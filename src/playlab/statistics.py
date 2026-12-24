"""Score/Wilson-based intervals and a fixed, shared release policy."""

import numpy as np
from scipy.stats import chisquare, fisher_exact
from statsmodels.stats.proportion import confint_proportions_2indep


def compare(tc, tn, cc, cn):
    if min(tn, cn) <= 0:
        return dict(
            control=None,
            treatment=None,
            difference=None,
            relative=None,
            low=None,
            high=None,
            one_low=None,
            one_high=None,
            p=None,
        )
    if not (0 <= tc <= tn and 0 <= cc <= cn):
        raise ValueError("Invalid binomial counts")
    low, high = confint_proportions_2indep(
        tc, tn, cc, cn, method="newcomb", compare="diff", alpha=0.05
    )
    one_low, one_high = confint_proportions_2indep(
        tc, tn, cc, cn, method="newcomb", compare="diff", alpha=0.10
    )
    t, c = tc / tn, cc / cn
    return dict(
        control=c,
        treatment=t,
        difference=t - c,
        relative=(t - c) / c if c else None,
        low=float(low),
        high=float(high),
        one_low=float(one_low),
        one_high=float(one_high),
        p=float(fisher_exact([[tc, tn - tc], [cc, cn - cc]]).pvalue),
    )


def balance(control, treatment, allocation=0.5):
    n = control + treatment
    return (
        float(chisquare([control, treatment], [n * (1 - allocation), n * allocation]).pvalue)
        if n
        else None
    )


def decide(retention, crash, *, blocked=False, final=False, sample_ok=True):
    if blocked:
        return (
            "Results blocked",
            "Data or assignment checks failed. Repair the source before interpreting an effect.",
        )
    if not final:
        return (
            "Collecting data",
            "Enrollment, observation or the 48-hour arrival allowance is still open.",
        )
    if not sample_ok:
        return (
            "Inconclusive",
            "Enrollment is closed below the planned sample target; precision is insufficient for the planned design.",
        )
    if retention["low"] is None or crash["one_high"] is None:
        return "Inconclusive", "A comparison needs observed outcomes in both groups."
    if retention["high"] < 0:
        return (
            "Keep current version",
            "The retention interval lies below zero, indicating retention harm.",
        )
    if crash["one_low"] > 0.005:
        return (
            "Keep current version",
            "The crash increase exceeds the 0.5 percentage-point margin with one-sided 95% evidence.",
        )
    if retention["low"] > 0 and retention["difference"] >= 0.01 and crash["one_high"] < 0.005:
        return (
            "Recommend rollout",
            "Retention improved, the observed gain meets 1 percentage point, and the crash upper bound is below 0.5 percentage points.",
        )
    if crash["one_high"] >= 0.005:
        return "Inconclusive", "The evidence cannot yet exclude an unacceptable crash increase."
    if retention["difference"] < 0.01:
        return (
            "Inconclusive",
            "The observed retention benefit is below the 1 percentage-point worthwhile threshold.",
        )
    return "Inconclusive", "The retention interval still includes no improvement."


def pp(v):
    return "Not observed" if v is None or not np.isfinite(v) else f"{v * 100:+.2f} pp"
