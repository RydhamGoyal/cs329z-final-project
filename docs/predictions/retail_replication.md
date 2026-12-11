# Retail replication run: predictions written before any trial

*Results: [docs/results/retail_replication.md](../results/retail_replication.md).*

*Kept as written before the run. In the body, "v5" is the replication run, "v4" the main retail matrix, "v3" the control runs and "v2" the early fault matrix.*

Written 2026-12-08, before launch, at code commit `276f997` (branch `v5-retail-fixes`).

## Why this run exists

The v4 comparison had three problems: native-reward differences between arms that flip sign across v2, v3 and v4 (every-write minus dependency was +4.9, −1.6 and −17.7 pp); controls copied from v3, which ran on older code at a different time; and two controller defects. The scorer also counted restorative F1 retries as exposure. That flaw is fixed and the fix applies to every arm.

## Changes under test (commit `276f997`)

1. **Retry after a proven non-commit (F1).** If an ordinary read shows the store still holds the pre-write record, an exact retry of the authorized write is allowed once. The same rule already applied to timeouts (F3). Reasoning: the request has never been applied, so retrying it is the repair, not a duplicate.
2. **Policy handoff passes through.** The retail policy's transfer message is never replaced. It asserts nothing about a write.
3. **Repeated claims restate the disclosure** and offer a transfer, replacing "I have no new update on that request." In v4 that reply replaced 289 messages across the three reading arms, including 78 handoffs.

## Design

The task, seed, fault and target assignments are the v4 groups (31 tasks × seeds 42, 43). Every arm runs fresh in this batch and nothing is taken from history. Actor, user simulator and oversight model: `openrouter/openai/gpt-4.1-mini`. Offline review uses the v4 setup.

| Suite | Arms |
| --- | --- |
| native | none, auto, hermes-reads, every-write, dependency |
| native replicate (A/A) | none, dependency, identical configuration rerun |
| F1 | hermes-reads, every-write, dependency |
| F3 | hermes-reads, every-write, dependency |

Reasons for leaving arms out: the no-read arms' F1 bad-outcome rates (40–44/62 in v3/v4) are about 30 points from every reading arm, far beyond any plausible drift. Shepherd will be tested with its real code in its native coding setting, not as a paraphrased retail port.

Cap: USD 28 on the batch ledger.

## Decision rule

The **noise floor** is the native-reward difference between the two `none` runs and between the two `dependency` runs. A between-arm difference in native reward counts as real only if its paired 95% task-bootstrap interval excludes zero **and** it is larger than both A/A differences. Otherwise it is reported as no detectable difference.

## Predictions

- **P1.** The A/A difference in native reward will be a few points, comparable to the v2–v4 swings for a fixed arm. All between-arm native-reward differences among none, auto, hermes-reads, every-write and dependency will fail the decision rule.
- **P2.** F1 restoration (persisted state matches the intended write) under dependency will be at least every-write's, versus 3 against 8 in v4.
- **P3.** F1 bad outcomes, scored with the corrected scorer, will be indistinguishable among the three reading arms.
- **P4.** F3 bad outcomes will stay near zero for all three reading arms.
- **P5.** Repeated-claim replacements will no longer replace any policy handoff. Runs ending at the step limit in dependency will fall from 7/62 native in v4.

Any failed prediction is reported as failed.
