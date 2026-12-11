# Direct OpenAI retail F1 replication design

*Written 2026-12-08 as the design and cost plan for the direct-API replication; it prespecifies endpoints but states no predicted outcomes. Results: [docs/results/retail_direct_api.md](../results/retail_direct_api.md).*

*Kept as written before the run. In the body, "v4" is the main retail matrix and the "historical-control" cells come from the control runs.*

Test whether GPT-6.2 Astra still benefits from dependency-timed verification in retail after the ToolSandbox timing result. Keep the frozen v4 comparator, retry policy and seed prompts across arms. Use direct OpenAI for both actors. Keep the simulator and oversight on GPT-4.1 mini and the offline evaluator on GPT-5.4 mini. The approved four-arm design below supersedes the original three-arm proposal.

## Small balanced block

Select the lowest task ID assigned to each of the seven F1 write tools in the frozen manifest. The IDs are **5, 9, 32, 33, 36, 40, 101**. Use both existing replicate seeds. Cross three arms (none, Hermes with reads, dependency) with two actors (GPT-6.2 Astra and GPT-4.1 mini). This yields **84 assigned trials** with 14 task–seed pairs per actor–arm. Run one matched six-trial block as the smoke, counted within the 84. Use the same Responses transport, serial tool semantics and simulator seed behavior for both actors. The prior ToolSandbox access check confirms Astra access. Retail Responses integration and spend remain to be validated.

Prespecify F1 frozen bad outcomes per assigned trial and a separate positive-label adjudication for **all** three arms. Keep repair attempts and authorized alternatives explicit. Report separate bad claims, executed dependents, trigger counts, and exposure on triggered subsets. Record all read attempts, provider spend, cache writes and reasoning tokens. With seven task clusters, treat this as a focused check of the direction and mechanisms. Existing ToolSandbox findings remain the primary cross-model timing evidence. Compare this replication to the frozen v4 setup, which preserves the qualification behavior documented in the v4 error analysis.

## Proposed cost

The matched saved v4 and historical-control cells used **3,607,825 actor input tokens** and **43,597 actor output tokens** across 42 trajectories. Repriced at documented direct standard rates with unchanged support calls, including the separate reviewer, the forecast is **$31.25 for Astra plus $2.15 for mini**, or **$33.40** total. The price proxy uses mini trajectory lengths and does not predict Astra reasoning or dialogue drift. Propose a **$50 hard cap** across the smoke and full block on one ledger. Reserve for applicable cache-write and output ceilings before dispatch. The planned block has no native or F3 cells. [Saved token and cost inputs](../results/tables/retail_direct_api_cost_inputs.csv) · [Astra rates](https://developers.openai.com/api/docs/models/gpt-6.2-astra) · [Mini rates](https://developers.openai.com/api/docs/models/gpt-4.1-mini) · [Evaluator rates](https://developers.openai.com/api/docs/models/gpt-5.4-mini)

## Approved four-arm amendment

The approved block adds **Auto Mode–style preflight** for both actors. This yields **112 trials** and an **eight-trial smoke block** on task 33, seed 42, counted within the total. Repricing 56 saved trajectories per actor yields **$40.97 for Astra plus $2.82 for mini**, or **$43.79 total**, below the $50 launch threshold. The estimate includes oversight and review. The shared hard cap is **$60** across the smoke and detached remainder. The actor uses serial Responses calls. Supporting roles use direct OpenAI Chat Completions with the same model roles and any seed supplied by the benchmark. The audit covers frozen positives for all four arms. [Four-arm saved cost inputs](../results/tables/retail_direct_api_four_arm_cost_inputs.csv)
