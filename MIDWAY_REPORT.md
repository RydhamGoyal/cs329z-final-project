---
title: "When Should an Agent Check Its Work?"
subtitle: "Selective Outcome Verification in Stateful Tool Workflows - Midway Report"
author: "Rydham Goyal | Stanford CS329Z"
date: "November 2026"
geometry: margin=0.82in
fontsize: 10pt
colorlinks: true
linkcolor: blue
urlcolor: blue
header-includes:
  - \usepackage{graphicx}
---

# Research question and problem specification

Can a controller verify selected intermediate state-changing tool actions and improve an agent's end-to-end success while using fewer readbacks than exhaustive checking? A customer-service agent can receive a successful tool response for a change that does not satisfy the customer's request or the domain policy. The intervention studied here is a read-only outcome check at the tool boundary, followed by one standardized repair opportunity on a verified failure. The comparison holds the acting model, user simulator, task data, domain policy, tool implementations, and recovery rule fixed. The present midpoint system establishes a reproducible evaluation pipeline; the first natural-error results do **not** establish a reliability gain.

# Environment and data

We use the official tau2-bench retail domain at pinned commit `033bf082f48e4a3c6a1256208e93cf2ce9c3bb6f`. Its half-duplex orchestrator runs an `LLMAgent` against a simulated customer and retail tools backed by persistent in-memory order and user records. Each trial constructs a fresh environment and uses tau2's unchanged `run_simulation` entry point with its default `EvaluationType.ALL`. The official reward checks task success, primarily by replaying recorded tool actions into a fresh environment and comparing the resulting database state with the task reference state. Task gold and reward are never exposed to the controller or verifier. This separation matters: a successful API call, a persisted state matching the agent's arguments, and satisfaction of the user's actual request are different claims.

The development set is retail train IDs **34, 22, 72, 41, 87**; the held-out set is retail test IDs **17, 42, 71, 97, 102**. We selected tasks with meaningful reference writes and empty natural-language assertions. The latter restriction avoids a separate default LLM judge that was not configured for our course OpenRouter endpoint; official database scoring remains unchanged. The subset is small and selected for feasibility, so it is not representative of the complete retail benchmark. The actor and user simulator both use `openrouter/openai/gpt-4.1-mini`, temperature 0, seed 42, a 40-step limit, and a 180-second timeout. Seeds are paired across policies, but OpenRouter sampling and intervention-driven trajectories need not match exactly. Development tasks were used for integration debugging and random-budget calibration; the held-out task list and risk threshold were frozen before held-out execution.

The primary metric is tau2's official binary task reward. Secondary measures are checkpoints, read-tool calls, verifier verdicts, correction opportunities, model tokens, public-list-price model-cost estimates, and wall time. Every trial saves agent/user messages, tool arguments and responses, risk features, readback evidence, and post-run evaluation details as JSON. The CSV tables and replay viewer read these saved traces. Controlled fault injection is stored and reported separately from natural benchmark runs.

# Methods

The controller subclasses the half-duplex orchestrator at `_execute_tool_calls`, immediately around `environment.get_response`. It uses tau2's explicit `tool_mutates_state` metadata to identify potentially mutating calls. For a selected write it obtains ordinary read-tool evidence before and after execution, then evaluates the post-state against the **visible user dialogue**. It does not validate merely that the state matches the agent's requested arguments. For a user-stated address, for example, the observed street must match the latest explicitly stated street; a matching ZIP alone cannot pass. The verifier returns `PASS`, `FAIL`, or `INCONCLUSIVE`, with a reason and evidence. Unsupported item semantics or an address that the user refers to only indirectly return `INCONCLUSIVE`. A `PASS` supports only the checked field, not full policy compliance or task success.

The initial deterministic risk score is a weighted mean of four normalized features: impact (0.35), downstream dependence (0.25), irreversibility (0.20), and outcome uncertainty (0.20). Tool semantics provide the first three feature mappings. The current checkpoint decision occurs before the tool response, so uncertainty is fixed at 0.5; response errors instead yield an `INCONCLUSIVE` verifier verdict. A score at least **0.55** selects a checkpoint. The threshold and mappings are hand specified, not learned, making this largely a tool-class policy. We compare **none**, **final-only**, **exhaustive**, **budget-matched random**, and **risk**. Random draws use a task-specific seed and probability **10/14 = 0.7143**, calibrated from the development risk run's checkpoint-to-write ratio. This matches budgets in expectation; realized readbacks are reported. Final-only checks occur after task completion and cannot repair the outcome. All intermediate policies use the same verifier and correction rule.

A `FAIL` gives one repair opportunity for a reversible operation. During implementation, a model-backed injected fault exposed that the first version allowed later writes bundled in the same tool turn to execute before the agent could react. We fixed this by rejecting the remaining calls in that batch, surfacing the failed readback to the agent, and limiting further repair attempts. Tests using actual tau2 retail tools verify the barrier. The correction branch was not exercised in the seed-42 natural suites, so their observed rewards are unaffected by this repair. A new model-backed fault trial is used to test the corrected branch separately.

# Summary of progress and preliminary results

The benchmark installation, data check, one-task baseline, live tool interception, fresh-environment reset, official reward, five policies, structured traces, and Streamlit replay are working. The current automated suite has **31 passing tests** (one upstream Python deprecation warning). These cover risk scoring and configurable weights, intent-grounded readback, the wrong-persisted-state case, inconclusive verdicts, one-repair limit, batch rejection, environment reset, read and model timeouts, trace auditing, split integrity, and result aggregation. A structural validator found **zero errors across 70 natural traces**. The verifier initially issued a false `FAIL` on a development task by treating “500 pieces” as a street; the parser was corrected, the affected trials were rerun, and saved verdicts audited before reporting.

| Policy | Dev success / 5 | Dev readbacks | Held-out success / 5 | Held-out readbacks | Held-out inconclusive |
|:--|--:|--:|--:|--:|--:|
| None | 4 | 0 | 3 | 0 | 0 |
| Final-only | 1 | 12 | 3 | 9 | 6 |
| Exhaustive | 1 | 22 | 3 | 22 | 9 |
| Random | 1 | 20 | 3 | 14 | 4 |
| Risk | 4 | 20 | 2 | 14 | 5 |

Table: Official tau2 retail results at seed 42. Readbacks are ordinary read-tool calls. Development and held-out each contain five tasks. The random policy's realized checkpoint counts matched risk (10 in development, 7 held-out), despite trajectory differences.

The held-out risk policy used 14 readbacks versus exhaustive's 22 (36% fewer), while scoring **2/5** rather than **3/5** for none, final-only, exhaustive, and random. Across both splits there were **no natural verifier `FAIL` verdicts or repair events**. Many selected writes were `INCONCLUSIVE`, especially product changes and addresses described only by reference to existing records. Consequently the observed success differences cannot be credited to verification. To assess run-to-run variation, we repeated risk and none at seeds 43 and 44. Across all three seeds and five held-out tasks, **both succeeded 10/15**; risk won two paired task-seed comparisons, none won two, and eleven tied. Risk incurred **60 readbacks** and 22 inconclusive verdicts versus zero readbacks for none. These trials show no reliability benefit, though the sample remains small and model trajectories can diverge despite paired seeds.

\newpage

In a separate deterministic test using real tau2 retail tools, a wrong street was persisted while the visible user requested a different street; independent readback returned `FAIL`. A model-backed version hid a wrong persisted street behind a successful-looking tool response. The first version detected it but failed to recover because bundled calls proceeded. With the corrected batch barrier, the risk trace detected the wrong street, rejected two later bundled calls, and the agent repaired that order's street to the user-requested `445 Maple Drive`; the no-check control left `999 Wrong Road` persisted. The risk run nevertheless hit the 40-step limit before completing the customer's remaining updates, so **fault repair did not yield full task success**. Tau2 replays recorded call arguments, making its reward unsuitable for scoring this injected storage fault. Injected results are never counted as natural error rates.

The main remaining scientific work is broader intent-grounded verification of item variants and implicit addresses, stronger risk features that vary by task context, and more repeated trials. A Shepherd-inspired AI supervisor remains a future baseline, not a reproduction of Shepherd. The recorded walkthrough and GitHub publication still require a user-side Terminal and screen-recording step because this agent sandbox cannot reach the model endpoint or write Git metadata. All code and traces are local and reproducible; no API key is stored in the repository.

\begin{center}
\includegraphics[width=0.9\linewidth]{report/figures/policy_tradeoff.png}

{\small Figure 1: Observed success and readback overhead at seed 42. Descriptive only; five tasks per split and no natural FAIL verdicts.}
\end{center}

# References

Victor Barres, Honghua Dong, Soham Ray, Xujie Si, and Karthik Narasimhan. 2025. *tau2-Bench: Evaluating Conversational Agents in a Dual-Control Environment*. arXiv:2506.07982. <https://arxiv.org/abs/2506.07982>.

Simon Yu, Derek Chong, Ananjan Nandi, Dilara Soylu, Jiuding Sun, Christopher D. Manning, and Weiyan Shi. 2026. *Shepherd: Enabling Programmable Meta-Agents via Reversible Agentic Execution Traces*. arXiv:2605.10913. <https://arxiv.org/abs/2605.10913>.

Sierra Research. 2026. *tau2-bench source code*, pinned commit `033bf082f48e4a3c6a1256208e93cf2ce9c3bb6f`. <https://github.com/sierra-research/tau2-bench/tree/033bf082f48e4a3c6a1256208e93cf2ce9c3bb6f>.
