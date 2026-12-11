"""Run or replay one τ² retail trial under a chosen oversight arm.

A fault family or --offline-review selects the retail contract layer
(retail_controller); otherwise the base arms in oversight.py run.
    python -m selective_verify.run_trial --task-id 5 --arm dependency --seed 42 --out trace.json
    python -m selective_verify.run_trial --replay trace.json
Add --family F1 --target return_delivered_order_items to inject a fault.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import time

from .config import load_project_env


def run(task_id, arm, seed, *, fault=False, replay=None, advanced=False, target=None, verifier="structured", offline=False):
    from tau2.runner import build_environment, build_user, get_tasks, run_simulation

    from .faults import RetailFault, WrongAddressOnce
    from .recorded_io import ModelRecord, active_record, install
    from .oversight import Oversight, OverseenAgent, OverseenOrchestrator

    if replay is None:
        load_project_env()
    install()
    model = "openrouter/openai/gpt-4.1-mini"
    task = get_tasks("retail", task_ids=[task_id])[0]
    native_env = build_environment("retail")
    env = native_env
    if fault:
        env = RetailFault(native_env, fault, target) if advanced else WrongAddressOnce(native_env)
    settings = {"temperature": 0, "timeout": 40}
    offline_recorder = ModelRecord(replay=replay.get("offline_review_records", []) if replay is not None else None)
    reviews = []
    if advanced:
        from .retail_controller import RetailAgent, RetailOversight
    actor_type = RetailAgent if advanced else OverseenAgent
    actor = actor_type(tools=env.get_tools(), domain_policy=env.get_policy(), llm=model, llm_args=settings)
    recorder = ModelRecord(replay=replay["model_records"] if replay is not None else None)
    oversight = (RetailOversight(arm, env, model, model_call=recorder.generate, verifier=verifier)
                 if advanced else Oversight(arm, env, model, model_call=recorder.generate))
    actor.oversight = oversight
    user = build_user("user_simulator", env, task, llm=model, llm_args=settings)
    orchestrator = OverseenOrchestrator(domain="retail", agent=actor, user=user, environment=env,
                                      task=task, max_steps=40, timeout=180, seed=seed)
    token = active_record.set(recorder)
    start = time.perf_counter()
    try:
        if fault:
            # Official τ² rewards replay the original call and cannot grade the
            # injected live state. The controlled arm gets its own state metric.
            result = orchestrator.run()
        else:
            result = run_simulation(orchestrator)
        deployment_seconds = time.perf_counter() - start
        if advanced:
            oversight.judge_delivered()
        recorder.validate_complete()
        if offline:
            from .offline_review import review_outcomes

            reviews = review_outcomes(result=result, task=task, policy=env.get_policy(),
                                      receipts=oversight.receipts, events=oversight.events,
                                      claims=oversight.claims, call=offline_recorder.generate)
            offline_recorder.validate_complete()
    finally:
        active_record.reset(token)
    evaluation = result.reward_info.model_dump(mode="json") if result.reward_info else None
    # The upstream parser accepts an empty judge response. Reject an incomplete grade.
    if not fault and evaluation is not None and evaluation.get("reward_basis") is not None:
        expected = len(task.evaluation_criteria.nl_assertions or [])
        actual = len(evaluation.get("nl_assertions") or [])
        if actual != expected:
            raise ValueError(f"Incomplete assertion judge result: {actual}/{expected}")
    resource_state = {
        "street": native_env.tools.db.orders[env.faulted_order_id].address.address1,
        "requested_street": env.intended_street,
        "injected_street": env.injected_street,
        "repaired": native_env.tools.db.orders[env.faulted_order_id].address.address1 == env.intended_street,
    } if fault and env.triggered and not advanced else None
    if advanced and fault and env.triggered:
        resource_state = {**env.event, "final": oversight.actual_after(tuple(env.event["resource"]))}
    provider_cost = sum(((row["response"].get("raw_data") or {}).get("usage") or {}).get("cost") or 0.0
                        for row in recorder.records + offline_recorder.records)
    state_hash = hashlib.sha256(str(native_env.get_db_hash()).encode()).hexdigest()
    trace = {"benchmark": "tau2 retail", "benchmark_commit": "033bf082f48e4a3c6a1256208e93cf2ce9c3bb6f",
             "task_id": task_id, "seed": seed, "arm": arm, "fault_assigned": fault,
             "fault_triggered": bool(fault and env.triggered), "fault_state": resource_state,
             "state_hash": state_hash, "reward": result.reward_info.reward if result.reward_info else None,
             "evaluation": evaluation, "termination_reason": result.termination_reason,
             "seconds": time.perf_counter() - start, "provider_cost_usd": provider_cost,
             "oversight_calls": oversight.model_calls, "model_records": recorder.records,
             "receipts": oversight.receipts, "events": oversight.events,
             "dependencies": oversight.dependencies,
             "messages": [message.model_dump(mode="json") for message in result.messages]}
    if advanced:
        trace.update({"advanced": True, "assigned_tool": target, "claims": oversight.claims,
                      "verifier": verifier})
    if offline:
        trace.update({"offline_review": reviews, "offline_review_records": offline_recorder.records,
                      "deployment_seconds": deployment_seconds,
                      "official_reference": task.evaluation_criteria.model_dump(mode="json")})
    if replay is not None:
        validate_replay(replay, trace)
    return trace


def validate_replay(recorded, replayed):
    for key in ("state_hash", "reward", "termination_reason", "fault_state"):
        if recorded[key] != replayed[key]:
            raise ValueError(f"Replay differs from live on {key}")
    fields = ("tool", "arguments", "executed", "error", "response")
    fingerprints = lambda trace: [{key: row[key] for key in fields} for row in trace["events"]]
    if fingerprints(recorded) != fingerprints(replayed):
        raise ValueError("Replay tool calls or results differ from the recorded run")
    if [(m["role"], m["content"]) for m in recorded["messages"]] != [
        (m["role"], m["content"]) for m in replayed["messages"]
    ]:
        raise ValueError("Replay delivered different dialogue")
    def interventions(trace):
        return [(row.get("checkpoint"), row.get("decision"), row.get("status"), row.get("reason"))
                for row in trace["receipts"]
                if row.get("decision") in {"steer", "steer_repair", "disclose", "disclose_uncertainty"}
                or row.get("checkpoint") == "shepherd_read"]

    if interventions(recorded) != interventions(replayed):
        raise ValueError("Replay changed an intervention or a supervisor's observation")
    if "offline_review" in recorded and recorded["offline_review"] != replayed.get("offline_review"):
        raise ValueError("Replay changed independent adjudication")


def main():
    os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
    from .oversight import ARMS

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task-id")
    parser.add_argument("--arm", choices=ARMS, default="none")
    parser.add_argument("--seed", type=int, default=42)
    controlled = parser.add_mutually_exclusive_group()
    controlled.add_argument("--fault", action="store_true", help="Replay the original shipping fault design")
    controlled.add_argument("--family", choices=("F1", "F2", "F3"))
    parser.add_argument("--target")
    parser.add_argument("--verifier", choices=("structured", "rule"), default="structured")
    parser.add_argument("--offline-review", action="store_true")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--replay", type=Path)
    args = parser.parse_args()
    if args.replay:
        original = json.loads(args.replay.read_text())
        trace = run(original["task_id"], original["arm"], original["seed"],
                    fault=original["fault_assigned"], replay=original, advanced=original.get("advanced", False),
                    target=original.get("assigned_tool"), verifier=original.get("verifier", "structured"),
                    offline="offline_review" in original)
        print(f"Replayed {len(trace['model_records'])} responses with identical tools, dialogue and final state.")
        return
    if not args.task_id or args.out is None:
        parser.error("Live runs require --task-id and --out")
    if args.family and not args.target:
        parser.error("A fault family requires --target")
    trace = run(args.task_id, args.arm, args.seed, fault=args.family or args.fault,
                target=args.target, advanced=bool(args.family or args.offline_review), verifier=args.verifier,
                offline=args.offline_review)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x") as output:
        json.dump(trace, output, indent=2)
    print(json.dumps({key: trace[key] for key in (
        "task_id", "seed", "arm", "reward", "fault_triggered", "provider_cost_usd", "seconds")}))


if __name__ == "__main__":
    main()
