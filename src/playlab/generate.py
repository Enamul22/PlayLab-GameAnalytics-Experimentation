"""Seeded offline simulator. Only this module accesses latent player traits."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .design import EXPERIMENTS, SEED, freeze

VERSION = "sim-1.0"
PARAMETERS = dict(
    retention_effects=[0.035, 0.002, 0.025],
    crash_baseline=0.025,
    animation_low_device_crash_effect=0.035,
    animation_other_crash_effect=0.002,
    tutorial=[0.84, 0.93],
    missing_session_end_probability=0.008,
)


def generate(root: Path, per_experiment=20000):
    freeze(root / "design.json")
    raw = root / "sources"
    raw.mkdir(parents=True, exist_ok=True)
    signature = dict(seed=SEED, version=VERSION, per_experiment=per_experiment)
    if (raw / "generation.json").exists():
        if json.loads((raw / "generation.json").read_text()) != signature:
            raise ValueError("Use a separate output directory for another simulation size")
        return
    rng = np.random.default_rng(SEED)
    players = []
    assignments = []
    events = []
    truth = []
    counts = {}
    part = 0
    serial = 0

    def emit(pid, sid, name, ts, game_version, **props):
        nonlocal serial
        serial += 1
        delay = float(rng.uniform(0, 6) if rng.random() < 0.95 else rng.uniform(24, 42))
        day = str(ts.date())
        counts[day] = counts.get(day, 0) + 1
        events.append(
            dict(
                event_id=f"E{serial:09}",
                player_id=pid,
                session_id=sid,
                event_name=name,
                event_at=ts,
                ingested_at=ts + pd.Timedelta(hours=delay),
                batch_id=day,
                schema_version=1,
                game_version=game_version,
                duration_seconds=props.get("duration_seconds"),
                level=props.get("level"),
            )
        )

    def flush():
        nonlocal part
        if events:
            frame = pd.DataFrame(events)
            frame["duration_seconds"] = frame.duration_seconds.astype("Int64")
            frame["level"] = frame.level.astype("Int64")
            frame.to_parquet(raw / f"events-{part:03}.parquet", index=False)
            part += 1
            events.clear()

    for exp_i, exp in enumerate(EXPERIMENTS):
        for i in range(per_experiment):
            pid = f"P{exp_i * per_experiment + i + 1:06}"
            variant = "treatment" if rng.random() < 0.5 else "control"
            entry = pd.Timestamp(exp["start"]) + pd.Timedelta(
                seconds=int(rng.integers(0, 14 * 86400))
            )
            country = rng.choice(["Finland", "Sweden", "Germany", "Canada"])
            platform = rng.choice(["Android", "iOS"], p=[0.62, 0.38])
            device = rng.choice(["Low", "Mid", "High"], p=[0.28, 0.47, 0.25])
            gv = rng.choice(["1.0.0", "1.0.1", "1.1.0"])
            trait = float(rng.beta(2, 3))
            base = (
                0.17
                + 0.17 * trait
                + (0.015 if device == "High" else -0.01 if device == "Low" else 0)
            )
            r7 = float(
                np.clip(
                    base
                    + (PARAMETERS["retention_effects"][exp_i] if variant == "treatment" else 0),
                    0.02,
                    0.9,
                )
            )
            extra = (
                (0.035 if device == "Low" else 0.002)
                if exp_i == 2 and variant == "treatment"
                else 0
            )
            crash = bool(rng.random() < 0.025 + extra)
            tutorial = bool(
                rng.random() < (0.93 if exp_i == 0 and variant == "treatment" else 0.84)
            )
            start_tutorial = bool(tutorial or rng.random() < 0.94)
            active = [True] + [
                bool(
                    rng.random()
                    < np.clip(
                        (0.46 if d == 1 else base * 1.25 if d < 7 else r7 if d == 7 else base * 0.7)
                        + (0.02 if exp_i == 0 and variant == "treatment" and d < 7 else 0),
                        0.02,
                        0.9,
                    )
                )
                for d in range(1, 15)
            ]
            players.append(
                dict(
                    player_id=pid,
                    installed_at=entry,
                    country=country,
                    platform=platform,
                    device=device,
                    game_version=gv,
                )
            )
            assignments.append(
                dict(
                    experiment_id=exp["id"],
                    player_id=pid,
                    variant=variant,
                    assigned_at=entry,
                    country=country,
                    platform=platform,
                    device=device,
                    game_version=gv,
                )
            )
            truth.append(dict(player_id=pid, retention_probability=r7, latent_engagement=trait))
            for d, play in enumerate(active):
                day = entry.normalize() + pd.Timedelta(days=d)
                emit(pid, None, "heartbeat", max(entry, day + pd.Timedelta(hours=23)), gv)
                if not play:
                    continue
                for session in range(1 + min(int(rng.poisson(0.7)), 3)):
                    ts = (
                        entry
                        if d == 0 and session == 0
                        else max(entry, day + pd.Timedelta(seconds=int(rng.integers(600, 82000))))
                    )
                    # No session crosses midnight: first entry is moved only for duration, never its date.
                    available = max(1, int(((day + pd.Timedelta(days=1)) - ts).total_seconds()) - 1)
                    duration = min(available, int(np.clip(rng.gamma(2.2, 170), 60, 1800)))
                    sid = f"{pid}-{d}-{session}"
                    emit(pid, sid, "session_start", ts, gv)
                    if d == 0 and session == 0:
                        if start_tutorial:
                            emit(
                                pid,
                                sid,
                                "tutorial_start",
                                ts + pd.Timedelta(seconds=duration * 0.05),
                                gv,
                            )
                        if tutorial:
                            emit(
                                pid,
                                sid,
                                "tutorial_complete",
                                ts
                                + pd.Timedelta(
                                    seconds=duration
                                    * (0.2 if exp_i == 0 and variant == "treatment" else 0.35)
                                ),
                                gv,
                            )
                    for level in range(1 + int(rng.integers(0, 3))):
                        offset = duration * (0.45 + level * 0.15)
                        emit(
                            pid,
                            sid,
                            "level_start",
                            ts + pd.Timedelta(seconds=offset),
                            gv,
                            level=d * 3 + level + 1,
                        )
                        if rng.random() < 0.83 and (d > 0 or tutorial):
                            emit(
                                pid,
                                sid,
                                "level_complete",
                                ts + pd.Timedelta(seconds=offset + duration * 0.05),
                                gv,
                                level=d * 3 + level + 1,
                            )
                    if d > 0:
                        emit(
                            pid, sid, "reward_claim", ts + pd.Timedelta(seconds=duration * 0.15), gv
                        )
                    if crash and d == 0 and session == 0:
                        emit(
                            pid,
                            sid,
                            "crash",
                            ts + pd.Timedelta(seconds=max(1, int(duration * 0.9))),
                            gv,
                            duration_seconds=max(1, int(duration * 0.9)),
                        )
                    elif rng.random() >= 0.008:
                        emit(
                            pid,
                            sid,
                            "session_end",
                            ts + pd.Timedelta(seconds=duration),
                            gv,
                            duration_seconds=duration,
                        )
            if (i + 1) % 1000 == 0:
                flush()
    flush()
    pd.DataFrame(players).to_parquet(raw / "players.parquet", index=False)
    pd.DataFrame(assignments).to_parquet(raw / "assignments.parquet", index=False)
    manifests = [
        dict(
            batch_id=str(d.date()),
            source_date=str(d.date()),
            expected_records=counts.get(str(d.date()), 0),
            declared_at=d + pd.Timedelta(days=3),
            outcome="complete",
        )
        for d in pd.date_range("2026-01-01", "2026-03-31")
    ]
    pd.DataFrame(manifests).to_parquet(raw / "manifests.parquet", index=False)
    hidden = root / "offline_validation"
    hidden.mkdir(exist_ok=True)
    (hidden / "parameters.json").write_text(json.dumps(PARAMETERS, indent=2))
    pd.DataFrame(truth).to_parquet(hidden / "latent.parquet", index=False)
    (raw / "generation.json").write_text(json.dumps(signature))
