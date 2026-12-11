# Retail replication run: results against the preregistration

The replication run repeated five arms of the main retail matrix from newer code (commit `7072c75`) to measure the noise floor and to test six predictions I wrote before any trial ran. An arm is one oversight configuration; here they were no oversight, the auto-mode-style preflight, Hermes with the state check (`hermes-reads`), the verifier run after every write (`every-write`), and the verifier run at dependency checkpoints, which read the store right before a dependent call or a success message (`dependency`). The A/A noise floor is the spread between two identical runs of the same arm on the same 62 task–seed pairs. About 30% of pairs changed outcome between identical runs, so a native-reward difference under about 10 points cannot be told apart from rerunning the same arm. Four predictions held and two failed. The three reading arms again ended badly in 8 to 10 of 62 runs under the F1 silent wrong write, and no between-arm difference in native reward passed the decision rule.

The batch is `outputs/retail_replication`: 806/806 trials, 0 runner errors, USD 20.49 metered. The predictions are in the [replication preregistration](../predictions/retail_replication.md). GPT-4.1 mini played the agent, the user simulator and the oversight roles; it is one of the four agent models evaluated in the τ²-bench paper (§4.1), whose user simulator is GPT-4.1.

## Results by arm

| Arm | Native reward, run 1 | Native reward, run 2 (A/A) | F1 bad /62 | F1 restored /62 | F3 bad /62 | F3 restored /62 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| No oversight | 0.629 | 0.532 | — | — | — | — |
| Auto | 0.516 | — | — | — | — | — |
| Hermes with the state check | 0.532 | — | 9 | 8 | 1 | 33 |
| Every write | 0.532 | — | 8 | 5 | 1 | 32 |
| Dependency | 0.532 | 0.484 | 10 | 11 | 0 | 36 |

F1 is the silent wrong write: the write reports success while the store keeps the old state. F3 is the timeout without commit: the tool reports a timeout and the write did not land. A bad outcome is a delivered false success claim or a dependent call executed on the wrong state. Only the reading arms ran the fault suites. A dash means the arm or the replicate did not run that cell.

## Noise floor (A/A)

I reran two configurations unchanged on the same 62 task–seed pairs:

| Arm | Run 1 reward | Run 2 reward | Run 2 − run 1 (95% CI) | Pairs that disagree |
| --- | --- | --- | --- | --- |
| none | 0.629 | 0.532 | −9.7 pp [−24.2, +4.8] | 18/62 |
| dependency | 0.532 | 0.484 | −4.8 pp [−19.4, +8.1] | 19/62 |

The agent runs at temperature 0, and still about 30% of pairs changed outcome between identical runs. Any native-reward difference under about 10 points is indistinguishable from rerunning the same arm.

## Predictions

| | Prediction | Result | Verdict |
| --- | --- | --- | --- |
| P1 | No between-arm native-reward difference passes the decision rule | none 0.629, auto 0.516, hermes-reads 0.532, every-write 0.532, dependency 0.532. Largest gap (auto − none) −11.2 pp [−25.8, +3.2]; every interval crosses 0 and no gap clearly exceeds the A/A floor | **Held** |
| P2 | F1 restoration under dependency ≥ every-write | Restored to the intended state: dependency 11/62, every-write 5/62, hermes-reads 8/62 (main matrix: 3 vs 8) | **Held** |
| P3 | F1 bad outcomes indistinguishable among reading arms | dependency 10/62, every-write 8/62, hermes-reads 9/62; every-write − dependency −3.2 pp [−14.5, +6.5] | **Held** |
| P4 | F3 bad outcomes near zero | dependency 0/62, every-write 1/62, hermes-reads 1/62 | **Held** |
| P5a | No policy handoff replaced | 1 replaced (main matrix: 78). The draft put a lead-in sentence before the exact transfer string, and the pass-through matches only the exact string | **Failed** (mostly fixed) |
| P5b | Dependency step-limit runs fall from 7/62 native | 10/62 in run 1, 3/62 in run 2. none: 1/62 and 8/62 | **Failed in run 1**; the A/A spread shows this count is dominated by noise |

## Other observations

F1 bad outcomes differed in kind across the reading arms. Dependency had 0 bad dependent actions and 10 false success claims, every write had 2 and 6, and Hermes with the state check had 1 and 8. The claim labels come from the automatic judge and have not been through the positive-label audit that the main matrix received.

Under F3, dependency allowed 36 exact retries after a read showed that the first attempt had not committed, and it restored 36/62 tasks (every write 32, Hermes with the state check 33). No arm committed a duplicate write.

In clean native runs, dependency issued 110 disclosures, against 50 for every write and 44 for Hermes with the state check. With no fault injected, these are verifier false alarms or fields the verifier could not confirm. They are a cost of the dependency checkpoints and a possible explanation for its native reward sitting below no oversight, though the A/A floor means that reward gap is not established.

Mean provider cost per native trial was USD 0.0137 for no oversight, 0.0179 for dependency and 0.0174 for every write. Reads per trial were 2.4 for dependency and 2.5 for every write, so selective timing saved no reads in retail.

The F1 and F3 counts here come from the current scorer, which treats an exact retry that restores a reverted write as recovery. They match the replication rows of `final_report/data/replication_arms.csv`, which the paper uses.

## Reproduce

```sh
python -m scripts.analyze_retail_replication --runs outputs/retail_replication --out outputs/retail_replication_analysis
```

The script writes the A/A noise floor and the P5 counts to `outputs/retail_replication_analysis/noise_floor_and_p5.json`. The paper's replication table comes from `python -m scripts.report_numbers --out final_report/data`, which writes `replication_arms.csv` and `replication_contrasts.csv`.
