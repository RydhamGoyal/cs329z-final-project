# Midway handoff - selective outcome verification

Updated 2026-11-08. This document distinguishes official tau2 results, controlled faults, and remaining submission steps.

## 1. Implemented and verified

- Pinned the official tau2-bench source at `033bf082f48e4a3c6a1256208e93cf2ce9c3bb6f` (tau2 2.0.0) and installed it with Python 3.12 and `uv sync --extra dev --frozen`. `tau2 check-data` succeeded. No upstream code was changed.
- Integrated through a small subclass of tau2's half-duplex `Orchestrator._execute_tool_calls`. Tau2's own `tool_mutates_state` metadata classifies writes. Its official retail tools, user simulator, `LLMAgent`, and `run_simulation` evaluator remain in use.
- Implemented five policies: none, final-only, exhaustive, random, and deterministic risk selection. The risk score logs impact, downstream dependence, irreversibility, uncertainty, and weighted score. The development-calibrated random probability is 0.7142857.
- Implemented ordinary-tool pre/post readback, intent-grounded `PASS` / `FAIL` / `INCONCLUSIVE` verdicts, one repair opportunity, rejection of later bundled calls after a `FAIL`, and stop/escalation for irreversible or repeated failures. A verifier `FAIL` is communicated through agent system context while preserving exact tool responses for tau2 replay.
- Saved complete JSON traces, CSV comparisons, aggregate tables, a descriptive plot, and a Streamlit trace viewer. The viewer loads saved genuine executions and labels fault injection separately.
- Unit and integration tests, including real retail writes/readbacks/resets and strict tau2 replay, pass: **31 passed, one upstream `audioop` deprecation warning**. A structural validator found **zero errors across 70 natural traces**.

## 2. Exact commands run and outcomes

From the Final Project folder, with `PYTHONPATH="$PWD:$(cd ../tau2-bench && pwd)/src"` set:

```bash
(cd ../tau2-bench && uv sync --extra dev --frozen && uv run tau2 check-data)
../tau2-bench/.venv/bin/python scripts/check_openrouter_key.py
../tau2-bench/.venv/bin/python -m pytest -q tests
../tau2-bench/.venv/bin/python -m scripts.real_tool_fault
../tau2-bench/.venv/bin/python -m scripts.run_dev_suite --output-dir outputs/benchmark_final_dev --reuse-source outputs/benchmark_verified --max-estimated-usd 5
../tau2-bench/.venv/bin/python -m scripts.run_heldout_suite --development-dir outputs/benchmark_final_dev --output-dir outputs/benchmark_heldout --max-estimated-usd 5
../tau2-bench/.venv/bin/python -m scripts.finish_experiments
../tau2-bench/.venv/bin/python -m scripts.run_fault_recovery
python3 -m scripts.summarize_comparison outputs/benchmark_final_dev
python3 -m scripts.summarize_comparison outputs/benchmark_heldout
python3 -m scripts.summarize_repeats
python3 -m scripts.plot_results
python3 -m scripts.audit_verdicts outputs/benchmark_final_dev/*_task*_seed*_*.json outputs/benchmark_heldout/*_task*_seed*_*.json outputs/benchmark_repeats/heldout_task*.json
python3 -m scripts.validate_traces outputs/benchmark_final_dev outputs/benchmark_heldout outputs/benchmark_repeats
pandoc MIDWAY_REPORT.md -o report/MIDWAY_REPORT.pdf --pdf-engine=pdflatex
```

`check_openrouter_key.py` reported authentication OK without printing the key. The development, held-out, and repeat suites completed **25, 25, and 20** official trials respectively. Their public-list-price model estimates were **$0.7652, $0.7705, and $0.6304**; OpenRouter/LiteLLM did not provide actual billed amounts. The 31-test command completed in about two seconds. A Streamlit `AppTest` of benchmark and fault views had zero exceptions. All reported natural benchmark verdicts recomputed consistently from saved user dialogue and readbacks; structural validation found zero errors across 70 traces.

Earlier diagnostic runs are retained locally under `outputs/benchmark/` and `outputs/benchmark_verified/` but excluded from Git. An initial task-41 false `FAIL` came from a street parser interpreting “500 pieces” as an address; the parser was corrected, affected runs rerun, and verdicts audited. The first random baseline also reused the same short RNG prefix on every task and behaved like exhaustive; task-specific RNG seeding fixed this, and only corrected random traces are reported. A first model-backed fault run detected a wrong persisted address but failed to recover because bundled writes continued. A second fault run found that appending verifier feedback to the tool response violates tau2's strict replay check; feedback was moved to agent system context and a strict replay integration test was added. The final replay-safe fault run completed and repaired the injected street, but hit the 40-step task limit before completing other updates.

## 3. Actual preliminary experiment results

All numbers below are official tau2 retail rewards on natural model-driven trajectories. Each split has five tasks at seed 42.

| Policy | Development success | Dev checkpoints / readbacks | Held-out success | Held-out checkpoints / readbacks | Held-out inconclusive |
|:--|--:|--:|--:|--:|--:|
| None | 4/5 | 0 / 0 | 3/5 | 0 / 0 | 0 |
| Final-only | 1/5 | 12 / 12 | 3/5 | 9 / 9 | 6 |
| Exhaustive | 1/5 | 11 / 22 | 3/5 | 11 / 22 | 9 |
| Random | 1/5 | 10 / 20 | 3/5 | 7 / 14 | 4 |
| Risk | 4/5 | 10 / 20 | 2/5 | 7 / 14 | 5 |

On held-out tasks, risk used 36% fewer readbacks than exhaustive (14 vs 22), but scored 2/5 vs 3/5 for none. No natural verifier `FAIL` or correction occurred in either seed-42 split. Across paired seeds **42, 43, 44** on the five held-out tasks, risk and none each scored **10/15**; risk won two task-seed comparisons, none won two, and 11 tied. Risk used **60 readbacks**, produced **22 inconclusive** verdicts and **zero natural FAILs**; none used zero readbacks. This is a null/inconclusive reliability result, not evidence of improvement. The five-task subset and three seeds give limited precision, and model trajectories can diverge even with paired seeds.

The controlled real-retail-tool test persisted `999 Wrong Road` while the visible user requested `123 Main Street`; independent readback returned `FAIL` and one correction instruction. It has no official benchmark reward. The model-backed injected fault is separate: it presents a successful-looking write response while persisting a wrong street. In the final replay-safe **risk** trace, the verifier returned `FAIL`, rejected two later bundled writes, then observed `PASS` on the agent's repair; the injected order's final street was `445 Maple Drive`. In the **none** control it remained `999 Wrong Road`. The risk trace hit tau2's `max_steps` termination before finishing other requested updates, so this is a successful **local fault repair**, not an end-to-end task success. Tau2's evaluator replays recorded tool arguments and cannot score the injected storage fault; use the actual final persisted street in the trace as the stress-test outcome. These injected trials are never included in natural task-success rates.

## 4. Tasks, model, and environment

- Development train IDs: `34, 22, 72, 41, 87`.
- Held-out test IDs: `17, 42, 71, 97, 102`.
- Both actor and user simulator: `openrouter/openai/gpt-4.1-mini`, temperature 0, tau2 seed 42 (repeats at 43 and 44), max 40 steps, 180-second timeout.
- Risk threshold `.55`, weights `(impact .35, downstream .25, irreversibility .20, uncertainty .20)`. Random probability `.7142857` from development risk's 10 checkpoints / 14 mutating calls. No held-out tuning.
- Every run constructs a fresh environment. A real retail reset test confirms no state persists across new environment instances.
- Selected tasks have reference state changes and empty NL assertions. Official `EvaluationType.ALL` remains in use; the separate default NL judge is not invoked in this convenience subset.

## 5. Architecture and rationale

Subclassing the tau2 tool-execution seam keeps the upstream runtime and official evaluator intact. Readback uses ordinary `get_order_details` and `get_user_details`, and evaluator-only reference state is not in any runtime verifier call. The verifier requires a user-visible target street and compares it with observed persisted street, not the agent's possibly wrong arguments. Unsupported operations return `INCONCLUSIVE`; they are not counted as successes. A correction barrier rejects later calls in the same tool batch because otherwise they could execute before the agent sees feedback. Rejected calls use tau2's native `execution_status='rejected'`, which replay skips. All original tool responses remain intact to satisfy strict replay.

Final-only checks are post-run and cannot repair. Random uses task-specific deterministic streams to avoid synchronized first draws. The UI replays saved traces; it does not fabricate outcomes or spend API credits.

## 6. Deviations from the proposal and limitations

The original proposal's custom B2B SaaS simulator was replaced by tau2 retail, following reviewer feedback. A full Shepherd baseline is not implemented; the [Shepherd paper](https://arxiv.org/abs/2605.10913) studies a reversible execution substrate and meta-agent supervision, so this prototype should not be described as a Shepherd reproduction.

The verifier covers only explicitly stated street addresses and a narrow cancellation rule. It cannot reliably validate most item variants, implicit “use my saved address” requests, or all business constraints. `PASS` is therefore field-specific. Risk weights are manually assigned and uncertainty is fixed at 0.5 when the checkpoint decision is made before tool execution; the selector is mainly tool-class based. The `.55` threshold has not been optimized. The restricted task subset may be easier or different from the full retail benchmark. Readback calls and elapsed time are measured, but USD cost is an estimate, not an invoice. A seed does not force deterministic OpenRouter completions. Natural error attribution needs more targeted verifier coverage and larger samples.

The controller sees user-visible dialogue, domain policy, tool arguments/results, and readback. It never receives task reference actions, hidden DB targets, or evaluator reward. The trace file includes post-run `evaluation_details` only for offline analysis and the replay viewer. In injected-storage tests, official tau2 replay ignores the fault; actual persisted-state readback is reported instead.

## 7. What remains for submission and final project

1. Record the 3- to 4-minute Streamlit walkthrough using `DEMO_GUIDE.md` and submit the video.
2. Commit the prepared repository and create a private GitHub remote. The user-side Terminal has valid `gh` login, but this agent sandbox sees an invalid CLI token and denies writes to `.git`. No remote or commit exists yet. Do not publish publicly without user approval.
3. For the final project, improve semantic item/address verification, make risk features context sensitive and post-outcome, add an explicitly labeled Shepherd-inspired supervisor baseline if resources permit, and evaluate more tasks/seeds. The current midpoint evidence does not show a reliability advantage.
