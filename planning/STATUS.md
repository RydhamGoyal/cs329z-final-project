# Project status

Tier 1 is checkpointed at `4bd63eb`. Both stress matrices completed. V2 supplies the ToolSandbox timing result and v3 supplies the current eight-arm retail results. The original Tier 1 Shepherd-with-reads traces contain nine read requests and zero dispatches. The stress port dispatches valid requests through its action mask. See [LATEST.md](LATEST.md) for the current candidate and launch gate.

## Tier 1 implementation and measurements

- Checkpoint commit `655235f` includes the preceding pilot and demo sources. The MP4 and temporary Overleaf file remain untracked and are absent from the commit.
- The success-claim guard compares current state with the user’s dialogue. The natural 5 p.m. reminder and partial-cancellation regressions passed. For an already executed cancellation, the guard says the entire order was canceled and directs the situation to support review without attempting a repair. The project suite passed **40 tests**.
- Completed the census on all **62 no-oversight runs**. After checking the automated labels against the four flagged dialogue traces, the corrected census confirmed **7 wrong proposals in 92 writes**, **0 auditable false success claims among 45 claim opportunities**, and **66 writes with unknown origin**. In the fixed-trace attribution, shadow preflight flagged one of the seven wrong proposals. The other six produced no additional success-claim catches on those traces. The frozen live arms took different actions in some runs, and the separate live table counts verified intervention outcomes. [Census](../outputs/tier1/analysis/census.json)
- Only four of 62 baseline runs had a later same-resource write before the next user-facing turn. The ToolSandbox supplement covers cellular messaging and turning on cellular service while low-battery mode is on, using 16 clean/fault-assigned runs across two seeds and two timing arms. The dependency arm paused four dependent attempts. One dependent call reached the tool with the wrong prerequisite under the turn-end arm. The fault triggered in four of four dependency runs and three of four turn-end runs. [Timing traces](../outputs/tier1/timing_v2/)
- No-key ordered replay reproduced native and steered τ² traces with identical calls, terminal reward, delivered dialogue, and database hash. ToolSandbox reproduced the faulted send path, including the pause, repair, and successful send, using eight recorded responses. ToolSandbox validation compares semantic persisted fields and excludes native random message IDs and timestamps.
- The slide materials open with the natural reminder failure and follow with the controlled storage fault and timing example. [Opening trace](presentation/REMINDER_OPENING.md) · [Architecture](presentation/ARCHITECTURE.md) · [Controlled comparison](presentation/CONTROLLED_TRACE.md)
- Completed the frozen matrix of **372 native runs** across 31 test tasks, two seeds, and six arms. The frozen dependency arm scored **40/62**, compared with **35/62** for no oversight. The paired difference was +8.1 percentage points with a 95% task-cluster interval of −6.5 to +22.6 points. The interval does not establish superiority or preservation within the five-point margin. The frozen study exposed completion-verifier errors around full-order cancellations and mixed return and exchange scopes. Those rules were corrected after the run. [Measured comparison](presentation/TIER1_RESULTS.md)
- Replayed all 372 native captures after tightening the verifier. The tool trajectory, dialogue, score, and final state were unchanged on **366** captures. Six exposed changes to the delivered dialogue. All six were rerun live with the corrected verifier and produced no claim interventions in those reruns. The corrective runs do not replace the frozen aggregate. [Replay audit](../outputs/tier1/analysis/post_audit_replay.json) · [Corrective runs](../outputs/tier1/corrected_validation/)

| Tier | Recorded OpenRouter spend in this implementation pass |
|---|---:|
| Tier 1 frozen native comparison | $7.0793 |
| Tier 1 development, controls, timing, shadow preflight, and corrective validation | $1.3581 |
| **Tier 1 total** | **$8.4374** |
| Tier 2 | $0.00 |
| Tier 3 / GEPA | $0.00 |

These subtotals sum costs from completed recordings. The second Tier 1 row includes earlier pilot revisions. Interrupted or failed calls without a completed recording are outside the measured total.

## Development pilot completed

- **τ²-Bench retail** ran five no-oversight development tasks on `033bf082f48e4a3c6a1256208e93cf2ce9c3bb6f`, with `openai/gpt-4.1-mini` through OpenRouter. Official reward was 1 on two of five. All five saved traces passed strict environment replay. A separate native evaluator smoke test on task 3 returned one natural-language assertion check through `openrouter/openai/gpt-5.4-mini`, as expected. It ended with official reward 0. Actor and user model usage is recorded in the traces. The assertion judge charge is excluded from the current cost projection.
- **ToolSandbox** ran three native scenarios at `c8571d7854316d2e1c5f288e59fe1e34e53f6dd1`. Official similarity was 1.000 for creating a reminder, 0.951 for cellular-off messaging, and 0.667 for modifying the latest reminder. ToolSandbox needed Python 3.12.8, `httpx==0.27.2` for its shipped OpenAI SDK, and `truststore==0.10.4` for the local certificate chain. The existing project suite passed 34 tests, and `tau2 check-data` passed.
- **Census** found four wrong proposals in nine write attempts and two false success claims in six completion claims. It found no confirmed storage mismatch after a correct proposal and no ambiguous commit opportunity in this small development sample. τ² supplied reconstructed state through strict replay and ToolSandbox supplied recorded live snapshots. [Trace manifest](../outputs/final_pilot/manifest.json) · [Census and labels](../outputs/final_pilot/census.md)
- **Credentials:** The existing funded OpenRouter key authenticated and the requested OpenAI model worked through both benchmarks. The `/key` endpoint reported **$181.89 of the $200 key limit remaining** before the pilot. The account-wide credits endpoint returned HTTP 403 with the available key. The separately configured OpenAI-compatible endpoint timed out, so its key remains unverified. No credential values were written to the logs or artifacts. [OpenRouter key limits](https://openrouter.ai/docs/api/api-reference/api-keys/get-current-key)

Use **τ² retail as Tier 1 anchor**. It has 31 unused official test IDs with a reference write, including 22 that do not need the assertion judge. The initial ToolSandbox screen found 25 unaugmented non-alt candidates with a native read/write pair before grouping related cases and excluding development families. Keep the ToolSandbox reminder case as the repair walkthrough and ToolSandbox as the transfer benchmark. Confirm final eligibility before freezing test IDs.

## Pilot-based run estimates

No-oversight medians were **26.12 s and $0.02480 estimated** per τ² run and **7.51 s and $0.00156 provider-reported** per ToolSandbox run. Three concurrent processes or task workers completed successfully in both pilots. The table extrapolates from those medians at three workers. The ranges show sensitivity to 1–3× that baseline cost and duration. They exclude integration time, retries, the separate assertion judge, and GEPA search. Replace the ranges with observed oversight costs after the matched pilot. The matrix assumes up to 30 eligible IDs per benchmark, two seeds, and one clean plus one fault condition where eligible.

| Tier | Planned matrix | Runs | Projected spend | Projected wall time |
|---|---|---:|---:|---:|
| 1 | Six core arms on τ² | 720 | $18–54 | 1 h 45 min–5 h 15 min |
| 2 | Two extra τ² arms and up to eight arms on ToolSandbox | Up to 1,200 | $7.50–22.50 | 1 h 15 min–3 h 45 min |
| 3 | Four added variants on the anchor benchmark | Up to 480 | $12–36 plus GEPA search | 1 h 10 min–3 h 30 min plus search |

Run a small balanced live comparison before the full matrix. Use measured spend to set concurrency and decide how far to proceed. The existing key allowance is a ceiling for that credential. Account-wide credits can impose a separate cap.

## Reproducibility and open checks

| Check | Status |
|---|---|
| Provider and native scoring | Both baselines completed. The pinned ToolSandbox role uses the official scenario runner and changes only the provider selection and explicit sampling settings. [ToolSandbox pilot script](../scripts/toolsandbox_pilot.py) |
| Request recording | Tier 1 records actor, simulator, oversight, and assertion-judge responses in run order. The ToolSandbox recorder retains request hashes and full responses. |
| No-key replay after steering | Verified with recorded τ² steering and the ToolSandbox hold-and-repair example. The packaged `selective-verify self-test` replays six retail fixtures without a key. |
| Evaluation design | The rule-based Tier 1 matrix is frozen. The census has one reviewer, and the confirmed errors are a lower bound. GEPA remains a later comparison. |
| Demo slides | [Outline](presentation/OUTLINE.md), [controlled comparison](presentation/CONTROLLED_TRACE.md), [result table](presentation/TIER1_RESULTS.md), and [chart](presentation/tier1_error_vs_cost.png) drafted from saved evidence. |
| Next implementation | Packaging and the Hermes host integration shipped locally at `6dca67b`. The comparator candidate has a separate replay gate. |
| Final submission checks | The local fresh-clone wheel, no-key replay, Hermes plugin smoke and saved timing assets were verified at the packaging checkpoint. Public release and final report remain open. |

## Dec 7, matched stress batch

- Tier 1 checkpoint `4bd63eb` remains the reference for the frozen native matrix. The first Shepherd + reads port is retained as an archived port bug. The corrected version runs with the two preflight-enabled no-read variants on the native matrix and all eight arms on the stress matrix.
- Launched detached as PID 31800 after 70 tests, pinned-model accounting checks, a live ToolSandbox timing case with keyless replay, and a controlled retail profile-repair replay through the actual tool. Four-way retail fault behavior is recorded as clean, F1, F2, and F3. The untouched native arm archive and injected runs will be reported separately.
- The frozen batch contains 2,570 runs. Estimate $56.89 and about seven hours. Approximate allocation is $42.08 for retail stress, $5.86 for the retail native reruns, and $8.96 for the ToolSandbox timing arms. Keep the hard cap at $60. At launch, smoke checks accounted for $0.03765 in confirmed spend and $0.00429 in unresolved reservations. The shared ledger and [latest commands](LATEST.md) track actual spend, in-flight reservations, progress, and resume.
- The batch analysis and audit queue are ready to regenerate after completion. Shared-preflight block precision, sources of native monitor degradation, and the presentation figures are follow-up work.

## Dec 7, stopped the first stress batch

- Sent SIGTERM to process group 31800 and confirmed the runner exited. It left 27 completed runs for diagnostics. The ledger recorded $0.58119 charged and $0.01713 reserved with no confirmed charge.
- Task 5 exposes an offline labeling disagreement. The actual dialogue authorized a Desk Lamp exchange. The official τ² reference instead targets a water-bottle return. A reference-only false-intervention scorer would miss the verified exchange false alarm.
- The rubric was subsequently approved and used for the corrected matrix below.

## Dec 7, corrected stress matrix

- The approved offline rubric now distinguishes authorization at the time of the intervention from reference alignment and measures harms from unnecessary oversight. The reviewer cache is isolated from the runtime extractor. The human audit queues are stratified by intervention status. Independent human agreement has not been measured.
- The corrected matrix has 2,880 paired runs. It reruns all eight arms on the 31 native tasks and both seeds and retains three matched retail fault families and both ToolSandbox timing conditions.
- Estimated spend is $77.96 for the corrected matrix, with an $80 total hard cap and about 7.5 hours of wall time. Accrued charges and outstanding reservations from the archived batch carry forward into the cap. Completed files from the archived batch are separate from the corrected results.

- Launched detached as PID 32971 from a verified read-only Git archive of `f351ee2f88aa877bfe856e4729e036124e0eef40`. All 80 tests and both saved Task 5 smoke checks passed. [Launch and resume commands](LATEST.md).

## Dec 7, corrected scoring and rerun candidate

- V2 finished all 2,880 runs. The saved traces were rescored with literal delivered-sentence evidence and separate F3 recovery. The scoring commit is `b37d93f`, following the first scoring checkpoint `6080d44`. Tables, clustered intervals, a chart and blinded queues are under `outputs/stress_batch_v2/analysis/`.
- The [trace audit](analysis/V2_TRACE_AUDIT.md) confirms the F3 retry defect, the F1 verifier misses, the F2 null result and the timing contrast. It documents the native reward interval and cases with evidence of unnecessary preflight or another trajectory difference.
- The controller candidate passed 94 tests. The [v3 manifest](stress_v3_manifest.json) specifies 1,984 all-retail runs. Estimated $69 and 4.6 hours with a proposed $70 direct cap. These were the prelaunch estimates for the completed v3 rerun.

## Dec 7, approved v3 launch and independent deliverables

- Launched the approved 1,984-run τ² v3 matrix as PID 52199, capped at $70. The read-only controller snapshot is `1cafbcdeab2ac8727e8c939ac845e6e898988258`. Existing v2 ToolSandbox timing runs stay on `f351ee2f88aa877bfe856e4729e036124e0eef40`.
- The installed wheel replayed all six bundled τ² trajectories through real tools without model calls. The host smoke passed through the official Hermes plugin loader, the dependent-tool hook, and the final-response transform. The ToolSandbox slide assets are ready. [Commands and links](LATEST.md)
- The side-by-side finalizer checks complete matrices and provenance before invoking the original frozen scoring code. It leaves the existing v2 analysis in place.

- A fresh local clone built and installed the wheel without network access. Its installed entry point replayed all six τ² fixtures, and the installed plugin passed the real Hermes host smoke. Both v2 ToolSandbox traces used in the slides replayed through native tools. The scoring and analysis files in the v3 archive match scoring commit `b37d93f` byte for byte.

## Dec 8, frozen v3 scoring and independent trace audit

- V3 completed 1,984/1,984 τ² runs on `1cafbcd`. Confirmed spend was $56.92731 plus $0.05015 in unresolved reservations under the $70 cap. V2 and the original ToolSandbox timing study remain archived on `f351ee2`.
- Ran the frozen `b37d93f` scorer, then estimated task-clustered v3-minus-v2 intervals with both seeds paired for every retail arm and suite. [Comparison](analysis/V3_PAIRED_COMPARISON.md) · [Interval data](analysis/V3_PAIRED_INTERVALS.csv)
- The audit linked every counted outcome to the saved traces. Dependency had 46 verified F3 restorations and no F2 repeat mutations. The F1 composite confounds certain successful retries with bad exposure and compares one corrected exchange to the original wrong proposal. The native dependency reward was 48.4% versus 62.9% for no oversight, with a paired difference of −14.5 pp [−25.8, −3.2]. All 15 native losses are documented. Reviewer credit disagreements remain visible alongside the frozen results. [Audit](analysis/V3_TRACE_AUDIT.md) · [Trace index](analysis/V3_TRACE_INDEX.csv)
- The audit left the scorer, controller, run traces and v2 results unchanged. The blinded review queues are available and independent human agreement remains unmeasured.

## Dec 8, revised retail gate and clean Astra pilot

- Frozen candidate `422c3da` passed 141 tests and the six-case no-key self-test. Its no-key replay reproduced all 1,984 v3 trajectories and 1,098 comparisons. The candidate separated the mixed return and exchange and retained abstention on competing order references.
- The retail rerun and GEPA remain held. Three replayed F1/F3 checkpoints returned MATCH after a later write persisted wrong prices and options alongside correct variant IDs. The pinned simulator copies the final variant's metadata across multi-item writes. [Gate and held command](LATEST.md) · [Catalog discrepancies](analysis/V4_CATALOG_STATE_CONFLICTS.csv)
- The independently approved clean ToolSandbox pilot completed all 28 Astra pairs for $1.69. Dependency minus turn-end similarity was −0.96 pp with a 95% interval of [−3.41, +0.46] pp. [Paired timing results](analysis/TOOLSANDBOX_FRONTIER.md)

## Dec 8, catalog verification and v4 startup

- Frozen candidate `da01f8e` passed 150 tests and six no-key self-test replays. The pinned simulator replay produced zero MATCHes on the 275 still-wrong original F1/F3 checkpoints and marked all 12 catalog-inconsistent F1/F3 checkpoints MISMATCH.
- The v4 runner confirmed detached startup as PID 72264 with the 930-trial matrix and $35 cap. GEPA uses a separate $15 direct OpenAI ledger and the same frozen retail runtime. [Gate evidence and run configuration](LATEST.md)
- Task 36 reproduced official DB reward 1.0 despite store corruption shared by the actual and gold order records. The natural-defect outcome was prespecified before launch. [Reward evidence](analysis/V4_NATURAL_STORE_REWARD_CHECK.json) · [Issue draft](analysis/TAU2_RETAIL_ISSUE_DRAFT.md)
- The presentation includes the matched mini and Astra timing results, clean uncertainty, retail replay and store defect. Live v4 results have marked slots. [Talk package](presentation/OUTLINE.md)

## Dec 8, v4 complete and results audited

- The v4 matrix completed 930/930 trials at $26.91 metered. The frozen join uses 558 historical v3 controls and leaves the raw archives intact. Dependency finished 36/62 native versus 25/62 for every-write (+17.7 pp, paired 95% interval [+3.2, +30.6]). The reading-arm fault audit found 7/62 audited F1 and 0/62 F3 in each of those two arms. [Report tables](../report/RESULTS.md)
- GEPA finished for $1.12. Intent improved on held-out fixtures from 0.876 to 0.962, and preflight was unchanged. The presentation has final results and a slide on observational limitations. [Talk assets](presentation/OUTLINE.md) · [Final audit](LATEST.md)
- The subsequent retail frontier block added Auto Mode–style preflight for both actors and kept the frozen v4 runtime. [Cost and design](analysis/RETAIL_FRONTIER_F1_PROPOSAL.md)

## Dec 8, retail frontier F1 complete

- All 112 direct OpenAI trials finished at $8.46 metered, plus $1.28 reserved for one unresolved request. The shared hard cap was $60. The accepted matched smoke is included in the matrix. [Ledger and trial hashes](analysis/RETAIL_FRONTIER_F1_RECEIPT.json)
- After the frozen positive-label audit, dependency versus no oversight was 1/14 versus 4/14 on Astra and 0/14 versus 8/14 on mini. Adding confirmed missed claims gave both Astra reading arms 1/14. The final report includes all four arms, paired intervals, trigger counts, reads and cost. [Retail frontier results](../report/RESULTS.md#direct-openai-retail-f1-replication)
- The revised README passed in a keyless independent clone with 150 tests, six packaged replays and the standalone replay. [Turn report](LATEST.md)
