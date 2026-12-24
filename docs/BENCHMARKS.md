# Measured pipeline and app evidence

All measurements are local observations, not enterprise throughput claims. See [machine-readable run evidence](evidence/pipeline-evidence.json).

Environment: Python 3.12.16, macOS-27.2.1-arm64-arm-64bit; DuckDB 1.5.6, dbt Core 1.12.8, dbt-duckdb 1.12.0. One recorded pipeline execution; filesystem and library caches are not isolated, and these are not repeated performance estimates. Generated sources were reused from the immutable fixed seed for the release verification run; the first generation took 68.81 seconds.

| Workload | Canonical events | New events | Changed player/date keys | Ingest seconds | dbt seconds | Total seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| March 17 full | 3,483,171 | 3,483,171 | 788,568 | 4.51 | 5.19 | 9.97 |
| March 18 incremental | 3,544,560 | 61,389 | 94,189 | 14.01 | 4.25 | 18.53 |
| March 18 full | 3,544,560 | 3,544,560 | 805,679 | 4.18 | 4.71 | 9.15 |
| March 31 full | 3,856,667 | 3,856,667 | 900,000 | 3.92 | 4.78 | 8.97 |
| March 31 replay | 3,856,667 | 0 | 4,329 | 14.20 | 3.48 | 17.94 |

The March 18 update processes **61,389 newly available events**, with a 72-hour arrival lookback. It reads 291,189 candidate deliveries, including overlap already present in canonical storage. Its 94,189 changed keys are smaller than the full calendar output, but it also hashes all immutable files and builds the prior ID index. **The incremental update was slower overall than a full rebuild on this workload.** This implementation demonstrates correctness and reduced model replacement, not a speed improvement. Candidate workload differences make a speedup ratio inappropriate.

Full and incremental March 18 snapshots have **zero differing rows** in both `player_day` and `experiment_player` under bidirectional EXCEPT ALL. The final rerun adds zero events and preserves metric results and snapshot fingerprint. Final output is 900,000 player-day rows, 60,000 experiment-player rows and 15 result rows; raw events are 3,856,667.

## App artifacts and observed loading

Prepared artifacts total **13,863,516 bytes** (13.22 MiB), including both snapshots and reports. The largest file is about 6.4 MiB; raw events and databases are not committed.

AppTest script durations: 0.40s, 0.13s, 0.13s. The first session has a cold application-data cache; the next two reuse it. These figures exclude network transport, browser rendering and server startup; they are not public-host response times. Browser interaction was separately inspected locally on desktop and a narrow phone layout. [Raw observations](evidence/app-load.json).
