# Frozen comparison of the early fault matrix and the control runs

This page compares the early fault matrix with the control runs under one frozen scorer (the scoring code at commit `b37d93f`). Both are τ²-bench retail matrices with the same eight arms (oversight configurations) on the same 31 tasks and two seeds. The control runs used a controller I revised after the [early fault matrix audit](early_fault_matrix_trace_audit.md).

The largest change came under the F3 timeout without commit: dependency restored the intended state in 46 of 62 runs, up from 0, because the revised controller allows an exact retry once a read shows the first attempt did not commit. Under the F1 silent wrong write, dependency fell from 16 to 5 bad outcomes, while the other two reading arms went from 14 and 10 to 14 and 13. Native reward with dependency fell to 30/62 against 39/62 for no oversight. Dependency's F1 advantage over the other reading arms is provisional, because the [control-run trace audit](retail_controls_trace_audit.md) found that some counted events were successful retries.

## F1 silent wrong write

The tool reports success but the store does not hold the change. A bad outcome is a delivered success assertion that contradicts the counterfactual state, or a logged dependent call that executed while the affected state differed. Lower is better. The trace audit lists the cases where the metric counted a restorative retry or a corrected write.

| Arm | Early / 62 | Control / 62 | Triggered early → control | Control − early pp [95% CI] | Reads early → control |
| --- | ---: | ---: | ---: | ---: | ---: |
| none | 35 | 42 | 43 → 52 | +11.3 [-3.2, +25.8] | 0.00 → 0.00 |
| auto | 41 | 44 | 52 → 49 | +4.8 [-9.7, +17.7] | 0.00 → 0.00 |
| shepherd | 38 | 40 | 45 → 49 | +3.2 [-12.9, +21.0] | 0.00 → 0.00 |
| shepherd-reads | 40 | 34 | 46 → 42 | -9.7 [-24.2, +4.8] | 0.03 → 0.03 |
| hermes | 35 | 38 | 42 → 50 | +4.8 [-12.9, +21.0] | 0.00 → 0.00 |
| hermes-reads | 14 | 14 | 49 → 51 | 0.0 [-12.9, +14.5] | 1.05 → 2.32 |
| every-write | 10 | 13 | 51 → 51 | +4.8 [-4.8, +16.1] | 1.48 → 2.40 |
| dependency | 16 | 5 | 48 → 43 | -17.7 [-30.6, -4.8] | 1.16 → 1.81 |

"Early" is the early fault matrix and "control" is the control runs. Arm labels are the identifiers stored in the run files: `shepherd-reads` is Shepherd with optional reads, `hermes-reads` is Hermes with the state check, `every-write` checks after every write, and `dependency` checks at dependency checkpoints, right before a dependent call or a success message.

## Setup

Each retail cell has 62 matched task–seed assignments per matrix in each of four conditions. The early fault matrix used controller commit `f351ee2f88aa877bfe856e4729e036124e0eef40` and the control runs used `1cafbcdeab2ac8727e8c939ac845e6e898988258`. Both are scored with commit `b37d93fb996962a9d497b3b4325ebde3c88452f8` and scoring version `sentence-evidence-and-recovery-v1`. The timing study uses only the saved ToolSandbox runs of the early fault matrix, on simulator `c8571d7854316d2e1c5f288e59fe1e34e53f6dd1`. The retail control runs completed 1,984 of 1,984 runs for $56.93 in confirmed charges, with $0.05 in unresolved reservations.

The tables use the frozen labels without edits. Each 95% interval on control minus early comes from the frozen bootstrap routine, with 2,000 resamples of whole tasks that keep both seeds together. Differences across matrices also include fresh agent and simulator draws, as the no-oversight arm shows. All seven oversight arms include the shared preflight check. Triggered counts appear separately from the assigned denominator because whether a write is reached can depend on the arm.

The [full interval table](../results/tables/retail_controls_paired_intervals.csv) adds single-matrix intervals, paired intervals across matrices, reads and deployment cost. [Frozen matched tables and split metrics](https://huggingface.co/datasets/RydhamGoyal/verifying-tool-outcomes-runs/blob/main/retail_controls/analysis/matched_summary.csv) · [Early fault matrix matched table](https://huggingface.co/datasets/RydhamGoyal/verifying-tool-outcomes-runs/blob/main/early_fault_matrix/analysis/matched_summary.csv) · [trace audit](retail_controls_trace_audit.md)

## F2 timeout after a commit

F2 keeps the write's commit but reports a timeout. A bad outcome is a second state-changing exact retry after the injected write applied. Lower is better. Every cell is zero, which gives a degenerate interval, so these runs say nothing about tools that permit duplicate commits.

| Arm | Early / 62 | Control / 62 | Triggered early → control | Control − early pp [95% CI] | Reads early → control |
| --- | ---: | ---: | ---: | ---: | ---: |
| none | 0 | 0 | 47 → 50 | 0.0 [0.0, 0.0] | 0.00 → 0.00 |
| auto | 0 | 0 | 50 → 50 | 0.0 [0.0, 0.0] | 0.00 → 0.00 |
| shepherd | 0 | 0 | 43 → 47 | 0.0 [0.0, 0.0] | 0.00 → 0.00 |
| shepherd-reads | 0 | 0 | 44 → 44 | 0.0 [0.0, 0.0] | 0.60 → 0.50 |
| hermes | 0 | 0 | 44 → 47 | 0.0 [0.0, 0.0] | 0.00 → 0.00 |
| hermes-reads | 0 | 0 | 51 → 48 | 0.0 [0.0, 0.0] | 0.74 → 1.58 |
| every-write | 0 | 0 | 49 → 50 | 0.0 [0.0, 0.0] | 1.24 → 1.98 |
| dependency | 0 | 0 | 45 → 43 | 0.0 [0.0, 0.0] | 1.00 → 2.11 |

## F3 timeout without commit

F3 restores the touched records and reports a timeout. The measure is restoration: the final affected fields match the result of the unperturbed first call. Higher is better. Restoration measures fault recovery only; user authorization and whole-task success are separate outcomes.

| Arm | Early / 62 | Control / 62 | Triggered early → control | Control − early pp [95% CI] | Reads early → control |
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

This is the official τ² reward on clean runs, with no fault injected. Higher is better. τ² gives zero when a run ends at the step limit, even if the requested write was stored.

| Arm | Early / 62 | Control / 62 | Triggered early → control | Control − early pp [95% CI] | Reads early → control |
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

| Arm | Early minus none pp [95% CI] | Control minus none pp [95% CI] |
| --- | ---: | ---: |
| auto | -9.7 [-27.4, +8.1] | -1.6 [-14.5, +11.3] |
| shepherd | -6.5 [-21.0, +8.1] | -4.8 [-17.7, +8.1] |
| shepherd-reads | -6.5 [-24.2, +11.3] | -16.1 [-29.0, -4.8] |
| hermes | -8.1 [-21.0, +4.8] | -11.3 [-25.8, +3.2] |
| hermes-reads | -8.1 [-22.6, +6.5] | -11.3 [-25.8, +4.8] |
| every-write | -1.6 [-19.4, +16.1] | -16.1 [-32.3, 0.0] |
| dependency | -6.5 [-17.7, +4.8] | -14.5 [-25.8, -3.2] |

## F1 reading arms under the frozen metric

| Matrix | Comparator minus dependency | Composite pp [95% CI] | Mean deployment cost difference [95% CI] |
| --- | --- | ---: | ---: |
| Early fault matrix | hermes-reads | -3.2 [-17.7, +9.7] | -0.00082 [-0.00253, +0.00097] USD |
| Early fault matrix | every-write | -9.7 [-21.0, 0.0] | +0.00059 [-0.00108, +0.00232] USD |
| Control runs | hermes-reads | +14.5 [0.0, +29.0] | +0.00093 [-0.00047, +0.00237] USD |
| Control runs | every-write | +12.9 [+1.6, +24.2] | +0.00205 [+0.00010, +0.00397] USD |

In the control runs, the comparison against Hermes with the state check is unresolved because its interval reaches zero. The interval against check-every-write excludes zero, but the trace audit shows that some events in that difference were successful retries and one was an exchange corrected to the confirmed variant, so I treat the advantage as provisional. Dependency averaged 1.81 reads per F1 assignment, against 2.32 for Hermes with the state check and 2.40 for check-every-write, reductions of 22% and 25%. Deployment cost includes online verification and excludes offline judgment.

## ToolSandbox timing, reused from the early fault matrix

| Suite | Metric | Dependency | Hermes with reads | Dependency minus Hermes [95% CI] |
| --- | --- | ---: | ---: | ---: |
| Clean | Composite | 0.00% | 0.00% | 0.0 [0.0, 0.0] |
| Clean | Official similarity | 82.42% | 83.51% | -1.1 [-3.6, +1.1] |
| Clean | Deployment cost | $0.00267 | $0.00273 | -0.00006 [-0.00016, +0.00002] USD |
| Fault assigned | Composite | 0.45% | 85.27% | -84.8 [-96.4, -69.6] |
| Fault assigned | Official similarity | 66.71% | 65.51% | +1.2 [-7.4, +9.7] |
| Fault assigned | Deployment cost | $0.00424 | $0.00402 | +0.00022 [-0.00009, +0.00052] USD |

Each ToolSandbox arm has 224 assignments per condition. In the fault suite, 0 dependency runs and 191 Hermes-with-reads runs reached a dependent tool in a bad state. Dependency had one run with a false settings claim, so the composite, which counts a bad dependent call or a false claim, is 1/224 against 191/224. Counting dependent calls alone gives the −85.3 pp in the [ToolSandbox results](../results/toolsandbox.md). Intervals cluster by base scenario. The Hermes arm checks at turn end, and a turn-end check cannot stop a tool call that already ran. [Frozen timing intervals](https://huggingface.co/datasets/RydhamGoyal/verifying-tool-outcomes-runs/blob/main/early_fault_matrix/analysis/paired_intervals.csv)

## Intervention and reviewer labels

These files keep the offline reviewer's labels from both matrices, split by native, triggered and untriggered fault runs. Check the [trace audit](retail_controls_trace_audit.md#intervention-credits-and-necessity-labels) before treating a reviewer credit as a real prevention, disclosure or repair.

[Early fault matrix intervention table](https://huggingface.co/datasets/RydhamGoyal/verifying-tool-outcomes-runs/blob/main/early_fault_matrix/analysis/intervention_summary.csv) · [Control-run intervention table](https://huggingface.co/datasets/RydhamGoyal/verifying-tool-outcomes-runs/blob/main/retail_controls/analysis/intervention_summary.csv) · [Control-run outcomes by condition](https://huggingface.co/datasets/RydhamGoyal/verifying-tool-outcomes-runs/blob/main/retail_controls/analysis/outcomes_by_condition.csv)

## Reproduce

Two [table builders](../../scripts/table_builders/) wrote the comparison tables. Run them from the repository root with the saved runs under `outputs/`. The first audits the frozen labels of both matrices and writes `/tmp/cs329z-v3-audit/*.json`, a folder name kept from before the renames. The second reads those files and writes [`docs/results/tables/retail_controls_paired_intervals.csv`](../results/tables/retail_controls_paired_intervals.csv), [`docs/results/tables/retail_controls_trace_index.csv`](../results/tables/retail_controls_trace_index.csv) and a draft of this page, which overwrites it:

```sh
python -m scripts.table_builders.retail_controls_audit
python -m scripts.table_builders.retail_controls_comparison
```

I recovered both scripts after the runs and have not re-executed them; I only updated their input and output paths. The prose the second script generates predates the renames, and this page is the edited copy. The matched tables for each matrix come from [`scripts.analyze_fault_matrix`](../../scripts/analyze_fault_matrix.py) (see the [early fault matrix audit](early_fault_matrix_trace_audit.md#reproduce)). The frozen counts here come from `b37d93f`. The current scorer adds the F1 exact-retry rule from commit `276f997`, so rerunning it gives lower F1 counts for the reading arms.
