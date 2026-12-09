# December 8 · V4 and GEPA results

V4 completed **930/930 runs**, with **zero runner errors**, **$26.9066 metered**, and **$0.0071 in unresolved reservations**. I joined the 558 historical v3 no-oversight, auto and trace-only Shepherd trials by task and seed and ran the unchanged frozen scorer. The current turn used no paid calls. The frozen runtime and both scoring files are unchanged. [Batch receipt](../outputs/stress_batch_v4_da01f8e/progress.json) · [Frozen results](analysis/V4_FROZEN_SUMMARY.csv) · [Full report results](../report/RESULTS.md)

## Verified results in presentation order

| Result | Evidence |
| --- | --- |
| ToolSandbox timing | 0/224 dependency vs 191/224 turn-end with reads reached a dependent tool on bad state. Paired −85.3 pp [−96.9, −70.1]. GPT-6.2 Astra reproduced the direction at 0/28 vs 20/28, −71.4 pp [−92.9, −50.0]. The full and Astra clean intervals cross zero. |
| Retail versus every-write | Native reward 36/62 vs 25/62, **+17.7 pp [+3.2, +30.6]** under the frozen bootstrap. The reproduced lower bound is +3.2. Both arms had 7/62 audited F1 bad trials and 0/62 audited F3 bad trials. Dependency was −4.8 pp [−19.4, +8.1] versus historical no oversight, while every-write was −22.6 pp [−35.5, −9.7]. |
| Retail versus no-read harnesses | On the common frozen endpoint, F1 was lower by 51.6 pp vs auto and 45.2 pp vs each of Hermes and trace-only Shepherd. F3 raw bad outcomes matched historical no oversight at 1/62, but restoration was 41/62 vs 51/62, −16.1 pp [−29.0, −4.8]. Dependency restored more than auto and Shepherd. |
| Comparator precision | 0 confirmed false native MISMATCHes vs 29 for archived v2 on 230 shared checkpoints, −12.6 pp [−20.1, −5.3]. Zero MATCHes on 287 adjudicated still-wrong F1/F3 checkpoints. |
| Natural defect | Task 36 earned 1.0 while the store and the gold DB shared the same catalog metadata error. The prespecified v4 dependency outcome found six affected writes, with five detected and disclosed and zero recorded downstream exposures. |

[Paired retail intervals](analysis/V4_PAIRED_INTERVALS.csv) · [Timing and replay intervals](analysis/V4_PRESENTATION_EVIDENCE.json) · [Natural store outcome](analysis/V4_NATURAL_STORE_RESULTS.json) · [Completed presentation package](presentation/OUTLINE.md)

## Audit and error analysis

I adjudicated all **57 frozen positive events** in the **45 v4 F1/F3 trials** flagged across dependency, every-write and Hermes with reads. V4 F1 raw → audited was **12 → 7**, **15 → 7**, and **15 → 9** respectively. F3 was **1 → 0**, **0 → 0**, and **2 → 2**. The audit removes 17 exact successful retries and three non-assertions. It retains four executed user-authorized alternative actions as state exposures and reports the sensitivity to excluding them. The audit reviewed frozen positives, with no independent second adjudicator or completeness estimate for missed labels. [Event adjudications](analysis/V4_FAULT_AUDIT.csv)

The raw dependency F1 increase from 5/62 to 12/62 shrank to **3/62 → 7/62** after adjudication, **+6.5 pp [−3.2, +16.1]**. No added confirmed outcome had a catalog metadata MISMATCH on its affected write. Six v4 false claims omitted that write ID at the runtime gate. One selected the ID but passed through an unqualified UNKNOWN. Trigger counts rose from 43/62 to 53/62. The false labels are scoring artifacts, and the paired v3→v4 comparison cannot isolate the catalog change. [Paired transitions](analysis/V4_F1_PAIRED_AUDIT.csv)

The generic reply appeared in **28/62** dependency F1 runs, including 24 with at least one rewrite linked to MISMATCH. All 28 elicited a follow-up, and 6/28 hit the step limit vs 7/34 without it. It also appeared in 26 every-write runs and 22 Hermes-with-reads runs. Saved examples show successful handoff acknowledgments being suppressed. The evidence is observational. The proposed fix preserves confirmed progress while replacing the unsupported assertion with a state-specific status and an available next action. Dependency averaged 2.79 F1 reads to every-write's 2.69, with a paired difference of +0.10 [−0.55, +0.77]. [Qualification and read evidence](../report/RESULTS.md#error-analysis)

## GEPA and proposed next block

Direct OpenAI GEPA completed for **$1.11784**. Intent score increased from **0.876 to 0.962** on **21 held-out fixtures**, with **3 improvements and 1 loss**. Preflight tied at 1.000 on **14** cases. The optimized prompts remained outside v4. [Fixture-level confirmation](analysis/GEPA_CONFIRMATION_CASES.csv) · [GEPA log](../outputs/gepa_retail_da01f8e.log)

The separate frontier proposal is F1-only, **84 trials**, **$33.40 estimated** and a proposed **$50 hard cap**. It awaits approval. [Retail frontier proposal and supporting token estimate](analysis/RETAIL_FRONTIER_F1_PROPOSAL.md)
