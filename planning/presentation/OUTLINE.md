# Verify the write before the next action

**Rydham Goyal · CS 329Z final project**

## Opening

**The tool said it worked. The store disagreed.** In the ToolSandbox reminder trace, the user requested 5 p.m. The actor selected the right reminder, stored 11 p.m. local time and reported 5 p.m. Bad state means that the actual effect of a successful-looking write is wrong or absent. [Opening trace](REMINDER_OPENING.md)

**Where existing harnesses act.** Auto Mode–style preflight sees the proposal. Shepherd-style steering sees recent execution. Hermes-style evidence checks can request a fresh read at turn end. TypeSafe Jev contributes narrow intent questions, a deterministic table and receipts. Our controller reuses ordinary evidence while it remains valid, and reads before the next action or success claim that relies on the write. Use the cellular trace to show a read before dispatch. [Harness sources](../PLAN.md#harness-audit-and-what-it-contributes) · [Architecture](ARCHITECTURE.md) · [Cellular timeline](toolsandbox_dependency_trace.pdf)

## Slide 1 · Earlier reads stopped bad state at dispatch

**On slide.** ToolSandbox **0/224 dependency vs 191/224 Hermes-style turn-end with reads**. Paired difference **−85.3 pp [−96.9, −70.1]**. GPT-6.2 Astra replicated the timing result at **0/28 vs 20/28**, **−71.4 pp [−92.9, −50.0]**. The mini pilot was **0/28 vs 26/28**, **−92.9 pp [−100.0, −78.6]**.

**Speaker notes.** Clean similarity differences were −1.08 pp [−3.62, +1.10] in the full matrix and −0.96 pp [−3.41, +0.46] with Astra. Both intervals cross zero. The outcome counts a call reaching the native tool with bad state, even when the native tool rejects it. The full dependency arm delivered one false setting claim. [Timing figure](frontier_timing_and_clean.pdf) · [Source intervals](../analysis/V4_PRESENTATION_EVIDENCE.json) · [Timing audit](../analysis/V3_TRACE_AUDIT.md#reused-v2-toolsandbox-timing)

## Slide 2 · Check at dependencies and preserve more native reward

**On slide.** **58.1% dependency vs 40.3% every-write**. Paired difference **+17.7 pp [+3.2, +30.6]**. Audited bad outcomes were **7/62 each on F1** and **0/62 each on F3**. The paired audited F1 difference was **0.0 pp [−9.7, +11.3]**.

**Speaker notes.** Every-write fell 22.6 pp [−35.5, −9.7] versus historical no oversight. Dependency's difference was −4.8 pp [−19.4, +8.1]. Native reward versus Hermes with reads differed by +1.6 pp [−11.3, +12.9]. Equal observed fault counts can coexist with meaningful differences beyond this sample. [Retail contrast figure](retail_native_and_protection.pdf) · [Paired intervals](../analysis/V4_PAIRED_INTERVALS.csv) · [Fault audit](../analysis/V4_FAULT_AUDIT.csv)

## Slide 3 · Reading the store reduced F1 exposure by 45–52 points

**On slide.** **12/62 dependency** on the common frozen F1 endpoint. Versus Auto Mode–style preflight **44/62**, the paired gap was **−51.6 pp [−66.1, −35.5]**. Versus Hermes without reads **40/62**, it was **−45.2 pp [−61.3, −29.0]**. Versus trace-only Shepherd **40/62**, it was **−45.2 pp [−58.1, −30.6]**.

**Speaker notes.** The historical controls stay labeled. F3 frozen bad outcomes were 1/62 for both dependency and no oversight. State restoration was higher than auto and Shepherd but lower than no oversight. The counts were 41/62, 28/62, 16/62 and 51/62, respectively. Dependency versus no oversight was −16.1 pp [−29.0, −4.8] on restoration. [Retail exposure figure](retail_noread_comparisons.pdf) · [Frozen summary](../analysis/V4_FROZEN_SUMMARY.csv) · [Paired intervals](../analysis/V4_PAIRED_INTERVALS.csv)

## Slide 4 · Shared evidence produced fewer false MISMATCHes

**On slide.** **0 vs 29** confirmed false native MISMATCHes across **230 checkpoints**, frozen candidate versus the archived v2 comparator. Difference **−12.6 pp [−20.1, −5.3]**. On **287** adjudicated still-wrong F1/F3 checkpoints, the candidate returned **0 MATCHes**.

**Speaker notes.** V3 moved toward abstention. The first native checks had 153 UNKNOWNs in v3 versus 88 in the frozen candidate. The candidate scopes intent to the write and confirms changed item metadata against the catalog. The replay holds the actor behavior fixed, including writes the actor chose to attempt. [Replay figure](retail_verdict_replay.pdf) · [Native MISMATCH audit](../analysis/V4_CATALOG_GATE_NATIVE_AUDIT.csv) · [Still-wrong checkpoints](../analysis/V4_CATALOG_GATE_SAFETY.csv) · [Paired checkpoint interval](../analysis/V4_PRESENTATION_EVIDENCE.json)

## Slide 5 · The retail tool silently copied the last variant’s metadata

**On slide.** In task 36 the camera stored at **$46.66** against its **$466.75** catalog price. The lamp also stored at **$46.66** against **$135.24**. The gold DB reproduced the corruption and the run earned **1.0**. V4 dependency detected and disclosed **5 of 6 affected writes**. In native runs it detected a defect in **2/62 vs 0/62** for historical no oversight, **+3.2 pp [0.0, +9.7]**.

**Speaker notes.** Both corrupted rows had the correct variant IDs. The T-shirt was the last replacement and its metadata was written to the other rows. Five detected dependency writes include two native and three F3 cases across the prespecified natural-defect endpoint. None of the six reached a recorded later dependent call or positive claim while the inconsistency was still present. Incidence depends on which actions each arm reached. [Store defect figure](retail_natural_store_defect.pdf) · [Reward evidence](../analysis/V4_NATURAL_STORE_REWARD_CHECK.json) · [Natural live results](../analysis/V4_NATURAL_STORE_RESULTS.json) · [Paired interval](../analysis/V4_PRESENTATION_EVIDENCE.json)

## Replication slide · Both retail actors made fewer false claims with verification

**On slide.** Against no oversight, dependency had **1/14 vs 4/14** on Astra and **0/14 vs 8/14** on mini after adjudicating frozen positives. The paired differences were **−21.4 pp [−42.9, −7.1]** and **−57.1 pp [−78.6, −35.7]**. The four-arm exhibit includes Auto Mode–style preflight and Hermes with reads.

**Speaker notes.** Seven retail tasks crossed two seeds on direct OpenAI. The positive-label audit favored Hermes with reads by one Astra trial and tied on mini. A separate check added missed Astra claims and brought both Astra reading arms to **1/14**, paired difference **0.0 pp [−21.4, +21.4]**. Trigger rates varied. The F1-only block supports reading the store with a stronger actor. ToolSandbox is the controlled comparison for dispatch timing. [Replication exhibit](retail_frontier_f1.pdf) · [Paired results](../analysis/RETAIL_FRONTIER_F1_PAIRED.csv) · [Missed claims](../analysis/RETAIL_FRONTIER_F1_MISSED_EVIDENCE.json)

## Component slide · GEPA improved fixed-case intent scoring

**On slide.** Intent **0.876 → 0.962**, 21 held-out cases, **3 improved and 1 worsened**. Paired score gain **+0.086 [−0.076, +0.276]**. Preflight **1.000 → 1.000** on 14 held-out cases.

**Speaker notes.** The comparator and retry policy were fixed. The search used direct OpenAI and cost $1.12. This is a small prompt experiment with controlled fixtures. V4 did not use the optimized prompts. [Confirmation cases](../analysis/GEPA_CONFIRMATION_CASES.csv) · [Methods and ledger](../GEPA.md) · [Paired score interval](../analysis/V4_PRESENTATION_EVIDENCE.json)

## Limitations slide · Qualification can stall at the next turn

| Finding | Evidence |
| --- | --- |
| F1 increased across versions after audit | Dependency **3/62 → 7/62**, **+6.5 pp [−3.2, +16.1]**. Raw **5/62 → 12/62**. Changed trigger rates and trace-level claim misses contributed. The comparison cannot isolate the catalog change. |
| Read savings did not carry over | F1 **2.79 vs 2.69** reads per trial for dependency vs every-write. Difference **+0.10 [−0.55, +0.77]**. |
| The fallback sometimes suppresses verified progress | **28/62** dependency F1 runs delivered the generic reply. **6/28** hit max steps versus **7/34** without it. In saved examples even a completed transfer acknowledgment was replaced. These are observational counts. |

**Closing point.** Preserve the verified contribution of advancing the checkpoint. Qualify unsupported claims without hiding confirmed handoffs or the next action. [F1 paired audit](../analysis/V4_F1_PAIRED_AUDIT.csv) · [Read intervals](../analysis/V4_PAIRED_INTERVALS.csv) · [Qualification traces](../analysis/V4_QUALIFICATION_TRIALS.csv) · [Full report results](../../report/RESULTS.md)

Regenerate the PDF and PNG exhibits from the repository root.

```sh
MPLCONFIGDIR=/tmp/cs329z-matplotlib python -m scripts.plot_final_talk_assets
```
