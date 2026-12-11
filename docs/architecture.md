# Verifier architecture

This note describes the dependency-checkpoint verifier in [`selective_verify/`](../selective_verify/) and the coding hooks in [`coding/tooling/`](../coding/tooling/). It follows Section 3 of the [paper](../final_report/main.pdf), and Appendix B.1 of the paper gives the same control flow as pseudocode.

## What the verifier guards against

A write tool has an intended effect, the field values the user authorized, and it returns a response. A *silent failure* is a write whose response reports success while the intended effect does not hold in the store. The retail experiments inject two faults. *F1, the silent wrong write*, is a silent failure: the write reports success but the store does not reflect it. Under *F3, the timeout without commit*, the tool reports a timeout and the write did not land. Two kinds of later step can then cause harm. A *dependent call* reads or changes the same resource, such as sending a message after enabling cellular, or exchanging an item in an order that was supposed to be cancelled. A *success claim* is a message that tells the user the write took effect. A *bad outcome* is a dependent call that executes, or a success claim that reaches the user, while the state contradicts the intended effect.

The verifier reads the state at the first points where a wrong state could cause harm, right before a dependent call and right before a success claim. I call these points *dependency checkpoints*.

## One write through the verifier

```mermaid
flowchart LR
    A[Agent calls a write tool] --> B[Shared preflight checks authorization]
    B -->|Allowed| C[Tool executes the write]
    C --> D[Harness records the intended effect in the ledger]
    D --> E[Agent proposes a dependent call or drafts a success claim]
    E --> F[Harness reuses fresh evidence or reads the store]
    F --> G[Comparator checks the state against the confirmed request]
    H[Confirmed request from the dialogue] --> G
    I[Catalog read for variant metadata] --> G
    G -->|MATCH| J[Continue]
    G -->|MISMATCH| K[Hold the call, allow one safe retry, steer a repair or disclose]
    G -->|UNKNOWN| L[Apply the operation's uncertainty rule]
    K --> M[Receipt for the write and its evidence]
    L --> M
```

## The effect ledger

After each executed write, the harness records an *effect*: the tool, the resource it targets and the intended field values. The controller keys effects by (write tool, resource) in `Controller.pending`. The intended values come from the confirmed request in the dialogue rather than the agent's arguments, so the verifier still catches a write that faithfully stores a misheard value. The verifier never uses the write's own success response as evidence.

Each write tool has a contract that names its ordinary reader and the later tools that depend on its resource. For example, every order tool depends on an earlier write to the same order. A later write to the same resource, or to a record it references, makes earlier evidence stale. The ledger also remembers earlier qualifications, so an unchanged unsupported success assertion cannot trigger the same warning again and again.

## Checkpoints

| Checkpoint | When it runs | What it checks |
| --- | --- | --- |
| Dependent action | Before any tool call that a pending effect's contract lists as dependent, including a retry of the same write | Every pending effect on that resource |
| Success claim | Before an agent message reaches the user | The writes that a claim detector finds the draft asserting as done |

The claim detector is a model call. It receives the draft and the list of pending writes and returns the IDs of the writes the draft asserts already took effect. A confirmation question, a proposal, a future promise, a failure report or an expression of uncertainty does not count as a success assertion.

## Reads and verdicts

The harness, never the model, issues the reads through the benchmark's ordinary read tools. In retail these are `get_order_details`, `get_user_details`, `get_product_details` and `get_item_details`. In ToolSandbox they are the settings getters. For changed order lines, an ordinary catalog read checks the stored variant metadata and grounds the variants named in exchange requests. The harness reuses evidence until a later write makes it stale.

A structured comparator checks the observed state against the confirmed request and returns one of three verdicts:

- **MATCH**: the observable fields agree with the confirmed request.
- **MISMATCH**: the state contradicts the confirmed request.
- **UNKNOWN**: the evidence cannot settle the question, for example when the target is unresolved.

Every check writes a receipt with the checkpoint, the evidence, the verdict and the number of read attempts.

## Interventions

On MISMATCH before a dependent call, the harness holds the call and tells the agent what the state shows. It allows an exact retry of the original write once, and only when the read proves that the write never committed, because then the retry cannot apply the change twice. The rule covered F3 timeouts from the start, and the replication run extended it to F1 silent wrong writes. The harness holds a duplicate of a write that already returned MATCH and tells the agent the earlier attempt took effect.

On MISMATCH at a success claim, the harness first sends the agent a repair instruction with the observed and intended values and lets it regenerate the reply. If the new draft still claims success, the harness replaces it with a disclosure, for example: "…does not reflect the confirmed request. I can't confirm that the requested change completed."

On UNKNOWN, the harness qualifies the claim only for operations whose contract requires it. Otherwise the claim goes through. This rule let one false claim through in the [main retail matrix](results/retail.md).

## Shared preflight

In retail, every arm except no oversight runs the same preflight classifier on proposed writes, in the style of Claude Code's auto mode. It can pause a write that the policy or the dialogue does not authorize. All the checking arms share it, so they differ only in how they check outcomes.

## How the arms differ

The three reading arms use the same reads, comparator and interventions. All three check success claims, and they differ in what else triggers a read.

| Arm | When the verifier reads |
| --- | --- |
| `dependency` | Before a dependent call and before a success claim |
| `every-write` | Right after each write, and before a success claim |
| `hermes-reads` | Only at the reply that ends the agent's turn, in the place of Hermes's turn-end nudge |

In the ToolSandbox timing study, the dependency arm intercepts the dependent tool (`send_message_with_phone_number`), reads the setting with its ordinary getter and, on a mismatch, returns "Paused before executing…" instead of running the call. The turn-end arm checks only at the success claim, so the call has already run by the time it checks. The guard is in [`scripts/toolsandbox_timing.py`](../scripts/toolsandbox_timing.py), and the results are in [the ToolSandbox timing study](results/toolsandbox.md).

## Coding hooks

The same design runs inside the unmodified Claude Code and Codex through their PreToolUse, PostToolUse and Stop hooks. [`coding/tooling/sv_agents.py`](../coding/tooling/sv_agents.py) registers the hooks, and [`coding/tooling/svloop.py`](../coding/tooling/svloop.py) implements them.

- **Claude Code.** The hooks match `Edit`, `MultiEdit` and `Write`. After each edit, the PostToolUse hook re-reads the file and checks that the edit's new lines are present. If they are missing, it tells the model the edit did not persist.
- **Codex.** Codex edits mostly through shell commands, so its hook records a hash of every git-changed file after each call and reports any file that no longer contains what the call left there.
- **Stop.** When the agent tries to finish, the hook finds the changed files that no passing test run has covered, runs the repository's existing tests named after them (`test_<module>.py` or `<module>_test.py`, up to six) and refuses the stop with the failures. It refuses at most twice per episode, because a failing test can be unrelated to the change.

The *tests every edit* arm runs the related tests after every edit instead of at Stop.

The coding fault runs inside the same hook script. PreToolUse snapshots the target file, and the PostToolUse hook of the first call that changes it writes the snapshot back. Claude Code checks whether its hooks changed a file and tells the model when they did, so it noticed this fault because the fault ran inside a hook. The coding runs therefore do not show whether Claude Code would notice a revert made outside the harness. The results are in [the coding results](results/coding.md).

## Code map

| File | Role |
| --- | --- |
| [`selective_verify/controller.py`](../selective_verify/controller.py) | Effect ledger, contracts, dependency and claim checkpoints, receipts |
| [`selective_verify/retail_controller.py`](../selective_verify/retail_controller.py) | Retail oversight: preflight, draft checks, repair and disclosure |
| [`selective_verify/retail_evidence.py`](../selective_verify/retail_evidence.py) | Ordinary retail readers for each resource type, and the evidence for non-commit decisions |
| [`selective_verify/intent.py`](../selective_verify/intent.py), [`selective_verify/outcomes.py`](../selective_verify/outcomes.py) | Intent extraction from the dialogue and the structured comparison with observed state |
| [`selective_verify/retail_catalog.py`](../selective_verify/retail_catalog.py) | Comparison of stored order-line metadata with the observed catalog variants |
| [`selective_verify/faults.py`](../selective_verify/faults.py) | F1 and F3 fault injection at the tool boundary |
| [`selective_verify/oversight.py`](../selective_verify/oversight.py) | The arms, including the re-created auto, Shepherd and Hermes baselines |
| [`scripts/toolsandbox_timing.py`](../scripts/toolsandbox_timing.py) | ToolSandbox dependency guard and turn-end arm |
| [`coding/tooling/svloop.py`](../coding/tooling/svloop.py), [`coding/tooling/sv_agents.py`](../coding/tooling/sv_agents.py) | Coding hooks and Harbor agent wiring |
