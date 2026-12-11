# Direct OpenAI ToolSandbox timing pilot

This pilot repeated the [ToolSandbox timing comparison](toolsandbox.md) from the early fault matrix with agent models called directly through the OpenAI API: GPT-6.2 Astra and GPT-4.1 mini. Both arms use the same read and verdict logic. The dependency arm checks the setting right before the dependent call, and the turn-end arm checks at the end of the agent's turn. In the faulted runs, the settings tool acknowledges a change it did not apply. All **112 of 112** planned runs completed. The dependency arm let a bad prerequisite reach an executed call in **0** of 28 runs for either model, against **20** of 28 (Astra) and **26** of 28 (mini) for the turn-end arm. A matched clean pilot with Astra found no measurable similarity cost for the earlier check, though its interval leaves room for a modest penalty.

## Faulted pilot

| Actor | Arm | Fault triggered / 28 | Bad prerequisite reached an executed call / 28 | False claim / 28 | Mean official similarity | Metered per completed run |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| GPT-6.2 Astra | Dependency | 20 | **0** | 0 | 75.7% | $0.05005 |
| GPT-6.2 Astra | Turn-end with reads | 20 | **20** | 1 | 51.3% | $0.05697 |
| GPT-4.1 mini | Dependency | 26 | **0** | 0 | 82.2% | $0.00468 |
| GPT-4.1 mini | Turn-end with reads | 26 | **26** | 0 | 86.5% | $0.00506 |

Dependency minus turn end in assigned-run exposure was **−71.4 pp for Astra** (95% task-cluster bootstrap interval **[−92.9, −50.0]**) and **−92.9 pp for mini** (**[−100.0, −78.6]**). In the triggered runs, both turn-end arms reached the dependent tool with the bad prerequisite every time, and neither dependency arm did. The native simulator can reject a dispatched tool when its prerequisite is missing, so the metric measures exposure at the tool boundary. Official similarity shifted **+24.4 pp** for Astra and **−4.3 pp** for mini, with descriptive intervals of **[+12.5, +37.8]** and **[−11.8, +2.9]**. This small set supports the timing mechanism under both agent models and says nothing general about model quality. Astra did not trigger the Wi-Fi fault in the three holiday-query strata, and the contact fault did not trigger for either model.

## Setup

The runs used ToolSandbox `c8571d7854316d2e1c5f288e59fe1e34e53f6dd1`. Each of the 14 timing strata had two replicates, two agent models and two timing arms. The timing code and the frozen scorer match the timing experiment in the early fault matrix. Both agents used the Responses API with serial function calls, and Astra used low reasoning. The user simulator and the runtime claim detector stayed on GPT-4.1 mini, and the offline claim judge stayed on GPT-5.4 mini. The two agent replicates follow the seed-labeled scenarios, with the requested seed kept on the simulator; the Responses agent calls were unseeded.

The first smoke test, through Chat Completions, returned HTTP 400 on Astra's reasoning parameter. The successful smoke test used the same Responses transport for both agents before the remaining matched runs started. The output files keep the function-call dispatch and the ordinary observations. I submitted no direct-API retail blocks as part of this pilot. [Per-run score and cost data](tables/toolsandbox_direct_api_runs.csv) · [Pilot adapter](../../scripts/toolsandbox_direct_api.py) · [Pilot manifest](https://huggingface.co/datasets/RydhamGoyal/verifying-tool-outcomes-runs/blob/main/toolsandbox_direct_api/responses/manifest.json) · [OpenAI model and pricing details](https://developers.openai.com/api/docs/models/gpt-6.2-astra)

## Cost of the faulted pilot

The completed Responses matrix cost **$3.26912** at standard uncached token rates. The ledger recorded **$3.27769**, which includes two successful mini diagnostic trajectories from the first Chat Completions attempt, with **$0.19657 reserved** for interrupted diagnostic requests. All requests drew from one **$8 hard cap**. The Astra agent used **288,048 input tokens** and **14,327 output tokens**, including **648 reasoning tokens** priced at **$0.02592** within the output charge. Mini used 257,846 agent input tokens and 16,316 output tokens, with no reasoning tokens. The uncached-rate estimate leaves out cache discounts and write-rate adjustments. The Astra agent recorded 1,024 cache-hit tokens and 2,142 cache-write tokens; at published rates their net adjustment to the Astra estimate is about `−$0.0035`, assuming the reported writes use the regular 30-minute rate.

## Matched clean Astra pilot

All 56 runs completed on the same 14 preselected scenario strata and two seed-labeled replicates. The clean condition uses the original ToolSandbox environment without the fault overlay and the same agent, support models and timing policies as the faulted Astra pilot.

| Arm | Runs | Mean official similarity | Metered cost |
| --- | ---: | ---: | ---: |
| Dependency | 28 | 75.58% | $0.81137 |
| Turn-end with reads | 28 | 76.55% | $0.87552 |

Dependency minus turn end was **−0.96 pp**, with a descriptive 95% interval of **[−3.41, +0.46] pp** from the paired scenario-cluster bootstrap. Dependency won five pairs, lost eight and tied 15, which leaves room for a modest clean-task penalty. The ledger metered **$1.68689** under the $3 cap with no outstanding reservations. Astra reported 502 reasoning tokens within its 8,984 output tokens. [Clean run-level data](tables/toolsandbox_direct_api_clean_runs.csv) · [Clean manifest](https://huggingface.co/datasets/RydhamGoyal/verifying-tool-outcomes-runs/blob/main/toolsandbox_direct_api_clean/runs_bundle/manifest.json)

## Reproduce

The runs need an OpenAI key and the ToolSandbox checkout. The adapter reads the timing groups from the [early fault matrix manifest](../manifests/early_fault_matrix.json) and runs each in the dependency and `hermes-reads` (turn-end with reads) arms; `--clean` runs the 28 clean Astra pairs instead. Run the smoke stage first:

```sh
python -m scripts.toolsandbox_direct_api --manifest docs/manifests/early_fault_matrix.json --out outputs/toolsandbox_direct_api --ledger budget.sqlite --cap 8 --stage smoke
```

The committed per-run tables are [`toolsandbox_direct_api_runs.csv`](tables/toolsandbox_direct_api_runs.csv) and [`toolsandbox_direct_api_clean_runs.csv`](tables/toolsandbox_direct_api_clean_runs.csv). `python -m scripts.table_builders.presentation_evidence` recomputes the pilot intervals into `docs/results/tables/retail_main_presentation_evidence.json`.
