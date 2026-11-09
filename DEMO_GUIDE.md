# Recorded demo guide

## Launch

From the Final Project folder, with the saved traces in `outputs/`:

```bash
uv run --no-project --with streamlit==1.56.0 streamlit run app.py
```

Open the local URL Streamlit prints, usually `http://localhost:8501`. The viewer replays saved traces; it does not make model calls. If the UI dependency is already installed locally, `python3 -m streamlit run app.py` also works.

## Recommended 3- to 4-minute walkthrough

1. **State the question.** A successful write-tool response may still leave an incorrect persisted state or fail the customer's request. The controller chooses when to read back state before the agent continues.
2. **Show a genuine benchmark run.** Select **Development benchmark**, task **41**, policy **risk**. The official reward is **1.0** in this saved seed-42 trace. In the timeline, inspect `modify_pending_order_items` (`INCONCLUSIVE` because the verifier cannot yet validate the requested product semantics), then `modify_pending_order_address` (risk 0.595, checkpoint selected, readback street `445 Maple Drive`, `PASS`). The task instruction is under a replay-only expander; runtime verification uses visible dialogue instead.
3. **Show the limitation honestly.** Select **Held-out benchmark**, task **42**, policy **risk**. The address checks pass, but the item-change check is inconclusive and the official reward is **0.0**. The verifier does not certify the full workflow. Compare the policy table: on five held-out tasks, risk scored **2/5** with **14** readbacks; exhaustive scored **3/5** with **22**. There were no natural `FAIL` verdicts in the seed-42 suites, so this is not evidence of a reliability benefit.
4. **Demonstrate detection separately.** Select **Controlled fault injection** for the key-free real-retail-tool trace. The user requests `123 Main Street`, the injected write persists `999 Wrong Road`, and independent readback returns `FAIL`. This is deterministic fault injection, **not** a natural benchmark error or official task reward. Then compare **Controlled model-backed fault (risk)** and **(none)**. The risk trace detects `999 Wrong Road`, rejects two later bundled writes, and repairs the injected order street to `445 Maple Drive`; the no-check trace leaves the wrong street. The risk run still fails the full task because it hits `max_steps` before completing other requested updates. The injected-storage experiment's official tau2 replay reward is not a valid fault outcome; use the actual final persisted street.
5. **Close with the result.** The system and evaluation pipeline are operational. The midpoint data show lower readback cost for risk than exhaustive, but no demonstrated reliability improvement. Product verification and stronger risk signals are next.

## Recreate the fault trace without an API key

```bash
export PYTHONPATH="$PWD:$(cd ../tau2-bench && pwd)/src"
../tau2-bench/.venv/bin/python -m scripts.real_tool_fault
```

The model-backed fault and repeated-seed experiments use OpenRouter and are cost bounded in `scripts.finish_experiments`; run them only if the project `.env` has the course-credit key. Their traces are already sufficient for replay once saved.

## Recording

Use macOS QuickTime Player's **File > New Screen Recording** (or the system screen-recording shortcut), capture the browser window, and keep `.env` and Terminal secrets off screen. The viewer contains genuine saved JSON traces, so the recording can be repeated without further API charges. Save the final video alongside the submission materials and include the GitHub repository link in the course submission.
