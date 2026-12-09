# Coding run: results against the predictions

Predictions: [CODING_PREREGISTRATION.md](../CODING_PREREGISTRATION.md) (main run) and [CODING_HARD_ADDENDUM.md](../CODING_HARD_ADDENDUM.md) (hard-task block, added after the main results). Traces: `outputs/coding_jobs/` (Harbor job folders, 1.6 GB). Tables: `outputs/coding_analysis/{main,hard}/`.

Reproduce from the traces:

```
cd coding
python analyze_main.py --block main --jobs ../outputs/coding_jobs/main_jobs --out ../outputs/coding_analysis/main
python analyze_main.py --block hard --jobs ../outputs/coding_jobs/main_jobs --out ../outputs/coding_analysis/hard
python recovery_mechanism.py --jobs ../outputs/coding_jobs/main_jobs --sbp <SWE-bench_Pro-os> --out ../outputs/coding_analysis/main/recovery.csv
python ../report/make_slide_figures.py --coding ../outputs/coding_analysis/main
```

## What ran

SWE-bench Pro v2 public set, Harbor 0.28 on Modal, the benchmark's locked agents. Real Claude Code 2.1.340 and real Codex CLI 0.155.1. GPT-6 Luna in both, GPT-6.2 Sol in Codex as the frontier block. One valid episode per cell and task.

Validity (`coding/valid.py`, fixed before any rerun): an episode counts if it finished with a verifier reward, raised no exception, and was not ended by the model API. The first launch ran about 80 agents at once; 88 Codex episodes ended on HTTP 429 and the cancelled in-flight episodes were rerun at lower concurrency. Every discarded episode and its reason is in `outputs/coding_analysis/*/invalid_trials.csv`. In the hard block, three tasks (one openlibrary, two qutebrowser) could not finish in any cell because the OpenRouter key ran out of credit (HTTP 402); the hard block is analyzed on the 17 tasks complete in all four cells.

## Main run (40 tasks)

| Harness, model | Arm | Clean pass | F1 pass | F1 fired | Passed when fired | Test runs / episode | Seconds in tests / episode |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Claude Code, Luna | shipped | 37/40 | 37/40 | 24 | 23 | 0 | 0 |
| Claude Code, Luna | loop | 38/40 | 37/40 | 23 | 21 | 0.8 | 2.4 |
| Claude Code, Luna | loop-every | 38/40 | 37/40 | 24 | 22 | 4.8 | 13.6 |

Test columns average the clean and F1 cells.
| Codex, Luna | shipped | 39/40 | | | | 0 | 0 |
| Codex, Luna | loop | 39/40 | | | | 0.8 | 2.6 |
| Codex, Sol | shipped | 38/40 | | | | 0 | 0 |
| Codex, Sol | loop | 39/40 | | | | 0.8 | 2.4 |

Paired differences (95% task bootstrap):

| | Prediction | Result | Verdict |
| --- | --- | --- | --- |
| P1 | F1 lowers shipped Claude Code's pass rate | 0.0 pp [0.0, 0.0]; the target change was in all 24 fired episodes' final patches | **Failed** |
| P2 | Under F1, loop beats shipped | 0.0 pp [−7.5, +7.5] | **Failed** |
| P3 | Clean: loop and shipped indistinguishable | Claude Code +2.5 [0.0, +7.5]; Codex Luna 0.0 [−7.5, +7.5]; Codex Sol +2.5 [0.0, +7.5] | **Held** |
| P4 | loop and loop-every indistinguishable; loop-every runs more tests | 0.0 pp in both conditions; 6x the test runs, 5.7x the seconds in tests | **Held** |
| P5 | Codex: Sol beats Luna when shipped; fewer refused stops with Sol | −2.5 pp [−10.0, +5.0]; refused stops 2 (Sol) vs 3 (Luna) | **Failed** (first part); second part too small to read |

The 40-task sample is near the ceiling for Luna (92–98% pass). The calibration meant to rule this out was misread: 25 of its 40 episodes had ended on HTTP 429.

## Why the fault did not hurt Claude Code

`coding/recovery_mechanism.py` classifies the agent's first later interaction with the target file after its first successful edit to it.

| Shipped Claude Code | First touch is a fresh Read | Ran tests first | Edited again without reading |
| --- | --- | --- | --- |
| Clean (edit persisted) | 0/23 | 6/23 | 17/23 |
| F1 (edit silently undone) | 20/24 | 3/24 | 1/24 |

Claude Code re-reads the file almost only when it has changed on disk behind it. No message appears in the logged tool results between the edit and the re-read. Claude Code is closed source; its sessions inject a notice into the model's context when a file it has read changes on disk (this analysis was itself done in a Claude Code session that receives such notices), which matches this pattern. The harness itself therefore performs a state re-check for files, and it is what made the injected fault harmless.

## Hard-task addendum (17 HARD-51 Python tasks, Claude Code, Luna)

| Arm | Clean pass | F1 pass | F1 fired | Passed when fired |
| --- | --- | --- | --- | --- |
| shipped | 12/17 | 13/17 | 8 | 6 |
| loop | 11/17 | 12/17 | 9 | 7 |

| | Prediction | Result | Verdict |
| --- | --- | --- | --- |
| H1 | Shipped clean passes fewer hard tasks than the main sample | 71% vs 92% | **Held** |
| H2 | F1 lowers shipped's pass rate on hard tasks | +6.2 pp [−12.5, +31.2] | **Failed** |
| H3 | Under F1, loop beats shipped on hard tasks | −6.2 pp [−31.2, +12.5] | **Failed** |

Shipped re-read the target first in 7 of 8 fired hard episodes; on clean hard runs, 0 of 9 (`outputs/coding_analysis/hard/recovery.csv`).

## Addendum 2: Codex under the silent edit fault (40 tasks, Luna and Sol)

Predictions in `planning/CODEX_F1_ADDENDUM.md`, written before this block ran. The fault covers any tool call (patch or shell) that changes the target. Clean numbers are the main run's.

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

The ported file-change notice reached the agent in every fired loop episode (15/15 Luna, 24/24 Sol). It made no measurable difference because shipped Codex already recovers without it. Its next command after the faulted edit (`outputs/coding_analysis/main/codex_recovery.txt`, approximate mapping of the fault to a tool item):

| Next command after the fault | Luna shipped (20) | Luna loop (15) | Sol shipped (26) | Sol loop (24) |
| --- | --- | --- | --- | --- |
| `git diff` / `git status` | 8 | 11 | 4 | 10 |
| Runs tests | 4 | 0 | 17 | 9 |
| Reads the target | 3 | 2 | 0 | 0 |
| Edits the target again | 1 | 1 | 3 | 5 |
| Other | 4 | 1 | 2 | 0 |

Codex has no state re-check in its code, but the models re-observe the workspace on their own: Luna mostly through `git diff`, Sol mostly by running tests. Either one reveals the missing change. With the notice, both models shift toward `git diff` and re-editing, which is the expected reaction to being told a file changed. Sol's cost under the fault: shipped USD 14.58, loop USD 13.60; Luna USD 0.97 and 1.11.

So the coding result holds across both harnesses: in coding workflows the state gets re-observed anyway, by the harness (Claude Code) or by the model's habits (Codex), so a harness-level outcome check adds little there. In the retail tool-API workflow, nothing re-observes state, and the check cuts bad outcomes from 40–44 to 7–9 of 62.

## Other observations

- Readback flagged the missing change in 22/23 fired episodes (loop), 24/24 (loop-every) and 8/9 (hard loop). The check looks for the edit's new lines in the file, so it misses when those lines already occur elsewhere in the reverted file.
- Codex's stop hook ran the existing tests in most loop episodes after unverified files were taken from git status. Name-matched existing tests (`test_<module>.py`) ran in 60/80 Claude Code loop episodes, 61/80 Codex loop episodes and 22/34 hard loop episodes; the rest had no test file named after an edited module.
- Wall-clock times differ across cells, but cells ran in different rounds under different load, so wall time is not a clean cost comparison. Seconds spent in tests is.
- Metered Codex cost on valid episodes: Luna USD 2.03, Sol USD 27.80. Claude Code ran through OpenRouter, which does not report per-episode cost to Harbor.
