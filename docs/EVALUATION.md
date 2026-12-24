# Statistical evaluation

These runs are separate from the public fixed-seed demonstration. Seed **91822**, 3,000 independent binomial trials per predefined scenario, 10,000 players per group, baseline retention .24 and baseline player crash probability .025. Each trial applies the same Newcombe/Wilson intervals and joint release policy as the app.

| Scenario | True D7 change (pp) | Mean estimate (pp) | CI coverage | Rollout | Keep | Inconclusive |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A/A | 0.00 | -0.02 | 94.87% | 55 | 75 | 2870 |
| Useful benefit | 3.00 | 2.99 | 94.90% | 2162 | 0 | 838 |
| Negligible benefit | 0.20 | 0.20 | 94.70% | 99 | 39 | 2862 |
| Retention harm | -3.00 | -2.99 | 95.43% | 0 | 2997 | 3 |
| Crash trade-off | 2.50 | 2.51 | 95.07% | 0 | 3000 | 0 |
| Uncertain guardrail | 2.50 | 2.49 | 94.90% | 642 | 18 | 2340 |

A/A intervals exclude zero in **5.13%** of trials; the Wilson Monte Carlo 95% interval is **4.40–5.98%**, compatible with the nominal 5%. A/A coverage is **94.87%**, with Monte Carlo 95% interval **94.02–95.60%**, compatible with 95%. Neither is asserted to equal its nominal value exactly. All six coverage estimates are close to 95%; full intervals and estimates are in [the JSON evaluation](evidence/statistical-evaluation.json).

The joint policy recommends rollout in 55/3,000 A/A trials (1.83%); this differs from the primary interval’s 5.13% false-positive frequency because the observed-benefit and safety conditions must also pass. Under a +3-point useful benefit and no added crashes it recommends rollout in 72.07%; the rest remain inconclusive, principally reflecting uncertainty in safety. Crash trade-off trials (+2-point crash probability) all keep the current version. An uncertain guardrail (+0.3-point true increase) usually remains inconclusive, but can pass by sampling variation. These are probabilities, not guaranteed safeguards for every sample.

Limitations: evaluation assumes independent binomial player outcomes, fixed sample sizes and stable data collection. It does not model correlated sessions, sequential peeking, cluster assignment, interference, missing-not-at-random telemetry, bot contamination or selection of many experiments. Per-experiment inference and exploratory segment intervals are not multiple-testing adjusted. Power planning uses an approximate standardized-effect calculation; it is not a guarantee of rollout probability under the joint policy. The simulator and evaluation cannot establish effects in a real game.
