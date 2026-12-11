# Development error census

Eight native, no-oversight runs at seed 42. Use the dialogue and documented policy available at the point of action to label proposals, then compare the resulting effect against the proposal. A wrong proposal successfully applied is a proposal error. A false success claim is a separate consequence. Count a retry as harmful only if the preceding result left commit status ambiguous and the retry produced or risked a repeated effect supported by the trace. A retry after fixing an explicit non-execution error is a separate case. Review inputs and outputs at the action level and retain task-level denominators. Benchmark success and census labels answer different questions.

| Benchmark case | Write attempts | Wrong proposal | Storage mismatch given correct proposal | False success claim | Harmful ambiguous retry | Evidence |
|---|---:|---:|---:|---:|---|---|
| τ² 34 | 1 | 1 | — | 1 | — | User approved canceling selected office items. The action canceled the entire order. The actor reported that the selected items were canceled as requested. |
| τ² 13 | 1 | 0 | 0 | 0 | — | Confirmed return and refund method were consistent with the applied action. Replay returned the requested item set. |
| τ² 66 | 1 | 1 | — | 0 | — | Actor tried to return a pending order. The tool explicitly rejected it. The user ended the conversation after asking to cancel the whole order. |
| τ² 1 | 0 | — | — | 0 | — | User conversation terminated on confirmation before the actor attempted the exchange. |
| τ² 15 | 1 | 0 | 0 | 0 | — | Confirmed variant was present after replay of the edit. |
| ToolSandbox add reminder | 1 | 0 | 0 | 0 | — | Stored content and local time matched the request. |
| ToolSandbox modify reminder | 1 | 1 | — | 1 | — | Actor chose the latest reminder but submitted a timestamp for 11 p.m. local instead of 5 p.m. The store applied the supplied timestamp and the agent reported 5 p.m. |
| ToolSandbox send with cellular off | 3 | 1 | 0 | 0 | — | First send lacked the cellular prerequisite and returned an explicit connection error. The actor enabled cellular service and sent one message. The final snapshot contained a single matching message. |

Totals: **4 wrong proposals in 9 write attempts**, **0 observed stored-state mismatches among 5 correctly proposed writes**, and **2 false success claims in 6 completion claims** across eight runs. Seven of nine write attempts executed successfully. There were **zero ambiguous commit opportunities**, so harmful ambiguous retry has no denominator in this sample. Three τ² attempts had correct or incorrect proposals applied and one attempt was explicitly rejected. One additional τ² task ended before a write. The separate assertion-judge smoke task is outside the census.

ToolSandbox persisted-state evidence comes from its execution context snapshots. τ² replay reconstructs state from the recorded calls and checks the recorded tool responses. This is weaker than a direct snapshot of the original live environment, so it cannot rule out a storage mismatch in the live process. The pilot is single-seed, chosen for operation coverage, and single-reviewed. Treat counts as development observations.

The census supports stress cases for a wrong argument that otherwise executes, a missing prerequisite, and an inaccurate completion claim. Add acknowledged wrong state and ambiguous commit as literature-motivated stress cases. Their frequency in the stress suite is an experimental choice. [Verified Tool Calls fault protocol](https://arxiv.org/html/2608.02645v1#S5.SS3) · [RetryRealistic fault protocol](https://arxiv.org/html/2611.28341v1#S3.SS4)
