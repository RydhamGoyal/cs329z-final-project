# τ² v3 running and v2 timing assets

The **1,984-run** τ² v3 rerun launched under **PID 52199** from the read-only archive of `1cafbcdeab2ac8727e8c939ac845e6e898988258`, with eight concurrent arms and a **$70 hard cap**. The archive uses [the separate v3 matrix](stress_v3_manifest.json), writes under `outputs/stress_batch_v3/`, and records the controller commit in its manifest and each result. The v2 outputs remain the before comparison. ToolSandbox timing retains its v2 controller commit `f351ee2f88aa877bfe856e4729e036124e0eef40` throughout.

- The wheel's `selective-verify self-test` replays six archived τ² fault paths through the real benchmark tools. The scorecard labels the original recording cost and the zero replay cost. The default bundle is the archived Tier 1 shipping-address case, so irreversible fault handling appears as disclosure.
- The Hermes host plugin passed actual plugin discovery, tool dispatch, and the final-response transform on Hermes commit `b5fb7be6a6bd81efb75754fa4bcf779d10d0a4ca`. Its local record demo showed a dependent tool held, a success claim qualified, and the actor's repaired value accepted. The test uses a temporary Hermes profile and no model key. [Install and verify](../README.md#hermes-host-plugin)
- ToolSandbox slide assets include a [trace timeline](presentation/toolsandbox_dependency_trace.pdf), a [matched comparison figure](presentation/toolsandbox_timing_comparison.pdf), PNG copies, and [speaker notes with exact scope and receipts](presentation/TOOLSANDBOX_TIMING.md).
- [Corrected v2 trace audit](analysis/V2_TRACE_AUDIT.md) and [blinded human claim labels](../outputs/stress_batch_v2/analysis/claim_audit_queue.json).

## Run commands

Read v3 progress from the repository root.

```sh
cat outputs/stress_batch_v3/progress.json
tail -n 40 outputs/stress_batch_v3/runner.log
```

Launch or resume with the same frozen snapshot and per-run files. A lock prevents a second runner.

```sh
project_root="$(pwd -P)"
retail_root="$(cd ../tau2-bench && pwd -P)"
code_commit=1cafbcdeab2ac8727e8c939ac845e6e898988258
snapshot="/tmp/cs329z-stress-v3-$code_commit"
(
  cd "$snapshot" &&
  PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$snapshot:$retail_root/src" LOGURU_LEVEL=ERROR LITELLM_LOCAL_MODEL_COST_MAP=True \
    "$retail_root/.venv/bin/python" -m scripts.run_stress_batch --detach --cap 70 --workers 8 \
    --manifest planning/stress_v3_manifest.json --code-commit "$code_commit" \
    --env-file "$project_root/.env" --out "$project_root/outputs/stress_batch_v3"
)
```

Once the batch is complete, the finalizer invokes the unchanged scorer in the frozen archive. It creates the v3 analysis and the per-arm comparison in `outputs/stress_batch_v3/comparison/`.

```sh
MPLCONFIGDIR=/tmp/cs329z-matplotlib python3 -m scripts.finalize_stress_comparison
```
