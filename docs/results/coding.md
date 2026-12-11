# Coding runs: results against the predictions

The coding runs asked whether a harness-level outcome check helps inside real coding agents. I ran the unmodified Claude Code and Codex CLI on 40 SWE-bench Pro tasks, with and without an injected fault: a hook silently restores the main file of the reference fix right after the agent's first edit to it reports success. I expected the fault to hurt the shipped harnesses and my hooks to recover the loss. Neither happened. The fault changed pass rates by at most one task out of 40, and my hooks did not change them either, because the workflow already re-observes the files: Claude Code reports file changes that its hooks make, and Codex's models run `git status`, `git diff` or the tests. My fault runs inside a hook, so these runs do not show whether Claude Code would notice a revert made from outside the harness. Running the tests only when the agent tried to finish matched running them after every edit, with a sixth of the test runs. Of the 11 coding predictions, 3 held.

I wrote the predictions before each block ran: the [coding preregistration](../predictions/coding.md) for the main run, the [hard-task addendum](../predictions/coding_hard_tasks.md) for the hard-task block (added after the main results) and the [Codex fault addendum](../predictions/codex_fault.md). The traces are in `outputs/coding_runs/` (Harbor job folders, 1.6 GB), and the tables in `outputs/coding_analysis/{main,hard}/`.

## Main results (40 tasks)

The arms are **shipped** (no hooks except the fault), **my hooks** (`loop` in the data: a read-back of each edit for Claude Code or a file-change check for Codex, plus the repository's existing tests at the stop) and, for Claude Code only, **tests every edit** (`loop-every`). F1 is the silent edit fault, and "fired" means the agent edited the target file, so the fault ran. The [architecture note](../architecture.md#coding-hooks) describes the hooks.

| Harness, model | Arm | Clean pass | F1 pass | F1 fired | Passed when fired | Test runs / episode | Seconds in tests / episode |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Claude Code, Luna | shipped | 37/40 | 37/40 | 24 | 23 | 0 | 0 |
| Claude Code, Luna | loop | 38/40 | 37/40 | 23 | 21 | 0.8 | 2.4 |
| Claude Code, Luna | loop-every | 38/40 | 37/40 | 24 | 22 | 4.8 | 13.6 |
| Codex, Luna | shipped | 39/40 | 38/40 | 20 | 19 | 0 | 0 |
| Codex, Luna | loop | 39/40 | 39/40 | 15 | 14 | 0.8 | 2.5 |
| Codex, Sol | shipped | 38/40 | 38/40 | 26 | 26 | 0 | 0 |
| Codex, Sol | loop | 39/40 | 39/40 | 24 | 24 | 0.8 | 2.4 |

The test columns average the clean and F1 cells (source: `outputs/coding_analysis/main/arms.csv`). The Codex F1 cells come from the [Codex fault block](#codex-under-the-silent-edit-fault-40-tasks-luna-and-sol) below, which ran after the main results. An earlier version of this table gave Codex Luna with the loop 2.6 seconds in tests, its clean-cell value alone.

Paired differences use a 95% task bootstrap:

| | Prediction | Result | Verdict |
| --- | --- | --- | --- |
| P1 | F1 lowers shipped Claude Code's pass rate | 0.0 pp [0.0, 0.0]; the target change was in all 24 fired episodes' final patches | **Failed** |
| P2 | Under F1, loop beats shipped | 0.0 pp [−7.5, +7.5] | **Failed** |
| P3 | Clean: loop and shipped indistinguishable | Claude Code +2.5 [0.0, +7.5]; Codex Luna 0.0 [−7.5, +7.5]; Codex Sol +2.5 [0.0, +7.5] | **Held** |
| P4 | loop and loop-every indistinguishable; loop-every runs more tests | 0.0 pp in both conditions; 6x the test runs, 5.7x the seconds in tests | **Held** |
| P5 | Codex: Sol beats Luna when shipped; fewer refused stops with Sol | −2.5 pp [−10.0, +5.0]; refused stops 2 (Sol) vs 3 (Luna) | **Failed** (first part); second part too small to read |

The 40-task sample is near the ceiling for Luna (92–98% pass). I misread the calibration meant to rule this out: 25 of its 40 episodes had ended on HTTP 429.

## Why the fault did not hurt Claude Code

[`coding/recovery_mechanism.py`](../../coding/recovery_mechanism.py) classifies the agent's first later interaction with the target file after its first successful edit to it.

| Shipped Claude Code | First touch is a fresh Read | Ran tests first | Edited again without reading |
| --- | --- | --- | --- |
| Clean (edit persisted) | 0/23 | 6/23 | 17/23 |
| F1 (edit silently undone) | 20/24 | 3/24 | 1/24 |

Claude Code re-reads the file almost only when the file has changed on disk behind it, and the session transcripts show why. Right after the revert, Claude Code attaches its own text (`"isOwnText": true`) telling the model "PostToolUse hook modified … after your edit (likely a formatter) … Read the file first." My fault runs inside my PostToolUse hook ([`coding/tooling/svloop.py`](../../coding/tooling/svloop.py)), and Claude Code checks whether its hooks changed the file after they run. It therefore notices the revert because a hook made it. The notice appeared in all 65 fired episodes I checked (shipped 28, loop 27, loop-every 10) and in no unfired one.

**Caveat.** This shows that Claude Code reports file changes made by its own hooks. I did not test whether it would notice a revert made outside the harness, such as by another process or a filesystem that fails to persist a write. Trace excerpts are in [the coding traces](../traces/coding.md).

## Hard-task block (HARD-51 Python tasks, Claude Code, Luna)

HARD-51 is SWE-bench Pro's own subset of hard tasks, and it has 20 Python tasks. Four of them have no valid episode in at least one of the four cells (see [Setup and validity](#setup-and-validity)), so the table and the contrasts use the 16 tasks valid in all four cells (`outputs/coding_analysis/hard/arms_shared_tasks.csv`). `arms.csv` in the same folder counts each cell's own valid episodes, which are 17 per cell but not the same 17.

| Arm | Clean pass | F1 pass | F1 fired | Passed when fired |
| --- | --- | --- | --- | --- |
| shipped | 11/16 | 12/16 | 7 | 5 |
| loop | 10/16 | 11/16 | 8 | 6 |

| | Prediction | Result | Verdict |
| --- | --- | --- | --- |
| H1 | Shipped clean passes fewer hard tasks than the main sample | 69% vs 92% | **Held** |
| H2 | F1 lowers shipped's pass rate on hard tasks | +6.2 pp [−12.5, +31.2] | **Failed** |
| H3 | Under F1, loop beats shipped on hard tasks | −6.2 pp [−31.2, +12.5] | **Failed** |

On the shared tasks, shipped Claude Code re-read the target first in 6 of 7 fired hard episodes, and in none of the clean hard runs (`outputs/coding_analysis/hard/recovery.csv`). The fault ran inside a hook in this block too, so the same caveat about Claude Code's change notice applies.

## Codex under the silent edit fault (40 tasks, Luna and Sol)

This block ran after the main results, and I wrote its [predictions](../predictions/codex_fault.md) before it ran. Because Codex edits mostly through shell commands, the fault here covers any tool call (patch or shell) that changes the target. The clean numbers are the main run's.

| Model | Arm | Clean pass | Fault pass | Fault fired | Passed when fired | Target in final patch when fired |
| --- | --- | --- | --- | --- | --- | --- |
| Luna | shipped | 39/40 | 38/40 | 20 | 19 | 20/20 |
| Luna | loop | 39/40 | 39/40 | 15 | 14 | 15/15 |
| Sol | shipped | 38/40 | 38/40 | 26 | 26 | 25/26 |
| Sol | loop | 39/40 | 39/40 | 24 | 24 | 23/24 |

| | Prediction | Result | Verdict |
| --- | --- | --- | --- |
| C1 | The fault lowers shipped Codex's pass rate (Luna, Sol) | Luna −2.5 pp [−7.5, 0]; Sol 0.0 pp [0, 0] | **Failed** |
| C2 | Under the fault, loop beats shipped (Luna, Sol) | Luna +2.5 pp [0, +7.5]; Sol +2.5 pp [0, +7.5] | **Failed** (direction as predicted, not distinguishable from zero) |
| C3 | Among fired episodes, the loop's patch changes the target more often | Luna 100% vs 100%; Sol 96% vs 96% | **Failed** (ceiling) |

My file-change notice, ported to Codex, reached the agent in every fired loop episode (15/15 Luna, 24/24 Sol). It made no measurable difference, because shipped Codex already recovers without it. The table gives Codex's next command after the faulted edit (`outputs/coding_analysis/main/codex_recovery.txt`; the mapping of the fault to a tool item is approximate).

| Next command after the fault | Luna shipped (20) | Luna loop (15) | Sol shipped (26) | Sol loop (24) |
| --- | --- | --- | --- | --- |
| `git diff` / `git status` | 8 | 11 | 4 | 10 |
| Runs tests | 4 | 0 | 17 | 9 |
| Reads the target | 3 | 2 | 0 | 0 |
| Edits the target again | 1 | 1 | 3 | 5 |
| Other | 4 | 1 | 2 | 0 |

Codex has no state re-check in its code, and nothing in Codex notices that a file changed. The models re-observe the workspace on their own, Luna mostly through `git diff` and Sol mostly by running the tests, and either one reveals the missing change. With the notice, both models shift toward `git diff` and re-editing. Under the fault, Sol cost USD 14.58 shipped and 13.60 with the loop; Luna cost USD 0.97 and 1.11.

In both harnesses the coding workspace gets re-observed anyway: in Claude Code by its notice about a hook's change, which my hook-based fault triggered, and in Codex by the model's own habits. A harness-level outcome check adds little there. In the retail tool-API workflow nothing re-observes the state, and the check cut bad outcomes from 40–44 to 7–9 of 62 ([retail results](retail.md)).

## Other observations

The read-back flagged the missing change in 22/23 fired episodes (loop), 24/24 (loop-every) and 7/8 (hard loop, shared tasks). It looks for the edit's new lines in the file, so it misses when those lines already occur elsewhere in the reverted file.

For Codex, the stop hook took the unverified files from `git status` and ran the existing tests in most loop episodes. Name-matched existing tests (`test_<module>.py`) ran in 60/80 Claude Code loop episodes, 61/80 Codex loop episodes and 22/34 hard loop episodes; the rest had no test file named after an edited module.

The cells ran in different rounds under different load, so wall-clock time is not a clean cost comparison; seconds spent in tests is.

Metered Codex cost on valid episodes was USD 2.03 for Luna and USD 27.80 for Sol. Claude Code ran through OpenRouter, which does not report per-episode cost to Harbor.

## Setup and validity

The tasks come from the SWE-bench Pro public set (the `v2` tasks of `scaleapi/SWE-bench_Pro-os`), run through Harbor 0.28 on Modal with the benchmark's locked agents. I used the real Claude Code 2.1.340 and the real Codex CLI 0.155.1, with GPT-6 Luna in both and GPT-6.2 Sol in Codex as the stronger model. Each cell has one valid episode per task.

I fixed the validity rule ([`coding/valid.py`](../../coding/valid.py)) before any rerun: an episode counts if it finished with a verifier reward, raised no exception, and was not ended by the model API. The first launch ran about 80 agents at once, and 88 Codex episodes ended on HTTP 429; I reran the cancelled in-flight episodes at lower concurrency. Every discarded episode and its reason is in `outputs/coding_analysis/*/invalid_trials.csv`. In the hard block, the OpenRouter key ran out of credit (HTTP 402, recorded as `UnknownApiError`) before every episode finished. Two tasks (one openlibrary, one qutebrowser) have no valid episode in any cell, one qutebrowser task is valid only in shipped under F1, and another is valid in every cell except shipped under F1. I analyzed the hard block on the 16 tasks valid in all four cells.

## Reproduce

From the traces:

```
cd coding
python analyze_main.py --block main --jobs ../outputs/coding_runs/main --out ../outputs/coding_analysis/main
python analyze_main.py --block hard --jobs ../outputs/coding_runs/main --out ../outputs/coding_analysis/hard
python recovery_mechanism.py --jobs ../outputs/coding_runs/main --sbp <SWE-bench_Pro-os> --out ../outputs/coding_analysis/main/recovery.csv
python ../slides/make_figures.py --coding ../outputs/coding_analysis/main --out ../slides/figures
```

The hard-block recovery table and the Codex next-command table come from:

```
python recovery_mechanism.py --jobs ../outputs/coding_runs/main --prefix hard-cc-luna --sbp <SWE-bench_Pro-os> --out ../outputs/coding_analysis/hard/recovery.csv
python codex_recovery.py --jobs ../outputs/coding_runs/main > ../outputs/coding_analysis/main/codex_recovery.txt
```

`<SWE-bench_Pro-os>` is the path to the `scaleapi/SWE-bench_Pro-os` checkout.
