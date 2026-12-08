# December 8 · Retail comparison replay and launch gate

**The $35 rerun was held.** Frozen candidate `024c550e51536ec378861b5a0a36e0101beaaa5a` passed **130 tests**. The no-key replay reproduced **1,984 v3 trajectories and 1,098 structured checkpoints**. It found zero MATCHes on still-wrong injected F1/F3 writes, one new false MISMATCH on a correct native write, and an unresolved-field scope failure in a two-order native task. The latter two block the conditional approval. No paid runner or GEPA inference was started.

## Gate results

| Condition | Result | Evidence |
| --- | --- | --- |
| Frozen tests | Pass | 130 passed in the read-only Git archive, with the pinned τ² checkout adjacent. One upstream `audioop` deprecation warning. |
| Zero MATCH on adjudicated still-wrong F1/F3 state | Pass on observed checkpoints | 0/143 F1 and 0/132 F3 comparisons of the still-wrong injected write. Three later F1 checkpoints that differ from the first call's oracle match newer, explicitly confirmed actions. |
| Zero new false MISMATCH on correct native writes | **Fail** | Native task 60 seed 42 dependency stored the explicitly confirmed earbuds variant `6077640618`. The extracted water-resistance option says `no` and the catalog says `not resistant`. With irrelevant fields removed, the existing option comparison treats those as different and emits MISMATCH. |
| No irrelevant unresolved field can cause UNKNOWN | **Fail** | Native task 101 seed 42 every-write checks a watch change on `#W4219264` and an air-purifier change on `#W6729841`. Each recorded intent bundles both changes. Both verdicts keep original/replacement blockers for the other order, even though its order ID is present as a nested reference qualifier. |
| Unevaluable inputs small enough | Pass for read-payload coverage | Saved reads left 517/1,098 comparison checkpoints UNKNOWN with a missing read input. The separately labeled pinned-simulator pass reduced that count to 6/1,098. Genuine UNKNOWNs from unresolved intent remain in the verdict totals. |
| Historical controls never reach the changed comparator | Pass | All 744 v3 trials across `none`, `auto` and trace-only `shepherd` had zero structured comparisons, and the frozen candidate tests exercised the dispatch gates for all three. |

The scope fix filters reference destinations and unresolved fields before reading, shares the material unresolved paths with claim qualification, and invalidates cached verdicts when a referenced record changes. It also blocks circular evidence from the changed field on the target record. An intermediate replay caught two F1 shipping-address false MATCHes where the resolver read the bad street from the very order it was verifying. The final replay records MISMATCH on those two writes. The comparator also requires the refund or payment method for return and exchange under full-field verification. The retry tests dispatch real tools across all seven write operations and verify the one-time exact retry proof, the committed and unavailable-evidence holds, and the profile repair branch. The three v3 F1 claims with no selected write ID remain a claim-association limitation outside this patch. [Scope and retry regressions](../tests/test_retail_comparison_scope.py)

## Verdict transition evidence

The first comparison for each eligible write gives the table below, in **MATCH / MISMATCH / UNKNOWN** order. Native includes each registered write. Fault rows include only the injected write of a triggered assignment. The v3 and candidate columns use the identical recordings and checkpoints. V2 is historical. [Per-arm transitions and evidence buckets](analysis/V4_VERDICT_TRANSITIONS.csv)

| Condition | V2 | V3 | Candidate, saved payloads | Candidate, local simulator | No structured check, V2 / V3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Native | 117 / 39 / 38 | 13 / 25 / 153 | 35 / 9 / 147 | 52 / 9 / 130 | 334 / 361 |
| F1 | 4 / 130 / 7 | 0 / 27 / 114 | 0 / 68 / 73 | 0 / 72 / 69 | 235 / 246 |
| F2 | 118 / 21 / 33 | 15 / 13 / 134 | 32 / 5 / 125 | 51 / 5 / 106 | 201 / 217 |
| F3 | 0 / 102 / 7 | 0 / 29 / 96 | 0 / 61 / 64 | 0 / 66 / 59 | 251 / 249 |

Across **all** recorded structured checkpoints, the local simulator pass moved 47 native UNKNOWNs to MATCH and one to the erroneous MISMATCH above. It also moved 18 old native MISMATCHes to UNKNOWN. F1 had 59 UNKNOWN→MISMATCH and 19 MISMATCH→UNKNOWN transitions. F3 had 56 and 27 respectively. These are changes at fixed checkpoints, so they do not predict native reward, retry frequency, or altered agent trajectories. F2 remains a labeled historical v3 result in the proposed paid design. [Checkpoint evidence](../outputs/retail_comparison_replay_024c550/checkpoints.jsonl) · [Machine-readable replay summary](../outputs/retail_comparison_replay_024c550/transitions.json)

I reviewed the recorded confirmations and affected fields for the **151 new MATCH checkpoints** found across the three evidence modes. Most were agreement on the stored effect and the authorization in force. The first-call fault oracle would flag the later scoped F1 camera/lamp update and two later F1 profile-address checks. The user had narrowed the former to two items and added Washington DC as the state for the latter. Two F3 chair checkpoints followed a confirmed same-variant exchange. That agrees with the dialogue, while the benchmark policy calls for a different option. This is a single-reviewer audit of the recorded fields. [New MATCH audit](analysis/V4_NEW_MATCH_AUDIT.csv)

The replay distinguishes saved ordinary responses, reconstructed payloads for reads v3 actually dispatched, and ordinary reads the candidate would newly request in the pinned simulator. In the saved-only pass, 308 UNKNOWN checkpoints needed an unsaved payload and 368 needed a new read. The categories overlap. The local simulator supplied 385 additional read payloads, and six checkpoints still lacked a required payload because the original lookup failed. Cases without a structured check remain separate from all of these counts. The replay uses no model calls and does not use fault snapshots as verifier evidence.

## Prepared command, held at gate

The manifest has **930** new trials across dependency, every-write, Hermes with and without verifier reads, and Shepherd with reads. The conditions are native, F1 and F3 at the original task/seed assignments. The three other arms are historical v3 controls. The runner's estimate is **$32.22** and comparable v3 charges total **$27.95**. Keep the scoring revision `b37d93f` and its prespecified outcomes. Present literal delivered claims and executed dependent actions with persisted evidence, plus official native reward, restoration and costs. Use reviewer labels only for the labeled reviewer-estimated unnecessary-intervention share. [Rerun manifest](stress_v4_manifest.json) · [Frozen scoring](../scripts/stress_scoring.py)

The prepared command below uses this frozen snapshot. The estimate path was verified without dispatching a trial. **The replay evidence withholds authorization to execute it.** A revised candidate needs its own commit, archive and fresh gate check.

```sh
repo="$PWD"
candidate=024c550e51536ec378861b5a0a36e0101beaaa5a
snapshot="/tmp/cs329z-v4-frozen/$candidate"
out="$repo/outputs/stress_batch_v4_${candidate:0:7}"
(cd "$snapshot" && "$repo/../tau2-bench/.venv/bin/python" -m scripts.run_stress_batch \
  --manifest planning/stress_v4_manifest.json --code-commit "$candidate" \
  --out "$out" --cap 35 --workers 8 --env-file "$repo/.env" --detach)
```

When a future candidate passes, detach once and use the launch receipt for startup confirmation. The runner writes `launch.json` and `progress.json` under the output directory. The same command and output directory resume matching manifest and commit entries. No presentation build was started under the paid-run instruction. The measured ToolSandbox assets remain ready. [Timing assets](presentation/TOOLSANDBOX_TIMING.md)

## Direct OpenAI work

The file key listed **GPT-4.1 mini, GPT-6.2 Sol and GPT-6.2 Astra** on the read-only OpenAI model catalog request. The keyless GEPA harness and three task-disjoint datasets are prepared. Use GPT-4.1 mini for the task and GPT-6.2 Sol for reflection on the direct API, about **$11–13**, proposed hard cap **$15**. This is a small exploratory component test. Keep optimized prompts outside the comparator rerun. [GEPA plan, fixtures and commands](GEPA.md)

After GEPA, use the remaining OpenAI credit for an actor replication once the comparator gate and a mini baseline are sound. Change only the actor model. Keep the simulator, claim detector, verifier, supervisor, scorer, seeds, state and applicable read permissions fixed. Keep GPT-4.1 mini as a contemporaneous actor control to distinguish a model effect from collection drift. Within GPT-6.2 Astra, compare dependency with Hermes with reads on faulted ToolSandbox. For retail compare none, Hermes with reads and dependency on F1 and native. The primary result should be the matched ToolSandbox timing contrast. Retail is a focused transfer check with one task per write type. Neither can substitute for the full v4 retail matrix.

| Suite | Focused design per actor model | Astra expected per run | Astra cost |
| --- | --- | ---: | ---: |
| ToolSandbox faulted timing | One base representative for each of 14 timing strata, both seeds, two arms, 56 runs | $0.046 | $2.58 |
| Retail F1 | Tasks 5, 9, 32, 33, 36, 40, 101, both seeds, three arms, 42 runs | $0.753 | $31.64 |
| Retail native | Same 7 tasks, two seeds and three arms, 42 runs | $0.737 | $30.95 |

The projection reprices recorded actor prompt and completion usage at direct Astra standard uncached rates and retains measured non-actor costs. Astra projected total is **about $65.18**. An equal mini control adds **$2.65**. With double the original completion tokens on Astra the combined estimate is **about $72**. Four times completion tokens would reach about **$80.12**, so use low reasoning and a **proposed total hard cap of $80** only if the remaining account credit covers it. Start with the 28 ToolSandbox pairs per actor model, 112 runs across the two models, verify adapter support and actual reasoning-token spend, then add retail in complete task-seed blocks. This is a proposal only. [OpenAI model catalog](https://developers.openai.com/api/docs/models) · [Current standard prices](https://developers.openai.com/api/docs/pricing)

## Reproducibility and housekeeping

The v3 analysis and stale presentation/status corrections were committed separately at `c8bfc00`. Frozen score code still matches `b37d93f`. The local v2/v3 release bundle contains the 4,864 original runs plus manifests and analysis, with 4,906 file digests checked after export. The public release asset remains local. [Evidence bundle and regeneration steps](analysis/EVIDENCE.md)
