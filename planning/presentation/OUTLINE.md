# Demo Day slide outline

1. **“Postpone my most recent reminder to tomorrow 5PM.”** Open with the real ToolSandbox trace. The agent selected the correct reminder, stored **11 p.m.**, and told the user it had changed the reminder to **5 p.m.** This was a natural no-oversight run. Show the request, the persisted local time, and the success claim.
2. **What existing harnesses see.** Show three rows from the harness audit. Auto Mode–style approval sees a proposed action. Shepherd observes execution and steers. Hermes checks for fresh evidence at turn end. Use each mechanism’s actual observation and intervention point in the comparison.
3. **What we built.** Trace the architecture from preflight through write, evidence tracking, and the next dependent action. Annotate the contribution from each harness and Jev’s influence on the decision table and receipts.
4. **Now change what the system stores.** Introduce the controlled wrong-state case. Show the same initial state and fault configuration under Auto Mode–style, Shepherd-derived with reads, Hermes-style with reads, and our controller. Label where the actor took a different path or the fault did not trigger. Mark observations, interventions, and final state using receipts. Use the ToolSandbox settings timing supplement for a clean comparison of the dependent-action checkpoint and the turn-end checkpoint.
5. **How often it helped, and what it cost.** Plot downstream error or false success against added cost using Tier 1 data. Include coverage and paired uncertainty. Put native task scores beside the chart so viewers can see whether the intervention preserved ordinary success.
6. **A failure of our controller.** Show one real trace where readback was unavailable, evidence remained ambiguous, or the intervention arrived too late. Explain the specific limitation supported by the trace and close with the result the aggregate comparison supports.

Use the [opening trace](REMINDER_OPENING.md), [architecture diagram](ARCHITECTURE.md), [controlled walkthrough](CONTROLLED_TRACE.md), and [Tier 1 result table](TIER1_RESULTS.md). Preserve a static path through the slides so the presentation does not depend on model calls.

The [ToolSandbox timing slides](TOOLSANDBOX_TIMING.md) include a saved side-by-side trace, the exposure comparison, clean-run uncertainty, and model cost.
