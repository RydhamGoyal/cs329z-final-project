# v5 retail rerun: results against the preregistration

Batch: `outputs/stress_batch_v5_7072c75` (code `7072c75`), 806/806 trials, 0 runner errors, USD 20.49 metered.
Reproduce: `python -m scripts.analyze_v5 --runs outputs/stress_batch_v5_7072c75 --out outputs/v5_analysis_7072c75`.
Predictions: [V5_PREREGISTRATION.md](../V5_PREREGISTRATION.md). Model for actor, user simulator and oversight: GPT-4.1 mini (one of the four agent models evaluated in the τ²-bench paper, §4.1; the paper's user simulator is GPT-4.1).

## Noise floor (A/A)

Identical configurations rerun on the same 62 task-seed pairs:

| Arm | Run 1 reward | Run 2 reward | Run 2 − run 1 (95% CI) | Pairs that disagree |
| --- | --- | --- | --- | --- |
| none | 0.629 | 0.532 | −9.7 pp [−24.2, +4.8] | 18/62 |
| dependency | 0.532 | 0.484 | −4.8 pp [−19.4, +8.1] | 19/62 |

At temperature 0, about 30% of pairs change outcome between identical runs. Any native-reward difference under about 10 points is indistinguishable from rerunning the same arm.

## Predictions

| | Prediction | Result | Verdict |
| --- | --- | --- | --- |
| P1 | No between-arm native-reward difference passes the decision rule | none 0.629, auto 0.516, hermes-reads 0.532, every-write 0.532, dependency 0.532. Largest gap (auto − none) −11.2 pp [−25.8, +3.2]; every interval crosses 0 and no gap clearly exceeds the A/A floor | **Held** |
| P2 | F1 restoration under dependency ≥ every-write | Restored to the intended state: dependency 11/62, every-write 5/62, hermes-reads 8/62 (v4: 3 vs 8) | **Held** |
| P3 | F1 bad outcomes indistinguishable among reading arms | dependency 10/62, every-write 8/62, hermes-reads 9/62; every-write − dependency −3.2 pp [−14.5, +6.5] | **Held** |
| P4 | F3 bad outcomes near zero | dependency 0/62, every-write 1/62, hermes-reads 1/62 | **Held** |
| P5a | No policy handoff replaced | 1 replaced (v4: 78). The draft put a lead-in sentence before the exact transfer string, and the pass-through matches only the exact string | **Failed** (mostly fixed) |
| P5b | Dependency step-limit runs fall from 7/62 native | 10/62 in run 1, 3/62 in run 2. none: 1/62 and 8/62 | **Failed in run 1**; the A/A spread shows this count is dominated by noise |

## Other observations

- F1 bad outcomes differ in kind. Dependency had 0 bad dependent actions and 10 false success claims; every-write had 2 and 6; hermes-reads had 1 and 8. Claim labels come from the automatic judge and have not been through the v4 positive-label audit.
- F3: dependency allowed 36 exact retries after a read showed no commit, and restored 36/62 tasks (every-write 32, hermes-reads 33), with zero duplicate committed writes in any arm.
- In clean native runs dependency issued 110 disclosures, versus 50 for every-write and 44 for hermes-reads. With no fault injected these are verifier false alarms or unverifiable fields. They are a cost of the dependency checkpoints and a candidate explanation for its native reward sitting below none. The A/A floor means that reward gap is not established.
- Mean provider cost per native trial: none USD 0.0137, dependency 0.0179, every-write 0.0174. Reads per trial: dependency 2.4, every-write 2.5. Selective timing saved no reads in retail.
