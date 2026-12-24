"""Owner-run reproducible pipeline. The UI never imports this module."""

import argparse
import hashlib
import json
import os
import platform
import subprocess
import time
from importlib.metadata import version
from pathlib import Path

import duckdb

from .analysis import analyze, export
from .design import CUTOFF
from .generate import generate
from .ingest import ingest

ROOT = Path(os.environ.get("PLAYLAB_ROOT", Path(__file__).resolve().parents[2]))


def dbt(db, cutoff, full=False, tests=True):
    env = {**os.environ, "PLAYLAB_DB": str(db.resolve())}
    args = [
        str(Path(__import__("sys").executable).parent / "dbt"),
        "build" if tests else "run",
        "--project-dir",
        str(ROOT / "dbt"),
        "--profiles-dir",
        str(ROOT / "dbt"),
        "--target-path",
        str(db.parent / (db.stem + "_dbt")),
        "--log-path",
        str(db.parent / (db.stem + "_logs")),
        "--vars",
        json.dumps({"cutoff": cutoff}),
    ]
    if full:
        args.append("--full-refresh")
    log = subprocess.run(args, env=env, capture_output=True, text=True, timeout=300)
    if log.returncode:
        raise RuntimeError(log.stdout[-6000:] + log.stderr[-1000:])
    return log.stdout


def build(root, cutoff, db, *, full=False, diagnostic=None, target=20000):
    tick = time.perf_counter()
    q = ingest(root, db, cutoff, diagnostic, full=full)
    ingestion = time.perf_counter() - tick
    logs = dbt(db, cutoff, full, tests=diagnostic is None)
    transformed = time.perf_counter() - tick - ingestion
    reports = analyze(db, cutoff, q, target)
    return (
        reports,
        dict(
            **q,
            ingestion_seconds=ingestion,
            dbt_seconds=transformed,
            total_seconds=time.perf_counter() - tick,
        ),
        logs,
    )


def equivalence(a, b):
    c = duckdb.connect(str(a))
    c.execute("attach '" + str(b).replace("'", "''") + "' as rebuilt")
    counts = {}
    for table in ["player_day", "experiment_player"]:
        delta = c.execute(
            f"select count(*) from ((select * from main.{table} except all select * from rebuilt.main.{table}) union all (select * from rebuilt.main.{table} except all select * from main.{table}))"
        ).fetchone()[0]
        counts[table] = delta
        if delta:
            raise ValueError(f"Incremental/full mismatch: {table}")
    c.close()
    return counts


def pipeline(root, per_experiment=20000, repetitions=3000):
    root.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    generate(root, per_experiment)
    generated = time.perf_counter() - start
    artifacts = root / "prepared"
    # A realistic one-day ingestion update, followed by a rebuild of the same snapshot.
    old = root / "incremental.duckdb"
    r0, b0, logs = build(root, "2026-03-17T23:59:59", old, full=True, target=per_experiment)
    r1, b1, logs1 = build(root, "2026-03-18T23:59:59", old, target=per_experiment)
    full = root / "rebuilt.duckdb"
    _, b2, _ = build(root, "2026-03-18T23:59:59", full, full=True, target=per_experiment)
    same = equivalence(old, full)
    export(old, r1, artifacts / "provisional")
    rfinal, bfinal, final_log = build(
        root, CUTOFF, root / "final.duckdb", full=True, target=per_experiment
    )
    export(root / "final.duckdb", rfinal, artifacts / "final")
    repeated, rerun, _ = build(root, CUTOFF, root / "final.duckdb", target=per_experiment)
    if [r["metrics"] for r in repeated] != [r["metrics"] for r in rfinal]:
        raise ValueError("Rerun changed inference")
    invalid, diag, _ = build(
        root,
        CUTOFF,
        root / "diagnostic.duckdb",
        full=True,
        diagnostic="incomplete_batch",
        target=per_experiment,
    )
    (artifacts / "diagnostic.json").write_text(
        json.dumps(invalid, indent=2, allow_nan=False) + "\n"
    )
    from .evaluate import evaluate

    evaluation = evaluate(root / "statistical-evaluation.json", repetitions)
    env = dict(
        python=platform.python_version(),
        platform=platform.platform(),
        packages={
            p: version(p)
            for p in ["duckdb", "dbt-core", "dbt-duckdb", "numpy", "statsmodels", "streamlit"]
        },
    )
    evidence = dict(
        environment=env,
        players=per_experiment * 3,
        generation_seconds=generated,
        initial=b0,
        incremental=b1,
        same_snapshot_full=b2,
        final=bfinal,
        rerun=rerun,
        diagnostic=diag,
        equality=same,
        incremental_added_events=b1["events"] - b0["events"],
        final_player_days=duckdb.sql(
            f"select count(*) from read_parquet('{artifacts / 'final/player_day.parquet'}')"
        ).fetchone()[0],
        benchmark_note="One-day incremental arrival workload versus full rebuild at the identical March 18 cutoff; not equivalent input workloads.",
    )
    (root / "pipeline-evidence.json").write_text(json.dumps(evidence, indent=2, default=str) + "\n")
    (root / "dbt-verification.log").write_text(final_log)
    seal(artifacts)
    return evidence, evaluation


def seal(artifacts: Path):
    """Content manifest excludes itself, including on repeated exports."""
    manifest = {
        str(p.relative_to(artifacts)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in artifacts.rglob("*")
        if p.is_file() and p.name != "manifest.json"
    }
    (artifacts / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=["pipeline"])
    p.add_argument("--output", type=Path, default=ROOT / "work")
    p.add_argument("--players-per-experiment", type=int, default=20000)
    p.add_argument("--repetitions", type=int, default=3000)
    a = p.parse_args()
    pipeline(a.output.resolve(), a.players_per_experiment, a.repetitions)
    print("Generation, dbt checks, replay, diagnostics and statistical evaluation completed.")


if __name__ == "__main__":
    main()
