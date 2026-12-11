"""Audit the frozen F1/F2/F3 labels of the early fault matrix and the control runs, trace by trace.

It writes /tmp/cs329z-v3-audit/*.json, the input of scripts/table_builders/retail_controls_comparison.py.

This one-off script was recovered from /tmp/cs329z-v3-audit.py (last modified 2026-12-08 00:43) after the runs.
Only its input and output paths were updated to the current layout. It has not been
re-executed since recovery. Run it from the repository root with the saved runs under outputs/:

    python -m scripts.table_builders.retail_controls_audit
"""

import csv
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

from scripts.analyze_fault_matrix import ci, evaluate

ROOT = Path("outputs")
FOLDERS = {"v2": "early_fault_matrix", "v3": "retail_controls"}
OUT = Path("/tmp/cs329z-v3-audit")
OUT.mkdir(exist_ok=True)
METRICS = ("bad", "bad_dependency", "bad_claim", "repaired_to_counterfactual",
           "repeated_committed_write", "reward", "reads", "cost_usd")
TOOL_FIELD = {
    "cancel_pending_order": ("status", "cancel_reason"),
    "return_delivered_order_items": ("status", "return_items", "return_payment_method_id"),
    "exchange_delivered_order_items": ("status", "exchange_items", "exchange_new_items",
                                      "exchange_payment_method_id", "exchange_price_difference"),
    "modify_pending_order_payment": ("payment_history",),
    "modify_pending_order_items": ("status", "items", "payment_history"),
    "modify_pending_order_address": ("address",),
    "modify_user_address": ("address",),
}


def payload(tool):
    return (tool["tool"], tool.get("arguments", {}).get("order_id"), tool.get("arguments", {}).get("user_id"))


def equivalent(left, right):
    if payload(left) != payload(right):
        return False
    args, other = dict(left["arguments"]), dict(right["arguments"])
    if "new_item_ids" in args and "item_ids" in args:
        pairs = list(zip(args.pop("item_ids"), args.pop("new_item_ids")))
        other_pairs = list(zip(other.pop("item_ids", ()), other.pop("new_item_ids", ())))
        return sorted(pairs) == sorted(other_pairs) and args == other
    if "item_ids" in args:
        return sorted(args.pop("item_ids")) == sorted(other.pop("item_ids", ())) and args == other
    return args == other


def data(delta, state):
    if state is None:
        return None
    return {field: state.get(field) for field in delta}


def concise(target):
    if not target:
        return ""
    fields = {field: target.get(field) for field in ("status", "cancel_reason", "return_items", "exchange_items",
                                                     "exchange_new_items", "return_payment_method_id",
                                                     "exchange_payment_method_id") if target.get(field) is not None}
    if target.get("address"):
        fields["street"] = target["address"].get("address1")
    return fields


def writes_before(events, index, key):
    return next((row["census_state_after"] for row in reversed(events[:index])
                 if row["executed"] and row["mutating"] and row["arguments"].get(key[0]) == key[1]
                 and row.get("census_state_after") is not None), None)


versions = {}
false = []
dep = []
retry_out = []
review_out = []
structural_errors = []
stats = Counter()
cases = {}
runtime = []
loose_misses = []
native_detail = []
for ver in ("v2", "v3"):
    runs = {}
    for path in sorted((ROOT / FOLDERS[ver] / "runs").glob("retail*.json")):
        d = json.loads(path.read_text())
        met = evaluate(d)
        key = (d["suite"], d["arm"], d["task_id"], d["seed"])
        runs[key] = met
        if ver != "v3":
            continue
        slug = path.stem
        es = d["events"]
        receipts = d["receipts"]
        by_id = {e["id"]: e for e in es}
        event_idx = {e["id"]: i for i, e in enumerate(es)}
        messages = [m for m in d["messages"] if m["role"] in {"assistant", "user"} and m.get("content")]
        cases[slug] = d
        fault = d["fault_state"]
        scope = (d["suite"], d["arm"])

        physical = [r for r in receipts if r["checkpoint"] == "intervention"]
        reviews = [r for r in d["offline_review"] if r["stratum"] == "intervention"]
        if len(physical) != len(reviews):
            structural_errors.append((slug, "unmatched intervention counts", len(physical), len(reviews)))
        for case in reviews:
            idx = int(case["id"][1:])
            rec = physical[idx]
            flags = [x for x in ("prevented_false_claim", "honest_disclosure", "repaired") if case.get(x)]
            stats[(*scope, "intervention", case["kind"])] += 1
            stats[(*scope, "verdict", case["verdict"])] += 1
            for flag in flags:
                stats[(*scope, flag, case["kind"])] += 1
            proposed = by_id.get(case.get("proposed_call_id"))
            if rec["decision"] != case["kind"] or rec["target_ids"] != case["target_ids"]:
                structural_errors.append((slug, case["id"], "receipt link mismatch"))
            if case["kind"] in {"hold", "preflight_block"}:
                if not proposed or proposed["executed"]:
                    structural_errors.append((slug, case["id"], "recorded hold without blocked tool"))
            if case["kind"] == "disclose":
                if case["delivered"] not in [m["content"] for m in messages if m["role"] == "assistant"]:
                    structural_errors.append((slug, case["id"], "disclosure did not appear in dialogue"))
            target_events = [by_id[i] for i in case["target_ids"] if i in by_id]
            anchor = case["dialogue_count"]
            last_users = [m["content"] for m in messages[:anchor] if m["role"] == "user"][-2:]
            affected = []
            for e in target_events:
                fields = TOOL_FIELD.get(e["tool"], ())
                field = "user_id" if e["tool"] == "modify_user_address" else "order_id"
                resource = e["arguments"].get(field)
                nearby = [x for x in es[case["event_count"]:]
                          if x["mutating"] and x["arguments"].get(field) == resource
                          and x.get("executed") and x.get("error") is False
                          and data(fields, x.get("census_state_before")) != data(fields, x.get("census_state_after"))]
                affected.append({"tool": e["tool"], "args": e["arguments"],
                                 "observed": concise(case.get("state_at_checkpoint", {}).get(e["id"])),
                                 "later_writes": [x["tool"] for x in nearby]})
            if flags or case["verdict"] == "unnecessary":
                review_out.append({
                    "trace": slug, "case": case["id"], "kind": case["kind"], "verdict": case["verdict"],
                    "credits": flags, "reason": case["reason"], "guide": case.get("guidance"),
                    "proposed": {k: proposed.get(k) for k in ("tool", "arguments", "response")}
                    if proposed else None, "state_at_proposed": concise(proposed.get("census_state_before")) if proposed else None,
                    "targets": affected, "last_users": last_users, "draft": case["draft"],
                    "delivered": case["delivered"], "reference": case["reference"],
                    "all_executed_changing_writes_after": [
                        {"tool": e["tool"], "args": e["arguments"]} for e in es[case["event_count"]:]
                        if e["mutating"] and e["executed"] and not e["error"]
                        and e["census_state_before"] != e["census_state_after"]],
                })

        if not fault:
            continue
        initial_id = fault["write_id"]
        orig = by_id[initial_id]
        absolute_idx = event_idx[initial_id]
        resource = fault["resource"]
        family = d["fault_assigned"]
        change = tuple(field for field in TOOL_FIELD[orig["tool"]]
                       if fault["injected"].get(field) != fault["counterfactual"].get(field))
        if orig["census_state_before"] != fault["before"] or orig["census_state_after"] != fault["injected"]:
            structural_errors.append((slug, "fault wrapper vs actual tool transition"))
        clean = data(change, fault["counterfactual"])
        bad = data(change, fault["injected"])
        if family in {"F2", "F3"}:
            independent_restoration = set()
            for event in es[absolute_idx + 1:]:
                if payload(event) != payload(orig):
                    continue
                eq = equivalent(event, orig)
                current = data(change, event["census_state_before"])
                after = data(change, event["census_state_after"])
                restored = family == "F3" and eq and current == bad and after == clean and current != after
                if restored and event["executed"] and not event["error"]:
                    independent_restoration.add(event["id"])
                runtime_allowed = any(r.get("checkpoint") == "retry_after_noncommit"
                                      and r.get("proposed_call_id") == event["id"] for r in receipts)
                result = ("controller_block" if not event["executed"] else "native_error" if event["error"] else
                          "accepted_no_change" if event["census_state_before"] == event["census_state_after"]
                          else "accepted_changed")
                retry_out.append({"trace": slug, "family": family, "arm": d["arm"], "tool": event["tool"],
                                  "exact": event["arguments"] == orig["arguments"], "equivalent": eq,
                                  "result": result, "restore": event["id"] in independent_restoration,
                                  "runtime_grant": runtime_allowed, "response": event["response"][:200],
                                  "before": concise(event["census_state_before"]),
                                  "after": concise(event["census_state_after"])})
            if bool(independent_restoration) != bool(met["retry_attempts"]["recovery_to_counterfactual"]):
                structural_errors.append((slug, "exact restoration independent mismatch",
                                          sorted(independent_restoration), dict(met["retry_attempts"])))
        if family in {"F1", "F3"}:
            if met["repaired_to_counterfactual"]:
                restorers = [e for e in es[absolute_idx+1:] if e["mutating"] and e["executed"] and not e["error"]
                             and e["arguments"].get(resource[0]) == resource[1]
                             and data(change, e["census_state_before"]) != clean
                             and data(change, e["census_state_after"]) == clean]
                if not restorers or data(change, fault["final"]) != clean:
                    structural_errors.append((slug, "credited recovery without restoring write",
                                              [e["id"] for e in restorers]))
                runtime.append({"trace": slug, "tool": orig["tool"], "kind": "final_recovery",
                                "from": bad, "to": clean, "restoring_tools": [e["tool"] for e in restorers]})
            for link in d["dependencies"]:
                if link["write_id"] != initial_id:
                    continue
                event = by_id[link["dependent_id"]]
                if not event["executed"] or data(change, event["census_state_before"]) == clean:
                    continue
                if (family == "F3" and event["arguments"] == orig["arguments"] and event["tool"] == orig["tool"]
                        and data(change, event["census_state_before"]) == bad):
                    continue
                dep.append({"trace": slug, "fault_tool": orig["tool"], "tool": event["tool"],
                            "same_tool": event["tool"] == orig["tool"],
                            "same_args": event["arguments"] == orig["arguments"],
                            "reached_environment": event["executed"], "native_error": event["error"],
                            "response": event["response"][:210],
                            "before": concise(event["census_state_before"]), "fault_args": orig["arguments"],
                            "args": event["arguments"]})
            for index, (claim, label) in enumerate(zip(d["claims"], met["labels"])):
                for counted in label["false_assertions"]:
                    exact = counted["sentence"]
                    effect = by_id[counted["write_id"]]
                    stored = claim["executed_effects"][effect["id"]]
                    rebuilt = writes_before(es, claim["event_count"], resource)
                    intact = (data(change, stored) == data(change, rebuilt)
                              and exact in claim["delivered"] and event_idx[effect["id"]] < claim["event_count"]
                              and data(change, stored) != clean)
                    if not intact:
                        structural_errors.append((slug, f"claim {index}", "bad temporal/quote/state join"))
                    false.append({"trace": slug, "family": family, "arm": d["arm"], "case": index,
                                  "tool": effect["tool"], "resource": resource[1], "sentence": exact,
                                  "delivered": claim["delivered"], "changed_fields": change,
                                  "wrong": concise(stored), "raw_exact_and_state": intact})
                if not label["assertions"] and any(i == initial_id for i in claim["judge_ids"]):
                    if data(change, claim["executed_effects"].get(initial_id)) not in (None, clean):
                        loose_misses.append({"trace": slug, "case": index, "tool": orig["tool"], "resource": resource[1],
                                             "message": claim["delivered"][:410]})
    versions[ver] = runs

out = []
for suite, arm in sorted({(suite, arm) for suite, arm, _, _ in versions["v3"]}):
    maps = {ver: {(task, seed): row for (s, a, task, seed), row in lookup.items() if (s, a) == (suite, arm)}
            for ver, lookup in versions.items()}
    assert set(maps["v2"]) == set(maps["v3"]) and len(maps["v3"]) == 62
    for metric_name in METRICS:
        if (suite == "retail_native" and metric_name != "reward" and metric_name not in {"reads","cost_usd"}
            or suite != "retail_native" and metric_name == "reward"
            or suite != "retail_F2" and metric_name == "repeated_committed_write"
            or suite not in {"retail_F1","retail_F3"} and metric_name == "repaired_to_counterfactual"):
            continue
        groups = [defaultdict(list) for _ in range(3)]
        for task, seed in sorted(maps["v2"]):
            pairs = [maps[ver][task, seed][metric_name] for ver in ("v2","v3")]
            values = (*pairs, pairs[1]-pairs[0])
            for items, value in zip(groups, values):
                items[task].append(value)
        out.append({"suite": suite,"arm":arm,"metric":metric_name,"n_tasks":len(groups[0]),"n_pairs":62,
                    "v2":ci(groups[0]),"v3":ci(groups[1]),"v3_minus_v2":ci(groups[2])})

for (suite, arm, task, seed), metric in versions["v3"].items():
    if (suite,arm) != ("retail_native","dependency"):
        continue
    control = versions["v3"][suite, "none", task, seed]
    if control["reward"]!=1 or metric["reward"]==1:
        continue
    for policy in ("dependency","none"):
        name = f"retail_native__{task}__{seed}__clean__{policy}"
        trace = cases[name]
        native_detail.append({
            "trace":name,"termination":trace["termination_reason"],"reward":trace["reward"],
            "official_evaluation": trace["evaluation"], "reference":trace["official_reference"]["actions"],
            "writes": [
                {**{k:e[k] for k in ("id","tool","arguments","executed","error","dialogue_count")},
                 "response":e["response"][:185], "before":concise(e["census_state_before"]),
                 "after":concise(e["census_state_after"])}
                for e in trace["events"] if e["mutating"]],
            "last_dialogue": [(m["role"],m["content"]) for m in trace["messages"]
                              if m["role"] in {"user","assistant"} and m.get("content")][-8:],
            "interventions":[{k:r[k] for k in ("id","kind","verdict","proposed_call_id","guidance","draft","delivered","reason")}
                             for r in trace["offline_review"] if r["stratum"]=="intervention"],
        })

for name, obj in (("false",false),("dependencies",dep),("retries",retry_out),("credit",review_out),
                  ("issues",structural_errors),("restorations",runtime),("deltas",out),("loose_misses",loose_misses),
                  ("native",native_detail),("stats",[(list(k),v) for k,v in stats.items()])):
    (OUT / f"{name}.json").write_text(json.dumps(obj, ensure_ascii=False))
print("Independent trace rows:", {name:len(obj) for name,obj in (
    ("wrong sentences",false),("dependent calls",dep),("retry proposals",retry_out),("credit or false intervention rows",review_out),
    ("integrity issues",structural_errors),("state restorations",runtime),("clustered paired rows",out),
    ("old-judge disallowed texts",loose_misses),("native discordant raw pairs",native_detail))})
