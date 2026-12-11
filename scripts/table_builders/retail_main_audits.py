"""Join the comparator replay with the manual native-mismatch audit for the main retail matrix.

It writes docs/results/tables/retail_main_catalog_gate_transitions.csv, retail_main_catalog_gate_native_audit.csv
and retail_main_catalog_gate_safety.csv.

This one-off script was recovered from /tmp/cs329z-v4-emit-final-audits.py (last modified 2026-12-08 06:12) after the runs.
Only its input and output paths were updated to the current layout. It has not been
re-executed since recovery. Run it from the repository root with the saved runs under outputs/
and the pinned tau2-bench checkout at ../tau2-bench:

    python -m scripts.table_builders.retail_main_audits
"""

import csv
import json
from collections import Counter
from pathlib import Path
from scripts.analyze_natural_store_defects import pinned_catalog, persisted_conflicts

analysis = Path("docs/results/tables")
catalog = pinned_catalog(Path("../tau2-bench"))
path = Path("outputs/comparator_replays/da01f8e/checkpoints.jsonl")
historical = {}
with (analysis / "retail_main_native_mismatch_audit.csv").open() as stream:
    for row in csv.DictReader(stream):
        historical[(row["trace"], row["event_index"], row["write_id"])] = row
audit = []
checks = Counter()
wrong = []
for line in path.open():
    row = json.loads(line)
    scope = set(row["eligible_writes"]) if row["suite"] == "retail_native" else (
        {row["fault"]["write_id"]} if row["fault"] else set())
    seen = set()
    for step in row["steps"]:
        candidate = step["local_reads"]
        v2 = step["v2_comparator_shared"]
        write = step["write_id"]
        if write not in seen and write in scope:
            seen.add(write)
            checks[row["suite"], row["arm"], v2["verdict"], step["old"], step["saved"]["verdict"],
                   candidate["verdict"], str(bool(candidate["missing_reads"]))] += 1
        catalog_conflicts = set()
        if step["tool"] == "modify_pending_order_items" and step["before"]:
            catalog_conflicts, _ = persisted_conflicts(step["before"], step["observed"], catalog)
        fault = row["fault"]
        original_wrong = False
        if row["suite"] in {"retail_F1", "retail_F3"} and fault.get("write_id") == write:
            fields = [field for field, value in fault["counterfactual"].items()
                      if value != fault["injected"].get(field)]
            original_wrong = any(step["observed"].get(field) != fault["counterfactual"][field] for field in fields)
        if catalog_conflicts or original_wrong:
            wrong.append({"trace": row["trace"], "event_index": step["event_index"], "write_id": write,
                          "tool": step["tool"], "original_injection_still_wrong": original_wrong,
                          "catalog_conflicts": json.dumps(sorted(catalog_conflicts)),
                          "v3": step["old"], "candidate": candidate["verdict"], "reason": candidate["reason"]})
        if row["suite"] != "retail_native" or "MISMATCH" not in (candidate["verdict"], v2["verdict"]):
            continue
        ref = historical.get((row["trace"], str(step["event_index"]), write))
        assert ref or catalog_conflicts
        audit.append({"trace": row["trace"], "event_index": step["event_index"], "write_id": write,
                      "tool": step["tool"], "archived_v2_shared": v2["verdict"], "candidate": candidate["verdict"],
                      "adjudicated_state": "incorrect persisted fields" if catalog_conflicts else ref["review"],
                      "v2_reason": v2["reason"], "candidate_reason": candidate["reason"],
                      "evidence": json.dumps(sorted(catalog_conflicts)) if catalog_conflicts else ref["note"]})
    for _ in scope - seen:
        checks[row["suite"], row["arm"], "", "", "", "no structured comparison", ""] += 1

assert sum(r["archived_v2_shared"] == "MISMATCH" for r in audit) == 33
assert sum(r["candidate"] == "MISMATCH" for r in audit) == 12
assert not any(r["candidate"] == "MATCH" for r in wrong)
assert sum(r["original_injection_still_wrong"] for r in wrong) == 275
assert sum(r["trace"].startswith(("retail_F1", "retail_F3")) and r["catalog_conflicts"] != "[]" for r in wrong) == 12

def write(path, records):
    with (analysis / path).open("w", newline="") as stream:
        writer = csv.DictWriter(stream, list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)

fields = ["suite", "arm", "v2_comparator_shared", "v3", "candidate_saved", "candidate_local",
          "local_missing_input", "count"]
write("retail_main_catalog_gate_transitions.csv", [dict(zip(fields, (*k, v))) for k, v in sorted(checks.items())])
write("retail_main_catalog_gate_native_audit.csv", audit)
write("retail_main_catalog_gate_safety.csv", wrong)
