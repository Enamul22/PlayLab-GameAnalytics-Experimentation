# Experiment plan and synthetic provenance

**Aster Trail** is an original fictional casual puzzle game. There are no real players or proprietary game records. The fixed demonstration is seed **420**, generator **sim-1.0**, design **design-1.0**, analysis **analysis-1.0**, period **1 January–31 March 2026 UTC**.

`data/design.json` was frozen and committed before the main outcome generation. `freeze()` rejects a changed existing design. Existing generation artifacts are reused only when seed/version/sample parameters match; otherwise a new isolated output is required. Pipeline reruns do not reassign players. No seeds or release thresholds were changed to select attractive findings.

| Experiment | Enrollment | Final analysis | Control → treatment |
| --- | --- | --- | --- |
| PL-01 | Jan 5–18 | Jan 29, 00:00 UTC | Six → three mandatory tutorial steps |
| PL-02 | Feb 2–15 | Feb 26, 00:00 UTC | Standard → redesigned daily reward panel |
| PL-03 | Mar 2–15 | Mar 26, 00:00 UTC | Standard → richer tutorial animation |

Each hypothesis predicts improved D7 retention while meeting the crash margin. Each distinct cohort has 20,000 new players, all four countries, both platforms and all device categories. Assignment is independent player-level 50/50 at the first eligible entry; one experiment per player. Primary/supporting outcomes and the common sample plan, safety margin and release policy are in [METRICS](METRICS.md).

## Stochastic mechanism

Country is sampled independently and uniformly; it is not a quality label. Platform probabilities are Android .62 / iOS .38; device Low/Mid/High .28/.47/.25. Versions 1.0.0, 1.0.1 and 1.1.0 advance with the three enrollment windows. Version therefore confounds calendar/experiment and is never treated as a causal comparison.

A Beta(2,3) engagement trait drives heterogeneous return propensity. Baseline D7 probability is .17+.17×trait, with +.015 High / −.01 Low device adjustment. Treatment D7 probability increments are .035, .002 and .025 for PL-01/02/03. These are probability parameters, not guaranteed realized estimates. Other days use declining return probabilities; D1 is approximately .46, with +.02 early-return benefit for shorter onboarding. Each player has at most 15 calendar days of generated follow-up; this is a finite acquisition-cohort simulation, not a steady-state live game.

Active days have 1+min(Poisson(.7),3) sessions. Gamma(2.2,170-second-scale) durations are clipped to 60–1,800 seconds and bounded by remaining UTC day time. First tutorial completion probability is .84, or .93 for shorter-onboarding treatment. Level starts/completions and reward claims occur in session time order. Non-ending sessions have probability .008; their duration is unmeasured. Baseline per-player crash probability is .025. Animation treatment adds .035 for Low devices and .002 otherwise, with crashes generated in the initial session. These simplified crash/activity relationships are not a model of production mobile reliability.

Daily heartbeats are background telemetry and excluded from qualifying activity. Ninety-five percent of event delays are uniform 0–6 hours; the remaining 5% are 24–42 hours. A manifest is declared available at the start of the source date +3 days (48 hours after the date closes), so its expected counts do not leak into an earlier replay.

## Offline truth boundary

`work/full/offline_validation/parameters.json` and `latent.parquet` contain simulation probabilities/traits. They are never analysis inputs. Public parameter provenance is copied to `docs/evidence/simulation-parameters.json`; hidden per-player truth and raw event files are not committed. All recommendations are derived from observable modeled events and authoritative assignments.

Independent Monte Carlo evaluation uses seed 91822 and different generated trials. It evaluates method behaviour without selecting the public demo seed. Synthetic effects do not establish benefits, adoption or business impact on real users.
