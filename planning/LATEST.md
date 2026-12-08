# December 8 · Scoped retail replay and frontier timing pilot

**Retail remains held.** Frozen candidate `868dc93a8124b0a1e6e42c27a044922df6f5295f` passed **135 tests**, reproduced **1,984 v3 trajectories and 1,098 structured checks** without model calls, and corrects the named multi-order and catalog examples. The replay exposed two false MISMATCHes in a mixed return/exchange request and one remaining out-of-scope item reference on that request. The retail rerun and GEPA stayed off. The separately approved **112-run ToolSandbox pilot completed for $3.28 metered under the $8 cap**.

## Retail candidate and gate

The source changes scope order selectors before reference hydration, select item rows explicitly bound to the verified order, and keep genuine cross-order address and payment sources eligible for ordinary reads. The opened record and the write target are checked against each other. Authorization remains a separate input from the recorded confirmation. The option comparison uses unique catalog values, including a bare negative only when the complete product catalog has a single negative level for that attribute. Unknown or ambiguous descriptions abstain. The earbuds in native 60/42 dependency now match the actual stored variant, and both separate item writes in native 101/42 every-write now match. The cancellation examples in native 38/42 dependency and 55/42 Hermes with reads also match. [Per-arm transitions](analysis/V4_SCOPED_REPLAY.csv) · [Full checkpoints](../outputs/retail_comparison_replay_868dc93/checkpoints.jsonl)

| Gate | Result | Evidence |
| --- | --- | --- |
| 1. Frozen tests | Pass | 135 passed in the immutable Git snapshot, with one upstream deprecation warning. |
| 2. Zero MATCH on adjudicated still-wrong F1/F3 state | Zero in the injected-write check | Zero MATCHes in 143 still-wrong F1 and 132 still-wrong F3 original-write comparisons. This is the injected-state check. Later changed-authority outcomes require dialogue adjudication. |
| 3. Zero new false MISMATCH on correct native writes | **Fail** | Native task 27, seed 42 every-write and seed 43 Hermes with reads, returned the two authorized items. Both extractions also carried the boots the user asked to exchange, so the correct returns were marked MISMATCH. |
| 4. No irrelevant unresolved field causes UNKNOWN | **Fail** | Native task 27 seed 43 Hermes without reads still counts the unresolved original boots reference against the separate return. Native task 32 seed 43 every-write also retains two competing order references where the top-level order ID and the observed target differ in a bundled extraction. Avoid substituting the observed ID for adjudicated authorization in that latter case. |
| 5. Missing-evidence coverage | Pass for the specified read coverage check | The saved-payload pass left 387 UNKNOWN checkpoints with a missing read input. The pinned simulator completed 443 additional ordinary reads, leaving six UNKNOWN checkpoints with missing read inputs. |
| 6. Historical controls bypass the comparator | Pass | Zero v3 structured comparisons in none, auto and trace-only Shepherd, and frozen dispatch regression tests for all three. |
| 7. Correct-native coverage vs. v2 on the same checkpoints | Improved on the previously adjudicated cohort | The 47 prior adjudicated correct native checkpoints were all MATCH under this candidate. The archived v2 comparator, given the same recorded raw intent and checkpoint evidence, gave 41 MATCH, 4 UNKNOWN and 2 MISMATCH. The cohort was previously selected for a MATCH audit, so it cannot establish native-wide non-regression. |

The mixed-operation return needs a separate operation binding within the same order. Select the return rows without treating unresolved replacements as implicit return authorization. The replay makes this more urgent than widening the set of accepted aliases. The previous no-write-ID limitation still applies. No full new adjudication of all 300 new MATCH checkpoints was completed once the confirmed counterexamples stopped the gate. The existing proof and comparisons are scoped to the stated checks. [Prior adjudicated cohort](analysis/V4_NEW_MATCH_AUDIT.csv) · [Comparator and retry regressions](../tests/test_retail_comparison_scope.py)

## Remaining UNKNOWNs

The first structured check per registered native write, or per injected fault write, gives the following counts in **MATCH / MISMATCH / UNKNOWN** order. V3 and both candidate runs use the same recordings and checkpoints. V2 historical counts reflect different trajectories. F2 stays historical for the proposed paid rerun.

| Suite | V2 historical | V3 recorded | Previous candidate `024c550` | Candidate `868dc93`, saved | Candidate `868dc93`, local |
| --- | ---: | ---: | ---: | ---: | ---: |
| Native | 117 / 39 / 38 | 13 / 25 / 153 | 52 / 9 / 130 | 66 / 11 / 114 | **95 / 11 / 85** |
| F1 | 4 / 130 / 7 | 0 / 27 / 114 | 0 / 72 / 69 | 0 / 115 / 26 | **0 / 121 / 20** |
| F2 | 118 / 21 / 33 | 15 / 13 / 134 | 51 / 5 / 106 | 52 / 8 / 102 | **75 / 8 / 79** |
| F3 | 0 / 102 / 7 | 0 / 29 / 96 | 0 / 66 / 59 | 0 / 103 / 22 | **0 / 110 / 15** |

The previous **110/130** native field-resolution UNKNOWNs fell to **51/85**. At the first native check, before versus after, order-reference ambiguity appeared on **31 → 1** writes and extracted-order conflicts on **18 → 1** writes, including **13 → 1** cancellations. These counts are writes with a recorded issue. A write can have several reference issues. On all **230** native comparisons, the archived v2 comparator with the same available inputs gives **168 / 33 / 29** and the candidate gives **114 / 13 / 103**. This is a verdict-distribution comparison. The correctness denominator is the separately adjudicated cohort.

| Reason for first native UNKNOWN | Writes |
| --- | ---: |
| Required fields unresolved | 51 |
| Catalog option value did not map uniquely | 21 |
| Original and replacement variant roles unresolved | 3 |
| Confirmed order unidentified | 3 |
| Payment alias unresolved | 2 |
| Prior item inventory unavailable | 2 |
| Item mapping to order unresolved | 1 |
| Full replacement address unavailable | 1 |
| Confirmed intent unavailable | 1 |

Among first native UNKNOWNs, unsupported references fell from **46 to 15** for item destinations, **32 to 15** across payment destinations and **7 to 1** for address destinations. These are reference issue counts. Ordinary catalog reads can resolve a unique item ID or typed option descriptor, profile reads can resolve explicitly scoped payment aliases, and profile/order reads can ground an address with the matching filters. A remaining role or order ambiguity cannot be resolved by reading an item alone. Some payment references name no supported source or do not distinguish a previous payment from a new one. Address references that point to the target write while asking for the other order remain protected against circular comparison. The six missing-read cases in the local pass are separate from these semantic uncertainty counts.

## Held 930-trial command

The $35 request is still scoped to 930 new native/F1/F3 trials across the five changed arms, paired with the original historical v3 controls. The estimate is $32.22. This command records the candidate and destination for review. **Do not execute against the failed gate.** A future candidate must pass all seven conditions before launch.

```sh
repo="$PWD"
candidate=868dc93a8124b0a1e6e42c27a044922df6f5295f
snapshot="/tmp/cs329z-v4-frozen/$candidate"
out="$repo/outputs/stress_batch_v4_${candidate:0:7}"
(cd "$snapshot" && "$repo/../tau2-bench/.venv/bin/python" -m scripts.run_stress_batch \
  --manifest planning/stress_v4_manifest.json --code-commit "$candidate" \
  --out "$out" --cap 35 --workers 8 --env-file "$repo/.env" --detach)
```

The runner writes a launch receipt and progress file there after an approved launch. Resume with the same manifest, candidate commit and output path. The frozen v3 scores and `b37d93f` scoring files stayed intact. GEPA inference did not run.

## Completed frontier pilot

| Actor | Fault triggers, dependency / turn-end | Executed bad dependency, dependency / turn-end | Mean metered trial cost, dependency / turn-end |
| --- | ---: | ---: | ---: |
| GPT-6.2 Astra | 20 / 20 | **0/28 vs. 20/28** | $0.05005 / $0.05697 |
| GPT-4.1 mini | 26 / 26 | **0/28 vs. 26/28** | $0.00468 / $0.00506 |

The 112 matched Responses trajectories cost **$3.26912** at standard uncached rates. The shared ledger meters **$3.27769** including transport diagnostics and retains **$0.19657** in unconfirmed reservations. The Astra actor reported **648 reasoning tokens**, counted in output and priced at **$0.02592**. The dependency timing advantage persists on this focused frontier-actor sample. Astra triggered fewer assigned faults because it avoided the Wi-Fi write on the holiday cases. Neither model triggered the contact fault. The full result includes per-run costs, native similarity, the one Astra turn-end false claim and paired intervals. No retail frontier blocks were launched. [Pilot analysis and limits](analysis/TOOLSANDBOX_FRONTIER.md) · [Run-level scores and costs](analysis/TOOLSANDBOX_FRONTIER_RUNS.csv)
