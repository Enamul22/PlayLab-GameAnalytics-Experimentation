import hashlib
import json
from datetime import date
from pathlib import Path

from streamlit.testing.v1 import AppTest

from playlab.ui import DATA, load, query_days


def widget(items, label):
    return next(x for x in items if x.label == label)


def test_prepared_integrity_and_daily_zero_dates():
    manifest = json.loads((DATA / "manifest.json").read_text())
    for key, digest in manifest.items():
        assert hashlib.sha256((DATA / key).read_bytes()).hexdigest() == digest
    ep, reports = load("final")
    assert len(ep) == 60000 and ep.player_id.nunique() == 60000
    daily = query_days(
        "final",
        list(ep.country.unique()),
        list(ep.platform.unique()),
        list(ep.game_version.unique()),
        date(2026, 1, 1),
        date(2026, 1, 7),
    )
    assert len(daily) == 7 and daily.iloc[:4].dau.sum() == 0
    assert daily.complete.all()
    diagnostic = json.loads((DATA / "diagnostic.json").read_text())
    assert diagnostic[2]["recommendation"] == "Results blocked"
    assert diagnostic[2]["srm_p"] >= 0.001  # completeness fails despite balanced assignments
    assert reports[2]["recommendation"] == "Keep current version"


def test_ui_navigation_filters_segments_and_report():
    at = AppTest.from_file(str(Path(__file__).parents[1] / "app.py"), default_timeout=30).run()
    assert not at.exception
    assert len(at.tabs) == 2
    outcomes = at.dataframe[0].value
    assert outcomes.iloc[1]["Denominator"] == 60000
    # The all-player estimate is weighted by cohort denominators.
    cohorts = at.dataframe[2].value
    assert cohorts.Returned.sum() == outcomes.iloc[1]["Players"]
    widget(at.selectbox, "Open experiment").select("Shorter onboarding").run()
    assert not at.exception
    assert at.query_params["experiment"] == "PL-01"
    official = at.success[0].value
    widget(at.selectbox, "Breakdown").select("device").run()
    widget(at.selectbox, "Segment").select("Low").run()
    assert not at.exception and at.success[0].value == official
    assert len(at.get("download_button")) == 1
    at.button[0].click().run()
    assert not at.exception and "experiment" not in at.query_params
    widget(at.multiselect, "Experiment name").set_value(["Shorter onboarding"]).run()
    widget(at.multiselect, "Recommendation").set_value(["Keep current version"]).run()
    assert any("No experiments match" in x.value for x in at.info)
    widget(at.multiselect, "Country").set_value([]).run()
    assert any("No players match" in x.value for x in at.info)
    assert not at.exception


def test_historical_unavailable_outcomes_and_diagnostic():
    at = AppTest.from_file(str(Path(__file__).parents[1] / "app.py"), default_timeout=30).run()
    widget(at.selectbox, "Data snapshot").select("provisional").run()
    assert not at.exception
    cohort = at.dataframe[2].value
    assert "Not yet observed" in cohort["D7 retention"].values
    table = at.dataframe[3].value
    assert table.iloc[2]["Recommendation"] == "Collecting data"
    assert table.iloc[2]["Mature"] < table.iloc[2]["Assigned"]
    at.checkbox[0].check().run()
    assert at.dataframe[3].value.iloc[2]["Recommendation"] == "Results blocked"
    assert not at.exception
