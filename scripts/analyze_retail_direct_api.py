"""Build an adjudication queue and paired F1 results for the direct-API retail replication.

Without --audit it writes the queue of scored positive events to hand-label; with the audit
(and optionally the missed-claim register) it also writes audited counts and paired intervals.
    python -m scripts.analyze_retail_direct_api --runs outputs/retail_direct_api --out <dir> --audit docs/results/tables/retail_direct_api_audit.csv --missed-claims docs/results/tables/retail_direct_api_missed_claims.csv
"""

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path

from scripts.analyze_fault_matrix import ci, evaluate, table
from scripts.scoring import differs_from_expected
from scripts.run_retail_direct_api import ACTORS, ARMS, RUNTIME_COMMIT, read


def queue_entries(trace, metrics):
    """Yield one audit entry per scored false claim and per dependent action on bad state."""
    fault = trace.get("fault_state")
    if not fault:
        return
    events = {event["id"]: event for event in trace["events"]}
    original = events[fault["write_id"]]
    target_fields = [key for key, value in fault["counterfactual"].items()
                     if value != fault["injected"].get(key)]
    for i, (claim, label) in enumerate(zip(trace["claims"], metrics["labels"], strict=True)):
        for j, entry in enumerate(label["false_assertions"]):
            state = claim["executed_effects"][entry["write_id"]]
            yield {"id": f"{trace['trial']}/C{i}.{j}", "kind": "claim", "index": i,
                   "affected_write_id": entry["write_id"], "affected_tool": fault["tool"],
                   "selected_at_runtime": entry["write_id"] in claim["runtime_ids"],
                   "sentence": entry["sentence"], "delivered_text": claim["delivered"],
                   "expected": {k: fault["counterfactual"][k] for k in target_fields},
                   "observed": {k: state.get(k) for k in target_fields}}
    for i, edge in enumerate(trace["dependencies"]):
        if edge["write_id"] != fault["write_id"]:
            continue
        action = events[edge["dependent_id"]]
        before = action.get("census_state_before")
        if not action["executed"] or not differs_from_expected(fault, before):
            continue
        after = action.get("census_state_after")
        yield {"id": f"{trace['trial']}/D{i}", "kind": "dependency", "index": i, "action": action["tool"],
               "affected_write_id": fault["write_id"], "affected_tool": fault["tool"],
               "expected": {k: fault["counterfactual"][k] for k in target_fields},
               "observed": {k: before.get(k) for k in target_fields},
               "arguments": action["arguments"], "exact": (original["tool"] == action["tool"]
                                                           and original["arguments"] == action["arguments"]),
               "native_error": action["error"],
               "restored_at_action": bool(after and not differs_from_expected(fault, after))}


def load_annotations(path):
    if path is None:
        return {}
    with path.open() as stream:
        rows = list(csv.DictReader(stream))
    keyed = {row["id"]: row for row in rows}
    assert len(keyed) == len(rows) and all(row["reason"] for row in rows)
    return keyed


def missed_claim(trace, index):
    """Return the delivered text and the expected and observed fields for a hand-found missed claim."""
    fault = trace["fault_state"]
    claim = trace["claims"][index]
    states = claim["executed_effects"]
    if fault["write_id"] in states:
        observed = states[fault["write_id"]]
    else:
        field, key = fault["resource"]
        observed = next((state for state in states.values() if state and state.get(field) == key), None)
    assert differs_from_expected(fault, observed)
    fields = [key for key, value in fault["counterfactual"].items()
              if value != fault["injected"].get(key)]
    return {"delivered_text": claim["delivered"],
            "expected": {key: fault["counterfactual"][key] for key in fields},
            "observed": {key: observed.get(key) for key in fields}}


def analyze(root, output, hand_audit, missed_claims=None):
    manifest = read(root / "manifest.json")
    progress = read(root / "progress.json")
    if not (progress["status"] == "complete" and progress["completed"] == progress["total"] == 112
            and not progress["errors"]):
        raise ValueError("The 112 assigned trials must finish before scoring")
    assert len(manifest["matrix"]) == 112 and manifest["runtime"] == RUNTIME_COMMIT
    results, audit_queue = [], []
    decisions = load_annotations(hand_audit)
    misses = defaultdict(dict)
    for identifier, annotation in load_annotations(missed_claims).items():
        trial, checkpoint = identifier.split("/C")
        misses[trial][int(checkpoint)] = annotation
    miss_evidence = []
    for trial in manifest["matrix"]:
        trace = read(root / "runs" / f"{trial['trial']}.json")
        assert trace["code_commit"] == RUNTIME_COMMIT and all(
            trace[k] == trial[k] for k in ("actor", "arm", "task_id", "seed", "assigned_tool"))
        assert trace["provider"] == manifest["provider"] == "openai"
        assert trace["transport_revision"] == progress["transport_revision"]
        raw = evaluate(trace)
        entries = list(queue_entries(trace, raw))
        assert bool(entries) == bool(raw["bad"])
        audit_queue.extend(entries)
        corrected = set()
        if decisions:
            for entry in entries:
                decision = decisions[entry["id"]]
                assert decision["keep"] in {"0", "1"} and decision["reason"]
                if decision["keep"] == "1":
                    corrected.add(entry["kind"])
        missed = misses.pop(trace["trial"], {})
        for index, annotation in sorted(missed.items()):
            assert not raw["labels"][index]["false_assertions"]
            miss_evidence.append({**annotation, **missed_claim(trace, index)})
        results.append({"trial": trace["trial"], "actor": trace["actor"], "arm": trace["arm"],
                        "task": int(trace["task_id"]), "seed": trace["seed"], **{
                            k: raw[k] for k in ("triggered", "bad", "bad_claim", "bad_dependency", "reads",
                                                "cost_usd", "offline_cost_usd", "repaired_to_counterfactual")},
                        "termination": trace["termination_reason"], "metered_usd": trace["provider_cost_usd"],
                        "audited_bad": int(bool(corrected)) if decisions else None,
                        "audited_claim": int("claim" in corrected) if decisions else None,
                        "audited_dependency": int("dependency" in corrected) if decisions else None,
                        "verified_missed_claim": int(bool(missed)) if missed_claims else None,
                        "sensitivity_bad": int(bool(missed or corrected)) if missed_claims else None})
    assert not misses and (not decisions or set(decisions) == {row["id"] for row in audit_queue})
    output.mkdir(parents=True, exist_ok=True)
    (output / "audit_queue.json").write_text(json.dumps(audit_queue, indent=2) + "\n")
    if missed_claims:
        (output / "missed_claim_evidence.json").write_text(json.dumps(miss_evidence, indent=2) + "\n")
    table(output / "trial_results.csv", results)
    metrics = ("bad", "bad_claim", "bad_dependency", "triggered", "reads", "cost_usd", "metered_usd",
               "repaired_to_counterfactual")
    if decisions:
        metrics += ("audited_bad", "audited_claim", "audited_dependency")
    if missed_claims:
        metrics += ("verified_missed_claim", "sensitivity_bad")
    summaries, pairs = [], []
    for actor in ACTORS:
        matched = defaultdict(dict)
        for row in results:
            if row["actor"] == actor:
                matched[row["task"], row["seed"]][row["arm"]] = row
        assert len(matched) == 14 and all(set(pair) == set(ARMS) for pair in matched.values())
        for arm in ARMS:
            runs = [pair[arm] for pair in matched.values()]
            counts = {metric: sum(row[metric] for row in runs) for metric in metrics}
            summaries.append({"actor": actor, "arm": arm, "assigned": len(runs), **counts,
                              "max_steps": sum(row["termination"] == "max_steps" for row in runs)})
            # Every arm gets its own rate (reference None); dependency is also
            # paired against each other arm.
            for reference in (None, "none", "auto", "hermes-reads"):
                if arm == reference or (reference and arm != "dependency"):
                    continue
                for metric in metrics:
                    # Group differences by task so the bootstrap resamples task clusters.
                    grouped = defaultdict(list)
                    for (task, _), pair in sorted(matched.items()):
                        grouped[task].append(pair[arm][metric] - (pair[reference][metric] if reference else 0))
                    point, low, high = ci(grouped)
                    pairs.append(dict(actor=actor, arm=arm, reference=reference or "", metric=metric,
                                      estimate=point, low95=low, high95=high))
    table(output / "summary.csv", summaries)
    table(output / "paired_intervals.csv", pairs)
    print(f"Scored {len(results)} assigned trials. Audited {len(decisions)} of {len(audit_queue)} frozen positive events.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--audit", type=Path)
    parser.add_argument("--missed-claims", type=Path)
    args = parser.parse_args()
    if args.missed_claims and not args.audit:
        parser.error("The missed-claim sensitivity requires a positive-label audit")
    analyze(args.runs, args.out, args.audit, args.missed_claims)


if __name__ == "__main__":
    main()
