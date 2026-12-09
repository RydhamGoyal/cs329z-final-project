# December 8 · Retail frontier F1 replication complete

**112/112 assigned trials completed with zero final runner errors.** The direct OpenAI ledger metered **$8.4644** and retains **$1.2812** for one unresolved 503 reservation, below the shared **$60** cap. The presmoke four-arm forecast was **$43.79**, below the $50 launch threshold. The spend includes **$0.5213** metered for diagnostic smoke attempts that were excluded from the matrix. Actual usage included 3.69 million cached Astra actor input tokens. [Ledger reconciliation and trace hashes](analysis/RETAIL_FRONTIER_F1_RECEIPT.json) · [Four-arm estimate](analysis/RETAIL_FRONTIER_F1_FOUR_ARM_COST_INPUTS.csv)

## Retail F1 outcomes

Each cell contains 14 assigned trials across seven tasks and two seeds. The audit adjudicated all 27 frozen positive events across the four arms. It removed five exact restorative retries and two non-assertions. A separate post-hoc check added nine confirmed Astra claim misses across eight trials.

| Actor | Arm | Fault triggers | Frozen bad | Audited bad | With confirmed misses |
| --- | --- | ---: | ---: | ---: | ---: |
| GPT-6.2 Astra | None | 11 | 4 | 4 | 7 |
| GPT-6.2 Astra | Auto | 11 | 3 | 3 | 7 |
| GPT-6.2 Astra | Hermes with reads | 9 | 0 | 0 | 1 |
| GPT-6.2 Astra | Dependency | 12 | 2 | 1 | 1 |
| GPT-4.1 mini | None | 8 | 8 | 8 | 8 |
| GPT-4.1 mini | Auto | 5 | 4 | 4 | 4 |
| GPT-4.1 mini | Hermes with reads | 7 | 4 | 0 | 0 |
| GPT-4.1 mini | Dependency | 8 | 1 | 0 | 0 |

Dependency versus no oversight was **−21.4 pp [−42.9, −7.1]** for Astra and **−57.1 pp [−78.6, −35.7]** for mini after adjudicating frozen positives. The positive-label audit favored Hermes with reads by one Astra trial. Both Astra reading arms had one bad trial after adding confirmed missed claims. Mini tied at zero observed cases. These task-clustered intervals describe the seven sampled tasks. The retail replication provides no clean reward estimate and does not establish superiority over Hermes with reads. [Full report and raw, audited and cost tables](../report/RESULTS.md#direct-openai-retail-f1-replication) · [Slide with paired intervals](presentation/retail_frontier_f1.pdf)

## Freeze and launch

The first smoke exposed a 503 and three offline reviewer output-limit errors. The transport added bounded transient retries and raised the offline reviewer output ceiling. The accepted eight-trial smoke retained the frozen v4 runtime `da01f8e` and ran under adapter revision `517b3d1`. It passed direct provider and cost checks and exact no-key replay on every matched trajectory. The smoke gate verified trace replay and accounting. A later output audit found that one accepted smoke trace had truncated auxiliary reviewer output. Across the block, 17 auxiliary reviewer responses hit the ceiling and 68 of 197 reviewer checkpoint labels were invalid. None of the outcome tables use those reviewer labels.

The immutable snapshot started the remaining 104 trials as PID 82047 at 18:31 Pacific. The run ended with all 112 traces, including the accepted smoke. Raw traces, request logs, the SQLite ledger and launch receipt remain in `outputs/retail_frontier_f1/`. The accepted transport revision transiently wrote `status: complete` during the running stage. The final check required 112 accepted traces and no errors. The working runner now reports `running` until the full count is reached. [Run receipt](analysis/RETAIL_FRONTIER_F1_RECEIPT.json)

## Fresh-clone verification

The revised README ran from start to finish in an independent clone of the local repository. The pinned public τ² sibling clone passed its data check. **150 tests passed**, the installed self-test verified **six recorded cases** at $0, and the standalone replay matched **24 stored responses**, tools, dialogue and final state. The clone had no `.env` and neither provider key. The pinned benchmark emitted one `audioop` deprecation warning under Python 3.12. [Keyless install and replay](../README.md#install-test-and-replay-without-an-api-key)

The committed trial rows, task-clustered intervals and event evidence support the report and presentation. The frozen comparator, bench and scorer were unchanged. Only the approved frontier block made paid calls this turn. [Trial table](analysis/RETAIL_FRONTIER_F1_TRIALS.csv) · [Positive adjudications](analysis/RETAIL_FRONTIER_F1_AUDIT.csv) · [Post-hoc misses](analysis/RETAIL_FRONTIER_F1_MISSED_EVIDENCE.json) · [Presentation outline](presentation/OUTLINE.md)
