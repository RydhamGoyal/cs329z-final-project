# Experimental design and validity notes

## Research estimand

For each retail task and seed, compare the official tau2 end-to-end reward and total execution cost under five checkpoint policies. The intervention changes **only** the choice of checkpoint; the acting agent, user simulator, domain policy, tools, correction wording, and task initialization stay fixed. Trajectories can diverge after feedback, so paired seeds are a variance-reduction device, not identical-treatment trajectories.

## Benchmark and split

The pinned tau2 commit is `033bf082f48e4a3c6a1256208e93cf2ce9c3bb6f`. The primary environment is its official retail domain. Development IDs `34,22,72,41,87` are in the published `train` split; held-out IDs `17,42,71,97,102` are in `test`. The former include address changes, item changes, and cancellation. No task evaluation criteria are passed to the verifier or risk policy. The agent and verifier see only the dialogue, domain policy, tool calls/results, and ordinary read-tool evidence.

The switch from the proposal's B2B simulator to tau2 retail uses an established benchmark and its official evaluator. This narrows the setting: tau2 retail is one in-memory domain, so cross-system transactional failures are not tested. Natural failures are primarily interpretation, authorization, and workflow errors; a tool can return success for an action that does not fulfill the user's request. Tool malfunction is a separate injected stress condition.

## Checkpoint policy and cost

The initial risk score is a weighted mean of four features in `[0,1]`: impact (.35), downstream dependence (.25), irreversibility (.20), and uncertainty (.20). Values are manually assigned from retail tool semantics. The `.55` threshold is a provisional development setting; it is not empirically validated. All features and scores are logged. Random checkpoint probability must be calibrated using only development risk traces so its **expected** budget matches risk. Realized budgets may differ on short or diverging trajectories; report both realized checkpoints and read calls.

`none` performs no extra reads. `final-only` checks after the official simulation and cannot repair its outcome. `exhaustive` checks each write. `risk` and `random` use the same verifier and single correction opportunity. Readback uses benchmark read tools but is not inserted into the agent trajectory. This is a measurement cost, and replay of official actions remains unchanged. Pre and post reads can still add latency and may observe overwritten state in final-only checks.

## Verifier limitations

The current deterministic verifier has an intent-grounded rule for address street and a limited cancellation rule. It returns `INCONCLUSIVE` otherwise. The address rule requires a visible, parseable user-stated street; a ZIP match alone cannot pass. It can still misparse unusual address phrasings or miss business constraints. A `PASS` is therefore a narrow claim about checked fields, not proof of full task success. Before reporting reliability effects, inspect representative traces manually and count inconclusive checks and false alarms. A semantic model verifier would need independent metering and consistent use across all checkpoint policies.

## Reporting plan

Report official reward per task/policy/seed; verification and readback counts; model tokens and cost when provided; wall time; failures, inconclusive verdicts, recovery attempts, and downstream actions. Provide paired differences with task-level traces, not a claim of improvement from one run. Keep deterministic fault-injection results in a separate table. Do not use held-out results to change risk weights, threshold, task list, or verifier prompts.

## Gates before any conclusion

1. Official tau2 install and `check-data` pass.
2. One `none` run on development task 34 yields a real official reward and full trace.
3. One checkpointed run shows the readback at the tool boundary and official reward.
4. The five core policies run over development tasks; random budget is calibrated there.
5. Held-out policies run with frozen code and configuration and enough repeats for uncertainty estimates.
6. Error analysis establishes that any detected FAIL was actually an intent or policy violation, rather than a verifier false alarm.

## Observed development failure

The first model-backed task (ID 34, no verification) obtained official reward 0.0 despite a successful address-update API call. The user simulator supplied and confirmed an address different from the task's expected stored address. This illustrates a limitation of intent-grounded verification: dialogue evidence can conflict with benchmark expectation. The verifier must remain isolated from that expectation and may need to return `INCONCLUSIVE` rather than fabricate certainty. The finding is one development example, not an error-rate estimate.

## Judge dependency and subset restriction

Most retail tasks include `NL_ASSERTION` in `reward_basis`, but many have an empty assertion list, so official `EvaluationType.ALL` uses the DB reward without calling a separate judge. Task 3 had a nonempty assertion and stalled on the default judge model. To keep the evaluator implementation unchanged and avoid mixing judge providers, the preliminary development and held-out sets include only tasks with meaningful state-changing reference actions and empty NL assertions. This is a convenience subset with possible selection bias; results cannot be generalized to the full retail population without configuring and validating the separate judge.

## Verifier false-alarm control

An initial task 41 risk run generated a false `FAIL` because a broad street regex treated `500 pieces` as an address. This changed the agent's subsequent context, making that trial invalid for comparison. The parser was narrowed to explicit street suffixes, and a trace audit recomputes saved verdicts from visible dialogue and readbacks. Mismatched trials are rerun; old traces remain labeled diagnostic. This illustrates why verifier false-positive rate must be reported alongside detection.

## Midway result and causal interpretation

The final development and held-out seed-42 suites have 25 trials each. Held-out risk scored 2/5 with 14 readbacks; none, final-only, exhaustive, and random each scored 3/5. Exhaustive used 22 readbacks. Two further held-out seeds for risk and none gave 15 task-seed trials per policy: each succeeded 10/15, with two pairs favoring risk, two favoring none, and eleven ties. Risk made 60 readbacks and 22 inconclusive verdicts across those 15 trials. No natural verifier `FAIL` occurred. The appropriate conclusion is that this prototype has not demonstrated a reliability benefit; success variation cannot be attributed to successful fault detection or repair. The small subset and model nondeterminism prevent a precise null-effect estimate.

The current risk score's uncertainty feature is fixed at 0.5 at decision time because selection precedes tool execution. It therefore mainly partitions tool classes using the other three manually assigned signals. A more faithful next version should decide after the response and incorporate task-specific uncertainty and whether independent evidence can actually adjudicate the user request. This would require a new frozen experiment version and fresh comparisons, not retroactive reinterpretation of these traces.

## Controlled fault and strict replay

The model-backed task-41 stress test injected `999 Wrong Road` into persisted state while the write response displayed the requested `445 Maple Drive`. The first controller version detected `FAIL` but allowed the rest of a bundled write turn to execute; the agent did not repair the fault. After adding a batch barrier and keeping exact tau2 tool responses intact, the final risk trace rejected two later bundled calls, exposed the mismatch through agent system context, and the agent repaired the injected order street. The no-check control left the wrong street. The risk run still ended at `max_steps` before completing all requested updates. This is local fault recovery, not end-to-end task success.

Tau2's environment evaluator replays recorded calls into a new environment and checks exact tool responses. It does not evaluate the injected persisted state. The controlled trial's replay reward must never be compared with natural official rewards or presented as a fault-sensitive success measure. The actual final street recorded from the live environment is the relevant controlled outcome. Real retail integration tests exercise strict replay with a spoofed-success response and with rejected bundled calls.

Shepherd's actual paper describes a reversible, Git-like execution substrate and meta-agent intervention, including a supervisor for parallel coding agents. The current controller is neither that substrate nor a full replication. Any later AI-supervisor baseline must be labeled Shepherd-inspired and metered separately. Primary source: [Yu et al., 2026](https://arxiv.org/abs/2605.10913).
