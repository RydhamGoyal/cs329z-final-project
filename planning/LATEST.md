# Corrected v2 analysis and v3 approval

The analysis uses all 2,880 saved v2 runs and scoring commit `b37d93f`. [Trace audit and evidence](analysis/V2_TRACE_AUDIT.md)

- F1 bad outcomes were 16/62 for dependency and 35/62 without oversight. Hermes with reads had 14/62 and check-every-write had 10/62. The dependency arm used fewer reads than check-every-write.
- F3 exact retries restored state in 45 no-oversight runs and zero dependency runs. The original no-oversight dependency errors were recoveries. F2 produced zero state-changing exact retries in every arm.
- Official native reward was 32/62 for dependency and 36/62 without oversight. The paired difference was −6.5 pp (95% interval −17.7 to +4.8 pp). The trace audit describes the cases with concrete preflight evidence and the cases with unresolved attribution.
- ToolSandbox let a bad prerequisite reach a dependent action on 0/224 dependency runs and 191/224 Hermes-style timing runs. One dependency run delivered a verifiable false claim about the cellular setting. Three archived flags were honest disclosures.

The candidate controller permits one exact, policy-checked retry after ordinary evidence of non-commit. It retries malformed intent JSON once, qualifies claims when that still fails, and verifies requested fields against ordinary evidence. The reference resolver covers supported order, profile and catalog fields and requires an identifiable source. It returns UNKNOWN when it cannot resolve required evidence. All 94 tests passed, including the three native-tool fault-family retry regressions and the delivered-claim fallback.

## Rerun proposal

| Suite | Candidate behavior change | Runs in the proposal |
| --- | --- | ---: |
| τ² native | Verifier and disclosure behavior | 496 |
| τ² F1 | Verifier, disclosure and duplicate handling | 496 |
| τ² F2 | Verifier, disclosure and ambiguous-commit handling | 496 |
| τ² F3 | Verifier, disclosure and bounded non-commit retry | 496 |
| ToolSandbox clean and faulted | Runtime code unaffected. The existing data uses the revised scoring. | 0 |

The bounded retry affects only the τ² dependency arm. The verifier changes also reach check-every-write, Hermes with reads, Hermes without reads when the actor supplies an ordinary observation, and Shepherd with reads when it requests a lookup. The no-oversight arm, the standalone Auto-style arm, and Shepherd without reads retain their decision logic. All eight arms run on the same frozen revision in v3 so comparisons retain their matched controls. The outputs will go to `outputs/stress_batch_v3/`, with the frozen code commit stamped in every file. The v2 run files remain in place.

The [candidate manifest](stress_v3_manifest.json) contains **1,984 runs**. The matching τ² portion of v2 cost **$53.06**. The conservative runner estimate is **$69.00** and roughly **4.6 hours**. Proposed new-batch hard cap **$70**. Launch is pending approval.

## Analysis artifacts

- [Matched results](../outputs/stress_batch_v2/analysis/matched_summary.csv)
- [Paired intervals](../outputs/stress_batch_v2/analysis/paired_intervals.csv)
- [Error versus cost chart](../outputs/stress_batch_v2/analysis/headline_error_vs_cost.png)
- [Blinded claim audit](../outputs/stress_batch_v2/analysis/claim_audit_queue.json)
- [Blinded intervention audit](../outputs/stress_batch_v2/analysis/outcome_audit_queue.json)
