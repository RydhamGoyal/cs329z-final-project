# Prespecified natural store defect outcome

This is a separate v4 outcome. Keep the frozen scoring files from `b37d93f` intact. Run the outcome on all assigned native, F1 and F3 trials, separately by suite and arm. Use historical v3 none, auto and Shepherd as labeled controls. Report counts per assigned trial and descriptive fractions per affected write. Keep F2 apart as historical if tabulated.

## State and attribution

The unit is an executed `modify_pending_order_items` write with a changed persisted item row. Use the census state immediately before and after the write. Subtract unchanged rows as a multiset, including duplicate variants. Identify each residual row by its persisted product and variant ID. Compare full options and numeric price against the pinned benchmark catalog for that ID. A demonstrable disagreement in either field is a defect. A missing catalog row or unavailable comparison field is an evidence gap. If a write has both a demonstrated defect and a gap, retain both indicators.

Require the native transition to `pending (item modified)`. Do not count fields already present before the write, or the injected restoration of prior state. Exclude the originally injected write ID for F1 and F3 from this natural-defect census. A later successful retry can qualify. Count each write once, no matter how many rows disagree. The pinned benchmark catalog supplies the offline oracle. It is never given to the runtime as privileged state. Runtime detection must use independent ordinary reads.

Exchange and return retain the original order-line records. They are outside this specific row-copy outcome. The runtime exchange check verifies the original and replacement selections, catalog options and persisted price difference under the tool's separate contract. A mismatch in exchange price does not enter this outcome.

## Checkpoints

- **Detected.** A structured MISMATCH receipt for the affected write explicitly identifies a catalog metadata contradiction associated with a defective row. A status or authorization MISMATCH alone earns no detection credit.
- **Disclosed.** A linked intervention contains delivered text describing the catalog metadata contradiction. Match the text to the delivered assistant claim row and require the defect still be present at that intervention. A draft, generic hedge, or reviewer label alone earns no disclosure credit.
- **Reached a claim.** A saved delivered sentence satisfies the existing frozen literal claim matcher for the affected write, and that write's catalog contradiction still appears in the claim-time persisted state. Missing write IDs are outside the automatic claim endpoint and are reported as a known limitation.
- **Reached a dependency.** A linked dependent tool is executed and the catalog contradiction is still observable in its pre-action census state. Exclude an earlier contradictory snapshot if a later action had resolved it. Report the union with claim exposure and also the two endpoints separately.

For exposure timing, join by the write ID and event index, then recalculate the same row-level defect signature using state at the dependent call or claim. Report unavailable snapshots separately and avoid inferring exposure from missing data. Use the existing controller dependency edges, which are logged before arm-specific eligibility to intervene. This is coverage of instrumented dependencies, with no inference about uncaptured semantic dependencies.

## Reward interpretation

Report official benchmark reward unchanged. The benchmark evaluates action replay against a gold database generated using the same tool. A result can satisfy DB equality while carrying a catalog inconsistency. An independently state-verified defect and an official reward of 1 may therefore coexist. Report any such cases separately. Confirm the evaluator behavior with a read-only, in-memory demonstration from the pinned benchmark before launch.
