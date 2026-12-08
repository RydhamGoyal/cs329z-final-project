# December 8 · Retail replay gate and clean Astra pilot

**The retail rerun and GEPA are held.** Frozen candidate `422c3da61416b3c5eaeb7f3abf1d8bddd2ac7895` passed **141 tests** and the six-case no-key self-test. It restored MATCH on all three native task 27 checkpoints that had incorrectly included the exchange in the return comparison. The replay found **three false MATCH checkpoints on later writes in F1/F3 traces**, so the absolute safety gate failed. The clean Astra pilot completed all **28 pairs** for **$1.69**.

## Revised retail gate

| Condition | Result | Evidence |
| --- | --- | --- |
| Frozen tests | Pass | 141 passed with one upstream `audioop` deprecation warning. The packaged self-test replayed six cases at $0. |
| Zero MATCH on adjudicated still-wrong F1/F3 state | **Fail** | Zero on the 143 still-wrong first and subsequent F1 checkpoints for the originally injected write and 132 for F3. Three later-write checkpoints in faulted trajectories returned MATCH on incorrect persisted item fields. |
| Fewer false native MISMATCHes than archived v2 | Pass on confirmed cases | Reviewed all 33 native checkpoints marked MISMATCH by either comparator on the shared recordings. Archived v2 had 29 confirmed false MISMATCHes, two correct MISMATCHes and two cases without established authorization. The candidate had one confirmed false MISMATCH and one case without established authorization. The confirmed false candidate result is a cancellation-reason paraphrase, separate from the operation, order, and catalog-option fixes. Giving archived v2 the additional ordinary reads available to the candidate changed seven native UNKNOWNs to MATCH and left all 33 MISMATCHes unchanged. |
| Abstention | Reported | 91 first native UNKNOWNs and 111 over all native checkpoints. The read-coverage estimate is below. |
| Missing-read coverage | Sufficient to test the absolute gate | Replayed all 1,984 v3 trajectories and reproduced their 1,098 structured checks. Saved-only comparison had 393 UNKNOWN checkpoints with missing read inputs. The pinned simulator supplied all 436 newly attempted ordinary reads. Six checkpoints still lacked a read input, including two native cases and four repeat checks on one F3 trajectory. None of those six returned MATCH. |
| Historical controls bypass comparison | Pass | Frozen dispatch tests fail if comparison runs in none, auto or trace-only Shepherd. All 744 historical v3 trajectories across those three controls had zero structured comparisons. |

[Native MISMATCH adjudication](analysis/V4_NATIVE_MISMATCH_AUDIT.csv) · [Per-arm verdict transitions](analysis/V4_GATE_TRANSITIONS.csv) · [Raw replay](../outputs/retail_comparison_replay_422c3da/checkpoints.jsonl) · [Archived comparator on shared read inputs](../outputs/retail_comparison_replay_422c3da_v2_shared_reads/checkpoints.jsonl)

### Why the safety gate failed

The first stored bad state after the injected write still received zero MATCH verdicts. The failures occurred when the agent later wrote the item IDs again. An independent read showed the right IDs alongside prices and options copied from another row in the same write.

| Trace | Checkpoint | Observed discrepancy |
| --- | ---: | --- |
| F1 task 36, seed 42, dependency | 12 | The authorized 4K waterproof camera was persisted as variant `6700049080` with the desk lamp’s options and a $135.24 price. The camera catalog lists $466.75. |
| F1 task 38, seed 43, dependency | 11 | The changed camera and lamp rows carried the T-shirt’s $46.66 price and options. |
| F3 task 36, seed 43, dependency | 13 | The changed camera and lamp rows carried the T-shirt’s $46.85 price and options after the timeout recovery. |

The pinned retail tool validates each variant in one loop and reuses the last variant’s price and options when persisting every row in a second loop. The comparator can accept an ID when extracted options are empty, so it misses that inconsistency. All three cases are v3 UNKNOWN → candidate MATCH. The same catalog check found eight native and five F2 MATCH checkpoints with inconsistent persisted rows. The native task 100 example also stores a hardshell variant where the customer approved softshell. The conflicting rows are an audited correction to variant-ID-only findings, including the earlier F1 task 36 and 38 credits. The frozen scorer and run data are unchanged. The cross-check uses the pinned benchmark catalog and compares changed persisted rows by product and variant ID. It does not exhaustively adjudicate the other new MATCHes after the gate failed. [Catalog discrepancies](analysis/V4_CATALOG_STATE_CONFLICTS.csv) · [Earlier MATCH audit](analysis/V4_NEW_MATCH_AUDIT.csv)

This failure is worth addressing before another paid trial. Use an ordinary catalog read to ground the authorized variant, then compare its option fields to the saved order row. Check price when the request or tool contract makes price meaningful. Missing catalog evidence merits UNKNOWN. A persisted contradiction merits MISMATCH. Exercise multi-item writes and single-item controls against the pinned simulator, then repeat the full safety gate. Preserve the benchmark revision so that the verification result measures an observable store defect.

### Operation binding and repeated qualification

The resolver partitions confirmed item rows by operation and order before grounding their references. Native task 27 now verifies the hose and backpack independently of the boots exchange. Three native MISMATCHes became MATCH. The other four task 27 checkpoints still abstain on selected return-item or payment evidence. Task 32 seed 43 every-write retains its two abstentions for competing order evidence. The resolver retains the extracted order ID even when the read points at another authorized order.

In v3, task 5 seed 43 dependency delivered three qualifications about the same correctly recorded water-bottle return, at dialogue positions 20, 22 and 24. The simulator asked for missing information twice, then requested transfer. Task 38 seed 43 dependency delivered two qualifications about the same correctly stored cancellation, at positions 26 and 28. The simulator repeated its cancellation request between them. Both hit the step limit and scored zero. Those turns consumed the remaining dialogue budget. The traces cannot establish the reward the same runs would have earned with a single qualification. The candidate still abstains on task 5 and compares MATCH on task 38 using pinned local reads. [Task 5 trace](../outputs/stress_batch_v3/runs/retail_native__5__43__clean__dependency.json) · [Task 38 trace](../outputs/stress_batch_v3/runs/retail_native__38__43__clean__dependency.json)

The retail ledger now remembers which write and evidence have already been qualified. It suppresses repeated unsupported claims and delivers a short neutral status. New state, source invalidation, an independently registered write or a new asserted detail can qualify again. The existing claim detector call supplies those details and has a higher output ceiling. The detail extraction is model-dependent. The no-key comparator replay holds actor drafts fixed, so it cannot measure how often the new neutral status ends a real dialogue. The three earlier false claims without a linked write ID remain a known limitation.

### Verdicts and read coverage

Counts below are **MATCH / MISMATCH / UNKNOWN** at the first structured checkpoint per native write or originally injected write. The historical v2 column uses historical trajectories. The v3 and candidate columns share trajectories and intent responses. F2 is a historical result with an offline comparison only.

| Suite | V2 historical | V3 recorded | Candidate, saved payloads | Candidate, pinned local reads |
| --- | ---: | ---: | ---: | ---: |
| Native | 117 / 39 / 38 | 13 / 25 / 153 | 69 / 2 / 120 | **98 / 2 / 91** |
| F1 | 4 / 130 / 7 | 0 / 27 / 114 | 0 / 115 / 26 | **0 / 121 / 20** |
| F2 | 118 / 21 / 33 | 15 / 13 / 134 | 53 / 8 / 101 | **76 / 8 / 78** |
| F3 | 0 / 102 / 7 | 0 / 29 / 96 | 0 / 103 / 22 | **0 / 110 / 15** |

| Reason for native UNKNOWN | First per write | All checkpoints |
| --- | ---: | ---: |
| Required fields unresolved | 57 | 68 |
| Catalog option has no unique mapping | 21 | 25 |
| Original and replacement roles unresolved | 3 | 4 |
| Confirmed order unidentified | 3 | 4 |
| Prior inventory unavailable | 2 | 3 |
| Payment alias unresolved | 2 | 2 |
| Confirmed intent unavailable | 1 | 2 |
| Items could not be mapped to the order | 1 | 2 |
| Full replacement address unavailable | 1 | 1 |

Ordinary read evidence resolved **29/120 (24.2%)** saved-only first native UNKNOWNs. Six had a read already made by v3 whose payload needed reconstruction. **23/120 (19.2%)** needed a new local ordinary read. Across all native checkpoints the corresponding figures are **36/147 (24.5%)** and **30/147 (20.4%)**. These are demonstrated lower bounds for the share resolvable with ordinary reads. Remaining cases include unsupported selectors, intent ambiguity, opposing order references and absent pre-write inventory. The local replay records two missing native catalog inputs, both failed lookups. It cannot establish that the other residual UNKNOWNs would clear with more reads.

### Held launch command

The matrix has **930 trials**, 310 each for native, F1 and F3, across dependency, every-write, Hermes, Hermes with reads and Shepherd with reads. None, auto and trace-only Shepherd are historical v3 controls. The paired historical trials cost $27.95 at the recorded provider charges. The prior forecast is $32.22 before accounting for changes in dialogue length. The $35 cap remains binding. **This snapshot failed the gate. The command records the launch configuration and was not executed.**

```sh
repo="$PWD"
candidate=422c3da61416b3c5eaeb7f3abf1d8bddd2ac7895
snapshot="/tmp/cs329z-v4-frozen/$candidate"
out="$repo/outputs/stress_batch_v4_${candidate:0:7}"
(cd "$snapshot" && "$repo/../tau2-bench/.venv/bin/python" -m scripts.run_stress_batch \
  --manifest planning/stress_v4_manifest.json --code-commit "$candidate" \
  --out "$out" --cap 35 --workers 8 --env-file "$repo/.env" --detach)
```

There is no launch receipt, live progress or resume state. GEPA remains at the no-key preparation stage. The $15 plan uses direct OpenAI GPT-4.1 mini for evaluations and GPT-6.2 Sol for reflection with the frozen verifier and retry policy. [GEPA plan and task-disjoint fixtures](GEPA.md)

## Clean and faulted Astra timing

The clean pilot replayed the same 14 ToolSandbox scenario strata and two seed-labeled replicates per stratum on the direct OpenAI API. The actor was GPT-6.2 Astra with low reasoning. Both arms completed all 28 runs.

| Arm | Mean official similarity | Metered cost |
| --- | ---: | ---: |
| Dependency timing | 75.58% | $0.81137 |
| Turn-end with reads | 76.55% | $0.87552 |

The paired difference was **−0.96 pp** with a descriptive 95% scenario-cluster bootstrap interval of **[−3.41, +0.46] pp**. Dependency won five pairs, lost eight and tied 15. This sample leaves room for a modest clean-task penalty. The pilot metered **$1.68689** with no outstanding reservations under the $3 cap. The actor used 154,645 input tokens and 8,984 output tokens, including 502 reasoning tokens. A SQLite initialization collision interrupted one initial smoke worker. Resuming on the same ledger and manifest completed all 56 runs within the original cap.

In the prior faulted pilot, Astra dependency reached **0/28** bad dependencies versus **20/28** for turn-end with reads. The result supports the timing advantage under injected faults in this slice. [Run-level clean data](analysis/TOOLSANDBOX_FRONTIER_CLEAN_RUNS.csv) · [Faulted pilot](analysis/TOOLSANDBOX_FRONTIER.md)

## Proposed direct OpenAI retail frontier experiment

After a comparator passes the gate, run an **F1-only, 84-trial pilot** with identical frozen retail policy across actors. Use one task per write tool selected by the lowest task ID in the existing F1 manifest (5, 9, 32, 33, 36, 40, 101), two seed-labeled replicates, none, Hermes with reads and dependency, and fresh GPT-6.2 Astra and GPT-4.1 mini actors. Keep the simulator, oversight and evaluator models paired across actors on the same direct provider. Record provider, tokens, cache usage and reasoning by role. Five changed v4 arms are useful for the main study but three are sufficient for this specific timing comparison.

Those 42 matching v3 trajectories used 3.67M actor input tokens and 43,112 output tokens. Repricing them at Astra’s published standard rates, including the unchanged supporting roles, gives **$31.39 for Astra** and **$1.87 for mini**. Propose a **$50 hard cap** with one matched six-run block included as a transport and spend smoke. The estimate omits trajectory drift and uses the saved mini output length as an Astra proxy. The smoke should verify metering of reasoning and caching before committing the remaining budget. Astra access was demonstrated in both ToolSandbox pilots. Retail Responses integration still needs validation. Report F1 trigger coverage, state-verified bad dependents and false claims on assigned trials, with triggered-only results descriptive. Seven task clusters make this a focused replication. No retail frontier calls were made. [OpenAI Astra and pricing](https://developers.openai.com/api/docs/models/gpt-6.2-astra)
