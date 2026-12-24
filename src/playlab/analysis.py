"""Analysis consumes analytical tables and the frozen design, never simulator truth."""

import json
from datetime import timedelta
from pathlib import Path

import duckdb
import pandas as pd

from .design import EXPERIMENTS, plan
from .statistics import balance, compare, decide

VERSION = "analysis-1.0"
BINARY = {
    "d7": "Day-seven retention",
    "d1": "Day-one retention",
    "tutorial": "Tutorial completed within 24h",
    "crash": "Players with a crash, days 0–7",
}


def metric_table(frame):
    groups = {v: frame[frame.variant == v] for v in ["control", "treatment"]}
    rows = []
    for key, label in BINARY.items():
        c, t = groups["control"], groups["treatment"]
        cc, tc = int(c[key].sum()), int(t[key].sum())
        rows.append(
            dict(
                metric=key,
                label=label,
                control_success=cc,
                control_n=len(c),
                treatment_success=tc,
                treatment_n=len(t),
                unit="proportion",
                **compare(tc, len(t), cc, len(c)),
            )
        )
    measured = {v: g[g.unmeasured_sessions == 0] for v, g in groups.items()}
    cm, tm = measured["control"], measured["treatment"]
    c = float(cm.playtime_seconds.mean() / 60) if len(cm) else None
    t = float(tm.playtime_seconds.mean() / 60) if len(tm) else None
    rows.append(
        dict(
            metric="playtime",
            label="Measured playtime, days 0–6",
            unit="minutes",
            control=c,
            treatment=t,
            control_n=len(cm),
            treatment_n=len(tm),
            control_assigned=len(groups["control"]),
            treatment_assigned=len(groups["treatment"]),
            difference=t - c if t is not None and c is not None else None,
            low=None,
            high=None,
            relative=None,
        )
    )
    return rows


def analyze(db: Path, cutoff: str, quality: dict, target: int):
    conn = duckdb.connect(str(db))
    frame = conn.execute("select * from experiment_player").df()
    reports = []
    result_rows = []
    for config in EXPERIMENTS:
        f = frame[frame.experiment_id == config["id"]]
        final = pd.Timestamp(cutoff) >= pd.Timestamp(config["final"])
        usable = f[f.mature & f.complete]
        rows = metric_table(usable)
        ncontrol = int((f.variant == "control").sum())
        ntreatment = int((f.variant == "treatment").sum())
        srm = balance(ncontrol, ntreatment)
        first = pd.Timestamp(config["start"]).date()
        last = pd.Timestamp(config["end"]).date() + timedelta(days=7)
        gaps = [d for d in quality["incomplete_dates"] if first <= pd.Timestamp(d).date() <= last]
        blocked = quality["critical"] or bool(gaps) or (srm is not None and srm < 0.001)
        sample_ok = len(f) >= target and min(ncontrol, ntreatment) >= plan()["minimum_per_arm"]
        recommendation, reason = decide(
            rows[0],
            rows[3],
            blocked=blocked,
            final=final and len(usable) == len(f),
            sample_ok=sample_ok,
        )
        # A closed, fully observed small cohort cannot remain Collecting forever.
        if final and not sample_ok and not blocked:
            recommendation, reason = decide(rows[0], rows[3], final=True, sample_ok=False)
        segments = []
        for dimension in ["country", "platform", "device"]:
            for value, g in usable.groupby(dimension):
                measures = metric_table(g)
                segments.append(
                    dict(
                        dimension=dimension,
                        value=value,
                        n=len(g),
                        sparse=min(measures[0]["control_n"], measures[0]["treatment_n"]) < 100,
                        retention=measures[0],
                        crash=measures[3],
                    )
                )
        report = dict(
            **config,
            cutoff=cutoff,
            analysis_version=VERSION,
            configuration=plan(),
            planned_n=target,
            minimum_per_arm=plan()["minimum_per_arm"],
            assigned=len(f),
            control_assigned=ncontrol,
            treatment_assigned=ntreatment,
            mature=len(usable),
            srm_p=srm,
            blocked=bool(blocked),
            sample_ok=bool(sample_ok),
            finalized=bool(final),
            recommendation=recommendation,
            reason=reason,
            metrics=rows,
            segments=segments,
            validity={**quality, "incomplete_dates": gaps},
            snapshot=quality["snapshot"],
            caveats=[
                "Synthetic outcomes; no real-player effect established.",
                "Fixed-horizon full-population policy; segments are exploratory.",
                "Valid manifests cannot detect events never emitted by the game.",
                "The 1 pp worthwhile threshold concerns the observed effect, not a proven minimum true effect.",
                "Playtime excludes players with unmeasured sessions; both available and assigned denominators are reported.",
            ],
        )
        reports.append(report)
        result_rows.extend(
            dict(
                experiment_id=config["id"],
                analysis_version=VERSION,
                cutoff=cutoff,
                valid=not blocked,
                **r,
            )
            for r in rows
        )
    results = pd.DataFrame(result_rows)
    conn.register("results_frame", results)
    conn.execute("create or replace table experiment_results as select * from results_frame")
    conn.close()
    return reports


def export(db: Path, reports, destination: Path):
    destination.mkdir(parents=True, exist_ok=True)
    c = duckdb.connect(str(db), read_only=True)
    for name in ["player_day", "experiment_player", "experiment_results"]:
        c.execute(
            f"copy {name} to '{destination / name}.parquet' (format parquet,compression zstd)"
        )
    c.execute(
        f"copy raw.coverage to '{destination / 'coverage.parquet'}' (format parquet,compression zstd)"
    )
    c.close()
    (destination / "reports.json").write_text(json.dumps(reports, indent=2, allow_nan=False) + "\n")
