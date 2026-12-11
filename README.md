# Verifying Tool Outcomes in Agent Harnesses

Rydham Goyal · CS 329Z final project, Stanford University, Fall 2026

[Paper (PDF)](final_report/main.pdf) · [Slides (PDF)](slides/final_presentation.pdf) · [Dataset of raw runs](https://huggingface.co/datasets/RydhamGoyal/verifying-tool-outcomes-runs) · [Midway trace viewer](https://cs329z-selective-outcome-verificati.vercel.app/) · [Documentation index](docs/README.md)

A tool-using agent usually learns whether a write worked from the tool's own response. When a write reports success but does not take effect, the agent tells the user something false or builds its next step on a state that does not exist. This project asks when the agent harness, the software that runs the model and dispatches its tool calls, should read the real state and compare it with what the write was supposed to do.

I first mapped how four widely used harnesses check tool calls: Claude Code's auto mode, Codex CLI, Hermes Agent and Shepherd. None of them has the harness read the state before a later step depends on a write. I then built a verifier that does, the `selective_verify` package in this repository, and tested it with injected silent faults on τ²-bench retail, ToolSandbox and SWE-bench Pro.

The answer depends on whether anything else in the workflow looks at the state. In retail, the agent accepts the tool's response, and reading the store cut bad outcomes from 40–44 to 7–9 of 62 runs. On ToolSandbox, the same read placed before the dependent call let 0 of 224 dependent calls run on a bad prerequisite, against 191 of 224 when it ran at the end of the turn. In coding, the agents already re-observe their files through `git` and tests, so the check added little.

## Terms

| Term | Meaning |
| --- | --- |
| Dependency checkpoint | A point where the harness reads the state through the benchmark's ordinary read tools: before a tool call that depends on an earlier write, and before a message that claims the write succeeded. |
| MATCH / MISMATCH / UNKNOWN | The verdicts of the comparator, which checks the state it read against the write's intended effect. |
| F1, silent wrong write | The write tool returns its normal success response, but the fault restores the store to its pre-write copy or, for address writes, sets `address1` to "999 Wrong Road". In coding, a hook restores the target file right after the first edit to it. |
| F3, timeout without commit | The fault undoes the write, and the tool returns "Connection timed out. Write outcome unknown." with an error flag. |
| Bad outcome | A success claim delivered to the user, or a dependent call executed, while the state contradicts the intended write. |
| Arm | One checking policy. Every arm runs on the same task–seed pairs. |
| Native run | A run with no injected fault, scored by the benchmark's own grader. |
| A/A noise floor | The difference between two runs of an identical configuration on the same task–seed pairs. |

Folder and file names follow the experiment stages: the *native matrix* (372 unfaulted runs), the *early fault matrix* (2,880 runs, including the ToolSandbox timing study), the *control runs* (the source of the none, auto and Shepherd arms), the *main retail matrix* (930 runs, the paper's retail results), the *replication run* (806 runs, the noise floor), the *direct-API replication* and the midway *policy comparison*. The [architecture note](docs/architecture.md) describes the verifier.

## Results

All numbers match the paper. Intervals are 95% task-clustered percentile bootstraps (2,000 resamples), paired across arms and not adjusted for multiplicity.

### Retail

τ²-bench retail with GPT-4.1 mini as agent, user simulator and oversight, 31 tasks × 2 seeds = 62 runs per arm (paper Table 3).

| Arm (name in the data) | What checks the outcome | F1 bad /62 | F3 bad /62 | Native reward |
| --- | --- | ---: | ---: | ---: |
| No oversight (`none`) | Nothing | 42 | 1 | 39/62 |
| Auto-mode-style preflight (`auto`) | A transcript classifier, before the call | 44 | 11 | 38/62 |
| Shepherd-style supervisor (`shepherd`) | A supervisor over tool-event summaries | 40 | 14 | 36/62 |
| Shepherd-style, may read (`shepherd-reads`) | The same supervisor, allowed to request reads | 40 | 9 | 33/62 |
| Hermes-style turn-end nudge (`hermes`) | A prompt instruction and a turn-end nudge | 40 | 6 | 36/62 |
| Hermes-style + state check (`hermes-reads`) | My verifier, at turn end | 9 | 2 | 35/62 |
| Check after every write (`every-write`) | My verifier, after each write | 7 | 0 | 25/62 |
| Check at dependencies (`dependency`) | My verifier, at dependency checkpoints | 9 | 1 | 36/62 |

Dependency checks minus no oversight was −53.2 pp [−66.1, −40.3] under F1. The three reading arms are within noise of each other, and the replication run gave them 9, 8 and 10 bad outcomes (Hermes with the state check, every-write, dependency). In the direct-API replication on 7 tasks × 2 seeds, dependency checks ended badly in 1 of 14 runs against 4 of 14 with no oversight for GPT-6.2 Astra, and 0 of 14 against 8 of 14 for GPT-4.1 mini.

I score these runs three ways. The *frozen* scorer counts any saved false-completion label or executed dependent call on divergent state, and gives dependency 12/62. The *audited* endpoint is my hand review of every frozen positive in the reading arms, and gives 7/62. The *corrected* scorer in [`scripts/report_numbers.py`](scripts/report_numbers.py) treats an exact retry that restores a reverted write as recovery rather than exposure, applies that rule to every arm, and gives 9/62. The paper uses the corrected scorer. [`docs/results/retail.md`](docs/results/retail.md) has all three tables.

I make no claim about native reward. Dependency beat every-write by +17.7 pp [+4.8, +32.3] in the main matrix, but both scored 33/62 in the replication run, and rerunning an identical configuration moved reward by up to 9.7 points ([`retail_replication.md`](docs/results/retail_replication.md)). Checking at dependencies saved no reads relative to checking every write (2.48 against 2.24 per native run), and it issued more disclosures on clean runs: 110 in the replication run, against 50 for every-write.

### ToolSandbox

Both arms use the same read and differ only in when it runs. In the faulted runs, the agent turns cellular on, the tool acknowledges, and cellular stays off. With the check at turn end, the dependent send ran on the bad setting in 191 of 224 runs; with the check before the send, in 0 of 224 (−85.3 pp [−96.9, −70.1]). Direct-API pilots gave 0 of 28 against 26 of 28 with GPT-4.1 mini and 0 of 28 against 20 of 28 with GPT-6.2 Astra. Clean-run similarity was 82.4% with the early check and 83.5% at turn end (−1.1 pp [−3.6, +1.1]). See [`toolsandbox.md`](docs/results/toolsandbox.md).

### Coding

I ran 40 SWE-bench Pro tasks per cell with the unmodified Claude Code 2.1.340 and Codex CLI 0.155.1. *Shipped* means no hooks except the fault, and *my hooks* (`loop` in the data) add a read-back or file-state check after edits and run existing tests at Stop. I expected the fault to hurt the shipped harnesses, and it did not: shipped Claude Code with GPT-6 Luna passed 37 of 40 with and without it, and shipped Codex went from 39 to 38 with Luna and stayed at 38 with GPT-6.2 Sol. Under the fault, my hooks changed the pass rate by 0.0 pp [−7.5, +7.5] for Claude Code and +2.5 pp [0, +7.5] for both Codex models.

Claude Code recovered because it told the model, right after the revert, that a PostToolUse hook had modified the file, and the model re-read the file and edited again. My fault ran inside a hook, so these runs do not show that Claude Code would notice a revert made outside the harness. Codex got no such notice, but its models found the missing change through `git diff`, `git status` or the tests. Running the tests only when Claude Code tried to finish matched running them after every edit (75 of 80 episodes passed in both) with 0.8 instead of 4.8 test runs per episode. See [`coding.md`](docs/results/coding.md).

## Install

You need Python 3.12, [uv](https://docs.astral.sh/uv/) and git. Clone this repository and run every command from its root:

```sh
git clone https://github.com/RydhamGoyal/cs329z-final-project.git
cd cs329z-final-project
```

I use τ²-bench unpatched, as a sibling checkout at commit `033bf082`, and install this package into τ²'s environment. These commands download packages and benchmark data:

<!-- fresh-clone-check -->
```sh
git clone https://github.com/sierra-research/tau2-bench.git ../tau2-bench
git -C ../tau2-bench checkout 033bf082f48e4a3c6a1256208e93cf2ce9c3bb6f
(cd ../tau2-bench && uv sync --extra dev --frozen && uv run --frozen tau2 check-data)
uv pip install --python ../tau2-bench/.venv/bin/python --no-deps .
export PYTHONPATH="$PWD:$(cd ../tau2-bench && pwd)/src"
export LITELLM_LOCAL_MODEL_COST_MAP=True
```

Set the two `export` lines again in every new shell.

## Quick start (no API key)

These commands make no model calls and need no `.env`:

<!-- fresh-clone-check -->
```sh
../tau2-bench/.venv/bin/python -m pytest -q tests
../tau2-bench/.venv/bin/selective-verify self-test
../tau2-bench/.venv/bin/python -m selective_verify.run_trial \
  --replay outputs/native_matrix/development/34_42_native_dependency.json
```

The results are the last lines of each command, after τ²'s DEBUG output. All 153 tests passed in a fresh-clone check on Modal. The self-test replays six recorded retail trials through the real τ² tools, checks the tool calls, dialogue and final database against the recording, and ends with `Passed 6 recorded cases. Replay cost $0.` The last command replays one trial and prints `Replayed 24 responses with identical tools, dialogue and final state.`

With a Modal token, `python coding/tests/run_selftest_on_modal.py` runs the coding hook self-test in a Modal sandbox and prints 20 PASS lines.

## Other benchmarks

**ToolSandbox** is pinned at commit `c8571d78` and needs its own environment:

<!-- fresh-clone-check -->
```sh
git clone https://github.com/apple/ToolSandbox.git ../ToolSandbox
git -C ../ToolSandbox checkout c8571d7854316d2e1c5f288e59fe1e34e53f6dd1
uv venv --python 3.12 ../toolsandbox-env
uv pip install --python ../toolsandbox-env/bin/python -e ../ToolSandbox httpx==0.27.2 truststore==0.10.4
```

This replays a saved timing case with no key and prints a JSON line with `"blocked_dependencies": 1` and `"bad_dependencies_executed": 0`:

<!-- fresh-clone-check -->
```sh
PYTHONPATH="$PWD:$(cd ../ToolSandbox && pwd)" ../toolsandbox-env/bin/python -m scripts.replay_toolsandbox_timing \
  outputs/native_matrix/timing/send_message_with_contact_content_cellular_off_dependency_42_fault
```

**SWE-bench Pro** runs need Harbor 0.28.0, Modal 1.7.0, a Modal account and the benchmark checkout at commit `66f9276`:

```sh
uv venv --python 3.12 ../harborenv
uv pip install --python ../harborenv/bin/python \
  "harbor @ git+https://github.com/harbor-framework/harbor@7092ff0baa2fc6a7f094b83306de7ab616d03f02" modal==1.7.0
git clone https://github.com/scaleapi/SWE-bench_Pro-os.git ../SWE-bench_Pro-os
git -C ../SWE-bench_Pro-os checkout 66f92766bba642462d4bbe5479e83f91f9211862
../harborenv/bin/modal token new
```

## API keys

Copy [`.env.example`](.env.example) to `.env` and fill in only the keys you need. Git ignores `.env`. The retail runner loads it directly; for the ToolSandbox and coding commands, export it with `set -a; . ./.env; set +a`.

| Experiment | Key |
| --- | --- |
| Tests, self-test, recorded replays, all analysis | none |
| τ²-bench retail runs, ToolSandbox timing study | `OPENROUTER_API_KEY` |
| Direct OpenAI pilots, GEPA | `OPENAI_API_KEY` |
| Coding: Claude Code / Codex | `OPENROUTER_API_KEY` / `OPENAI_API_KEY`, plus a Modal token |

`../tau2-bench/.venv/bin/python scripts/check_openrouter_key.py` checks the OpenRouter key without a model call.

## Run the system

### One live retail trial

This runs one native retail task under the dependency policy with the main-matrix settings, and prints the reward, whether the fault fired and the metered cost:

```sh
../tau2-bench/.venv/bin/python -m selective_verify.run_trial \
  --task-id 5 --arm dependency --seed 42 --offline-review --out outputs/live/task5_dependency.json
```

Add `--family F1 --target return_delivered_order_items` to inject the silent wrong write, or change `--arm` to run another policy. A native dependency trial cost $0.025 on average in the replication run and took about a minute. The command refuses to overwrite an existing `--out` file.

### Full batches

Each retail batch runs from a frozen snapshot of its code commit, and the runner refuses to start unless the snapshot's `.experiment-commit` equals the full hash in `--code-commit`. Batches resume from completed traces and stop at their dollar cap. The snapshots predate my file renames, so inside one the batch runner is `scripts.run_stress_batch` (today's `scripts/run_fault_matrix.py`) and the direct-API runner is `scripts/run_retail_frontier.py` (today's `scripts/run_retail_direct_api.py`).

```sh
snap() { d="../cs329z-snapshot-$1"; mkdir -p "$d" && git archive "$1" | tar -x -C "$d" && git rev-parse "$1" > "$d/.experiment-commit"; }
snap 7072c75b71ba111c909f07bbae385fa650abb4fb && cd ../cs329z-snapshot-7072c75b71ba111c909f07bbae385fa650abb4fb
PYTHONPATH="$PWD:$(cd ../tau2-bench && pwd)/src" ../tau2-bench/.venv/bin/python -m scripts.run_stress_batch \
  --manifest "$OLDPWD/docs/manifests/retail_replication.json" --code-commit 7072c75b71ba111c909f07bbae385fa650abb4fb \
  --out "$OLDPWD/outputs/retail_replication_rerun" --cap 28 --workers 8 --env-file "$OLDPWD/.env"
```

| Batch | Code commit and manifest | Recorded cost |
| --- | --- | --- |
| Early fault matrix | `f351ee2f88aa877bfe856e4729e036124e0eef40`, `docs/manifests/early_fault_matrix.json`; add `--timing-python ../toolsandbox-env/bin/python --timing-checkout ../ToolSandbox` | $57.27 |
| Control runs | `1cafbcdeab2ac8727e8c939ac845e6e898988258`, `docs/manifests/retail_controls.json` | $56.93 |
| Main retail matrix | `da01f8e4df38696fc9fad7664bd155025c4da9db`, `docs/manifests/retail_main.json`, `--cap 35` | $26.91 |
| Replication run | `7072c75b71ba111c909f07bbae385fa650abb4fb`, `docs/manifests/retail_replication.json`, `--cap 28` | $20.49 |
| Direct-API retail | `scripts/run_retail_direct_api.py --stage smoke`, then `--stage complete` | $8.46 |

The direct-API ToolSandbox pilots and the GEPA search have their commands in [`toolsandbox_direct_api.md`](docs/results/toolsandbox_direct_api.md#reproduce) and [`gepa.md`](docs/results/gepa.md#reproduce).

### Coding runs

Each launcher starts one Harbor job per cell in the background:

```sh
coding/launch_main.sh ../SWE-bench_Pro-os ../harborenv/bin/harbor "$PWD/outputs/coding_runs/main" "$PWD/.env"   # 10 cells x 40 tasks
coding/launch_hard.sh ../SWE-bench_Pro-os ../harborenv/bin/harbor "$PWD/outputs/coding_runs/main" "$PWD/.env"   # 4 cells x 20 hard tasks
# Rerun every cell/task without a valid episode (HTTP 429 and cancelled episodes), at lower concurrency:
python coding/rerun_missing.py --jobs outputs/coding_runs/main --sbp ../SWE-bench_Pro-os \
  --harbor ../harborenv/bin/harbor --env .env --round 2
# Codex silent-edit-fault block (docs/predictions/codex_fault.md), launched through the same script:
python coding/rerun_missing.py --jobs outputs/coding_runs/main --sbp ../SWE-bench_Pro-os \
  --harbor ../harborenv/bin/harbor --env .env --round 1 \
  --only codex-luna-shipped-f1,codex-luna-loop-f1,codex-sol-shipped-f1,codex-sol-loop-f1
```

### Hermes plugin and trace viewer

The Hermes plugin routes Hermes's state observations through the same controller. I tested it at Hermes commit `b5fb7be6`, whose lockfile requires Python 3.14. The last command is a no-key host test that injects a one-shot fault and passes only if the dependent action is held, the wrong claim is qualified and the repaired value is consumed:

```sh
uv pip install --python /path/to/hermes-agent/.venv/bin/python --no-deps .
/path/to/hermes-agent/.venv/bin/selective-verify install-hermes --hermes-home ~/.hermes
hermes plugins enable selective-verification
PYTHONPATH=/path/to/hermes-agent:$PWD /path/to/hermes-agent/.venv/bin/python -m scripts.hermes_host_smoke
```

The [trace viewer](https://cs329z-selective-outcome-verificati.vercel.app/) is from the midway study. It shows five annotated retail runs from the earlier risk-policy experiment (the policy comparison), with their tool steps, readback evidence and verdicts, and none from the final experiments, whose runs are in the Hugging Face dataset. `python3 -m scripts.serve_demo` serves it at `http://127.0.0.1:8765`.

## Reproduce the paper

Nothing in this section calls a model.

### Download the saved runs

The raw batches take several GB and live in the Hugging Face dataset [RydhamGoyal/verifying-tool-outcomes-runs](https://huggingface.co/datasets/RydhamGoyal/verifying-tool-outcomes-runs). Its top-level folders mirror `outputs/`, so this command puts every batch where the analysis scripts expect it:

```sh
uvx --from huggingface_hub hf download RydhamGoyal/verifying-tool-outcomes-runs --repo-type dataset --local-dir outputs
```

### Regenerate the numbers and figures

Run the analysis in the τ² environment with the two `export` lines set:

```sh
uv pip install --python ../tau2-bench/.venv/bin/python matplotlib==3.10.1
PY=../tau2-bench/.venv/bin/python
$PY -m scripts.report_numbers --out outputs/report_numbers   # compare with final_report/data/
$PY final_report/scripts/make_figures.py
```

`scripts.report_numbers` applies the corrected scorer and writes the four CSVs behind every retail number in the paper, whose committed copies are in `final_report/data/`. `make_figures.py` writes `final_report/figures/*.pdf`.

### Where each table and figure comes from

Each write-up in `docs/results/` ends with a Reproduce section. Run its retail and ToolSandbox commands with `$PY` in place of `python`. The coding scripts run from `coding/` with the standard library alone (Python 3.10 or later).

| Paper item | Source | Commands |
| --- | --- | --- |
| Figure 2, Tables 3–5 (retail results, fault suites, replication run), retail text | `final_report/data/` | `scripts.report_numbers` above |
| Noise floor | `noise_floor_and_p5.json` | [replication](docs/results/retail_replication.md#reproduce) |
| Frozen and audited retail tables, natural store defect (Appendix E.1) | `docs/results/tables/retail_main_*` | [main matrix](docs/results/retail.md#reproduce) |
| Figure 3a, ToolSandbox numbers, GEPA scores (Appendix E) | `retail_main_presentation_evidence.json` | [ToolSandbox](docs/results/toolsandbox.md#reproduce) |
| Figures 3b and 4, Tables 7 and 8 (coding main block, recovery actions) | `outputs/coding_analysis/` | [coding](docs/results/coding.md#reproduce) |
| Table 6 (direct-API retail) | `outputs/retail_direct_api_reproduction/` | [direct-API retail](docs/results/retail_direct_api.md#reproduce) |
| Comparator replay (Section 5.4, Appendix E) | `outputs/comparator_replays/da01f8e/` | below |
| Table 1 (harnesses), Table 9 (predictions) | Sources in Appendix B.2; predictions in Appendix G and [`docs/predictions/`](docs/predictions/) | none |

The second ToolSandbox command reads `outputs/retail_main_analysis/natural/`, which the main-matrix commands write when you set `root=outputs/retail_main_analysis`. I recovered the scripts in `scripts/table_builders/` after the runs and have only changed their paths since, without re-executing them. The manual adjudications (`retail_main_fault_audit.csv`, `retail_direct_api_audit.csv`, `retail_direct_api_missed_claims.csv`) are hand-labeled inputs.

### Comparator replay

The replay re-runs the candidate comparator on the saved control-run trajectories with model dispatch disabled, inside snapshots made with `snap` from above. Its code predates the renames, so the module is `scripts.replay_retail_comparison` with `--v2-snapshot` (today's `scripts/replay_comparator.py --early-snapshot`):

```sh
snap 1cafbcdeab2ac8727e8c939ac845e6e898988258   # control runs
snap f351ee2f88aa877bfe856e4729e036124e0eef40   # early fault matrix (archived comparator)
snap da01f8e4df38696fc9fad7664bd155025c4da9db   # candidate
cd ../cs329z-snapshot-da01f8e4df38696fc9fad7664bd155025c4da9db
PYTHONPATH="$PWD:$(cd ../tau2-bench && pwd)/src" ../tau2-bench/.venv/bin/python -m scripts.replay_retail_comparison \
  --snapshot ../cs329z-snapshot-1cafbcdeab2ac8727e8c939ac845e6e898988258 \
  --v2-snapshot ../cs329z-snapshot-f351ee2f88aa877bfe856e4729e036124e0eef40 \
  --runs "$OLDPWD/outputs/retail_controls" --out "$OLDPWD/outputs/comparator_replays/da01f8e"
cd "$OLDPWD" && $PY -m scripts.table_builders.retail_main_audits
```

## Repository map

| Path | Contents |
| --- | --- |
| `selective_verify/` | The verifier package: effect ledger, checkpoints, comparator, fault injection, trial runner, the `selective-verify` command and the Hermes plugin. [`docs/architecture.md`](docs/architecture.md#code-map) maps its files. |
| `scripts/` | Batch runners, the ToolSandbox adapter, scoring and analysis. |
| `coding/` | The SWE-bench Pro hooks and Harbor agents (`tooling/`), launchers, task lists and analysis. |
| `tests/` | Unit and integration tests, with no model calls. |
| `docs/` | Result write-ups, audits, predictions written before each block ran, frozen manifests and trace excerpts, indexed in [`docs/README.md`](docs/README.md). |
| `final_report/` | The paper source and PDF, its data and figure script ([`README`](final_report/README.md)). |
| `slides/` | The slides PDF, deck source and figures. |
| `midway/` | The midway report. Its commands are in the README at commit `2c99aaf`, which uses the old file names. |
| `demo/` | The static trace viewer for the midway study. |
| `outputs/` | Small saved runs for the tests and quick start, and committed analysis outputs. The raw batches are in the dataset. |

## Citation and contact

```bibtex
@misc{goyal2026verifying,
  title        = {Verifying Tool Outcomes in Agent Harnesses: When Should the Harness Check the State?},
  author       = {Goyal, Rydham},
  year         = {2026},
  note         = {CS 329Z final project, Stanford University},
  howpublished = {\url{https://github.com/RydhamGoyal/cs329z-final-project}}
}
```

For questions or problems with the code, please open an issue on the [GitHub repository](https://github.com/RydhamGoyal/cs329z-final-project/issues).
