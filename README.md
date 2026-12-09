# Dependency-timed outcome verification

Rydham Goyal · CS 329Z final project

This tool-boundary controller checks whether a write that appears successful actually changed the store as the user authorized. It uses ordinary reads before a dependent action or success claim, and reuses the evidence while it stays valid. The evaluations use a pinned, unpatched [τ²-bench](https://github.com/sierra-research/tau2-bench) checkout for retail and a separate ToolSandbox timing study. [Final results](report/RESULTS.md) · [Controller architecture](planning/presentation/ARCHITECTURE.md)

## Install, test and replay without an API key

Use Python 3.12 and [uv](https://docs.astral.sh/uv/). With this project cloned, run the following commands from its root. They install τ²-bench as a sibling checkout at the recorded revision. Dependency installation downloads packages and benchmark data. The tests and replays make zero model requests and require no `.env`.

```sh
git clone https://github.com/sierra-research/tau2-bench.git ../tau2-bench
git -C ../tau2-bench checkout 033bf082f48e4a3c6a1256208e93cf2ce9c3bb6f
(cd ../tau2-bench && uv sync --extra dev --frozen && uv run --frozen tau2 check-data)
uv pip install --python ../tau2-bench/.venv/bin/python --no-deps .
export PYTHONPATH="$PWD:$(cd ../tau2-bench && pwd)/src"
export LITELLM_LOCAL_MODEL_COST_MAP=True
../tau2-bench/.venv/bin/python -m pytest -q tests
../tau2-bench/.venv/bin/selective-verify self-test
../tau2-bench/.venv/bin/python -m selective_verify.run_tier1 \
  --replay outputs/tier1/development_v2/34_42_native_dependency.json
```

The installable package contains the shared controller and a recorded τ² fault
example for six policies. The replay runs the real benchmark tools, consumes the
original actor, user and oversight responses in order, and verifies the tool
calls, delivered dialogue, and final database state. It prints a scorecard with
fault activation, detection, repair, read calls, and original recording cost.
Replay makes zero provider requests. In this recorded shipping-address case, the
correct controller response is disclosure because the retail policy allows a
single change per order.

Use `--json` for a machine-readable scorecard and `--trace PATH` to replay a
custom recording with its compatible controller revision. The bundled fixture
comes from the archived Tier 1 runs in commit `4bd63eb`. The separate expanded
[ToolSandbox timing notes](planning/presentation/TOOLSANDBOX_TIMING.md) identify
the simulator and controller commits used for the timing slides.

## Hermes host plugin

The plugin passes ordinary state observations through the same controller used
in the benchmarks. The shipped adapter covers a local SQLite demo record. A supported
user instruction is `Set demo record sample to ready, then use it.` The plugin
registers `sv_demo_write`, `sv_demo_read`, and `sv_demo_consume`. Hermes calls
the controller before the dependent use and runs its final-response transform
before streaming a success claim. The test uses controlled local records and
makes no model or messaging calls.

Install the wheel in the Python environment used by Hermes and enable the
plugin in that Hermes profile:

```sh
uv pip install --python /path/to/hermes-agent/.venv/bin/python --no-deps .
/path/to/hermes-agent/.venv/bin/selective-verify install-hermes --hermes-home ~/.hermes
hermes plugins enable selective-verification
```

The plugin was verified with the real host loader, tool dispatch, and final
response transform at Hermes commit `b5fb7be6a6bd81efb75754fa4bcf779d10d0a4ca`.
The environment's lockfile requires Python 3.14. The host test creates a separate
temporary profile:

```sh
PYTHONPATH=/path/to/hermes-agent:$PWD /path/to/hermes-agent/.venv/bin/python -m scripts.hermes_host_smoke
```

The adapter's default behavior uses real ordinary reads without injected faults.
The no-key host smoke enables a one-shot fault in its temporary profile and
prints its success only after a dependent action is held, the wrong claim is
qualified, and the repaired value is consumed. [Hermes hook reference](https://github.com/NousResearch/hermes-agent/blob/b5fb7be6a6bd81efb75754fa4bcf779d10d0a4ca/website/docs/user-guide/features/hooks.md)

## Explore the saved runs

Public demo: [cs329z-selective-outcome-verificati.vercel.app](https://cs329z-selective-outcome-verificati.vercel.app/)

From the repository folder, launch the local viewer. It builds a sanitized replay bundle from the included traces and serves only the `demo/` directory. This command needs no API key and makes no model calls.

```bash
python3 -m scripts.serve_demo
```

Open `http://127.0.0.1:8765`. The home page explains the experiment. **Saved traces** contains five named examples chosen to show the mechanism and its limits; each has a short explanation of what happened and why it matters. The repeat trials are summarized in **Results** rather than listed individually. Click a tool step to inspect its arguments, response, risk features, and independent readback. **Replay simulation** presents the saved run at a reading pace; the slider adjusts playback speed. Replay does not start a new experiment. The two controlled fault traces are labeled separately from natural benchmark trials. Saved runs remain under `outputs/` for reproduction.

To publish the same static viewer on Vercel, regenerate its five sanitized traces and deploy from `demo/`. The deployment does not need a model key or the tau2 runtime.

```bash
npm install -g vercel
vercel login
python3 -m scripts.build_demo_data
cd demo
vercel deploy --prod
```

## Optional paid runs

Create a private `.env` in this project folder from `.env.example` and set `OPENROUTER_API_KEY` for the course-credit configuration. The runner loads this file explicitly. Do not commit it. To check authentication without a model call:

```bash
../tau2-bench/.venv/bin/python scripts/check_openrouter_key.py
```

Run commands from the project root with the environment variables set in the install section. A single F3 trial incurs model charges.

```sh
../tau2-bench/.venv/bin/python -m selective_verify.run_tier1 \
  --task-id 5 --arm dependency --seed 42 --family F3 \
  --target return_delivered_order_items --offline-review --out outputs/live_retail.json
```

## Reproduce the midway experiments

The development suite is task IDs `34, 22, 72, 41, 87` from tau2's train split. The held-out suite is `17, 42, 71, 97, 102` from its test split. These tasks have reference writes and empty natural-language assertions, so the unchanged official `EvaluationType.ALL` evaluator does not require a separate judge model. This convenience subset limits generality.

```bash
../tau2-bench/.venv/bin/python -m scripts.run_dev_suite \
  --output-dir outputs/benchmark_final_dev --max-estimated-usd 5
../tau2-bench/.venv/bin/python -m scripts.run_heldout_suite \
  --development-dir outputs/benchmark_final_dev \
  --output-dir outputs/benchmark_heldout --max-estimated-usd 5
python3 -m scripts.summarize_comparison outputs/benchmark_final_dev
python3 -m scripts.summarize_comparison outputs/benchmark_heldout
python3 -m scripts.audit_verdicts outputs/benchmark_final_dev/*_task*_seed*_*.json
python3 -m scripts.audit_verdicts outputs/benchmark_heldout/*_task*_seed*_*.json
python3 -m scripts.validate_traces outputs/benchmark_final_dev outputs/benchmark_heldout outputs/benchmark_repeats
```

Both suite runners resume completed traces and stop before their `$5` public-list-price *estimate* cap. They use `openrouter/openai/gpt-4.1-mini` for both the actor and user simulator, temperature 0, seed 42, and the same domain policy and agent prompt. The risk threshold is `.55`. The random checkpoint probability is calibrated from development risk traces only (`10/14 = 0.7143`) and frozen in `outputs/benchmark_heldout/run_config.json`. Random and risk matched exactly in development (10 checkpoints each); realized held-out budgets also matched (7 each). Paired seeds do not force identical model trajectories.

For the optional repeated-seed and controlled-fault runs:

```bash
../tau2-bench/.venv/bin/python -m scripts.finish_experiments
```

The controlled fault is explicitly excluded from natural task-success comparisons. It persists a wrong address while the write response reports the requested address, so only independent readback reveals the discrepancy. Tau2's official evaluator replays recorded tool arguments; its reward does **not** score this injected storage fault. The controlled trace instead records whether the final persisted street was repaired.

The traces are JSON; per-run tables are `comparison.csv`, aggregate tables are `policy_summary.csv`, and the descriptive figure is `report/figures/policy_tradeoff.png`. Regenerate the figure with `python3 -m scripts.plot_results` in an environment with `matplotlib==3.8.4`.

The viewer reads saved JSON traces. It shows customer instructions, state-changing actions, risk features, readback evidence, verdicts, and official reward. The injected fault is excluded from natural benchmark success rates. To regenerate its data without serving the UI, run `python3 -m scripts.build_demo_data`.

## Final controller and benchmark replay

The final controller checks supported effects against intent grounded in the user's dialogue. It checks before a dependent write or a success claim and can disclose an irreversible mismatch. The Tier 1 runner supports both recorded replay and paid retail trials.

With the pinned τ² environment and import path from the install section, run one final-controller trial using the project OpenRouter key:

```bash
../tau2-bench/.venv/bin/python -m selective_verify.run_tier1 \
  --task-id 34 --arm dependency --seed 42 --out outputs/final_task34.json
```

The no-key replay in the install section checks the saved calls, delivered dialogue and final database state against a fresh execution of the ordinary benchmark tools. Run `../tau2-bench/.venv/bin/python -m scripts.real_tool_fault` for an additional local demonstration. Its expected verifier verdict is `FAIL` because the stored address is wrong.

The ToolSandbox timing adapter has a separate keyless replay. With the pinned ToolSandbox environment, run `python -m scripts.replay_toolsandbox_timing outputs/tier1/timing_v2/send_message_with_contact_content_cellular_off_dependency_42_fault`. This case includes the verification hold, setting repair, and successful send. Replay compares final settings and message content after removing native random IDs and timestamps.

Rebuild the Tier 1 tables from saved traces. The optional `--figure` requires matplotlib. The offline census uses the baseline directory and records unsupported outcomes separately.

```bash
python3 -m scripts.census_tier1 outputs/tier1/heldout \
  --saved-shadow outputs/tier1/census_shadow_first.json \
  --out outputs/tier1/analysis/census.json
python3 -m scripts.analyze_tier1 --baseline outputs/tier1/heldout \
  --live outputs/tier1/heldout_v2 --timing outputs/tier1/timing_v2 \
  --out outputs/tier1/analysis --figure planning/presentation/tier1_error_vs_cost.png
```

## Midway architecture and limits

`selective_verify/core.py` overrides tau2's synchronous `Orchestrator._execute_tool_calls` seam. Tau2's `tool_mutates_state` metadata classifies writes; readback uses ordinary retail read tools. The deterministic score uses impact, downstream dependence, irreversibility, and outcome uncertainty with weights `.35/.25/.20/.20`. A selected write gets pre/post readback, and the verifier returns `PASS`, `FAIL`, or `INCONCLUSIVE`. A `FAIL` gives the actor one correction opportunity. The verifier sees only user-visible dialogue and ordinary tool evidence, never task gold or reward. Final-only verification happens after task completion and cannot affect reward.

The midway verifier had narrow rules for user-stated street addresses and cancellation. Item changes and implicit addresses were often `INCONCLUSIVE`. The uncertainty feature was static for successful tool responses, and weights were manually set. The seed-42 suites recorded zero natural `FAIL` verdicts. Their cost fields use public list-price estimates. The [final results](report/RESULTS.md) cover the later baselines and the seven supported retail writes.

The comparison tables and run configurations are stored with the saved traces under `outputs/benchmark_final_dev`, `outputs/benchmark_heldout`, and `outputs/benchmark_repeats`.
