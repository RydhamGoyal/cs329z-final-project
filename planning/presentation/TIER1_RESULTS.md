# Tier 1 results

These are historical development results. Use the v4 results for the final retail comparison. [Report tables](../../report/RESULTS.md) · [Final slides](OUTLINE.md)

## Native τ² retail

Frozen comparison of 31 fresh task IDs, two seeds, and six arms. Each arm has 62 task-seed trials. The native scores come from the original executions. The census and claim columns use the corrected offline audit.

| Arm | Native successes | Runs with audited false success | Runs with verified false claim prevented and honest disclosure | Independent reads | Mean model cost per run |
|---|---:|---:|---:|---:|---:|
| No oversight | 35/62 | 0 | 0 | 0 | 1.63¢ |
| Auto Mode–style | 34/62 | 1 | 0 | 0 | 1.95¢ |
| Shepherd-derived with reads | 29/62 | 1 | 0 | 0 | 2.32¢ |
| Hermes-style with reads | 30/62 | 0 | 1 | 51 | 1.88¢ |
| Check every eligible write | 35/62 | 0 | 2 | 69 | 1.74¢ |
| Dependency controller | 40/62 | 0 | 1 | 65 | 1.90¢ |

The dependency arm made four fewer independent reads than checking every write, while costing more overall on this sample. It cost about 18% less per run than the Shepherd-derived arm. The supervisor proposed nine reads on these runs, and the original port dispatched zero. Use the corrected stress port to assess Shepherd with reads. The dependency arm's native success difference versus no oversight was +8.1 percentage points with a 95% task-cluster interval from −6.5 to +22.6. Treat this as an observed difference with considerable uncertainty.

The frozen dependency arm intervened on three claim drafts. One intervention was supported by the corrected audit and delivered an honest disclosure. The other cases motivated tightening cancellation scope. The corrected verifier also abstains when it cannot reliably separate a return from an exchange. The correction preserved the recorded execution on 366 of the 372 replays. The six affected cases were rerun live for code validation and retained separately. [Audited table and intervals](../../outputs/tier1/analysis/summary.json) · [Per-trial metrics](../../outputs/tier1/analysis/native_trials.csv) · [Replay audit](../../outputs/tier1/analysis/post_audit_replay.json) · [Cost and error chart](tier1_error_vs_cost.png)

## Fixed natural trajectories and timing

- Shadow preflight flagged **1 of 7** rule-confirmed wrong proposals in 62 no-oversight runs. The other six did not give the post-write claim checkpoint an additional catch in the corrected census. There were 66 writes whose error origin could not be settled by the rules. [Census](../../outputs/tier1/analysis/census.json)
- Only **4 of 62** τ² baseline runs had a later same-resource write before turn end. The ToolSandbox supplement adds two explicit dependency families. On four fault-assigned trials per timing arm, the dependency guard paused four dependent attempts. One attempt reached the native tool with the wrong prerequisite under the turn-end guard. The fault triggered in every dependency run and three of the four turn-end runs. [Controlled traces](CONTROLLED_TRACE.md)
- The strongest demonstration is the cellular send trace where a fresh read revealed the still-disabled prerequisite. The send was paused, ordinary tools restored the setting, and the message was sent. The separate retail address case shows an honest disclosure when the agent did not repair the wrong stored state. [Controlled traces and replay context](CONTROLLED_TRACE.md)
