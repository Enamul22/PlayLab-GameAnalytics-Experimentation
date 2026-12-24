"""Independent repeated trials, not alternative seeds for the public demonstration."""

import json

import numpy as np
from statsmodels.stats.proportion import proportion_confint

from .statistics import compare, decide

SCENARIOS = [
    ("A/A", 0, 0),
    ("Useful benefit", 0.03, 0),
    ("Negligible benefit", 0.002, 0),
    ("Retention harm", -0.03, 0),
    ("Crash trade-off", 0.025, 0.02),
    ("Uncertain guardrail", 0.025, 0.003),
]


def evaluate(path, repetitions=3000):
    rng = np.random.default_rng(91822)
    out = []
    for name, effect, crash_effect in SCENARIOS:
        cover = positive = 0
        recommendations = {}
        recovered = []
        for _ in range(repetitions):
            cc, tc = rng.binomial(10000, [0.24, 0.24 + effect])
            cr, tr = rng.binomial(10000, [0.025, 0.025 + crash_effect])
            retention = compare(int(tc), 10000, int(cc), 10000)
            crash = compare(int(tr), 10000, int(cr), 10000)
            cover += retention["low"] <= effect <= retention["high"]
            positive += retention["low"] > 0 or retention["high"] < 0
            recommendation, _ = decide(retention, crash, final=True)
            recommendations[recommendation] = recommendations.get(recommendation, 0) + 1
            recovered.append(retention["difference"])
        lo, hi = proportion_confint(cover, repetitions, method="wilson")
        flo, fhi = proportion_confint(positive, repetitions, method="wilson")
        out.append(
            dict(
                scenario=name,
                true_retention_effect=effect,
                true_crash_effect=crash_effect,
                repetitions=repetitions,
                mean_estimated_effect=float(np.mean(recovered)),
                coverage=cover / repetitions,
                coverage_mc95=[float(lo), float(hi)],
                interval_excludes_zero=positive / repetitions,
                exclusion_mc95=[float(flo), float(fhi)],
                decisions=recommendations,
            )
        )
    result = dict(
        seed=91822, method="Newcombe/Wilson difference intervals; fixed policy", scenarios=out
    )
    path.write_text(json.dumps(result, indent=2) + "\n")
    return result
