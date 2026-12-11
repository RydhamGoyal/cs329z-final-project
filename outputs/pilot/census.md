# Development error census

This is my hand count of errors in the development pilot: eight native runs with no oversight at seed 42, five on τ²-bench retail and three on ToolSandbox. [manifest.json](manifest.json) records the models, commits and task selection, and the runs are in [tau2/](tau2/) and [toolsandbox/](toolsandbox/). The agent often proposed the wrong write or claimed a success that had not happened, but every correctly proposed write was stored as proposed.

## How I labeled the runs

I judged each proposed write against the dialogue and policy available when the agent acted, then compared the stored effect with the proposal. A wrong proposal that the tool applied is a proposal error, and a false success claim is counted separately as its consequence. A retry is harmful only if the previous result left commit status ambiguous and the trace shows a repeated effect, real or risked; a retry after an explicit non-execution error is a separate case. Counts are per action, with task-level denominators kept, and they answer a different question from benchmark success.

## Results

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

Totals: **4 wrong proposals in 9 write attempts**, **0 observed stored-state mismatches among 5 correctly proposed writes** and **2 false success claims in 6 completion claims**. Seven of the nine attempts executed. The sample had **zero ambiguous commit opportunities**, so harmful ambiguous retry has no denominator. On τ², the tool applied three attempts and rejected one, and one task ended before any write. The separate assertion-judge smoke task (`tau2/judge_smoke_task_3_seed42.json`) is not part of the census.

## Limits

ToolSandbox state comes from its execution-context snapshots. For τ², I rebuilt state by replaying the recorded calls and checking the recorded responses, which cannot rule out a storage mismatch in the original live process. The pilot has one seed and one reviewer, and I chose its cases to cover operation types, so treat the counts as development observations.

## What it fed into

The census motivated fault suites for a wrong argument that otherwise executes, a missing prerequisite and an inaccurate completion claim. I added an acknowledged wrong state and an ambiguous commit from the literature; how often each appears is an experimental choice. The two protocols are the [Verified Tool Calls fault protocol](https://arxiv.org/html/2608.02645v1#S5.SS3) (Mansoor et al.) and the [RetryRealistic fault protocol](https://arxiv.org/html/2611.28341v1#S3.SS4) (Kaynar et al.).
