# Metrics and release policy

## Observation windows

UTC calendar dates are used throughout. Assignment is at first server entry/install, before variant behaviour. D7 closes at the beginning of calendar day 8 after installation, followed by **48 hours of arrival allowance**. A fully mature comparison uses complete source coverage for days 0–7. Historical outcomes remain provisional until those requirements hold.

| Metric | Numerator / value | Denominator and window |
| --- | --- | --- |
| DAU | Distinct players with qualifying activity on event date | Activity-date population; selected days include explicit observed zero-activity dates. The average includes all selected dates, including explicitly marked provisional dates. It is not retention. |
| D1 retention | Any qualifying activity on installation calendar day 1 | All assigned players with complete D1 observation plus arrival allowance. |
| D7 retention, primary | Any qualifying activity on installation calendar day 7 | All assigned players in fully mature, complete cohorts. |
| Tutorial completion | Completion after tutorial start, within 24 hours of assignment | All assigned players with that full window plus arrival allowance. A near-midnight installation has 24 elapsed hours, not the remainder of its date. |
| Crash guardrail | Players with ≥1 crash on installation days 0–7 | All assigned players in fully mature, complete cohorts. Multiple crashes count one player. |
| Seven-day playtime | Cumulative measured session seconds /60 on installation days 0–6 | Complete-observation assigned players; players with any unmeasured session are excluded from the displayed descriptive mean and their number is explicit. Both available and assigned counts are reported. This is not a fully observed intention-to-treat playtime estimate when duration is missing. |

Qualifying activity: session_start, tutorial_start/complete, level_start/complete, reward_claim. Heartbeats and crash telemetry alone do not count as returns. Session duration is taken from the first end/crash, checked against timestamps and bounded to 0–1,800 seconds. Sessions are generated within one UTC date. Missing ending/duration is unmeasured, never silently replaced with measured zero. A player with genuinely no sessions and complete coverage has zero playtime.

The ordered first-24-hour funnel is assigned entry → tutorial start → tutorial completion → first-level completion; every step uses the eligible entrant denominator. Cohort retention combines sums of return counts and denominators, never unweighted cohort rates.

For experiment supporting rates, the app uses the same mature D7 population as the primary comparison. The overview can use each metric’s readiness flag and labels its separate denominators. Overview country/platform/version and date filters are descriptive and do not alter official experiment decisions. Activity dates and installation dates select different populations.

## Effect and uncertainty

Treatment minus control is shown first in **percentage points**; relative change is `(treatment-control)/control`. Relative lift is unavailable when control is zero. Empty denominators produce unavailable estimates, not zero or infinite results.

Retention uses the established statsmodels Newcombe method combining Wilson score intervals, with a two-sided 95% difference interval. It remains defined at zero/all successes and is checked against small fixtures. Crash safety uses the upper/lower endpoints of the analogous two-sided 90% interval, corresponding to one-sided 95% bounds. Fisher’s exact two-sided p-value is secondary diagnostic detail; the decision uses confidence bounds.

## Fixed-horizon design

At baseline D7=24%, an absolute 2-point improvement, alpha=.05 two-sided and 80% target power, statsmodels `NormalIndPower` with Cohen’s h gives **7,356 players per arm** (rounded up). Target enrollment is 20,000 per experiment (~10,000 per arm). This approximate planning calculation is distinct from the final Wilson-based interval analysis and does not guarantee crash-guardrail power.

The **2-point detectable effect** differs from the **1-point worthwhile observed benefit**. Reaching the point-estimate threshold does not prove that the true benefit exceeds one point. No repeated-peeking release decision is made from daily charts.

Authoritative assignment counts are tested against configured 50/50 allocation with chi-square SRM; p<.001 blocks results. Missing assignments, duplicate/conflicting IDs, invalid event fields, join loss and relevant incomplete due source dates also block. Players are not dropped or rebalanced to repair SRM.

## Deterministic precedence

1. Critical validity failure → **Results blocked**.
2. Before planned final analysis or without full mature observation → **Collecting data**. Once enrollment is closed, a below-target experiment becomes **Inconclusive**, with insufficient precision explained.
3. For finalized adequately enrolled data, retention interval entirely below zero or crash lower one-sided bound >+0.5 points → **Keep current version**.
4. Positive retention lower 95% bound, observed gain ≥+1 point, and crash upper one-sided 95% bound strictly <+0.5 points → **Recommend rollout**.
5. Otherwise → **Inconclusive**, explaining small benefit, retention uncertainty or inability to exclude unacceptable crashes.

A non-significant result is not proof of no effect. An uncertain safety bound is not evidence that crashes are safe. Supporting outcomes do not establish success independently. Segment intervals are exploratory, unadjusted and retain all mature assigned players in the selected pre-assignment segment. Official recommendations remain fixed. Sparse segments (<100 in either arm) are flagged; differing significance alone is not evidence of interaction.
