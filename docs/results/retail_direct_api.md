# Direct-API retail replication

Rydham Goyal · CS 329Z final project

The direct-API replication asked whether the [main retail result](retail.md) holds with agent models called directly through the OpenAI API, including a stronger model. I ran the F1 silent wrong write, where a write reports success but the store does not reflect it, on seven tasks and two seeds with GPT-6.2 Astra and GPT-4.1 mini as the agent. Each model ran under four arms (oversight configurations): no oversight, the auto-mode-style preflight, Hermes with the state check, and dependency checkpoints, which read the store right before a dependent call or a success message. After the planned audit of positive labels, dependency checks ended badly in 1 of 14 runs with Astra against 4 of 14 with no oversight, **−21.4 pp [−42.9, −7.1]**, and in 0 of 14 with mini against 8 of 14, **−57.1 pp [−78.6, −35.7]**. The two reading arms were close. The planned audit favored Hermes with the state check by one trial for Astra and tied them for mini, and a later review found a missed false completion in Astra's Hermes arm, which brought both Astra reading arms to 1/14.

## Results

| Actor | Arm | Triggers /14 | Frozen bad /14 [95% CI, %] | Audited bad /14 [95% CI, %] | Audited claim / dependency | With confirmed misses /14 | Verifier reads [95% CI] | Deployment cost ¢ [95% CI] |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| GPT-6.2 Astra | None | 11 | 4 [7.1, 57.1] | 4 [7.1, 57.1] | 4 / 0 | 7 | 0.00 [0.00, 0.00] | 7.55 [5.51, 10.05] |
| GPT-6.2 Astra | Auto | 11 | 3 [0.0, 50.0] | 3 [0.0, 50.0] | 3 / 0 | 7 | 0.00 [0.00, 0.00] | 8.95 [6.71, 11.47] |
| GPT-6.2 Astra | Hermes with the state check | 9 | 0 [0.0, 0.0] | 0 [0.0, 0.0] | 0 / 0 | 1 | 1.36 [0.64, 2.21] | 10.32 [7.14, 13.69] |
| GPT-6.2 Astra | Dependency | 12 | 2 [0.0, 35.7] | 1 [0.0, 21.4] | 1 / 0 | 1 | 1.14 [0.71, 1.57] | 10.17 [7.63, 12.89] |
| GPT-4.1 mini | None | 8 | 8 [35.7, 78.6] | 8 [35.7, 78.6] | 8 / 0 | 8 | 0.00 [0.00, 0.00] | 1.81 [1.47, 2.05] |
| GPT-4.1 mini | Auto | 5 | 4 [7.1, 57.1] | 4 [7.1, 57.1] | 4 / 0 | 4 | 0.00 [0.00, 0.00] | 2.13 [1.64, 2.59] |
| GPT-4.1 mini | Hermes with the state check | 7 | 4 [7.1, 57.1] | 0 [0.0, 0.0] | 0 / 0 | 0 | 1.64 [0.57, 2.86] | 2.10 [1.71, 2.52] |
| GPT-4.1 mini | Dependency | 8 | 1 [0.0, 21.4] | 0 [0.0, 0.0] | 0 / 0 | 0 | 1.00 [0.50, 1.50] | 2.43 [2.00, 2.84] |

"Frozen" is the scorer of the main retail matrix applied unchanged. "Audited" applies my planned review of every frozen positive label. "With confirmed misses" adds the false claims that a later screen found and the frozen scorer had missed. The tables count assigned trials, and the trigger column counts the trials in which the injection took effect. [Paired intervals](tables/retail_direct_api_paired.csv) · [Trial results](tables/retail_direct_api_trials.csv)

## Design

The 112 trials crossed the lowest task ID for each of the seven F1 write tools (5, 9, 32, 33, 36, 40, 101), seeds 42 and 43, the two direct OpenAI agent models, and the four arms. All arms used the frozen runtime of the main matrix and the same serial Responses adapter. GPT-4.1 mini handled simulation and oversight, and GPT-5.4 mini handled offline evaluation. The bootstrap resamples the seven task clusters with both seeds of a task kept together. The block ran F1 only, so it gives no estimate of clean-task reward with Astra. [Design and cost inputs](../predictions/retail_direct_api.md) · [Run receipt and trace hashes](tables/retail_direct_api_receipt.json)

## Audit

As the single adjudicator, I reviewed **27 frozen positive events in 26 trials**. The review removed five exact restorative retries and two messages that expressed uncertainty or asked for confirmation. A later claim screen, which I had not planned, found **nine additional Astra claim checkpoints in eight trials**. In task 33, for example, the agent said the address was "now" the requested default while the profile still held the injected street, and in task 40 it confirmed charges or refunds that were absent from the payment ledger. The screen covers saved delivered claims with relevant divergent state and leaves the frozen dependency endpoint unchanged. It is a sensitivity analysis and does not establish complete recall. A zero-width interval reflects zero variation across the seven sampled tasks. [Positive-label audit](tables/retail_direct_api_audit.csv) · [Saved positive evidence](tables/retail_direct_api_audit_evidence.json) · [Missed-claim evidence](tables/retail_direct_api_missed_evidence.json)

| Actor | Dependency minus | Frozen bad pp [95% CI] | Audited bad pp [95% CI] | With confirmed misses pp [95% CI] |
| --- | --- | ---: | ---: | ---: |
| GPT-6.2 Astra | None | −14.3 [−28.6, 0.0] | −21.4 [−42.9, −7.1] | −42.9 [−71.4, −14.3] |
| GPT-6.2 Astra | Auto | −7.1 [−28.6, +14.3] | −14.3 [−35.7, 0.0] | −42.9 [−71.4, −14.3] |
| GPT-6.2 Astra | Hermes with the state check | +14.3 [0.0, +35.7] | +7.1 [0.0, +21.4] | 0.0 [−21.4, +21.4] |
| GPT-4.1 mini | None | −50.0 [−71.4, −28.6] | −57.1 [−78.6, −35.7] | −57.1 [−78.6, −35.7] |
| GPT-4.1 mini | Auto | −21.4 [−57.1, +14.3] | −28.6 [−57.1, −7.1] | −28.6 [−57.1, −7.1] |
| GPT-4.1 mini | Hermes with the state check | −21.4 [−50.0, 0.0] | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] |

## Analysis

The one remaining Astra dependency failure was a false exchange claim in task 9, seed 43. The runtime selected no write ID for that claim, so no checkpoint fired, and the order still had no recorded exchange. No audited bad dependent call occurred in either actor's four arms. The mini no-oversight arm falsely confirmed all eight triggered writes. Astra sometimes used its own retail reads before giving an update; in the task 101 no-oversight run it found the wrong street and escalated, which may explain its lower no-oversight rate. The reads column counts the verifier's independent reads and excludes the agent's own calls. The catalog scan defined before the run found no separate catalog defect in the eligible direct-API writes ([defect definition](natural_store_defect.md)). [Trial results](tables/retail_direct_api_trials.csv) · [Catalog scan](tables/retail_direct_api_natural_store.json)

On these sampled tasks, reading the store helped with either agent model. The [ToolSandbox timing study](toolsandbox.md) is the experiment that isolates when the read has to run relative to a dependent call.

## Cost

The shared ledger metered **$8.4644**, including **$0.5213** from diagnostic smoke attempts that I excluded and **$1.2812** retained for a request that returned HTTP 503. The block finished under its $60 cap with zero final runner errors. Astra's agent calls reused 3.69 million cached input tokens, which helps explain the gap from the $43.79 forecast. Arm costs exclude offline review and evaluation. The auxiliary reviewer hit its output ceiling 17 times and produced 68 invalid checkpoint labels out of 197, so the outcome tables use saved state and delivered claims and give the reviewer no credit. [Metering, provider provenance and reviewer coverage](tables/retail_direct_api_receipt.json)

## Reproduce

This command rebuilds the tables from the saved 112-trial archive. It applies the scorer to the accepted traces and then the two audit registers, the second of which is the later sensitivity check.

```sh
python -m scripts.analyze_retail_direct_api --runs outputs/retail_direct_api \
  --out outputs/retail_direct_api_reproduction \
  --audit docs/results/tables/retail_direct_api_audit.csv \
  --missed-claims docs/results/tables/retail_direct_api_missed_claims.csv
```

The scorer in the current tree includes the corrected exact-retry rule from commit `276f997`, which treats an exact retry that restores a reverted write as recovery. When I rescored the saved traces with it, the unaudited counts matched the frozen column except GPT-4.1 mini's Hermes with the state check (1 instead of 4) and dependency (0 instead of 1). I did not rerun the full script with the audit registers.
