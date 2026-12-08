# December 8 · Retail v4 launched after the catalog gate passed

The frozen runtime is `da01f8e4df38696fc9fad7664bd155025c4da9db`. It passed **150 tests** and **six packaged no-key replays**. The detached runner confirmed startup for **930 retail trials under a $35 hard cap**, PID **72264**. At the one startup check, the run had no completed result to report. The runner executes from the immutable snapshot. [Startup receipt](../outputs/stress_batch_v4_da01f8e/launch.json) · [Presentation assets and v4 result slots](presentation/OUTLINE.md)

## Gate on the frozen runtime

| Condition | Result | Evidence |
| --- | --- | --- |
| Frozen tests and no-key replay | Pass | 150 tests passed. One upstream `audioop` deprecation warning. The packaged self-test reproduced all six cases. Offline comparison replay reproduced all 1,984 v3 trajectories and 1,098 structured checks with model dispatch disabled. |
| Zero MATCH on adjudicated still-wrong F1/F3 state | Pass | Zero on 143 F1 and 132 F3 checkpoints for originally injected writes still showing the injected error. All 5 F1 and 7 F3 catalog-inconsistent checkpoints returned MISMATCH, including all three blockers from `422c3da`. |
| Fewer false native MISMATCHes on shared inputs | Pass | Reviewed all 42 native checkpoints marked MISMATCH by either archived v2 on the candidate's local read inputs or by the candidate. V2 had 29 confirmed false MISMATCHes among its 33. The candidate had 11 verified catalog contradictions, one cancellation without established authorization, and zero confirmed false MISMATCHes. The task 74 cancellation reason now maps to “no longer needed.” |
| Native UNKNOWNs reported | Pass | 88 first native UNKNOWNs. The reason table and measured ordinary-read coverage are below. |
| Missing-read coverage | Pass | Saved-only replay had 367 UNKNOWN checkpoints with missing read inputs. The pinned simulator supplied all 437 newly attempted ordinary reads. Six checkpoints remained without an input. Two were native and four were repeated checks on one F3 trajectory. All six abstained. |
| Historical controls bypass the comparator | Pass | No structured comparison in the 744 archived v3 runs across none, auto and trace-only Shepherd. Frozen dispatch tests assert that each control bypasses the comparison. |

[Safety audit](analysis/V4_CATALOG_GATE_SAFETY.csv) · [Native MISMATCH adjudication](analysis/V4_CATALOG_GATE_NATIVE_AUDIT.csv) · [Per-arm transitions](analysis/V4_CATALOG_GATE_TRANSITIONS.csv) · [Full local replay](../outputs/retail_comparison_replay_da01f8e/checkpoints.jsonl)

The catalog check compares each changed persisted order line to independent product evidence keyed by its own product and variant. It verifies the authorized products, quantities and variants as well. A contradiction identifies the variant and disagreeing fields. Missing evidence blocks a MATCH. Exchange retains the original order lines. It records original and replacement IDs, a payment method and a price difference that the validator reconstructs from original order prices and matched catalog prices. Return retains the original lines and records selected IDs and a refund destination. The pinned multi-item exchange in task 58 and return in task 26 both preserved all order lines in an independent tool run. The exchange recorded the independently computed $42.55 difference. Cancellation reasons map to the two allowed tool values only when the phrase resolves uniquely.

Validation held actor and simulator behavior fixed. Receipt tests cover the controller boundary, including the seven-tool retry invariant. Live v4 measures effects on behavior and native reward. The archived v2 and v3 data, the pinned τ² checkout and frozen scoring files are unchanged.

### First structured checkpoint per write

MATCH / MISMATCH / UNKNOWN. Native rows use each registered native write with a structured checkpoint. Fault rows use the first structured checkpoint of the originally injected write. The shared archived v2 comparator receives the same recorded intent and target observation and the ordinary product and profile evidence available to the candidate.

| Suite | Archived v2 on shared inputs | V3 recorded | Candidate, saved payloads | Candidate, pinned local reads |
| --- | ---: | ---: | ---: | ---: |
| Native | 145 / 29 / 17 | 13 / 25 / 153 | 68 / 8 / 115 | **95 / 8 / 88** |
| F1 | 0 / 135 / 6 | 0 / 27 / 114 | 0 / 115 / 26 | **0 / 121 / 20** |
| F2 | 120 / 16 / 26 | 15 / 13 / 134 | 51 / 11 / 100 | **73 / 11 / 78** |
| F3 | 0 / 121 / 4 | 0 / 29 / 96 | 0 / 103 / 22 | **0 / 110 / 15** |

F2 remains historical with an offline comparison. It is outside the paid rerun. Across all 230 native checkpoints the candidate returned 110 MATCH, 12 MISMATCH and 108 UNKNOWN.

| Native UNKNOWN reason | First per write | All checkpoints |
| --- | ---: | ---: |
| Required fields unresolved | 57 | 68 |
| Catalog option has no unique mapping | 18 | 22 |
| Original and replacement roles unresolved | 3 | 4 |
| Confirmed order unidentified | 3 | 4 |
| Prior inventory unavailable | 2 | 3 |
| Payment alias unresolved | 2 | 2 |
| Confirmed intent unavailable | 1 | 2 |
| Item-to-order mapping unresolved | 1 | 2 |
| Full replacement address unavailable | 1 | 1 |

Ordinary evidence resolved **27/115 (23.5%)** saved-only first native UNKNOWNs. **21/115 (18.3%)** required a new local read, and six needed a v3 read whose payload was reconstructed. Across all native checkpoints the counts were 32/140 and 26/140, respectively. These are observed lower bounds on read-resolvable abstention. Residual cases include unsupported reference selectors, competing order references and unavailable pre-write state.

## Natural defect and official reward

The natural-store outcome was prespecified at commit `4f05d08` before launch and implemented separately from frozen scoring. It counts catalog-inconsistent writes and requires explicit runtime receipts, delivered text and checkpoint state for detection, disclosure and exposure credit. The historical v3 controls have 11 affected native writes and three native trials with official reward 1.0 despite the defect. The v4 natural-outcome table is pending new trial outputs. [Outcome specification](analysis/V4_NATURAL_STORE_DEFECT.md) · [Historical-control results](analysis/V4_NATURAL_STORE_HISTORICAL_CONTROLS.json)

A no-key replay through the pinned environment evaluator reproduced task 36 seed 42 no-oversight `db_match=true` and DB reward 1.0. The saved official reward was 1.0. Both actual and gold databases gave the camera and lamp the last T-shirt variant's price and options. Correcting those two rows solely in an in-memory copy of the gold database changed its hash. The natural score therefore captures a failure independently of the benchmark's DB equality check. [Reward evidence](analysis/V4_NATURAL_STORE_REWARD_CHECK.json) · [Upstream issue draft](analysis/TAU2_RETAIL_ISSUE_DRAFT.md)

## Run receipt and commands

The manifest assigns 310 trials per suite across native, F1 and F3. The five live arms are dependency, every-write, Hermes, Hermes with reads and Shepherd with reads. None, auto and Shepherd are historical v3 controls. The archived estimate was $32.22. The startup receipt confirms cap $35, eight workers and PID 72264. The runner retries transient errors and can pause for manual resume. No later status was checked.

Inspect progress when ready.

```sh
out="$PWD/outputs/stress_batch_v4_da01f8e"
python -m json.tool "$out/progress.json"
tail -n 30 "$out/runner.log"
```

Resume only if the detached runner is no longer active, using the same snapshot, ledger and output path.

```sh
repo="$PWD"
candidate=da01f8e4df38696fc9fad7664bd155025c4da9db
snapshot="/tmp/cs329z-v4-frozen/$candidate"
out="$repo/outputs/stress_batch_v4_${candidate:0:7}"
(cd "$snapshot" && env -u OPENROUTER_API_KEY PYTHONDONTWRITEBYTECODE=1 \
  "$repo/../tau2-bench/.venv/bin/python" -m scripts.run_stress_batch \
  --manifest planning/stress_v4_manifest.json --code-commit "$candidate" \
  --out "$out" --cap 35 --workers 8 --env-file "$repo/.env" --detach)
```

After completion, run the separately labeled natural store outcome.

```sh
python -m scripts.analyze_natural_store_defects \
  --tau2 ../tau2-bench --historical outputs/stress_batch_v3 \
  --v4 outputs/stress_batch_v4_da01f8e --out outputs/v4_natural_store_defect_da01f8e
```

## GEPA and presentation

The direct OpenAI search uses the same frozen runtime files with its own harness revision `85d6db5` and separate **$15** ledger. GPT-4.1 mini evaluates task examples and GPT-6.2 Sol reflects. The harness finished its no-key adapter smoke. Two earlier start attempts made zero API requests. The confirmed search output is `outputs/gepa_retail_da01f8e_search`. Prompt selection is independent of the v4 runtime. [Prompt plan and dataset](GEPA.md) · [Direct model pricing](https://developers.openai.com/api/docs/models/gpt-6.2-sol)

At 14:19 UTC the GEPA search was still running with 50 task calls and seven reflection calls completed, $0.19186 metered and $0.34576 reserved for an in-flight call. Held-out confirmation was pending. The two failed starts exposed a missing TLS dependency and a GEPA evaluator keyword mismatch. Both were corrected before live requests. [Recorded direct calls](../outputs/gepa_retail_da01f8e_search/calls.jsonl)

The talk package includes source-linked slide copy, a diagram and three new vector exhibits plus PNG copies. It covers matched mini and Astra fault timing, clean Astra uncertainty, harness limitations, the v2/v3/frozen replay path and the natural defect. The v4 live results and GEPA confirmation have marked slots. The retail frontier F1 experiment remains deferred until v4 results are available. [Talk outline](presentation/OUTLINE.md) · [Timing exhibit](presentation/frontier_timing_and_clean.pdf) · [Retail replay exhibit](presentation/retail_verdict_replay.pdf) · [Store defect exhibit](presentation/retail_natural_store_defect.pdf)
