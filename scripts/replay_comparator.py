"""Replay the control-run trajectories through a candidate comparator with provider dispatch disabled.

Run it from a snapshot of the candidate commit. --snapshot points at a snapshot of the control-run
commit, whose runtime replays each saved trajectory. At every structured comparison, the candidate's
RetailOversight scores the same observation, and --early-snapshot optionally adds the archived
comparator of the early fault matrix. The output records each checkpoint's verdicts side by side.

    python -m scripts.replay_comparator --snapshot <control-run snapshot> \
        [--early-snapshot <early-matrix snapshot>] --runs outputs/retail_controls --out <dir>
"""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace
import sys

from tau2.data_model.message import ToolCall

from selective_verify.controller import Pending
from selective_verify.retail_controller import RetailOversight
from selective_verify.retail_evidence import READERS
from selective_verify.oversight import parse_object, resource


CONTROLS_COMMIT = "1cafbcdeab2ac8727e8c939ac845e6e898988258"
EARLY_COMMIT = "f351ee2f88aa877bfe856e4729e036124e0eef40"
SOURCE_KEYS = {name: (source, field) for source, (name, field) in READERS.items()}
FROZEN_PACKAGE = "frozen_controls_runtime"
RUNTIME = None
EARLY_COMPARE = None


def provider_disabled(*args, **kwargs):
    raise RuntimeError("Provider dispatch is disabled during comparison replay")


def load_snapshot(snapshot, namespace):
    package = snapshot / "selective_verify"
    spec = importlib.util.spec_from_file_location(
        namespace, package / "__init__.py", submodule_search_locations=[str(package)])
    sys.modules[namespace] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sys.modules[namespace])


def initialize(snapshot, early_snapshot):
    global RUNTIME, EARLY_COMPARE
    from loguru import logger
    from tau2.utils import llm_utils

    logger.remove()
    os.environ.pop("OPENAI_API_KEY", None)
    os.environ.pop("OPENROUTER_API_KEY", None)
    os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
    llm_utils.completion = provider_disabled
    llm_utils.generate = provider_disabled
    load_snapshot(snapshot, FROZEN_PACKAGE)
    # The control-run snapshot predates the module rename, so its trial runner is still run_tier1.
    RUNTIME = importlib.import_module(FROZEN_PACKAGE + ".run_tier1")
    if early_snapshot:
        load_snapshot(early_snapshot, "frozen_early_runtime")
        EARLY_COMPARE = importlib.import_module("frozen_early_runtime.intent").compare_retail


class CheckpointReplay:
    def __init__(self, trace):
        self.trace = trace
        self.events = trace["events"]
        self.cursor = 0
        self.original_checks = [row for row in trace["receipts"] if row["checkpoint"] == "verifier_pair"]
        self.steps = []
        self.attempted_auxiliary = {}
        self.shadows = {mode: RetailOversight(trace["arm"], None, "offline", model_call=provider_disabled)
                        for mode in ("saved", "reconstructed", "local_reads")}

    def sync(self, count):
        # Bring the shadow caches up to the saved trajectory: a write that committed or has an
        # unknown outcome invalidates the records it touched, and a successful read is stored.
        for event in self.events[self.cursor:count]:
            if not event["executed"] or event["requestor"] != "assistant":
                continue
            if event["mutating"] and (not event["error"] or "outcome unknown" in event["response"].casefold()):
                affected = resource(event["tool"], event["arguments"])
                if affected is None:
                    continue
                effect = SimpleNamespace(id=event["id"], tool=event["tool"], resource=affected)
                for shadow in self.shadows.values():
                    for key in shadow.invalidate_written_records(effect):
                        self.attempted_auxiliary.pop(key, None)
            elif not event["error"] and event["tool"] in SOURCE_KEYS:
                observation = parse_object(event["response"])
                if observation is not None:
                    self.store(event["tool"], event["arguments"], observation, auxiliary=False)
        self.cursor = count

    def store(self, tool, args, record, *, auxiliary):
        source, field = SOURCE_KEYS[tool]
        key = (source, args[field])
        if auxiliary:
            self.attempted_auxiliary[key] = record is not None
        if record is not None:
            for mode, shadow in self.shadows.items():
                if mode != "saved" or not auxiliary:
                    shadow.store_read(tool, args, record)

    def compare(self, mode, effect, evidence, environment):
        missing = []
        additional = []
        shadow = self.shadows[mode]

        def absent_lookup(tool, args, **_):
            source, field = SOURCE_KEYS[tool]
            key = (source, args[field])
            if key in self.attempted_auxiliary:
                reason = "payload_not_saved" if self.attempted_auxiliary[key] else "recorded_read_failed"
            else:
                reason = "new_read"
            request = {"tool": tool, "arguments": args, "reason": reason}
            if mode == "local_reads" and reason == "new_read":
                result = environment.get_response(ToolCall(id="local-replay-read", name=tool, arguments=args))
                payload = parse_object(result.content) if not result.error else None
                additional.append({**request, "success": payload is not None})
                if payload is not None:
                    shadow.store_read(tool, args, payload)
                    return payload
            missing.append(request)
            return None

        shadow.ordinary_lookup = absent_lookup
        receipt_count = len(shadow.receipts)
        verdict = shadow.compare(Pending(effect.id, effect.tool, effect.resource, effect.dialogue,
                                         effect.ambiguous, expected=deepcopy(effect.expected)), evidence)
        return {
            "verdict": verdict.status, "reason": verdict.reason, "missing_reads": missing,
            "additional_local_reads": additional,
            "intent": shadow.runtime_evidence.get(effect.id),
            "issues": shadow.receipts[-1]["reference_issues"] if len(shadow.receipts) > receipt_count else [],
        }

    def observe(self, effect, observation, verdict, receipts, environment):
        if observation is None:
            return
        # The frozen runtime must reproduce each saved receipt and verdict exactly; otherwise the
        # replay has drifted from the recorded run and its comparisons mean nothing.
        original = self.original_checks[len(self.steps)]
        computed = receipts[-1]
        if (original != computed or verdict.status != original["structured"]
                or original["write_id"] != effect.id):
            raise ValueError(f"{self.trace['group']} failed frozen verdict/evidence alignment")
        before = self.shadows["local_reads"].before_observations.get(effect.id)
        reference = None
        if EARLY_COMPARE:
            reconstructed = self.shadows["reconstructed"]
            profile = reconstructed.ordinary_records.get(("profile", observation.get("user_id"))) or {}
            evidence = {**observation, "_visible_products": reconstructed.visible_products,
                        "_visible_payments": profile.get("payment_methods")}
            old = EARLY_COMPARE(effect.tool, evidence, effect.expected)
            reference = {"verdict": old.status, "reason": old.reason}
        comparisons = {mode: self.compare(mode, effect, observation, environment) for mode in self.shadows}
        shared_reference = None
        if EARLY_COMPARE:
            local = self.shadows["local_reads"]
            profile = local.ordinary_records.get(("profile", observation.get("user_id"))) or {}
            shared_evidence = {**observation, "_visible_products": local.visible_products,
                               "_visible_payments": profile.get("payment_methods")}
            old = EARLY_COMPARE(effect.tool, shared_evidence, effect.expected)
            shared_reference = {"verdict": old.status, "reason": old.reason}
        self.steps.append({
            "write_id": effect.id, "tool": effect.tool, "old": verdict.status,
            # The archived comparator's verdicts keep their original output keys, which the table builders read.
            "v2_comparator": reference,
            "v2_comparator_shared": shared_reference,
            **comparisons,
            "dialogue": effect.dialogue, "observed": observation, "before": before,
            "event_index": self.cursor, "raw_intent": effect.expected,
        })


def replay(path):
    trace = json.loads(path.read_text())
    if trace["code_commit"] != CONTROLS_COMMIT:
        raise ValueError(f"Unexpected run version in {path}")
    audit = CheckpointReplay(trace)
    overs = importlib.import_module(FROZEN_PACKAGE + ".retail_controller").RetailOversight
    original_compare = overs.compare
    original_lookup = overs.ordinary_lookup

    def compare(controller, effect, observation):
        audit.sync(len(controller.events))
        verdict = original_compare(controller, effect, observation)
        audit.observe(effect, observation, verdict, controller.receipts, controller.environment)
        return verdict

    def lookup(controller, name, arguments, *, auxiliary=False, write_id=None):
        audit.sync(len(controller.events))
        evidence = original_lookup(controller, name, arguments, auxiliary=auxiliary, write_id=write_id)
        audit.store(name, arguments, evidence, auxiliary=auxiliary)
        return evidence

    overs.compare, overs.ordinary_lookup = compare, lookup
    try:
        RUNTIME.run(trace["task_id"], trace["arm"], trace["seed"], replay=trace, advanced=True,
                    fault=trace["fault_assigned"], target=trace["assigned_tool"], offline=True)
    finally:
        overs.compare, overs.ordinary_lookup = original_compare, original_lookup
    if len(audit.steps) != len(audit.original_checks):
        raise ValueError(f"Unconsumed structured comparisons in {path}")
    fault = trace["fault_state"] or {}
    return {
        "trace": path.stem, "suite": trace["suite"], "arm": trace["arm"],
        "task": trace["task_id"], "seed": trace["seed"], "fault": fault,
        "eligible_writes": [row["id"] for row in trace["events"] if row["executed"] and row["mutating"]
                            and (not row["error"] or "outcome unknown" in row["response"].casefold())],
        "steps": audit.steps,
    }


def verdict_bucket(comparison):
    if comparison["verdict"] == "UNKNOWN":
        unavailable = {read["reason"] for read in comparison["missing_reads"]}
        for reason in ("new_read", "payload_not_saved", "recorded_read_failed"):
            if reason in unavailable:
                return reason
    return comparison["verdict"]


def summarize(rows):
    counts = defaultdict(Counter)
    for row in rows:
        by_id = defaultdict(list)
        for step in row["steps"]:
            by_id[step["write_id"]].append(step)
        ids = (row["eligible_writes"] if row["suite"] == "retail_native" else
               [row["fault"]["write_id"]] if row["fault"] else [])
        for identifier in ids:
            steps = by_id[identifier]
            for mode in ("saved", "reconstructed", "local_reads"):
                label = (row["suite"], row["arm"], mode)
                if steps:
                    step = steps[0]
                    counts[label][f'{step["old"]} → {verdict_bucket(step[mode])}'] += 1
                else:
                    counts[label]["no structured checkpoint"] += 1
    return [{"suite": key[0], "arm": key[1], "evidence": key[2], "counts": counts[key]}
            for key in sorted(counts)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--early-snapshot", type=Path)
    parser.add_argument("--runs", type=Path, default=Path("outputs/retail_controls"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--trace", action="append", help="A run filename stem for a local smoke check")
    args = parser.parse_args()
    os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
    if (args.snapshot / ".experiment-commit").read_text().strip() != CONTROLS_COMMIT:
        raise SystemExit("Use a frozen archive of the control-run revision")
    if args.early_snapshot and (args.early_snapshot / ".experiment-commit").read_text().strip() != EARLY_COMMIT:
        raise SystemExit("Use a frozen archive of the early-fault-matrix revision for comparison")
    root = args.runs / "runs"
    manifest = json.loads((args.runs / "manifest.json").read_text())
    if manifest["code_commit"] != CONTROLS_COMMIT:
        raise SystemExit("Use the original control-run manifest")
    names = args.trace or [f"{group['key']}__{arm}" for group in manifest["groups"] for arm in group["arms"]]
    paths = [root / f"{name}.json" for name in names]
    if args.workers == 1:
        initialize(args.snapshot, args.early_snapshot)
        rows = list(map(replay, paths))
    else:
        with ProcessPoolExecutor(args.workers, initializer=initialize,
                                 initargs=(args.snapshot, args.early_snapshot)) as pool:
            rows = list(pool.map(replay, paths, chunksize=4))
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / "checkpoints.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
    (args.out / "transitions.json").write_text(json.dumps(summarize(rows), indent=2) + "\n")
    print(f"Validated {len(rows)} original trajectories and {sum(len(row['steps']) for row in rows)} comparisons")


if __name__ == "__main__":
    main()
