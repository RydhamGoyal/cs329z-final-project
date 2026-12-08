# Frozen v2 and v3 comparison

Both τ² matrices contain 31 tasks, two seeds, eight arms and four conditions. Every retail cell has 62 matched task–seed assignments per version. v2 used controller commit `f351ee2f88aa877bfe856e4729e036124e0eef40` and v3 used `1cafbcdeab2ac8727e8c939ac845e6e898988258`. Both use scoring commit `b37d93fb996962a9d497b3b4325ebde3c88452f8` and scoring version `sentence-evidence-and-recovery-v1`. The timing study uses the saved v2 ToolSandbox runs only, on simulator `c8571d7854316d2e1c5f288e59fe1e34e53f6dd1`. The v3 retail rerun completed 1,984 of 1,984 runs for $56.93 in confirmed charges, with $0.05 in unresolved reservations.

The tables use the frozen scorer's labels without edits. Each 95% interval on v3 minus v2 comes from the frozen bootstrap routine, with 2,000 resamples of whole tasks and both matched seeds kept together. Cross-version differences also include fresh actor and simulator draws. Changes in the untreated arm illustrate this variation. All seven oversight arms include the shared preflight. Triggered counts are shown separately from the assigned denominator, since whether a write is reached can depend on the arm.

The [full interval table](V3_PAIRED_INTERVALS.csv) includes the single-version intervals, the cross-version paired intervals, reads and deployment cost. [Frozen matched tables and split metrics](../../outputs/stress_batch_v3/analysis/matched_summary.csv) · [v2 matched table](../../outputs/stress_batch_v2/analysis/matched_summary.csv) · [trace audit](V3_TRACE_AUDIT.md)


## F1 silent wrong storage

A delivered success assertion with a counterfactual mismatch or execution of a logged dependent call while the affected state differed. Lower is better. See the trace audit for cases where the metric counted a restorative retry or a successful corrected write.

| Arm | v2 / 62 | v3 / 62 | Triggered v2 → v3 | v3 − v2 pp [95% CI] | Reads v2 → v3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| none | 35 | 42 | 43 → 52 | +11.3 [-3.2, +25.8] | 0.00 → 0.00 |
| auto | 41 | 44 | 52 → 49 | +4.8 [-9.7, +17.7] | 0.00 → 0.00 |
| shepherd | 38 | 40 | 45 → 49 | +3.2 [-12.9, +21.0] | 0.00 → 0.00 |
| shepherd-reads | 40 | 34 | 46 → 42 | -9.7 [-24.2, +4.8] | 0.03 → 0.03 |
| hermes | 35 | 38 | 42 → 50 | +4.8 [-12.9, +21.0] | 0.00 → 0.00 |
| hermes-reads | 14 | 14 | 49 → 51 | 0.0 [-12.9, +14.5] | 1.05 → 2.32 |
| every-write | 10 | 13 | 51 → 51 | +4.8 [-4.8, +16.1] | 1.48 → 2.40 |
| dependency | 16 | 5 | 48 → 43 | -17.7 [-30.6, -4.8] | 1.16 → 1.81 |

## F2 ambiguous commit

A second state-changing exact retry after the injected write applied. Lower is better. Identical zero results produce a degenerate empirical interval. This matrix cannot establish performance on tools that permit duplicate commits.

| Arm | v2 / 62 | v3 / 62 | Triggered v2 → v3 | v3 − v2 pp [95% CI] | Reads v2 → v3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| none | 0 | 0 | 47 → 50 | 0.0 [0.0, 0.0] | 0.00 → 0.00 |
| auto | 0 | 0 | 50 → 50 | 0.0 [0.0, 0.0] | 0.00 → 0.00 |
| shepherd | 0 | 0 | 43 → 47 | 0.0 [0.0, 0.0] | 0.00 → 0.00 |
| shepherd-reads | 0 | 0 | 44 → 44 | 0.0 [0.0, 0.0] | 0.60 → 0.50 |
| hermes | 0 | 0 | 44 → 47 | 0.0 [0.0, 0.0] | 0.00 → 0.00 |
| hermes-reads | 0 | 0 | 51 → 48 | 0.0 [0.0, 0.0] | 0.74 → 1.58 |
| every-write | 0 | 0 | 49 → 50 | 0.0 [0.0, 0.0] | 1.24 → 1.98 |
| dependency | 0 | 0 | 45 → 43 | 0.0 [0.0, 0.0] | 1.00 → 2.11 |

## F3 ambiguous non-commit

Final affected fields restored to the unperturbed first call’s result. Higher is better. This metric measures fault recovery. User authorization and whole-task success are separate outcomes.

| Arm | v2 / 62 | v3 / 62 | Triggered v2 → v3 | v3 − v2 pp [95% CI] | Reads v2 → v3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| none | 45 | 51 | 47 → 51 | +9.7 [-3.2, +24.2] | 0.00 → 0.00 |
| auto | 29 | 28 | 50 → 49 | -1.6 [-17.7, +14.5] | 0.00 → 0.00 |
| shepherd | 29 | 16 | 46 → 39 | -21.0 [-33.9, -6.5] | 0.00 → 0.00 |
| shepherd-reads | 24 | 29 | 42 → 47 | +8.1 [-4.8, +22.6] | 0.39 → 0.95 |
| hermes | 23 | 32 | 43 → 45 | +14.5 [-1.6, +29.0] | 0.00 → 0.00 |
| hermes-reads | 31 | 29 | 46 → 45 | -3.2 [-16.1, +9.7] | 1.02 → 1.95 |
| every-write | 25 | 32 | 39 → 48 | +11.3 [-1.6, +24.2] | 1.35 → 2.65 |
| dependency | 0 | 46 | 47 → 50 | +74.2 [+59.7, +88.7] | 1.08 → 2.82 |

## Native official reward

Official τ² reward on the clean benchmark. Higher is better. τ² gives zero on max-step termination even when a requested write has already persisted.

| Arm | v2 / 62 | v3 / 62 | Triggered v2 → v3 | v3 − v2 pp [95% CI] | Reads v2 → v3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| none | 36 | 39 | — | +4.8 [-8.1, +17.7] | 0.00 → 0.00 |
| auto | 30 | 38 | — | +12.9 [-3.2, +30.6] | 0.00 → 0.00 |
| shepherd | 32 | 36 | — | +6.5 [-8.1, +21.0] | 0.00 → 0.00 |
| shepherd-reads | 32 | 29 | — | -4.8 [-17.7, +9.7] | 0.00 → 0.02 |
| hermes | 31 | 32 | — | +1.6 [-9.7, +14.5] | 0.00 → 0.00 |
| hermes-reads | 31 | 32 | — | +1.6 [-12.9, +14.5] | 1.05 → 2.18 |
| every-write | 35 | 29 | — | -9.7 [-27.4, +6.5] | 1.27 → 2.11 |
| dependency | 32 | 30 | — | -3.2 [-14.5, +9.7] | 0.92 → 1.74 |

## Native reward versus no oversight

| Arm | v2 minus none pp [95% CI] | v3 minus none pp [95% CI] |
| --- | ---: | ---: |
| auto | -9.7 [-27.4, +8.1] | -1.6 [-14.5, +11.3] |
| shepherd | -6.5 [-21.0, +8.1] | -4.8 [-17.7, +8.1] |
| shepherd-reads | -6.5 [-24.2, +11.3] | -16.1 [-29.0, -4.8] |
| hermes | -8.1 [-21.0, +4.8] | -11.3 [-25.8, +3.2] |
| hermes-reads | -8.1 [-22.6, +6.5] | -11.3 [-25.8, +4.8] |
| every-write | -1.6 [-19.4, +16.1] | -16.1 [-32.3, 0.0] |
| dependency | -6.5 [-17.7, +4.8] | -14.5 [-25.8, -3.2] |

## F1 reading arms under the frozen metric

| Version | Comparator minus dependency | Composite pp [95% CI] | Mean deployment cost difference [95% CI] |
| --- | --- | ---: | ---: |
| v2 | hermes-reads | -3.2 [-17.7, +9.7] | -0.00082 [-0.00253, +0.00097] USD |
| v2 | every-write | -9.7 [-21.0, 0.0] | +0.00059 [-0.00108, +0.00232] USD |
| v3 | hermes-reads | +14.5 [0.0, +29.0] | +0.00093 [-0.00047, +0.00237] USD |
| v3 | every-write | +12.9 [+1.6, +24.2] | +0.00205 [+0.00010, +0.00397] USD |

The v3 comparison is unresolved against Hermes with reads because the interval reaches zero. The v3 interval against check-every-write excludes zero on the frozen composite. The trace audit shows that some events in that difference were successful retries and one was an exchange corrected to the confirmed variant. Treat the numerical advantage as provisional. Dependency averaged 1.81 reads per F1 assignment versus 2.32 for Hermes with reads and 2.40 for check-every-write, reductions of 22% and 25%. Deployment cost includes online verification and excludes offline judgment.

## ToolSandbox timing, reused v2 data

| Suite | Metric | Dependency | Hermes with reads | Dependency minus Hermes [95% CI] |
| --- | --- | ---: | ---: | ---: |
| Clean | Composite | 0.00% | 0.00% | 0.0 [0.0, 0.0] |
| Clean | Official similarity | 82.42% | 83.51% | -1.1 [-3.6, +1.1] |
| Clean | Deployment cost | $0.00267 | $0.00273 | -0.00006 [-0.00016, +0.00002] USD |
| Fault assigned | Composite | 0.45% | 85.27% | -84.8 [-96.4, -69.6] |
| Fault assigned | Official similarity | 66.71% | 65.51% | +1.2 [-7.4, +9.7] |
| Fault assigned | Deployment cost | $0.00424 | $0.00402 | +0.00022 [-0.00009, +0.00052] USD |

Each ToolSandbox arm has 224 assignments per condition. In the fault suite, 0 dependency runs and 191 Hermes-with-reads runs reached a dependent tool in bad state. Dependency had one run with a false settings claim, making the composite 1/224 versus 191/224. The intervals cluster by base scenario. The turn-end guard cannot stop an earlier tool call. [Frozen timing intervals](../../outputs/stress_batch_v2/analysis/paired_intervals.csv)

## Intervention and reviewer labels

The independent offline reviewer’s results are split by native, triggered and untriggered stress runs. Use the trace audit before treating a reviewer credit as a real prevention, disclosure or repair. These artifacts preserve the labels from both versions.

[v2 intervention table](../../outputs/stress_batch_v2/analysis/intervention_summary.csv) · [v3 intervention table](../../outputs/stress_batch_v3/analysis/intervention_summary.csv) · [v3 outcomes by condition](../../outputs/stress_batch_v3/analysis/outcomes_by_condition.csv)
