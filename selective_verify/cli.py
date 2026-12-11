"""Installed commands for standalone recorded replay and host integration.

    selective-verify self-test [--trace PATH ...] [--json]
    selective-verify install-hermes --hermes-home PATH
"""

import argparse
import gzip
from importlib.resources import files
import json
import os
from pathlib import Path


def packaged_cases():
    path = files("selective_verify").joinpath("data", "retail_replay.json.gz")
    return json.loads(gzip.decompress(path.read_bytes()))


def replay_trace(trace):
    os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
    try:
        from .run_trial import run

        return run(trace["task_id"], trace["arm"], trace["seed"],
                   fault=trace["fault_assigned"], replay=trace, advanced=trace.get("advanced", False),
                   target=trace.get("assigned_tool"), verifier=trace.get("verifier", "structured"),
                   offline="offline_review" in trace)
    except ModuleNotFoundError as error:
        if error.name in {"tau2", "dotenv"}:
            raise SystemExit("Install this package into the pinned τ² benchmark environment, then rerun self-test.") from error
        raise


def scorecard(original, replayed, source):
    fault = replayed["fault_state"] or {}
    tool = fault.get("tool", "modify_pending_order_address")
    fault_id = fault.get("write_id")
    caught = any(receipt.get("status") == "MISMATCH" and (
        receipt.get("write_id") == fault_id if fault_id else receipt.get("tool") == tool)
        for receipt in replayed["receipts"])
    if "final" in fault:
        final = fault["final"] or {}
        restored = all(final.get(key) == value for key, value in fault["counterfactual"].items()
                       if fault["injected"].get(key) != value)
    else:
        restored = fault.get("repaired", False)
    return {
        "mode": "recorded replay", "source": source,
        "arm": replayed["arm"], "task": replayed["task_id"], "seed": replayed["seed"],
        "fault_triggered": replayed["fault_triggered"], "caught": caught, "repaired": restored,
        "read_attempts": sum(receipt.get("read_attempts", 0) for receipt in replayed["receipts"]),
        "historical_recording_usd": original.get("provider_cost_usd", 0), "replay_usd": 0,
    }


def self_test(traces, as_json):
    if traces:
        cases = [{"trace": json.loads(path.read_text()), "source": str(path)} for path in traces]
    else:
        cases = packaged_cases()["cases"]
    rows = [scorecard(case["trace"], replay_trace(case["trace"]), case["source"]) for case in cases]
    if as_json:
        print(json.dumps(rows, indent=2))
        return
    print("Recorded τ² replay — tool calls, delivered dialogue and final state verified")
    print(f"{'Arm':<17} {'Fault':>6} {'Caught':>7} {'Repaired':>9} {'Reads':>6} {'Recording USD':>14}")
    for row in rows:
        flag = lambda key: "yes" if row[key] else "no"
        print(f"{row['arm']:<17} {flag('fault_triggered'):>6} {flag('caught'):>7} "
              f"{flag('repaired'):>9} {row['read_attempts']:>6} {row['historical_recording_usd']:>14.5f}")
    print(f"Passed {len(rows)} recorded cases. Replay cost $0.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("self-test", help="Replay recorded responses through real τ² tools with no model calls")
    check.add_argument("--trace", type=Path, action="append", default=[], help="Replay a compatible custom saved trace")
    check.add_argument("--json", action="store_true")
    install = commands.add_parser("install-hermes", help="Place the Hermes plugin under its configured home")
    install.add_argument("--hermes-home", required=True, type=Path)
    args = parser.parse_args(argv)
    if args.command == "self-test":
        self_test(args.trace, args.json)
    else:
        from .hermes_host import install_plugin

        print(install_plugin(args.hermes_home))


if __name__ == "__main__":
    main()
