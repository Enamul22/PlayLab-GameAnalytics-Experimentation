# Architecture and data contracts

The owner-run pipeline and the public read-only app have separate execution paths. UI imports neither the generator nor ingestion. `playlab.analysis` reads modeled DuckDB tables and the frozen design; it does not read simulator parameters or latent outcomes. An automated boundary test makes any source-file read fail during analysis.

```mermaid
flowchart LR
  P[Players + assignments] --> I[Cutoff-scoped ingestion]
  E[Gameplay deliveries] --> I
  M[Expected-count manifests] --> I
  I --> S[dbt stg_events]
  S --> D[dbt player_day]
  D --> X[dbt experiment_player]
  X --> A[Python statistical analysis]
  A --> R[experiment_results + JSON reports]
  D --> F[Prepared Parquet snapshots]
  R --> F
  F --> U[Streamlit + Plotly]
```

## Sources

Timestamps are UTC, stored as timezone-naive timestamps with a single documented UTC interpretation. All source times must be non-null; event time must be at/after installation and no later than ingestion. IDs are strings. Source files are immutable Parquet deliveries.

| Dataset | Grain and key | Fields and relationships |
| --- | --- | --- |
| Players | One row per `player_id` | `installed_at` first server entry, country, platform, device, game_version. Four countries: Canada, Finland, Germany, Sweden; Android/iOS; Low/Mid/High devices. |
| Experiments | One definition per experiment ID in `data/design.json` | Name, hypothesis, control/treatment, enrollment dates, final-analysis timestamp; shared allocation, sample plan, primary outcome, alpha/power, worthwhile and safety thresholds. Complete outcome windows are defined in the metric dictionary. |
| Assignments | One row per player, exactly one experiment | `experiment_id`, `player_id`, `variant`, `assigned_at`, country/platform/device/version captured at entry. Assignment time equals installation; valid player foreign key. Stable 50/50 intended allocation. |
| Gameplay | One logical event per `event_id`, potentially repeated deliveries | Player, optional session, event_name, event_at, ingested_at, batch_id, schema_version=1, game_version; typed nullable `duration_seconds` and `level`. Accepted names: session_start/end, tutorial_start/complete, level_start/complete, reward_claim, crash, heartbeat. |
| Manifests | One batch per UTC event date | `batch_id`=event date, source_date, expected_records, declared_at, outcome. Declaration is available 48 hours after the date closes. Counts include heartbeat telemetry; they count logical IDs rather than retransmissions. |
| Coverage | One UTC date | Expected records, received unique events, complete and due flags. Observed inactivity is available only when coverage is complete. |

`ingested_at` models when a record became available. Installation and authoritative assignment are available at first server entry in this simulation. A production source would also need delivery history for corrections to these dimensions.

## Models

- **`stg_events` (view):** cutoff-visible canonical events. Uniqueness, relationships, accepted values and temporal/duration invariants are tested.
- **`player_day` (dbt incremental, delete+insert):** unique player/date, installation days 0–14 up to the snapshot date. Explicit inactive calendar rows retain source completeness; counts sessions and levels, any qualifying activity, measured session seconds and unmeasured sessions. First ending/crash determines measured duration, not the longest duplicate ending. Actual inactivity contributes zero only with complete coverage.
- **`experiment_player` (dbt table):** exactly one row per authoritative assignment. Includes all assigned players, pre-assignment dimensions, D1/D7, ordered 24-hour funnel outcomes, any crash days 0–7, playtime days 0–6, source completeness and per-window readiness. No tutorial/reward/retention filter selects the primary population.
- **`experiment_results` (Python analysis → DuckDB table):** one row per experiment/metric, with successes, denominators, effect, intervals, cutoff, analysis version and validity. Statistical functions run in Python rather than fragile handwritten SQL. Five metrics × three experiments = 15 rows per snapshot.
- **Prepared outputs:** compressed player-day, experiment-player, experiment-results, coverage and reports for final and historical snapshots; a separate diagnostic report and SHA-256 manifest. The app scans prepared player-day with an in-memory DuckDB connection for filtered DAU, and caches player/report loading.

## Validity and failure handling

Source/model tests check key uniqueness, non-null fields, relationships, accepted categories, source join losses, first-entry assignment, event times, duration bounds and duration/timestamp consistency. Duplicate deliveries do not inflate metrics. Conflicting payloads are recorded persistently in `raw.conflicts`; subsequent runs remain blocked until an explicit reviewed full rebuild from corrected source data.

The diagnostic removes the 10 March batch in an isolated database while preserving its expected manifest. PL-03 is blocked; unaffected experiments retain their clean recommendations. Assignment SRM remains valid, demonstrating that balance cannot establish telemetry completeness. The default artifacts contain no deliberate failure.

Limits: a correct manifest cannot detect telemetry never emitted upstream, a correctly counted but semantically wrong payload, or unmodeled cross-device identity errors. The model assumes immutable source files and rejects rewritten/deleted historical files during incremental runs.
