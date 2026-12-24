# PlayLab — Game Analytics & Experimentation

[![Validate PlayLab](https://github.com/Enamul22/PlayLab-GameAnalytics-Experimentation/actions/workflows/checks.yml/badge.svg)](https://github.com/Enamul22/PlayLab-GameAnalytics-Experimentation/actions/workflows/checks.yml)

**Did a gameplay change improve the experience enough to release it?** PlayLab connects gameplay events, tested analytical tables and fixed-horizon experiment evidence to a clear release recommendation.

Aster Trail is a fictional casual mobile puzzle game with short levels, onboarding and daily rewards. All data and results here are **synthetic simulations**, covering **1 January–31 March 2026**, with a final data cutoff of **31 March 2026, 23:59:59 UTC**.

![Game overview](docs/screenshots/overview-desktop.jpg)

## Try it locally

Python **3.12** is the supported deployment target. No credentials, database service or secrets are needed.

```sh
git clone https://github.com/Enamul22/PlayLab-GameAnalytics-Experimentation.git
cd PlayLab-GameAnalytics-Experimentation
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run app.py
```

The app reads committed compact Parquet/JSON artifacts; opening it never generates events or runs dbt. Streamlit Community Cloud entrypoint: **`app.py`**. Deployment is prepared; a public deployment has not been made. See [hosting](docs/HOSTING.md).

## Workflow

- **Game Overview:** country/platform/version filters, distinct activity and installation windows, DAU, mature retention denominators, ordered onboarding funnel and cohort retention.
- **Experiments:** all three experiments, name/status filters, selectable rows and a keyboard-friendly experiment picker.
- **Experiment detail:** brief, decision, effect interval, crash guardrail, supporting metrics, exploratory segments, validity checks and downloadable JSON report.
- **Historical replay:** the 18 March snapshot shows incomplete observation windows without treating unavailable outcomes as zero.
- **Diagnostic:** an isolated missing-batch scenario blocks the affected experiment despite balanced assignments.

![Experiment detail](docs/screenshots/experiment-desktop.jpg)

## Simulated findings

These are observed estimates from the frozen seed, not measured effects on real players.

| Experiment | D7 retention change | Recommendation |
| --- | ---: | --- |
| Shorter onboarding | +3.67 percentage points | Recommend rollout |
| Daily reward redesign | −0.33 percentage points | Inconclusive |
| Tutorial animation update | +1.47 percentage points | Keep current version: crash harm |

Decisions come from shared tested rules. Supporting outcomes and exploratory segments cannot change the official full-population recommendation. A positive estimate alone is insufficient: uncertainty, observation maturity, source validity and crash safety all matter.

## Pipeline and validation

Python → idempotent DuckDB ingestion → SQL/dbt player-day and experiment-player models → statsmodels/SciPy analysis → read-only prepared artifacts → Streamlit/Plotly.

The full dataset contains **60,000 players, 3,856,667 events and 900,000 player-day rows**. A one-day incremental update added **61,389 events** and matched a full rebuild exactly. Monte Carlo evaluation uses 3,000 independent repetitions in each of six predefined scenarios; A/A false-positive frequency was 5.13%, with a Monte Carlo 95% interval of 4.40–5.98%.

```sh
pytest -q
ruff check .
ruff format --check .
# Full reproducible pipeline, including dbt tests, replay, diagnostics and evaluation:
playlab pipeline --output work/full --players-per-experiment 20000 --repetitions 3000
```

[Verification](docs/VERIFICATION.md) distinguishes executed checks from limitations. [Benchmarks](docs/BENCHMARKS.md) reports timings honestly, including incremental ingestion overhead.

## Documentation

- [Architecture and source/model contracts](docs/ARCHITECTURE.md)
- [Metric dictionary and release policy](docs/METRICS.md)
- [Frozen experiment plan and simulation](docs/SIMULATION.md)
- [Statistical evaluation](docs/EVALUATION.md)
- [Setup, rebuild and incremental processing](docs/DEVELOPMENT.md)
- [Streamlit and Docker hosting](docs/HOSTING.md)
- [Sources and licenses](docs/SOURCES.md)

The simulator is deliberately simplified; missing emission cannot be detected from source manifests alone, playtime with missing duration is explicitly unavailable, and exploratory intervals are unadjusted. This is a decision-support demonstration, not an automatic release system.

Built by **Enamul Haque**. MIT license.
