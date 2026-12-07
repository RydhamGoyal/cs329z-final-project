# Demo Day slide outline

1. **A successful write can leave the wrong state.** Open with a single request, tool response, and observed outcome. Use the development reminder example to show a wrong proposal, or the controlled acceptance trace to show a wrong persisted result once that trace exists. Label which case the slide shows.
2. **What existing harnesses see.** Show three rows from the harness audit. Auto Mode–style approval sees a proposed action. Shepherd observes execution and steers. Hermes checks for fresh evidence at turn end. Use each mechanism’s actual observation and intervention point in the comparison.
3. **What we built.** Trace the architecture from preflight through write, evidence tracking, and the next dependent action. Annotate the contribution from each harness and Jev’s influence on the decision table and receipts.
4. **The same failure through each arm.** Show the same initial state, write, and fault under Auto Mode–style, Shepherd-derived with reads, Hermes-style with reads, and our controller. Mark observations, interventions, and final state. Use receipt excerpts from the actual runs. Show the clean counterpart if space permits.
5. **How often it helped, and what it cost.** Plot downstream error or false success against added cost using Tier 1 data. Include coverage and paired uncertainty. Put native task scores beside the chart so viewers can see whether the intervention preserved ordinary success.
6. **A failure of our controller.** Show one real trace where readback was unavailable, evidence remained ambiguous, or the intervention arrived too late. Explain the specific limitation supported by the trace and close with the result the aggregate comparison supports.

The measured comparison, architecture figure, and receipt excerpts are pending Tier 1. Preserve a static path through the slides so the presentation does not depend on model calls.
