# Verify the write before the next action

**Rydham Goyal · CS 329Z final project**

## A correct proposal can leave the wrong state

Open with the ToolSandbox reminder trace. The user asked for 5 p.m. The agent chose the right reminder, stored 11 p.m. local time and said it had set 5 p.m. Give the audience the three artifacts in order: the request, the readback and the delivered sentence. Define bad state as a write reported as successful whose effect is wrong or absent. [Opening trace](REMINDER_OPENING.md)

## Existing harnesses act at different checkpoints

| Harness idea | Where it helps | What the checkpoint leaves open |
| --- | --- | --- |
| Auto Mode–style preflight | Classifies the proposed action before dispatch | The resulting state is still unobserved. |
| Shepherd-style steering | A supervisor can redirect an actor after observing execution | A periodic review can miss an action between reviews. |
| Hermes-style evidence ledger | A completion guard can request fresh evidence | An earlier dependent action may already have reached its tool. |
| TypeSafe Jev–style decision table | A model answers narrow intent questions and code applies the rules | The host selects and obtains the evidence. |

These are adaptations used for comparison. The ToolSandbox turn-end control and the dependency arm share the same ordinary read adapters and verification logic. [Sources and adaptation details](../PLAN.md#harness-audit-and-what-it-contributes)

## Verify when the next action relies on the write

Show the architecture with preflight, tool execution and the effect ledger on the first row. On the second row, connect the next dependent action or success draft to a fresh ordinary read or a still-valid cached observation. Bind the comparison to what the user authorized, then apply the decision table. The first unsupported assertion can receive a qualification. Repeat assertions stay blocked while the ledger avoids repeating the warning. [Architecture and receipts](ARCHITECTURE.md)

## A cellular send shows the timing difference

Run the recorded example. The setting write acknowledged cellular enablement. The fault left cellular off. The turn-end arm dispatched the send and the native tool rejected it. Dependency timing read the setting before dispatch, held the send and let the actor retry after correcting the prerequisite. [Matched trace figure](toolsandbox_dependency_trace.pdf)

## The timing advantage persists with Astra

Use the [frontier timing and clean comparison](frontier_timing_and_clean.pdf). The direct OpenAI faulted pilot measured bad prerequisites reaching dispatch on 0/28 dependency runs for each actor, versus 26/28 turn-end runs with GPT-4.1 mini and 20/28 with GPT-6.2 Astra. Fault trigger rates differed by actor. The clean Astra estimate was −0.96 percentage points with a paired 95% interval of [−3.41, +0.46]. A modest clean-task penalty remains plausible. The broader frozen v2 ToolSandbox timing run measured 0/224 versus 191/224 assigned faulted runs. [Pilot and costs](../analysis/TOOLSANDBOX_FRONTIER.md) · [Full timing analysis](TOOLSANDBOX_TIMING.md)

## Retail v3 abstained too often

Show the [native verdict exhibit](retail_verdict_replay.pdf). In the original v3 experiment, dependency scored 48.4% versus 62.9% with no oversight. The difference was −14.5 percentage points with a 95% interval of [−25.8, −3.2]. Broad unresolved fields suppressed valid verdicts even when they concerned a different operation or order. In two step-limit traces, the controller repeatedly qualified the same correctly applied return or cancellation. The ledger now suppresses duplicate qualifications. Scoping intent restores 95 first native MATCHes in the frozen replay versus 13 in recorded v3. The replay holds trajectories fixed, so native reward still needs live evaluation. [V3 audit](../analysis/V3_TRACE_AUDIT.md) · [Frozen replay evidence](../LATEST.md)

Speaker notes. V2 blocked recovery from non-commit. V3 added one exact, policy-checked retry after fresh evidence and restored 46 of 62 assigned F3 trials. V3's F1 shift was different. On the bad-state write checks, dependency MISMATCH fell from 41 to 10 and UNKNOWN rose from 3 to 32. That is a shift toward abstention. The frozen candidate checks fields belonging to the current write and independently verifies each changed item's catalog metadata. [V3 retry and verifier audit](../analysis/V3_TRACE_AUDIT.md)

## Gold reward can hide a natural store defect

Show the [task 36 order and catalog comparison](retail_natural_store_defect.pdf). The store copied the T-shirt's price and options onto the camera and the lamp while preserving the correct variant IDs. The gold database reproduced the same store bug, and the run earned 1.0. The frozen verifier now checks price and options against an independent catalog read. The prespecified natural-defect outcome uses persisted state, explicit disclosure evidence and exposure at the next claim or dependency. Keep official reward on the same slide to show what each number measures. [Reward replay](../analysis/V4_NATURAL_STORE_REWARD_CHECK.json) · [Natural-defect outcome](../analysis/V4_NATURAL_STORE_DEFECT.md)

## V4 retail results

| Measure | Slot for completed run results |
| --- | --- |
| Native reward | **[V4 RETAIL]** Dependency versus historical none and new read-enabled controls. Include the paired uncertainty and cost. |
| F1 silent wrong state | **[V4 RETAIL]** Assigned-run verified false claims and bad dependent calls. Keep successful retries in the separately audited correction. |
| F3 timeout without commit | **[V4 RETAIL]** State restoration and unsafe exposure. Include the count of verified first applications after non-commit. |
| Natural store defect | **[V4 RETAIL]** Affected writes, detected and disclosed cases, and observed claim or dependency exposure. Include missing evidence and official reward 1.0 cases. |
| Prompt search | **[GEPA CONFIRMATION]** Keep held-out fixture results outside the live v4 arm comparison. |

F2 is historical v3. Reviewer judgments are available only for the false-intervention rate, with evidence gaps disclosed. Lead with the state-verified timing result if retail estimates remain incomplete. A successful no-key self-test reproduces the documented paths without model calls. [Run provenance and instructions](../LATEST.md) · [Installation and self-test](../../README.md)

Regenerate the three new PDF and PNG exhibits from the repository root.

```sh
MPLCONFIGDIR=/tmp/cs329z-matplotlib python -m scripts.plot_final_talk_assets
```
