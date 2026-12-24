import pandas as pd
import pytest

from playlab.pipeline import build


@pytest.fixture(scope="session")
def fixture_source(tmp_path_factory):
    root = tmp_path_factory.mktemp("fixture")
    raw = root / "sources"
    raw.mkdir()
    players = []
    assignments = []
    events = []
    for i in range(8):
        pid = f"F{i}"
        entry = (
            pd.Timestamp("2026-01-05T23:55:00") if i != 6 else pd.Timestamp("2026-03-15T23:55:00")
        )
        exp = "PL-01" if i != 6 else "PL-03"
        players.append(
            dict(
                player_id=pid,
                installed_at=entry,
                country="Finland",
                platform="Android",
                device="Mid",
                game_version="1.0.0",
            )
        )
        assignments.append(
            dict(
                experiment_id=exp,
                player_id=pid,
                assigned_at=entry,
                variant="control" if i % 2 == 0 else "treatment",
                country="Finland",
                platform="Android",
                device="Mid",
                game_version="1.0.0",
            )
        )

        def add(name, ts, sid=None, duration=None, level=None, late=1):
            events.append(
                dict(
                    event_id=f"E{len(events)}",
                    player_id=pid,
                    session_id=sid,
                    event_name=name,
                    event_at=ts,
                    ingested_at=ts + pd.Timedelta(hours=late),
                    batch_id=str(ts.date()),
                    schema_version=1,
                    game_version="1.0.0",
                    duration_seconds=duration,
                    level=level,
                )
            )

        if i == 7:
            continue  # assigned entrant with no gameplay telemetry
        add("session_start", entry, pid + "s")
        if i != 5:
            add("session_end", entry + pd.Timedelta(seconds=60), pid + "s", 60)
        add("tutorial_start", entry + pd.Timedelta(seconds=10), pid + "s")
        if i == 0:
            add("tutorial_complete", entry + pd.Timedelta(hours=23), pid + "next")
            add("level_complete", entry + pd.Timedelta(hours=23, seconds=1), pid + "next", level=1)
        if i == 1:
            add("tutorial_complete", entry + pd.Timedelta(hours=24, seconds=1), pid + "next")
        if i in (0, 2):
            day = entry.normalize() + pd.Timedelta(days=7, hours=12)
            add("session_start", day, pid + "d7", late=30)
            add("session_end", day + pd.Timedelta(seconds=60), pid + "d7", 60, late=30)
        if i == 3:
            add("crash", entry + pd.Timedelta(seconds=5), pid + "s", 5)
            add("crash", entry + pd.Timedelta(seconds=6), pid + "s", 6)
        if i == 4:
            add("heartbeat", entry.normalize() + pd.Timedelta(days=7, hours=15))
    pd.DataFrame(players).to_parquet(raw / "players.parquet", index=False)
    pd.DataFrame(assignments).to_parquet(raw / "assignments.parquet", index=False)
    frame = pd.DataFrame(events)
    frame.duration_seconds = frame.duration_seconds.astype("Int64")
    frame.level = frame.level.astype("Int64")
    frame.to_parquet(raw / "events-000.parquet", index=False)
    counts = frame.groupby("batch_id").size().to_dict()
    pd.DataFrame(
        [
            dict(
                batch_id=str(d.date()),
                source_date=str(d.date()),
                expected_records=counts.get(str(d.date()), 0),
                declared_at=d + pd.Timedelta(days=3),
                outcome="complete",
            )
            for d in pd.date_range("2026-01-01", "2026-03-31")
        ]
    ).to_parquet(raw / "manifests.parquet", index=False)
    return root


@pytest.fixture(scope="session")
def modeled(fixture_source):
    db = fixture_source / "fixture.duckdb"
    reports, q, log = build(fixture_source, "2026-03-31T23:59:59", db, full=True, target=7)
    return fixture_source, db, reports, q, log
