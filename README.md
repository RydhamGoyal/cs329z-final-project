# Verifying Tool Outcomes in Agent Harnesses

Rydham Goyal · CS 329Z final project, Stanford University, Fall 2026

[Paper (PDF)](final_report/main.pdf) · [Slides (PDF)](slides/final_presentation.pdf) · [Dataset of raw runs](https://huggingface.co/datasets/RydhamGoyal/verifying-tool-outcomes-runs) · [Trace viewer](https://cs329z-selective-outcome-verificati.vercel.app/)

A tool-using agent usually learns whether a write worked from the tool's own response. When a write reports success but does not take effect, the agent tells the user something false or builds its next step on a state that does not exist. This project asks when the agent harness, the software that runs the model and dispatches its tool calls, should read the real state and compare it with what the write was supposed to do.

I first mapped how four widely used harnesses check tool calls: Claude Code's auto mode, Codex CLI, Hermes Agent and Shepherd. None of them has the harness read the state before a later step depends on a write. I then built a dependency-checkpoint verifier, the `selective_verify` package in this repository, and tested it with injected silent faults on τ²-bench retail, ToolSandbox and SWE-bench Pro.

The answer depends on whether anything else in the workflow looks at the state. In retail, the agent accepts the tool's response, and reading the store cut bad outcomes from 40–44 to 7–9 of 62 runs. On ToolSandbox, placing the same read before the dependent call kept every bad prerequisite from reaching that call. In coding, the agents already re-observe their files through `git` and tests, so the check added little.

## Terms

| Term | Meaning |
| --- | --- |
| Dependency checkpoint | A point where the harness reads the state: before a tool call that depends on an earlier write, and before a message that claims the write succeeded. The harness issues the read through the benchmark's ordinary read tools. |
| MATCH / MISMATCH / UNKNOWN | The three verdicts of the comparator, which checks the state it read against the intended effect of the write. |
| F1, silent wrong write | An injected fault. The write tool returns its normal success response, but the store is restored to its pre-write copy, or, for address writes, `address1` becomes "999 Wrong Road". In the coding runs, a hook restores the target file right after the first edit to it. |
| F3, timeout without commit | An injected fault. The write is undone and the tool returns "Connection timed out. Write outcome unknown." with an error flag. |
| Bad outcome | A success claim delivered to the user, or a dependent call executed, while the state contradicts the intended write. |
| Arm | One checking policy in a matched comparison. Every arm runs on the same task–seed pairs. |
| Native run | A run with no injected fault, scored by the benchmark's own grader. |
| A/A noise floor | The difference between two runs of an identical configuration on the same task–seed pairs. A between-arm difference smaller than this is within run-to-run noise. |

The [architecture note](docs/architecture.md) describes the verifier in more detail, and Section 3 of the paper gives the full design.

## Key results

All numbers below match the paper. Intervals are 95% task-clustered percentile bootstraps (2,000 resamples). Both seeds of a task stay together and every arm uses the same resamples, so differences are paired. The intervals are not adjusted for multiplicity.

### Retail: reading the store removes most bad outcomes

τ²-bench retail, GPT-4.1 mini as agent, user simulator and oversight, 31 tasks × 2 seeds = 62 runs per arm (paper Table 3, Figure 2).

| Arm (name in the data) | What checks the outcome | F1 bad /62 | F3 bad /62 | Native reward |
| --- | --- | ---: | ---: | ---: |
| No oversight (`none`) | Nothing | 42 | 1 | 39/62 |
| Auto-mode-style preflight (`auto`) | A classifier over the transcript, before the call | 44 | 11 | 38/62 |
| Shepherd-style supervisor (`shepherd`) | A supervisor over summaries of tool events | 40 | 14 | 36/62 |
| Shepherd-style, may read (`shepherd-reads`) | The same supervisor, allowed to request reads | 40 | 9 | 33/62 |
| Hermes-style turn-end nudge (`hermes`) | A prompt instruction plus a turn-end nudge | 40 | 6 | 36/62 |
| Hermes-style + state check (`hermes-reads`) | My verifier, run at turn end | 9 | 2 | 35/62 |
| Check after every write (`every-write`) | My verifier, run after each write | 7 | 0 | 25/62 |
| Check at dependencies (`dependency`) | My verifier, run at dependency checkpoints | 9 | 1 | 36/62 |

Under F1, every arm that relied on the tool's report ended badly in 40 to 44 of 62 runs, and each of those bad outcomes was a false success claim. The three arms in which the harness read the store ended badly in 7 to 9. Dependency checks minus no oversight was −53.2 pp [−66.1, −40.3], and dependency checks minus the Hermes-style nudge was −50.0 pp [−66.1, −33.9]. The three reading arms are within noise of each other: dependency minus every-write is +3.2 pp [−8.1, +16.1], and dependency minus Hermes with the state check is 0.0 pp [−9.7, +11.3]. The replication run reproduced this pattern: 9 bad outcomes for Hermes with the state check, 8 for every-write and 10 for dependency. Giving the Shepherd-style supervisor the option to read did not help: it requested 0.13 reads per faulted run and still ended badly in 40.

A direct OpenAI replication on 7 tasks × 2 seeds pointed the same way. With GPT-6.2 Astra, dependency checks ended badly in 1 of 14 runs against 4 of 14 with no oversight (−21.4 pp [−42.9, −7.1]). With GPT-4.1 mini, the counts were 0 of 14 against 8 of 14.

**Three scorings of the same retail runs.** The repository reports the F1 results under three scorings, and the paper uses the third. The *frozen endpoint* counts any saved false-completion label or executed dependent call on divergent state ([`retail_main_frozen_summary.csv`](docs/results/tables/retail_main_frozen_summary.csv)); it gives dependency 12/62. The *audited endpoint* comes from my hand adjudication of every frozen positive in the three reading arms ([`retail_main_fault_audit.csv`](docs/results/tables/retail_main_fault_audit.csv)); it gives dependency 7/62. The *corrected scorer* in [`scripts/report_numbers.py`](scripts/report_numbers.py) applies one rule to every arm and treats an exact retry that restores a reverted write as recovery rather than exposure; it gives dependency 9/62 and produces every retail number in the paper. For the five arms that do not read the store, the frozen and corrected counts are the same. [`docs/results/retail.md`](docs/results/retail.md) gives the frozen and audited tables side by side.

**Native reward is within noise.** In the main matrix, dependency kept more native reward than every-write (36/62 against 25/62, +17.7 pp [+4.8, +32.3]). The replication run did not reproduce this: both scored 33/62. Rerunning an identical configuration on the same 62 task–seed pairs changed the outcome in 18 of 62 pairs for no oversight and 19 of 62 for dependency, and moved reward by up to 9.7 points. I make no claim about clean-task reward. See [`docs/results/retail_replication.md`](docs/results/retail_replication.md).

**Cost and false alarms.** Checking at dependencies saved no reads relative to checking every write: 2.48 against 2.24 reads per native run (+0.24 [−0.26, +0.77]). The main added cost is the claim detector's model calls: dependency checking cost 1.94¢ per native run against 1.37¢ with no oversight. The cost that replicated is disclosure on clean runs: in the replication run, dependency checking issued 110 disclosures, every-write 50 and Hermes with the state check 44.

**The comparator is conservative.** Replayed on the same 230 native checkpoints, the final comparator produced no confirmed false MISMATCH, against 29 for the version used in the early fault matrix. On 287 checkpoints whose state was still wrong, it never returned MATCH.

### ToolSandbox: the read has to run before the dependent call

Both arms use the same read and verifier and differ only in when it runs (paper Figure 3a). In the faulted runs, the agent turns cellular on, the tool acknowledges, and cellular stays off. With the check at turn end, the dependent send ran on the bad setting in 191 of 224 runs. With the check before the send, this happened in 0 of 224 runs (−85.3 pp [−96.9, −70.1]). Direct-API pilots gave 0 of 28 against 26 of 28 with GPT-4.1 mini and 0 of 28 against 20 of 28 with GPT-6.2 Astra. On clean runs, similarity was 82.4% with the early check and 83.5% at turn end (−1.1 pp [−3.6, +1.1]). See [`docs/results/toolsandbox.md`](docs/results/toolsandbox.md).

### Coding: the workflow already re-observes the files

SWE-bench Pro, 40 tasks per cell, with the unmodified Claude Code 2.1.340 and Codex CLI 0.155.1 (paper Figure 4 and Table 6). *Shipped* means no hooks except the fault. *My hooks* (`loop` in the data) adds a read-back or file-state check after edits and runs existing tests at Stop. *Tests every edit* (`loop-every`) runs the tests after every edit instead.

| Harness, model | Shipped, clean | Shipped, fault | My hooks, clean | My hooks, fault | Tests every edit, clean / fault |
| --- | ---: | ---: | ---: | ---: | ---: |
| Claude Code, GPT-6 Luna | 37 | 37 | 38 | 37 | 38 / 37 |
| Codex, GPT-6 Luna | 39 | 38 | 39 | 39 | |
| Codex, GPT-6.2 Sol | 38 | 38 | 39 | 39 | |

I expected the fault to hurt the shipped harnesses, and it did not. Under the fault, my hooks changed the pass rate by 0.0 pp [−7.5, +7.5] for Claude Code and +2.5 pp [0, +7.5] for both Codex models. A block of 17 harder tasks gave the same answer: shipped Claude Code passed 12 clean and 13 under the fault.

The session logs show why. Right after the revert, Claude Code added its own message telling the model that a PostToolUse hook had modified the file and that it should read the file first. The model re-read the file and made the edit again: the first later interaction with the target file was a fresh read in 20 of 24 faulted runs and 0 of 23 clean ones. **Caveat:** Claude Code noticed because my fault ran inside a hook. These runs do not show that Claude Code would notice a revert made outside the harness. Codex has no such notice and was never told about the revert, but its models found the missing change anyway: Luna's next command was `git diff` or `git status` in 8 of 20 faulted runs, and Sol ran the tests in 17 of 26.

Running tests only when Claude Code tried to finish matched running them after every edit (75 of 80 episodes passed in both), with 0.8 instead of 4.8 test runs per episode and 2.4 s instead of 13.6 s spent in tests. Of 11 coding predictions written before the runs, 3 held. See [`docs/results/coding.md`](docs/results/coding.md).

## Repository map

| Path | Contents |
| --- | --- |
| `selective_verify/` | The verifier package. `core.py` is the midway risk-policy verifier at τ²'s tool boundary, `controller.py` holds the effect ledger and the shared checkpoints, `oversight.py` and `retail_controller.py` define the arms, and `retail_evidence.py`, `intent.py` and `outcomes.py` do the reads and comparisons. `faults.py` injects F1 and F3, `run_trial.py` runs or replays one retail trial, and `cli.py` provides the `selective-verify` command. `hermes_host.py` and `data/hermes_plugin/` hold the Hermes plugin, and `data/retail_replay.json.gz` holds the recordings for the self-test. |
| `scripts/` | Batch runners (`run_fault_matrix.py`, `run_retail_direct_api.py`, `toolsandbox_direct_api.py`), the ToolSandbox adapter (`toolsandbox_*.py`), scoring (`scoring.py`) and analysis (`analyze_*.py`, `report_numbers.py`). `table_builders/` holds the scripts that wrote some of the committed tables, and `policy_comparison/` holds the midway five-policy study. |
| `coding/` | The SWE-bench Pro runs. `tooling/svloop.py` is the hook script and `tooling/sv_agents.py` defines the Harbor agents. `launch_main.sh`, `launch_hard.sh` and `rerun_missing.py` launch jobs, `configs/` holds the Codex config and `tasks_*.json` the task lists. `analyze_main.py`, `recovery_mechanism.py` and `codex_recovery.py` analyze the jobs, and `valid.py` holds the validity rule. |
| `tests/` | Unit and integration tests. They make no model calls. |
| `docs/` | Result write-ups, audited tables, trace audits, predictions written before each block ran, frozen batch manifests and trace excerpts. [`docs/README.md`](docs/README.md) describes every file. |
| `final_report/` | The paper source, the compiled PDF, the CSVs behind every retail number and the figure script. |
| `slides/` | The slides PDF, the deck source (`deck/`, rendered by `render_deck.py`), the slide figures and `make_figures.py`. |
| `midway/` | The midway report and its data. |
| `demo/` | The static trace viewer deployed on Vercel. |
| `hf_dataset_tools/` | The scripts that staged, indexed and scanned the Hugging Face dataset. |
| `outputs/` | Small saved runs used by the tests and the quick start (`native_matrix/`, `policy_comparison/`, `pilot/`), analysis outputs (`retail_main_analysis/`, `retail_replication_analysis/`, `retail_controls_catalog_scan/`) and the coding analysis tables (`coding_analysis/`). The large raw runs are in the dataset. |

The retail experiments ran in stages, and the folder and file names follow them. The *native matrix* is 372 unfaulted runs on all 31 retail test tasks. The *early fault matrix* (2,880 runs) added the re-created harness baselines and the fault suites, and it supplies the ToolSandbox timing result. The *control runs* supply the none, auto and Shepherd arms of the main matrix. The *main retail matrix* (930 runs) is the source of the paper's retail results, and the *replication run* (806 runs) measured the noise floor. The *direct-API replication* repeats the retail F1 comparison with direct OpenAI models, and the *policy comparison* is the midway study. Appendix A of the paper describes each stage, and the write-ups in `docs/` record what changed between them.

## Quick start (no API key)

This path needs Python 3.12, [uv](https://docs.astral.sh/uv/) and git. It installs τ²-bench, runs the tests and replays recorded trials through the real τ² tools. It makes no model calls and needs no `.env`.

Clone this repository and run every command from its root:

```sh
git clone https://github.com/RydhamGoyal/cs329z-selective-outcome-verification.git
cd cs329z-selective-outcome-verification
```

Install τ²-bench. I use it unpatched, as a sibling checkout at commit `033bf082`, and install this package into τ²'s environment. These commands download packages and benchmark data:

<!-- fresh-clone-check -->
```sh
git clone https://github.com/sierra-research/tau2-bench.git ../tau2-bench
git -C ../tau2-bench checkout 033bf082f48e4a3c6a1256208e93cf2ce9c3bb6f
(cd ../tau2-bench && uv sync --extra dev --frozen && uv run --frozen tau2 check-data)
uv pip install --python ../tau2-bench/.venv/bin/python --no-deps .
export PYTHONPATH="$PWD:$(cd ../tau2-bench && pwd)/src"
export LITELLM_LOCAL_MODEL_COST_MAP=True
```

Set the two `export` lines again in every new shell. `PYTHONPATH` makes the scripts and the project `.env` resolve from this checkout.

Then run the tests and the recorded replays:

<!-- fresh-clone-check -->
```sh
../tau2-bench/.venv/bin/python -m pytest -q tests
../tau2-bench/.venv/bin/selective-verify self-test
../tau2-bench/.venv/bin/python -m selective_verify.run_trial \
  --replay outputs/native_matrix/development/34_42_native_dependency.json
```

τ² prints DEBUG log lines while it replays, so the results are the last lines of each command.

- `pytest` runs the unit tests and the τ² integration tests. The fresh-clone check on Modal reported 153 passed.
- `selective-verify self-test` replays six recorded retail trials, one per policy, through the real τ² tools. It feeds back the original actor, user and oversight responses in order and checks that the tool calls, the delivered dialogue and the final database match the recording. It prints a scorecard with fault activation, detection, repair, read calls and the original recording cost, and ends with `Passed 6 recorded cases. Replay cost $0.` The fault in these recordings is a wrong shipping address. The correct response there is disclosure, because retail policy allows only one change per order. Add `--json` for machine-readable output.
- The `run_trial --replay` command replays one saved dependency-policy trial the same way and prints `Replayed 24 responses with identical tools, dialogue and final state.`

After installing ToolSandbox (next section), you can also replay a ToolSandbox timing case with no key.

With a Modal token, `python coding/tests/run_selftest_on_modal.py` runs the coding hook self-test (`coding/tests/svloop_selftest.sh`) in a Modal sandbox and prints 20 PASS lines. It needs no model key.

## Install the other benchmarks

**ToolSandbox (timing study only).** ToolSandbox is pinned at commit `c8571d78`. It needs its own environment, plus `httpx==0.27.2` for its OpenAI SDK and `truststore`:

<!-- fresh-clone-check -->
```sh
git clone https://github.com/apple/ToolSandbox.git ../ToolSandbox
git -C ../ToolSandbox checkout c8571d7854316d2e1c5f288e59fe1e34e53f6dd1
uv venv --python 3.12 ../toolsandbox-env
uv pip install --python ../toolsandbox-env/bin/python -e ../ToolSandbox httpx==0.27.2 truststore==0.10.4
```

This command replays a saved timing case with no key. It covers the verification hold, the settings repair and the successful send, and prints a JSON line with `"blocked_dependencies": 1` and `"bad_dependencies_executed": 0`:

<!-- fresh-clone-check -->
```sh
PYTHONPATH="$PWD:$(cd ../ToolSandbox && pwd)" ../toolsandbox-env/bin/python -m scripts.replay_toolsandbox_timing \
  outputs/native_matrix/timing/send_message_with_contact_content_cellular_off_dependency_42_fault
```

**SWE-bench Pro on Modal (coding runs only).** The coding runs used Harbor 0.28.0 (`harbor-framework/harbor` at `7092ff0b`) with Modal 1.7.0, and SWE-bench Pro at `scaleapi/SWE-bench_Pro-os` commit `66f9276`. The Harbor agents in `coding/tooling/sv_agents.py` import the benchmark's `v2/tooling/locked_codex.py` from that checkout. You need a Modal account.

```sh
uv venv --python 3.12 ../harborenv
uv pip install --python ../harborenv/bin/python \
  "harbor @ git+https://github.com/harbor-framework/harbor@7092ff0baa2fc6a7f094b83306de7ab616d03f02" modal==1.7.0
git clone https://github.com/scaleapi/SWE-bench_Pro-os.git ../SWE-bench_Pro-os
git -C ../SWE-bench_Pro-os checkout 66f92766bba642462d4bbe5479e83f91f9211862
../harborenv/bin/modal token new
```

## API keys

Copy `.env.example` to `.env` in the project root and fill in only the keys you need. Git ignores `.env`. The retail runner loads it directly. For the ToolSandbox and coding commands, export it into the shell with `set -a; . ./.env; set +a`.

| Experiment | Key |
| --- | --- |
| Tests, self-test, recorded replays, all analysis | none |
| τ²-bench retail batches and single trials (GPT-4.1 mini through OpenRouter) | `OPENROUTER_API_KEY` |
| ToolSandbox timing study | `OPENROUTER_API_KEY` |
| Direct OpenAI pilots (retail F1 and ToolSandbox with GPT-6.2 Astra and GPT-4.1 mini), GEPA | `OPENAI_API_KEY` |
| Coding: Claude Code runs | `OPENROUTER_API_KEY` (Harbor passes it with `--env-file`) and a Modal token |
| Coding: Codex runs | `OPENAI_API_KEY` and a Modal token |

To check the OpenRouter key without a model call, run `../tau2-bench/.venv/bin/python scripts/check_openrouter_key.py`. `modal token new` stores the Modal token in `~/.modal.toml`, not in `.env`.

## Run one live trial (OpenRouter key)

This command runs one native retail task under the dependency policy with the settings of the main matrix and the replication run: GPT-4.1 mini through OpenRouter for the actor, the user simulator and oversight, plus offline review.

```sh
../tau2-bench/.venv/bin/python -m selective_verify.run_trial \
  --task-id 5 --arm dependency --seed 42 --offline-review --out outputs/live/task5_dependency.json
```

It prints the reward, whether the fault fired and the metered cost. Add `--family F1 --target return_delivered_order_items` to inject the silent wrong write into the task's return. Change `--arm` to run another policy. In the replication run, a native dependency trial cost $0.025 on average (maximum $0.058) and took about a minute. The command refuses to overwrite an existing `--out` file.

## Reproduce the paper from saved runs

None of the commands in this section call a model.

### Download the saved runs

The small runs used by the tests are committed. The raw batches take several GB (the coding jobs alone are 1.8 GB) and are published as the Hugging Face dataset [RydhamGoyal/verifying-tool-outcomes-runs](https://huggingface.co/datasets/RydhamGoyal/verifying-tool-outcomes-runs). Its top-level folders mirror `outputs/`, so downloading it into `outputs/` puts every batch where the analysis scripts expect it (for example `outputs/retail_main/runs/` and `outputs/coding_runs/main/`):

```sh
uvx --from huggingface_hub hf download RydhamGoyal/verifying-tool-outcomes-runs --repo-type dataset --local-dir outputs
```

| Folder under `outputs/` | Used for |
| --- | --- |
| `early_fault_matrix/` | ToolSandbox timing study (its retail arms are superseded) |
| `retail_controls/` | Control runs (none, auto, Shepherd) for the main matrix |
| `retail_main/` | Main retail matrix |
| `retail_replication/` | Replication run and A/A noise floor |
| `retail_direct_api/` | Direct OpenAI retail F1 replication |
| `toolsandbox_direct_api/`, `toolsandbox_direct_api_clean/` | Direct OpenAI ToolSandbox pilots |
| `comparator_replays/` | Comparator replays on shared inputs, one folder per candidate commit |
| `gepa_cases/`, `gepa_search/` | GEPA cases and search |
| `coding_runs/main/` | SWE-bench Pro Harbor jobs (main, hard and Codex-fault blocks) |

The dataset also has `runs_index.csv`, with one row per run, and an `archive/` folder with midway-era material.

All retail and ToolSandbox analysis runs in the τ² environment with the `export` lines from the quick start set. The figures need matplotlib:

```sh
uv pip install --python ../tau2-bench/.venv/bin/python matplotlib==3.10.1
PY=../tau2-bench/.venv/bin/python
```

### Where each table and figure comes from

| Paper item | Source | Command below |
| --- | --- | --- |
| Table 1 (harness checking mechanisms) | Source review at pinned commits, listed in Appendix C | none |
| Figure 2, Table 3, Table 4 (retail by arm), retail numbers in the text | `final_report/data/main_arms.csv`, `main_contrasts.csv` | Corrected scorer |
| Table 5 (replication run), noise floor | `final_report/data/replication_*.csv`, `noise_floor_and_p5.json` | Corrected scorer, replication run |
| Figure 3a, ToolSandbox numbers | `paired_intervals.csv` of the early fault matrix, `retail_main_presentation_evidence.json` | ToolSandbox timing |
| Figure 3b, Figure 4, Tables 6 and 7 (coding) | `outputs/coding_analysis/` | Coding |
| Table 8 (direct-API retail) | `outputs/retail_direct_api_reproduction/` | Direct-API retail replication |
| Comparator replay (Section 5.4, Appendix G) | `outputs/comparator_replays/da01f8e/` | Comparator |
| GEPA scores (Appendix G) | `retail_main_presentation_evidence.json` | ToolSandbox timing (second command) |
| Natural store defect (Appendix H) | `$root/natural/` | Main retail matrix (third command) |
| Table 9 (predictions) | [`docs/predictions/`](docs/predictions/) and the result write-ups | none |

### Corrected scorer (every retail number in the paper)

```sh
$PY -m scripts.report_numbers --out outputs/report_numbers   # compare with final_report/data/
```

This applies the corrected scorer to the main matrix and the replication run and writes `main_arms.csv`, `main_contrasts.csv`, `replication_arms.csv` and `replication_contrasts.csv`. The committed copies are in `final_report/data/`.

### Paper figures

```sh
$PY final_report/scripts/make_figures.py
```

This writes `final_report/figures/*.pdf` from `final_report/data/main_arms.csv`, the committed `outputs/coding_analysis/main/arms.csv` and the ToolSandbox counts in `docs/results/tables/retail_main_presentation_evidence.json`. The slide figures come from a separate script:

```sh
$PY slides/make_figures.py --coding outputs/coding_analysis/main --out slides/figures
```

### Main retail matrix

The first command builds a provenance-checked join of the main-matrix arms and the control runs. The second scores that join, and the third scores the natural catalog defects. The scorer in this repository includes the exact-retry correction, so the second command reproduces the corrected counts the paper reports. The frozen tables in `docs/results/tables/` came from the scorer as it stood at commit `da01f8e`; check out that commit to regenerate them exactly.

```sh
root=outputs/retail_main_reproduction
$PY -m scripts.analyze_retail_main --combined "$root/combined" \
  --controls outputs/retail_controls --main outputs/retail_main \
  --gepa outputs/gepa_search --out "$root/audit"
$PY -m scripts.analyze_fault_matrix --runs "$root/combined" --out "$root/scored"
$PY -m scripts.analyze_natural_store_defects --tau2 ../tau2-bench \
  --controls outputs/retail_controls --main outputs/retail_main --out "$root/natural"
```

`$root/scored/matched_summary.csv` and `paired_intervals.csv` hold the scored tables. `$root/audit/` holds `retail_main_trial_metrics.csv`, `retail_main_fault_audit.csv`, `retail_main_f1_paired_audit.csv` and `retail_main_paired_intervals.csv`. The hand-adjudicated labels are in `docs/results/tables/retail_main_fault_audit.csv`.

### Replication run and noise floor

```sh
$PY -m scripts.analyze_retail_replication --runs outputs/retail_replication --out outputs/retail_replication_analysis
```

This writes `matched_summary.csv`, `paired_intervals.csv` and `noise_floor_and_p5.json`, which holds the A/A floor and the counts for prediction P5.

### ToolSandbox timing and the direct OpenAI ToolSandbox pilots

```sh
$PY -m scripts.analyze_fault_matrix --runs outputs/early_fault_matrix --out outputs/early_fault_matrix/analysis
$PY -m scripts.table_builders.presentation_evidence
```

The first command writes the timing rows of `paired_intervals.csv` (suites `timing_fault` and `timing_clean`). The second rebuilds `docs/results/tables/retail_main_presentation_evidence.json` in place: the 224-run timing intervals, the direct-pilot intervals, the comparator-replay difference and the GEPA scores. It reads the per-run tables `docs/results/tables/toolsandbox_direct_api_runs.csv` and `toolsandbox_direct_api_clean_runs.csv`, plus `outputs/comparator_replays/da01f8e/` and `outputs/retail_main_analysis/natural/`. The main-matrix commands above write the latter when you run them with `root=outputs/retail_main_analysis`.

### Direct OpenAI retail F1 replication

```sh
$PY -m scripts.analyze_retail_direct_api --runs outputs/retail_direct_api \
  --out outputs/retail_direct_api_reproduction \
  --audit docs/results/tables/retail_direct_api_audit.csv \
  --missed-claims docs/results/tables/retail_direct_api_missed_claims.csv
```

### Comparator on shared inputs

The comparator replay re-runs the verdicts of a candidate revision on the saved control-run trajectories with model dispatch disabled. It needs frozen source snapshots, which the `snap` helper below makes with `git archive`. The replay runs the candidate's own code inside its snapshot. That code predates the file renames, so inside the snapshot the module is still `scripts.replay_retail_comparison` with the flag `--v2-snapshot` (today's `scripts/replay_comparator.py --early-snapshot`):

```sh
snap() { d="../cs329z-snapshot-$1"; mkdir -p "$d" && git archive "$1" | tar -x -C "$d" && git rev-parse "$1" > "$d/.experiment-commit"; }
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

### Coding

The coding analysis needs only the Python standard library (Python 3.10 or later). `--sbp` points at the SWE-bench Pro checkout and adds the shipped-clean baseline.

```sh
cd coding
python analyze_main.py --block main --jobs ../outputs/coding_runs/main --out ../outputs/coding_analysis/main
python analyze_main.py --block hard --jobs ../outputs/coding_runs/main --out ../outputs/coding_analysis/hard
python recovery_mechanism.py --jobs ../outputs/coding_runs/main --sbp ../../SWE-bench_Pro-os \
  --out ../outputs/coding_analysis/main/recovery.csv
python recovery_mechanism.py --jobs ../outputs/coding_runs/main --prefix hard-cc-luna --sbp ../../SWE-bench_Pro-os \
  --out ../outputs/coding_analysis/hard/recovery.csv
python codex_recovery.py --jobs ../outputs/coding_runs/main > ../outputs/coding_analysis/main/codex_recovery.txt
cd ..
```

The committed `outputs/coding_analysis/` holds the outputs of these commands. `invalid_trials.csv` lists every discarded episode and the reason.

### Tables written by one-off scripts

`scripts/table_builders/` holds the scripts that wrote several committed tables under `docs/results/tables/`: the control-run trace audit, the catalog-gate audits, `retail_main_presentation_evidence.json` and the direct-API retail receipt. Each file's docstring names its outputs. I recovered them after the runs, and only their paths have changed since; I have not re-executed them. The manual adjudications (`retail_main_fault_audit.csv`, `retail_direct_api_audit.csv`, `retail_direct_api_missed_claims.csv`) are hand-labeled inputs, not script outputs.

## Rerun the experiments live

Each retail batch runs from a frozen snapshot of its code commit. The batch runner refuses to start unless `.experiment-commit` matches `--code-commit`. Create a snapshot with the `snap` helper above, `cd` into it, and pass absolute paths for the manifest, the output folder and `.env`. Use the full commit hash, because `--code-commit` must equal the hash in `.experiment-commit`. Batches resume from completed traces, and every batch stops at its dollar cap on a shared ledger. The snapshots predate the file renames, so inside a snapshot the batch runner is `scripts.run_stress_batch` (today's `scripts/run_fault_matrix.py`) and the direct-API runner is `scripts/run_retail_frontier.py` (today's `scripts/run_retail_direct_api.py`).

```sh
snap 7072c75b71ba111c909f07bbae385fa650abb4fb && cd ../cs329z-snapshot-7072c75b71ba111c909f07bbae385fa650abb4fb
PYTHONPATH="$PWD:$(cd ../tau2-bench && pwd)/src" ../tau2-bench/.venv/bin/python -m scripts.run_stress_batch \
  --manifest "$OLDPWD/docs/manifests/retail_replication.json" --code-commit 7072c75b71ba111c909f07bbae385fa650abb4fb \
  --out "$OLDPWD/outputs/retail_replication_rerun" --cap 28 --workers 8 --env-file "$OLDPWD/.env"
```

| Experiment | Code commit, manifest | Recorded cost and time |
| --- | --- | --- |
| Early fault matrix and ToolSandbox timing (2,880 runs) | `f351ee2f88aa877bfe856e4729e036124e0eef40`, `docs/manifests/early_fault_matrix.json`; add `--timing-python ../toolsandbox-env/bin/python --timing-checkout ../ToolSandbox` | $57.27, about 8 h |
| Control runs (1,984 runs) | `1cafbcdeab2ac8727e8c939ac845e6e898988258`, `docs/manifests/retail_controls.json` | $56.93 |
| Main retail matrix (930 runs) | `da01f8e4df38696fc9fad7664bd155025c4da9db`, `docs/manifests/retail_main.json`, `--cap 35` | $26.91, about 3.5 h |
| Replication run (806 runs) | `7072c75b71ba111c909f07bbae385fa650abb4fb`, `docs/manifests/retail_replication.json`, `--cap 28` | $20.49, about 5 h |
| Direct OpenAI retail F1 (112 runs) | `scripts/run_retail_direct_api.py --stage smoke`, then `--stage complete` | $8.46 |
| Direct OpenAI ToolSandbox pilots (112 faulted and 56 clean runs) | `scripts/toolsandbox_direct_api.py` (add `--clean` for the clean block) | $3.28 and $1.69 |
| GEPA prompt search | `scripts/build_gepa_retail_cases.py`, then `scripts/optimize_retail_prompts.py --execute`; see `docs/results/gepa.md` | $1.12 |

### Coding experiments

The SWE-bench Pro runs use Harbor on Modal. Each launcher takes the SWE-bench Pro checkout, the `harbor` executable, an output folder and the `.env` file, and starts one Harbor job per cell in the background:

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

The launchers set the arm of each cell with `SVLOOP_ARM`. I sampled 20 hard tasks, but three of them could not finish in any cell because the API key ran out of credit, so the paper analyzes the hard block on the 17 tasks that finished in all four cells. Metered Codex cost on valid episodes was $2.03 for Luna and $27.80 for Sol in the clean main run, and $28.18 for Sol and $2.08 for Luna in the fault block. The Claude Code runs went through OpenRouter, which does not report per-episode cost to Harbor. Modal bills compute separately.

## Hermes plugin

The plugin routes ordinary state observations through the same controller. Its adapter covers a local SQLite demo record and registers `sv_demo_write`, `sv_demo_read` and `sv_demo_consume`. A supported instruction is `Set demo record sample to ready, then use it.` Hermes calls the controller before the dependent use and runs the final-response transform before a success claim is streamed. Install the package into the Hermes environment and enable the plugin:

```sh
uv pip install --python /path/to/hermes-agent/.venv/bin/python --no-deps .
/path/to/hermes-agent/.venv/bin/selective-verify install-hermes --hermes-home ~/.hermes
hermes plugins enable selective-verification
```

I tested the plugin with the real host loader, tool dispatch and final-response transform at Hermes commit `b5fb7be6`, whose lockfile requires Python 3.14. The no-key host test creates a temporary profile and injects a one-shot fault. It succeeds only if the dependent action is held, the wrong claim is qualified and the repaired value is consumed:

```sh
PYTHONPATH=/path/to/hermes-agent:$PWD /path/to/hermes-agent/.venv/bin/python -m scripts.hermes_host_smoke
```

## Trace viewer

The trace viewer at [cs329z-selective-outcome-verificati.vercel.app](https://cs329z-selective-outcome-verificati.vercel.app/) shows five saved retail traces from the midway policy comparison, with their tool steps, arguments, readback evidence and verdicts. To run it locally with no key, use `python3 -m scripts.serve_demo` and open `http://127.0.0.1:8765`. To redeploy, run `python3 -m scripts.build_demo_data`, then `vercel deploy --prod` from `demo/`.

## Further reading

- [`docs/README.md`](docs/README.md) indexes the result write-ups, audits, predictions, manifests and trace excerpts.
- [`final_report/README.md`](final_report/README.md) explains how to compile the paper and regenerate its numbers and figures.
- The midway materials ([`midway/`](midway/), `outputs/policy_comparison/`, `scripts/policy_comparison/`) remain for reference. Their commands are in the README at commit `2c99aaf`, which still uses the old file names.

## Citation and contact

```bibtex
@misc{goyal2026verifying,
  title        = {Verifying Tool Outcomes in Agent Harnesses: When Should the Harness Check the State?},
  author       = {Goyal, Rydham},
  year         = {2026},
  note         = {CS 329Z final project, Stanford University},
  howpublished = {\url{https://github.com/RydhamGoyal/cs329z-selective-outcome-verification}}
}
```

For questions or problems with the code, please open an issue on the [GitHub repository](https://github.com/RydhamGoyal/cs329z-selective-outcome-verification/issues).
