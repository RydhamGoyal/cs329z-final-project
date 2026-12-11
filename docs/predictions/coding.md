# Coding run: predictions written before any main-run episode

*Results: [docs/results/coding.md](../results/coding.md).*

Written 2026-12-09, before launch. Pilot and calibration runs are listed at the end and are excluded from every result.

## Question

Popular coding harnesses trust the edit tool's own report. Codex writes the file and returns "Success. Updated the following files" without reading it back (`codex-rs/apply-patch/src/lib.rs`), and its turn diff is built "from committed apply_patch mutations, without rereading the workspace filesystem" (`codex-rs/core/src/turn_diff_tracker.rs`). Hermes's system prompt tells the model to read back writes to external systems but says "Do NOT re-verify internal file edits a tool already confirmed" (`agent/prompt_builder.py`, v2026.9.24). Claude Code is closed source and ships hooks without a check on them.

1. When an edit silently fails to persist, how often do the shipped harnesses notice and repair it?
2. Does a harness-level outcome-verification loop (re-read every edit; run existing tests before the agent may finish) raise the hidden-test pass rate under that fault, without lowering it on clean runs?
3. Selective versus every-time for the expensive check: does running tests only at the stop lose anything compared with running them after every edit, and what does each cost?

## Benchmark and harnesses

- Tasks: SWE-bench Pro v2 public set (Scale AI, `scaleapi/SWE-bench_Pro-os` at `66f9276`). 40 tasks sampled with `random.Random(329)` from the 237 Python tasks (ansible, openlibrary, qutebrowser). Python only because the loop script runs in the task container's own Python; the loop logic is language-independent. All 40 are used; no task is filtered on outcome.
- Runner: Harbor 0.28.0 on Modal, the benchmark's locked protocol (agent offline except the model endpoint, 50-minute budget, patch captured for re-grading). In-sandbox verifier rewards are the primary outcome.
- Codex CLI 0.155.1, the benchmark's `locked_codex` agent and Codex config (reasoning effort high).
- Claude Code 2.1.340, the benchmark's `locked_claude_code` agent (one-line compatibility fix for Harbor 0.28), routed through OpenRouter.
- Hermes is not in this run. Under Harbor its OpenAI calls failed with "Connection error" in every trial (three attempts), although the same release and config reached OpenAI from a hand-built Modal sandbox. The time box for fixing it ran out.
- Model: GPT-6 Luna (`gpt-6-luna`) in both harnesses, so harness differences are not model differences. Frontier block: GPT-6.2 Sol in Codex.

## Fault (F1)

Claude Code only. Shipped Codex with GPT-6 Luna mostly edits through shell commands: in the 40-task calibration, 23 runs called `apply_patch` as a shell command that does not exist in the sandbox and fell back to `patch`, `sed` or scripts, and only 12 used the edit tool. An edit-tool fault would rarely fire there, so Codex runs only the clean condition.

The first edit-tool write (Claude Code `Edit`/`MultiEdit`/`Write`) that changes the target file is undone immediately after the tool reports success: the file is restored to what it held just before that call. The target is the first non-test file the reference patch modifies, a file the correct solution must change. There is no deeper reason for "first" over another such file; it is deterministic. The fault fires at most once. It is injected through each harness's own PreToolUse/PostToolUse hooks; no harness code is modified. Episodes where the agent never edits the target through an edit tool are "untriggered" and reported separately.

## Arms

| Arm | Readback after every edit | Existing tests | 
| --- | --- | --- |
| shipped | no | no |
| loop | yes | at the stop, when edits are not yet covered by a passing run; refuse the stop at most twice |
| loop-every (Claude Code only) | yes | after every edit |

For Codex the loop is the stop-time tests alone (no edit-tool readback, for the reason above). Unverified files at the stop are taken from `git status`, so edits made through shell commands count.

Tests are the repository's existing test files named after each edited module (`test_<module>.py`, `<module>_test.py`), run with the task's own `run_script.sh`. The hidden fail-to-pass tests are never visible to the loop. The two-refusal bound is Hermes's own verify-on-stop bound.

## Matrix

| Block | Harness | Model | Arms | Conditions | Episodes |
| --- | --- | --- | --- | --- | --- |
| A | Claude Code | Luna | shipped, loop, loop-every | clean, F1 | 240 |
| B | Codex | Luna | shipped, loop | clean | 80 |
| C | Codex | Sol | shipped, loop | clean | 80 |

One episode per cell. Paired by task. Intervals: 95% task bootstrap (2,000 resamples). With 40 tasks, a difference below about 15 points cannot be distinguished from zero; it is reported as no detectable difference, not as equality.

## Predictions

- **P1.** Claude Code: under F1, shipped passes fewer tasks than shipped on clean runs (paired difference below zero).
- **P2.** Claude Code: under F1, loop passes more tasks than shipped (paired interval above zero). Among triggered episodes, the loop's final patch changes the target file more often than shipped's.
- **P3.** Clean runs, all three blocks: loop and shipped show no detectable difference in pass rate.
- **P4.** Claude Code: loop and loop-every show no detectable difference in pass rate under either condition; loop-every runs more test executions and takes longer per episode.
- **P5.** Codex: Sol passes more tasks than Luna when shipped. The stop-time tests refuse fewer stops with Sol than with Luna.

Any failed prediction is reported as failed.

## Excluded pilot and calibration runs

Smoke runs on one or two tasks (oracle, Codex, Claude Code, Hermes, and loop wiring tests) and a 40-task clean calibration of shipped Codex on Luna (27/40 solved, USD 0.45) were used only to check that the setup works and that the tasks are neither trivial nor impossible for Luna. They are not part of any result.
