from pathlib import Path

import duckdb
import pandas as pd

from playlab.analysis import analyze
from playlab.ingest import ingest
from playlab.pipeline import build, equivalence


def test_independent_metric_fixture(modeled):
    root, db, reports, q, _ = modeled
    with duckdb.connect(str(db), read_only=True) as c:
        f = c.execute("select * from experiment_player order by player_id").df()
        days = c.execute("select * from player_day where player_id='F4'").df()
    assert len(f) == 8  # includes non-returners and non-completers
    assert f[f.player_id < "F6"].d7.sum() == 2
    assert f[f.player_id < "F6"].crash.sum() == 1  # repeated crashes, one player
    assert f[f.player_id == "F0"].tutorial.item()
    assert not f[f.player_id == "F1"].tutorial.item()  # after full 24 hours
    assert f[f.player_id == "F0"].first_level.item()
    assert not f[f.player_id == "F4"].d7.item()  # heartbeat is not qualifying activity
    assert f[f.player_id == "F5"].unmeasured_sessions.item() == 1
    assert f[f.player_id == "F7"].playtime_seconds.item() == 0
    assert not f[f.player_id == "F7"].d7.item()
    r = reports[0]["metrics"][0]
    assert r["control_n"] == 3 and r["treatment_n"] == 4
    assert r["control_success"] == 2 and r["treatment_success"] == 0
    assert reports[0]["metrics"][-1]["treatment_n"] == 3
    assert reports[0]["metrics"][-1]["treatment_assigned"] == 4
    assert not days[days.day == pd.Timestamp("2026-01-12")].active.item()
    assert days.source_complete.all() and not q["critical"]


def test_replay_late_cutoff_idempotency_and_incremental(fixture_source, tmp_path):
    inc = tmp_path / "inc.duckdb"
    full = tmp_path / "full.duckdb"
    build(fixture_source, "2026-01-12T23:59:59", inc, full=True, target=7)
    with duckdb.connect(str(inc), read_only=True) as c:
        assert not c.execute(
            "select mature from experiment_player where player_id='F0'"
        ).fetchone()[0]
        assert (
            c.execute(
                "select count(*) from raw.events where event_at::date='2026-01-12' and event_name='session_start'"
            ).fetchone()[0]
            == 0
        )
    build(fixture_source, "2026-01-16T23:59:59", inc, target=7)
    build(fixture_source, "2026-01-16T23:59:59", full, full=True, target=7)
    assert equivalence(inc, full) == dict(player_day=0, experiment_player=0)
    before = analyze(
        inc, "2026-01-16T23:59:59", ingest(fixture_source, inc, "2026-01-16T23:59:59"), 7
    )
    build(fixture_source, "2026-01-16T23:59:59", inc, target=7)
    after = analyze(
        inc, "2026-01-16T23:59:59", ingest(fixture_source, inc, "2026-01-16T23:59:59"), 7
    )
    assert [r["metrics"] for r in before] == [r["metrics"] for r in after]


def test_diagnostics_and_identical_delivery(fixture_source, tmp_path):
    q = ingest(
        fixture_source, tmp_path / "missing.duckdb", "2026-03-31T23:59:59", "missing_assignment"
    )
    assert q["events_without_assignment"] > 0 and q["critical"]
    q = ingest(fixture_source, tmp_path / "conflict.duckdb", "2026-03-31T23:59:59", "conflict")
    assert q["conflicting_event_ids"] > 0 and q["critical"]
    # Replay an identical delivery in another physical file; event IDs still count once.
    raw = fixture_source / "sources"
    pd.read_parquet(raw / "events-000.parquet").head(1).to_parquet(
        raw / "events-replay.parquet", index=False
    )
    q = ingest(fixture_source, tmp_path / "replayed.duckdb", "2026-03-31T23:59:59")
    assert q["replayed_deliveries"] == 1 and q["conflicting_event_ids"] == 0
    assert not q["incomplete_dates"]
    (raw / "events-replay.parquet").unlink()


def test_truth_boundary(modeled, monkeypatch):
    root, db, reports, q, _ = modeled

    def no_files(*args, **kwargs):
        raise AssertionError("Analysis attempted to read a source file")

    monkeypatch.setattr(pd, "read_parquet", no_files)
    monkeypatch.setattr(Path, "read_text", no_files)
    after = analyze(db, "2026-03-31T23:59:59", q, 7)
    assert [r["metrics"] for r in after] == [r["metrics"] for r in reports]


def test_assignment_ratio_blocks_authoritative_population(modeled):
    root, db, reports, q, _ = modeled
    # Replicate assigned-player rows with distinct IDs, retaining valid outcome fields.
    # Deliberately skew all additional assignments to control; no post-treatment filter.
    with duckdb.connect(str(db)) as c:
        c.execute("create temp table saved as select * from experiment_player")
        c.execute(
            "insert into experiment_player select saved.* replace (player_id || x::varchar as player_id, 'control' as variant) from saved cross join range(100) t(x) where experiment_id='PL-01'"
        )
    try:
        r = analyze(db, "2026-03-31T23:59:59", q, 7)[0]
        assert r["srm_p"] < 0.001 and r["recommendation"] == "Results blocked"
    finally:
        with duckdb.connect(str(db)) as c:
            c.execute("delete from experiment_player where length(player_id)>2")


def test_immutable_source_rewrite_requires_rebuild(fixture_source, tmp_path):
    import pytest

    db = tmp_path / "immutable.duckdb"
    ingest(fixture_source, db, "2026-03-31T23:59:59")
    path = fixture_source / "sources/events-000.parquet"
    original = path.read_bytes()
    try:
        f = pd.read_parquet(path)
        f.loc[0, "schema_version"] = 99
        f.to_parquet(path, index=False)
        with pytest.raises(ValueError, match="[Ii]mmutable|[Cc]hanged|[Mm]odified"):
            ingest(fixture_source, db, "2026-03-31T23:59:59")
        q = ingest(fixture_source, db, "2026-03-31T23:59:59", full=True)
        assert q["invalid_events"] > 0 and q["critical"]
    finally:
        path.write_bytes(original)


def test_conflicts_remain_blocking_after_lookback_expires(fixture_source, tmp_path):
    db = tmp_path / "conflict-history.duckdb"
    q = ingest(fixture_source, db, "2026-03-20T23:59:59", "conflict")
    assert q["conflicting_event_ids"] > 0
    later = ingest(fixture_source, db, "2026-03-31T23:59:59")
    assert later["conflicting_event_ids"] == q["conflicting_event_ids"]
    assert later["critical"]


def test_manifest_can_be_sealed_repeatedly(tmp_path):
    import hashlib
    import json

    from playlab.pipeline import seal

    (tmp_path / "report.json").write_text("{}")
    seal(tmp_path)
    before = (tmp_path / "manifest.json").read_bytes()
    seal(tmp_path)
    assert (tmp_path / "manifest.json").read_bytes() == before
    assert json.loads(before) == {"report.json": hashlib.sha256(b"{}").hexdigest()}
