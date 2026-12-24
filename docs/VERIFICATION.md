# Verification record

## Executed locally

- **27 Python/AppTest tests:** independent eight-player fixture verifies all-assigned inclusion, no-activity players, repeated crashes counted once, missing duration denominators, late D7 arrivals and full 24-hour tutorial windows across midnight. Tests cover zero/all successes, empty denominators, percentage-point/relative formatting, weighted cohort aggregation, under-target/blocked/collecting/harm/safety decisions, authoritative-assignment SRM, missing assignments, invalid schema, conflicts that remain blocking beyond the lookback, immutable source rewrites and repeatable artifact manifests.
- **AppTest:** both tabs render, details/back and JSON report control work, country/experiment empty selections are graceful, historical unavailable cohorts remain unavailable, segment exploration preserves the official recommendation, and diagnostic telemetry blocks PL-03. All committed artifact checksums are verified.
- **dbt:** three models and **18 data tests** pass on the full 60,000-player dataset. [Recorded output](evidence/dbt-verification.log).
- **Full pipeline:** 3,856,667 events →900,000 player-day rows →60,000 experiment-player rows →15 experiment-result rows. March 18 incremental/full equality has zero differing rows; the final rerun adds no events and leaves inference unchanged. The separate incomplete March 10 source blocks PL-03 despite assignment balance.
- **Statistical evaluation:** 18,000 independent trials across six predefined scenarios. A/A interval exclusion and coverage agree with nominal behaviour within Monte Carlo uncertainty. [Evaluation and limits](EVALUATION.md).
- **Packaging:** pinned dependencies installed into a fresh Python 3.12 environment; a separate clean checkout copy runs all tests using only committed source/prepared files, without an untracked database, credentials or full data generation. `pip check`, Ruff lint/format, Python compilation and a Python wheel build pass. The compact pipeline (120 players per experiment, 50 evaluation repetitions) also completes.

## Browser inspection

Inspected locally in Chrome on desktop (1600-pixel screenshot width) and a narrow phone layout (433 CSS-pixel effective width; requested viewport 390, browser scaling applied). The page had equal viewport/document width in the narrow check, with no page-wide horizontal overflow. Tables retain their own horizontal scrolling, while metrics stack and text/chart content fit the column. This is responsive emulation, not a physical-device test.

Executed interactions: both main tabs; experiment table checkbox row selection and alternate picker; detail/back navigation; country filtering and empty selection; date-window editing; effect charts; expanded glossary and exploratory segment control; JSON report downloaded successfully; historical March 15 cohort displays “Not yet observed” with zero available denominator and 1,466 assigned players. Screenshots are actual application captures:

- [Game Overview](screenshots/overview-desktop.jpg)
- [Experiment decision and evidence](screenshots/experiment-desktop.jpg)
- [Phone decision view](screenshots/experiment-phone.jpg)
- [Historical unavailable cohort](screenshots/historical-unavailable.jpg)

AppTest additionally exercises the experiment/status empty intersection, device segment selection and the isolated diagnostic. It does not replace the browser layout inspection. Keyboard-friendly controls use Streamlit’s standard components; a formal assistive-technology accessibility audit was not performed.

## CI and hosting checks

The GitHub workflow runs dependency consistency, lint/format, compilation, tests and a compact end-to-end pipeline on Linux after publishing. See [the GitHub workflow runs](https://github.com/Enamul22/PlayLab-GameAnalytics-Experimentation/actions/workflows/checks.yml) for Linux execution records. A Dockerfile is supplied, but a Docker engine is unavailable in the local environment, so a container build/run has not been executed. Streamlit Community Cloud deployment has not been performed; [HOSTING](HOSTING.md) provides the manual steps.

Synthetic data cannot validate real-game instrumentation, causal assumptions or actual release impact. Source manifests cannot detect missing emission upstream. Missing-duration playtime is descriptive with explicit available/assigned counts. Exploratory intervals are unadjusted. Benchmarks report the observed incremental overhead rather than claiming a speedup.
