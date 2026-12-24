"""Cutoff-scoped ingestion with canonical event IDs and explicit source diagnostics."""

import hashlib
import json
from pathlib import Path

import duckdb
import pandas as pd

EVENT_NAMES = [
    "session_start",
    "session_end",
    "tutorial_start",
    "tutorial_complete",
    "level_start",
    "level_complete",
    "reward_claim",
    "crash",
    "heartbeat",
]


def ingest(root: Path, db: Path, cutoff: str, diagnostic=None, full=False):
    c = duckdb.connect(str(db))
    c.execute("set timezone='UTC'")
    c.execute("create schema if not exists raw")
    previous = (
        c.execute("select cutoff from raw.state").fetchone()[0]
        if c.execute(
            "select count(*) from information_schema.tables where table_schema='raw' and table_name='state'"
        ).fetchone()[0]
        else None
    )
    if full:
        previous = None
    if previous and pd.Timestamp(cutoff) < pd.Timestamp(previous):
        c.close()
        raise ValueError("An earlier replay needs a separate database or full rebuild")
    old = (
        c.execute("select event_id,player_id,cast(event_at as date) as day from raw.events").df()
        if previous
        else pd.DataFrame(columns=["event_id", "player_id", "day"])
    )
    raw = root / "sources"
    files = {
        str(p.resolve()): hashlib.sha256(p.read_bytes()).hexdigest() for p in raw.glob("*.parquet")
    }
    known = dict(c.execute("select path,sha256 from raw.files").fetchall()) if previous else {}
    if any(path not in files or files[path] != digest for path, digest in known.items()):
        c.close()
        raise ValueError("An immutable source file changed; review it and use a full rebuild")
    new_files = [path for path in files if path not in known]

    # File paths are owner-controlled local inputs, not UI strings.
    for table in ["players", "assignments"]:
        frame = pd.read_parquet(raw / f"{table}.parquet")
        frame = frame[
            frame["installed_at" if table == "players" else "assigned_at"] <= pd.Timestamp(cutoff)
        ]
        if diagnostic == "missing_assignment" and table == "assignments":
            frame = frame.iloc[1:]
        c.register("frame", frame)
        c.execute(f"create or replace table raw.{table} as select * from frame")
    c.execute(
        """create or replace temp table incoming as
        select * exclude(filename) from read_parquet(?,filename=true)
        where ingested_at<=cast(? as timestamp) and
        (? is null or ingested_at>cast(? as timestamp)-interval '72 hours'
         or filename in (select unnest(?::varchar[])))""",
        [str(raw / "events-*.parquet"), cutoff, previous, previous, new_files],
    )
    if previous:
        c.execute(
            "create or replace temp table delivery as select * from incoming union all select e.* from raw.events e semi join incoming i using(event_id)"
        )
    else:
        c.execute("create or replace temp table delivery as select * from incoming")
    if diagnostic == "incomplete_batch":
        c.execute("delete from delivery where batch_id='2026-03-10'")
    if diagnostic == "conflict":
        c.execute(
            "insert into delivery select event_id,player_id,session_id,'crash',event_at,ingested_at,batch_id,schema_version,game_version,duration_seconds,level from delivery limit 1"
        )
    payload = "hash(player_id,session_id,event_name,event_at,schema_version,game_version,duration_seconds,level)"
    if not previous:
        c.execute("create or replace table raw.conflicts (event_id varchar)")
    c.execute(
        f"insert into raw.conflicts select event_id from delivery group by event_id having count(distinct {payload})>1"
    )
    conflicts = c.execute("select count(distinct event_id) from raw.conflicts").fetchone()[0]
    duplicates = c.execute("select count(*)-count(distinct event_id) from delivery").fetchone()[0]
    c.execute(
        "create or replace temp table canonical as select * exclude(rn) from (select *,row_number() over(partition by event_id order by ingested_at,batch_id) rn from delivery) where rn=1"
    )
    if previous:
        c.execute(
            "insert into raw.events select n.* from canonical n anti join raw.events e using(event_id)"
        )
    else:
        c.execute("create or replace table raw.events as select * from canonical")
    orphan = c.execute(
        "select count(*) from raw.events e left join raw.assignments a using(player_id) where a.player_id is null"
    ).fetchone()[0]
    missing_assignment = c.execute(
        "select count(*) from raw.players p anti join raw.assignments a using(player_id)"
    ).fetchone()[0]
    bad = c.execute(
        "select count(*) from raw.events e left join raw.players p using(player_id) where p.player_id is null or e.event_id is null or e.player_id is null or e.event_name is null or e.event_at is null or e.ingested_at is null or e.event_at<p.installed_at or e.ingested_at<e.event_at or schema_version is null or schema_version<>1 or batch_id is null or batch_id<>cast(cast(e.event_at as date) as varchar) or e.game_version is null or duration_seconds<0 or duration_seconds>1800 or event_name not in (select unnest(?))",
        [EVENT_NAMES],
    ).fetchone()[0]
    assignment_duplicates = c.execute(
        "select count(*)-count(distinct player_id) from raw.assignments"
    ).fetchone()[0]
    assignment_bad = c.execute(
        "select count(*) from raw.assignments a left join raw.players p using(player_id) where p.player_id is null or assigned_at<>installed_at or variant is null or variant not in ('control','treatment') or a.country<>p.country or a.platform<>p.platform or a.device<>p.device"
    ).fetchone()[0]
    manifests = pd.read_parquet(raw / "manifests.parquet")
    c.register("manifests", manifests)
    c.execute(
        "create or replace table raw.manifests as select * from manifests where declared_at<=cast(? as timestamp)",
        [cutoff],
    )
    c.execute(
        """create or replace table raw.coverage as
      select cast(d.day as date) as day,m.expected_records,coalesce(r.received,0) received_records,
       m.batch_id is not null and m.expected_records=coalesce(r.received,0) and m.outcome='complete' complete,
       d.day+interval '3 days' <=cast(? as timestamp) due
      from generate_series(timestamp '2026-01-01',timestamp '2026-03-31',interval '1 day') d(day)
      left join raw.manifests m on cast(m.source_date as date)=d.day
      left join (select batch_id,count(*) received from raw.events group by 1) r on r.batch_id=m.batch_id""",
        [cutoff],
    )
    incomplete = c.execute("select day from raw.coverage where due and not complete").fetchall()
    current = c.execute(
        "select event_id,player_id,cast(event_at as date) as day from raw.events"
    ).df()
    newly = current[~current.event_id.isin(old.event_id)]
    c.register("new_keys", newly[["player_id", "day"]].drop_duplicates())
    c.execute(
        """create or replace table raw.changed_days as
       select player_id,cast(day as date) as day from new_keys
       union select p.player_id,cast(g.day as date) from raw.players p,
       lateral generate_series(cast(p.installed_at as date),least(cast(p.installed_at as date)+14,cast(? as date)),interval '1 day') g(day)
       where ? is null or g.day>=cast(? as date)-3""",
        [cutoff, previous, previous],
    )
    file_frame = pd.DataFrame([{"path": p, "sha256": h} for p, h in files.items()])
    c.register("file_frame", file_frame)
    c.execute("create or replace table raw.files as select * from file_frame")
    c.execute("create or replace table raw.state as select cast(? as timestamp) cutoff", [cutoff])
    report = dict(
        cutoff=cutoff,
        events=len(current),
        new_events=len(newly),
        incoming_deliveries=c.execute("select count(*) from incoming").fetchone()[0],
        replayed_deliveries=duplicates,
        conflicting_event_ids=conflicts,
        events_without_assignment=orphan,
        players_without_assignment=missing_assignment,
        invalid_events=bad,
        duplicate_assignments=assignment_duplicates,
        invalid_assignments=assignment_bad,
        incomplete_dates=[str(x[0]) for x in incomplete],
        changed_days=c.execute("select count(*) from raw.changed_days").fetchone()[0],
    )
    report["critical"] = any(
        report[k]
        for k in [
            "conflicting_event_ids",
            "events_without_assignment",
            "players_without_assignment",
            "invalid_events",
            "duplicate_assignments",
            "invalid_assignments",
        ]
    )
    signature = c.execute(f"select count(*),sum({payload})::varchar from raw.events").fetchone()
    report["snapshot"] = hashlib.sha256(
        json.dumps(
            [cutoff, signature, conflicts, orphan, report["incomplete_dates"]], sort_keys=True
        ).encode()
    ).hexdigest()
    c.close()
    return report
