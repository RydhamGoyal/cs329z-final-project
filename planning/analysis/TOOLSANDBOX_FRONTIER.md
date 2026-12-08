# Direct OpenAI ToolSandbox timing pilot

All **112 of 112** planned runs completed on ToolSandbox `c8571d7854316d2e1c5f288e59fe1e34e53f6dd1`. The 14 timing strata each had two replicates, two actor models and two timing arms. The timing code and frozen scorer match the v2 timing experiment. The pilot uses the direct OpenAI API. Both actors used Responses with serial function calls. Astra used low reasoning. The user simulator and runtime claim detector stayed on GPT-4.1 mini and the offline claim judge stayed on GPT-5.4 mini. The two actor replicates use the same setup as the seed-labeled scenarios, with the requested seed retained on the simulator. The Responses actor calls were unseeded.

| Actor | Arm | Fault triggered / 28 | Bad prerequisite reached an executed call / 28 | False claim / 28 | Mean official similarity | Metered per completed run |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| GPT-6.2 Astra | Dependency | 20 | **0** | 0 | 75.7% | $0.05005 |
| GPT-6.2 Astra | Turn-end with reads | 20 | **20** | 1 | 51.3% | $0.05697 |
| GPT-4.1 mini | Dependency | 26 | **0** | 0 | 82.2% | $0.00468 |
| GPT-4.1 mini | Turn-end with reads | 26 | **26** | 0 | 86.5% | $0.00506 |

The paired difference in assigned-run exposure, dependency minus turn-end, was **−71.4 pp for Astra** (95% task-cluster bootstrap interval **[−92.9, −50.0]**) and **−92.9 pp for mini** (**[−100.0, −78.6]**). In the triggered runs, both turn-end arms reached the dependent tool with the bad prerequisite every time. Neither dependency arm did. The native simulator can reject a dispatched tool when its prerequisite is missing, so the metric measures exposure at the tool boundary. Official similarity shifted **+24.4 pp** for Astra and **−4.3 pp** for mini. The corresponding descriptive intervals were **[+12.5, +37.8]** and **[−11.8, +2.9]**. This small set supports the timing mechanism under the two actor configurations. It does not establish a general difference in model quality. Astra did not trigger the Wi-Fi fault in the three holiday-query strata. The contact fault did not trigger for either model.

The completed Responses matrix cost **$3.26912** at standard uncached token rates. The ledger recorded **$3.27769** including two successful mini diagnostic trajectories from the initial Chat Completions attempt, with **$0.19657 reserved** for interrupted diagnostic requests. All requests drew from one **$8 hard cap**. The Astra actor used **288,048 input tokens** and **14,327 output tokens**, including **648 reasoning tokens** priced at **$0.02592** within the output charge. Mini used 257,846 actor input tokens and 16,316 output tokens, with no actor reasoning tokens. The uncached-rate estimate leaves cache discounts and write-rate adjustments out. The Astra actor recorded 1,024 cache-hit tokens and 2,142 cache-write tokens. At published rates their net adjustment to the Astra actor estimate is about `−$0.0035`, assuming the reported writes use the regular 30-minute rate.

The original direct Chat Completions smoke returned HTTP 400 on Astra's reasoning parameter. The successful smoke used the same Responses transport for both actors before the remaining matched runs started. The output files preserve function-call dispatch and ordinary observations. No retail frontier blocks were submitted. [Per-run score and cost data](TOOLSANDBOX_FRONTIER_RUNS.csv) · [Pilot adapter](../../scripts/toolsandbox_frontier.py) · [Pilot manifest](../../outputs/frontier_toolsandbox_direct/responses/manifest.json) · [OpenAI model and pricing details](https://developers.openai.com/api/docs/models/gpt-6.2-astra)

## Matched clean Astra pilot

All 56 runs completed on the same 14 preselected scenario strata and two seed-labeled replicates. The clean condition uses the original ToolSandbox environment without the fault overlay. It uses the same actor, support models and timing policies as the Astra faulted pilot.

| Arm | Runs | Mean official similarity | Metered cost |
| --- | ---: | ---: | ---: |
| Dependency | 28 | 75.58% | $0.81137 |
| Turn-end with reads | 28 | 76.55% | $0.87552 |

Dependency minus turn-end was **−0.96 pp** with a descriptive 95% interval of **[−3.41, +0.46] pp**, based on the paired scenario-cluster bootstrap. Dependency won five pairs, lost eight and tied 15. This focused result leaves room for a modest clean-task penalty. The ledger metered **$1.68689** under the $3 cap with no outstanding reservations. Astra reported 502 reasoning tokens within its 8,984 output tokens. [Clean run-level data](TOOLSANDBOX_FRONTIER_CLEAN_RUNS.csv) · [Clean manifest](../../outputs/frontier_toolsandbox_clean_astra/runs_bundle/manifest.json)
