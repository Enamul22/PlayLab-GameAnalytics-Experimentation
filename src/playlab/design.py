"""Frozen experiment configuration; written before outcomes are generated."""

import json
from pathlib import Path

from statsmodels.stats.power import NormalIndPower
from statsmodels.stats.proportion import proportion_effectsize

VERSION = "design-1.0"
SEED = 420
START = "2026-01-01"
END = "2026-03-31"
CUTOFF = "2026-03-31T23:59:59"
ALLOWANCE_HOURS = 48
EXPERIMENTS = [
    dict(
        id="PL-01",
        name="Shorter onboarding",
        start="2026-01-05",
        end="2026-01-18",
        final="2026-01-29T00:00:00",
        hypothesis="Fewer mandatory steps will improve day-seven return without increasing crashes.",
        control="Six mandatory tutorial steps",
        treatment="Three mandatory tutorial steps",
    ),
    dict(
        id="PL-02",
        name="Daily reward redesign",
        start="2026-02-02",
        end="2026-02-15",
        final="2026-02-26T00:00:00",
        hypothesis="A clearer daily-reward presentation will improve day-seven return without increasing crashes.",
        control="Standard reward panel",
        treatment="Redesigned reward panel",
    ),
    dict(
        id="PL-03",
        name="Tutorial animation update",
        start="2026-03-02",
        end="2026-03-15",
        final="2026-03-26T00:00:00",
        hypothesis="Richer tutorial animation will improve day-seven return while meeting the crash margin.",
        control="Standard tutorial animation",
        treatment="Richer tutorial animation",
    ),
]


def plan():
    required = int(
        __import__("math").ceil(
            NormalIndPower().solve_power(
                effect_size=abs(proportion_effectsize(0.24, 0.26)),
                alpha=0.05,
                power=0.8,
                ratio=1,
                alternative="two-sided",
            )
        )
    )
    return dict(
        version=VERSION,
        seed=SEED,
        period=[START, END],
        cutoff=CUTOFF,
        baseline_retention=0.24,
        detectable_difference=0.02,
        alpha=0.05,
        power=0.8,
        minimum_per_arm=required,
        planned_per_experiment=20000,
        allocation=0.5,
        worthwhile=0.01,
        crash_margin=0.005,
        srm_alpha=0.001,
        allowance_hours=ALLOWANCE_HOURS,
        assignment_unit="player",
        primary="Calendar day-seven retention",
        experiments=EXPERIMENTS,
    )


def freeze(path: Path):
    body = json.dumps(plan(), indent=2) + "\n"
    if path.exists() and path.read_text() != body:
        raise ValueError("An existing frozen design differs")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body)
