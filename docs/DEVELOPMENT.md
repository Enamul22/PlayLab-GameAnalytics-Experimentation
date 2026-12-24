# Development and reproducibility

Use Python 3.12 and the README quick start. `requirements.lock` pins the resolved Python environment, including test tools; `requirements.txt` installs those pins and the local package. `pip check` verifies compatibility. No environment secrets are required.

```sh
pytest -q
ruff check .
ruff format --check .
python -m compileall -q src app.py
playlab pipeline --output work/full --players-per-experiment 20000 --repetitions 3000
```

The full pipeline generates immutable sources once, then builds March 17, incrementally advances March 18, independently fully rebuilds March 18 and reconciles every player-day/player outcome in both directions. It exports the March 18 replay and March 31 final snapshot, repeats the final run to test idempotency, builds an isolated missing-batch diagnostic and runs six statistical scenarios. Existing sources are reused without resampling. Below-target compact CI experiments honestly stay inconclusive.

## Targeted update and replay

```python
from pathlib import Path
from playlab.pipeline import build, equivalence

root = Path("work/full").resolve()
build(root, "2026-03-17T23:59:59", root / "custom.duckdb", full=True)
build(root, "2026-03-18T23:59:59", root / "custom.duckdb")
build(root, "2026-03-18T23:59:59", root / "comparison.duckdb", full=True)
assert equivalence(root / "custom.duckdb", root / "comparison.duckdb") == {
    "player_day": 0,
    "experiment_player": 0,
}
```

Never move a database watermark backward; an earlier replay needs a separate database or explicit full rebuild. `full=True` clears canonical ingestion state and conflict history, so use it only after reviewing source corrections. Pipeline subprocesses have a five-minute per-dbt-command timeout.

## Incremental strategy

Each delivery file is SHA-256 tracked. Rewritten/deleted previously known files fail rather than silently changing history. Incoming canonical events use a 72-hour ingestion-time lookback; new physical files are read at every available event time up to cutoff, even if an old event date arrives late. Previously hidden future arrivals in existing files become visible as the watermark advances.

Canonical deduplication is by event ID. Identical delivery replays count once; non-identical payloads remain in a persistent conflict ledger and block conclusions. The earliest delivery is kept only for deterministic storage, not to assert the conflict is resolved. Changed player/date keys include new event dates plus the most recent four UTC dates, updating coverage maturity as well as facts. dbt replaces only these player-day keys; experiment-player/results are rebuilt from the smaller analytical layer.

This implementation also hashes source files, loads an ID index and verifies lookback deliveries, so incremental ingestion is not guaranteed faster. See the measured workload comparison. Assignment/dimension files are immutable source snapshots; corrections require a reviewed full rebuild.

## Committed and rebuilt files

- Committed: source/SQL/tests/docs, frozen design, prepared final/historical Parquet + JSON, separate diagnostic JSON, checksum manifest and measured evaluation evidence.
- Rebuilt under ignored `work/`: millions of raw events, manifest/player/assignment sources, DuckDB databases, dbt targets/logs and per-player latent truth.
- Downloadable in-app: one experiment report containing configuration, counts, metrics, validity, caveats, cutoff, analysis version and fingerprint. No external storage download is needed to launch the demo.

After an intentional validated rebuild, replace `data/prepared/` from the generated `prepared/` directory, copy evidence and rerun tests before committing. Keep raw databases out of Git. The app only needs the committed files; a clean-checkout AppTest verifies that assumption.
