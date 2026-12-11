# Addendum 2: silent edit failures in Codex (written after the main and hard-block results, before this block ran)

*Results: the Codex fault section of [docs/results/coding.md](../results/coding.md).*

Written 2026-12-09 ~07:55 PST.

## Why

Claude Code was not hurt by the silent edit revert because it notices when a file changes on disk and re-reads it (re-read first in 20/24 faulted vs 0/23 clean episodes). Codex has no such mechanism in its code: `apply_patch` reports "Success. Updated the following files" without re-reading, and its turn diff is built "without rereading the workspace filesystem". The main run could not test Codex under the fault because Codex with GPT-6 Luna mostly edits through shell commands, which the edit-tool fault did not cover.

## Design

- Codex CLI 0.155.1 (locked agent), the 40 main-run tasks, GPT-6 Luna and GPT-6.2 Sol.
- Fault (`fault,fault_any`): the first tool call of any kind (patch, shell command, script) that changes the target file is undone right after it returns; target as in the main run. Shipped arms get only this.
- Loop (`fault,fault_any,statecheck,stop_tests`): Claude Code's file-change notice ported through Codex's own PreToolUse/PostToolUse hooks (record each changed file when a tool call finishes; if it no longer matches before the agent acts again, tell the agent it changed on disk), plus the existing-test check at the stop.
- Clean cells are the main run's (shipped clean; loop clean had only the stop-time tests).
- 4 cells x 40 tasks = 160 episodes, same validity rule and reruns.

## Predictions

- **C1.** Under the fault, shipped Codex passes fewer tasks than shipped Codex clean, for Luna and for Sol.
- **C2.** Under the fault, the loop passes more tasks than shipped, for Luna and for Sol.
- **C3.** Among fired episodes, the loop's final patch changes the target file more often than shipped's.

With 40 tasks, differences below about 15 points cannot be distinguished from zero.
