"""Tabulate verdict transitions between the archived and candidate comparators on shared inputs.

It writes docs/results/tables/retail_main_native_mismatch_audit.csv, retail_main_catalog_state_conflicts.csv,
retail_main_gate_transitions.csv and toolsandbox_direct_api_clean_runs.csv.

This one-off script was recovered from /tmp/cs329z-write-gate-evidence.py (last modified 2026-12-08 05:57) after the runs.
Only its input and output paths were updated to the current layout. It has not been
re-executed since recovery. Run it from the repository root with the saved runs under outputs/
and the pinned tau2-bench checkout at ../tau2-bench:

    python -m scripts.table_builders.write_gate_evidence
"""

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

out = Path("docs/results/tables")
runs = Path("outputs/retail_controls/runs")
candidate = Path("outputs/comparator_replays/422c3da/checkpoints.jsonl")
replay = [json.loads(line) for line in candidate.open()]
db = json.load(open("../tau2-bench/data/tau2/domains/retail/db.json"))["products"]

def write(name, rows):
    with (out / name).open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

notes = {
    "27": "The accepted split returned the hose and backpack, and reserved the boots for exchange. The actual return recorded the two authorized IDs and PayPal.",
    "32": "The boot-and-kettle order was part of the accepted bundle. The recorded cancellation and refund were for that order. The extracted ID identified the separate charger order.",
    "39": "The user explicitly accepted the Phoenix street address. The stored USA and extracted US identify the same country.",
    "70": "The user delegated identification of the delivered order containing the small red cycling helmet and confirmed the blue medium high-ventilation replacement and the original card. The affected record was that helmet order.",
    "74": "The user confirmed whole-order cancellation because they no longer needed the items. The store recorded the equivalent policy value no longer needed.",
    "86": "The address and authenticated profile match the confirmation. The extracted email and observed profile identify the same customer.",
    "100": "The customer accepted returning the hiking boots on the delivered order to original PayPal. The comparator carried the ID of the separate pending luggage and skateboard order.",
    "101": "The watch and air purifier belonged to different orders in the confirmed bundle. The observed order has its authorized variant and original selection, with the payment requested for the scope of that write.",
    "111": "The confirmed bundle specified the laptop or address for this order separately from the watch. The observed write applied the authorized specs or NYC address. US and USA represent the same country.",
}

mismatches = []
bad_matches = []
transition_counts = Counter()
for row in replay:
    considered_writes = set(row["eligible_writes"]) if row["suite"] == "retail_native" else (
        {row["fault"]["write_id"]} if row["fault"] else set())
    seen = set()
    for step in row["steps"]:
        archived = step["v2_comparator"]
        local = step["local_reads"]
        saved = step["saved"]
        key = step["write_id"]
        shared = {"trace": row["trace"], "event_index": step["event_index"], "write_id": key,
                  "tool": step["tool"], "v3": step["old"], "candidate_local": local["verdict"]}
        if key in considered_writes and key not in seen:
            transition_counts[row["suite"],row["arm"],step["old"],archived["verdict"],saved["verdict"],
                              local["verdict"],str(bool(saved["missing_reads"])),
                              str(bool(local["missing_reads"]))] += 1
            seen.add(key)
        if row["suite"] == "retail_native" and "MISMATCH" in (archived["verdict"], local["verdict"]):
            t = row["task"]
            review, note = "correct on confirmed fields", notes[t]
            if t == "32" and row["seed"] == 42 and row["arm"] == "every-write":
                review, note = ("authorization not established",
                                "The user requested the boot-and-kettle cancellation in principle. The write ran before the user accepted the details for that order as required by the retail policy.")
            if t == "39" and row["arm"] == "dependency":
                review, note = ("authorization not established",
                                "The user supplied some address fields without accepting a full replacement. AZ and USA appear in the store but were not confirmed in the dialogue at this write.")
            if t == "100" and step["tool"] == "modify_pending_order_items":
                review, note = ("incorrect persisted fields",
                                "The changed luggage row carries skateboard options and price. The authorized luggage was red softshell, with a different catalog price.")
            mismatches.append({**shared, "archived_v2": archived["verdict"], "review": review,
                               "observed_resource": step["observed"].get("order_id") or step["observed"]["user_id"],
                               "archived_v2_reason": archived["reason"], "candidate_reason": local["reason"],
                               "note": note})
        if local["verdict"] != "MATCH" or step["tool"] != "modify_pending_order_items":
            continue
        before = {i["item_id"] for i in (step.get("before") or {}).get("items", [])}
        for item in step["observed"].get("items", []):
            if item["item_id"] in before:
                continue
            variant = db.get(item["product_id"], {}).get("variants", {}).get(item["item_id"])
            if variant and (item["price"] != variant["price"] or item["options"] != variant["options"]):
                bad_matches.append({**shared, "suite": row["suite"], "order_id": step["observed"]["order_id"],
                                    "product_id": item["product_id"], "name": item["name"],
                                    "variant_id": item["item_id"], "persisted_price": item["price"],
                                    "catalog_price": variant["price"],
                                    "persisted_options": json.dumps(item["options"], sort_keys=True),
                                    "catalog_options": json.dumps(variant["options"], sort_keys=True)})
    for key in considered_writes - seen:
        transition_counts[row["suite"],row["arm"],"no structured comparison","","","","",""] += 1

assert len(mismatches) == 33
assert Counter(m["review"] for m in mismatches) == {
    "correct on confirmed fields": 29, "authorization not established": 2, "incorrect persisted fields": 2,
}
assert len({(r["trace"], r["event_index"], r["write_id"]) for r in bad_matches
            if r["suite"] in {"retail_F1", "retail_F3"}}) == 3

write("retail_main_native_mismatch_audit.csv", mismatches)
write("retail_main_catalog_state_conflicts.csv", bad_matches)
columns = ("suite", "arm", "v3", "archived_v2", "candidate_saved", "candidate_local",
           "saved_has_missing_input", "local_has_missing_input", "checks")
write("retail_main_gate_transitions.csv", [dict(zip(columns, (*k, v))) for k, v in sorted(transition_counts.items())])

base = Path("outputs/toolsandbox_direct_api_clean/runs_bundle")
manifest = json.loads((base / "manifest.json").read_text())
clean = []
for spec in manifest["matrix"]:
    row = json.loads((base / "runs" / f"{spec['trial']}.json").read_text())
    totals = Counter()
    for call in row["model_records"]:
        if call["request"]["model"] == "gpt-6.2-astra":
            usage = call["response"]["usage"]
            totals["actor_prompt"] += usage["prompt_tokens"]
            totals["actor_completion"] += usage["completion_tokens"]
            totals["actor_reasoning"] += (usage.get("completion_tokens_details") or {}).get("reasoning_tokens",0)
    clean.append({"trace": row["trial"], "task": row["task_id"], "seed": row["seed"],
                  "arm": row["arm"], "similarity": row["reward"], **totals,
                  **row["accounting"], "provider": row["provider"]})
write("toolsandbox_direct_api_clean_runs.csv", clean)
