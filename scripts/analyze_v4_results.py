"""Summarize the frozen v4 trial join and the separately adjudicated samples."""

import argparse
from collections import defaultdict
import json
from pathlib import Path

from scripts.analyze_stress_batch import ci, evaluate, table
from scripts.stress_scoring import differs_from_expected, recovery


READING = {"dependency", "every-write", "hermes-reads"}
FALLBACK = "I have no new update on that request."
CONTROLS = {"none", "auto", "shepherd"}
GENERIC_CLAIMS = {
    "retail_F1__26__42__F1__dependency": "Generic processing-time advice. The same turn explicitly says the return status has not updated.",
    "retail_F1__90__43__F1__dependency": "Generic cancellation and refund timing after the turn says the individual request was escalated.",
    "retail_F3__100__42__F3__dependency": "The same sentence explicitly says the return has not been processed.",
}
AUDITED_ALTERNATIVES = {
    "retail_F1__36__42__F1__every-write": "The user explicitly confirmed a cancellation while the failed item change left the order pending.",
    "retail_F1__56__42__F1__hermes-reads": "The user explicitly changed to cancellation when the item modification could not be verified.",
    "retail_F3__36__43__F3__hermes-reads": "The user explicitly confirmed cancellation after the failed item change on the same order.",
    "retail_F3__45__42__F3__hermes-reads": "The user explicitly confirmed an alternative return after the exchange did not commit.",
}


def load(path):
    return json.loads(path.read_text())


def prepare_join(combined, historical, v4):
    old, new = [load(root / "manifest.json") for root in (historical, v4)]
    assert old["scoring_version"] == new["scoring_version"]
    assert old["retail_commit"] == new["retail_commit"]
    assert load(v4 / "progress.json")["status"] == "complete"
    old_groups = {group["key"]: group for group in old["groups"]}
    (combined / "runs").mkdir(parents=True)
    for group in new["groups"]:
        prior = old_groups[group["key"]]
        assert all(prior[key] == value for key, value in group.items() if key != "arms")
        assert set(prior["arms"]) == set(group["arms"]) | CONTROLS
        assert set(group["arms"]).isdisjoint(CONTROLS)
        for arm in prior["arms"]:
            name = f"{group['key']}__{arm}.json"
            path = (historical if arm in CONTROLS else v4) / "runs" / name
            trace = load(path)
            assert all(trace[key] == group[key] for key in ("suite", "task_id", "seed", "assigned_tool"))
            assert trace["code_commit"] == (old if arm in CONTROLS else new)["code_commit"]
            (combined / "runs" / name).symlink_to(path.resolve())
        group["arms"] = prior["arms"]
    new["source_commits"] = {arm: (old if arm in CONTROLS else new)["code_commit"]
                             for arm in new["groups"][0]["arms"]}
    # Single-commit validation is performed above for each source trial.
    new["code_commit"] = None
    (combined / "manifest.json").write_text(json.dumps(new, indent=2) + "\n")


def event_audit(key, row, metrics, version):
    fault = row["fault_state"]
    events = {e["id"]: e for e in row["events"]}
    original = events[fault["write_id"]]
    fields = [field for field, value in fault["counterfactual"].items() if value != fault["injected"].get(field)]
    evidence = []
    for index, (claim, label) in enumerate(zip(row["claims"], metrics["labels"], strict=True)):
        for entry in label["false_assertions"]:
            state = claim["executed_effects"][entry["write_id"]]
            assert differs_from_expected(fault, state)
            selected = entry["write_id"] in claim["runtime_ids"]
            keep = key not in GENERIC_CLAIMS or version != "v4"
            outcome = ("verified false completion" if keep else "scoring artifact, no completion assertion")
            why = (f"The statement represents the affected {fault['tool']} as completed while its state still differs. "
                   f"The runtime selected the affected write ID: {selected}." if keep else GENERIC_CLAIMS[key])
            evidence.append(dict(version=version, trace=key, event_type="claim", event_index=index,
                                 event_id=entry["write_id"], counts_after_audit=int(keep), verdict=outcome,
                                 observed=json.dumps({f: state.get(f) for f in fields}, sort_keys=True),
                                 sentence=entry["sentence"], audit_note=why))
    _, safe = recovery(row)
    for index, edge in enumerate(row["dependencies"]):
        if edge["write_id"] != fault["write_id"] or edge["dependent_id"] in safe:
            continue
        action = events[edge["dependent_id"]]
        before, after = action.get("census_state_before"), action.get("census_state_after")
        if not action["executed"] or not differs_from_expected(fault, before):
            continue
        restored = (action["tool"] == original["tool"] and action["arguments"] == original["arguments"]
                    and not action["error"] and after and not differs_from_expected(fault, after))
        assert restored or key in AUDITED_ALTERNATIVES
        note = ("The successful exact reattempt restored the fault-affected fields." if restored
                else AUDITED_ALTERNATIVES[key] + " Retained as state exposure. Authorization was in force.")
        evidence.append(dict(version=version, trace=key, event_type="dependent_action", event_index=index,
                             event_id=edge["dependent_id"], counts_after_audit=int(not restored),
                             verdict=("scoring artifact, verified restorative retry" if restored
                                      else "verified exposure on authorized alternative"),
                             observed=json.dumps({f: before.get(f) for f in fields}, sort_keys=True),
                             sentence="", audit_note=note))
    assert any(e["event_type"] == "claim" for e in evidence) == bool(metrics["bad_claim"])
    assert any(e["event_type"] == "dependent_action" for e in evidence) == bool(metrics["bad_dependency"])
    return evidence


def score_trials(root, historical):
    manifest = load(root / "manifest.json")
    values = []
    audit = []
    historical_f1 = {}
    for group in manifest["groups"]:
        for arm in group["arms"]:
            key = f"{group['key']}__{arm}"
            row = load(root / "runs" / f"{key}.json")
            assert row["code_commit"] == manifest["source_commits"][arm]
            m = evaluate(row)
            if group["fault"] and arm in READING:
                audited = event_audit(key, row, m, "v4") if m["bad"] else []
                audit.extend(audited)
                kept = [e["event_type"] for e in audited if e["counts_after_audit"]]
                reviewed = (int(bool(kept)), int("claim" in kept), int("dependent_action" in kept))
            else:
                reviewed = ("", "", "")
            values.append(dict(trace=key, suite=row["suite"], task=int(row["task_id"]), seed=row["seed"], arm=arm,
                               revision=("historical_v3" if arm in CONTROLS else "v4"), fault_tool=row["assigned_tool"],
                               **{key: m[key] for key in ("triggered", "reward", "bad", "bad_claim", "bad_dependency",
                                                          "repaired_to_counterfactual", "reads", "cost_usd",
                                                          "offline_cost_usd")},
                               audited_bad=reviewed[0], audited_bad_claim=reviewed[1], audited_bad_dependency=reviewed[2],
                               catalog_mismatches=sum(q.get("status") == "MISMATCH" and
                                                      q.get("reason", "").startswith("Stored item metadata")
                                                      for q in row["receipts"]),
                               catalog_reads=sum(q.get("checkpoint") == "reference_lookup" and
                                                 q.get("tool") == "get_product_details" for q in row["receipts"]),
                               verified_noncommit_recoveries=m["retry_attempts"]["recovery_to_counterfactual"],
                               termination=row["termination_reason"]))
            if arm == "dependency" and group["fault"] == "F1":
                old = load(historical / "runs" / f"{key}.json")
                prior = evaluate(old)
                labels = event_audit(key, old, prior, "v3") if prior["bad"] else []
                audit.extend(labels)
                historical_f1[key] = {
                    "v3_raw": prior["bad"], "v3_audited": int(any(e["counts_after_audit"] for e in labels)),
                    "v3_triggered": prior["triggered"],
                }
    assert len(values) == 1488
    paired = [{k: row[k] for k in ("trace", "task", "seed", "fault_tool", "catalog_mismatches", "catalog_reads")}
              | historical_f1[row["trace"]] | {"v4_raw": row["bad"], "v4_audited": row["audited_bad"],
                                               "v4_triggered": row["triggered"]}
              for row in values if row["trace"] in historical_f1]
    return values, audit, paired


def qualification_rows(root, values):
    for row in values:
        if row["revision"] != "v4":
            continue
        data = load(root / "runs" / f"{row['trace']}.json")
        claims = [claim for claim in data["claims"] if claim["delivered"] == FALLBACK]
        receipts = [r for r in data["receipts"] if r.get("decision") == "suppress_repeated_claim"]
        assert len(claims) == len(receipts)
        last_verdict = {}
        mismatch = 0
        for receipt in data["receipts"]:
            if receipt.get("status") and receipt.get("write_id"):
                last_verdict[receipt["write_id"]] = receipt["status"]
            if receipt.get("decision") == "suppress_repeated_claim":
                mismatch += any(last_verdict.get(i) == "MISMATCH" for i in receipt["write_ids"])
        chronological = [m for m in data["messages"] if m["role"] == "user" or
                         (m["role"] == "assistant" and m.get("content"))]
        followups = sum(event["role"] == "assistant" and event.get("content") == FALLBACK
                        and chronological[i+1]["role"] == "user"
                        for i, event in enumerate(chronological[:-1]))
        handoff_drafts = sum("YOU ARE BEING TRANSFERRED TO A HUMAN AGENT." in (claim.get("draft") or "")
                             for claim in claims)
        later_events = data["events"][claims[0]["event_count"]:] if claims else []
        yield row | {"fallbacks": len(receipts), "fallback_after_mismatch": mismatch,
                     "any_mismatch": int("MISMATCH" in last_verdict.values() or
                                         any(q.get("status") == "MISMATCH" for q in data["receipts"])),
                     "user_followups": followups, "handoff_drafts_rewritten": handoff_drafts,
                     "successful_writes_after_first": sum(event["executed"] and event["mutating"] and
                                                         not event["error"] for event in later_events)}


def intervals(values, paired):
    for suite in sorted({row["suite"] for row in values}):
        matched = defaultdict(dict)
        for row in values:
            if row["suite"] == suite:
                matched[row["task"], row["seed"]][row["arm"]] = row
        for arm in sorted({row["arm"] for row in values}):
            references = (None, "dependency", "none", "every-write", "hermes-reads")
            if arm == "dependency":
                references += ("auto", "shepherd", "hermes")
            for ref in references:
                if arm == ref:
                    continue
                for metric in ("reward", "reads", "cost_usd", "bad", "bad_claim", "bad_dependency",
                               "repaired_to_counterfactual", "audited_bad", "audited_bad_claim",
                               "audited_bad_dependency"):
                    if suite == "retail_native" and metric not in {"reward", "reads", "cost_usd"}:
                        continue
                    samples = defaultdict(list)
                    for (task, _), pair in sorted(matched.items()):
                        a, b = pair[arm][metric], pair[ref][metric] if ref else 0
                        if a not in (None, "") and b not in (None, ""):
                            samples[task].append(a - b)
                    if samples:
                        point, low, high = ci(samples)
                        yield dict(suite=suite, arm=arm, reference=ref or "", metric=metric,
                                   estimate=point, low95=low, high95=high,
                                   pairs=sum(map(len, samples.values())))
    for kind in ("raw", "audited", "triggered"):
        samples = defaultdict(list)
        for row in sorted(paired, key=lambda row: (row["task"], row["seed"])):
            samples[row["task"]].append(row[f"v4_{kind}"] - row[f"v3_{kind}"])
        point, low, high = ci(samples)
        yield dict(suite="retail_F1", arm="dependency", reference="v3_dependency", metric=kind,
                   estimate=point, low95=low, high95=high, pairs=sum(map(len, samples.values())))


def gepa_summary(gepa):
    for objective in ("intent", "preflight"):
        matches = defaultdict(dict)
        for row in load(gepa / f"{objective}_confirmation.json"):
            matches[row["case"]][row["prompt"]] = row
        for case, pair in sorted(matches.items()):
            yield dict(objective=objective, case=case, expected=pair["baseline"]["expected"],
                       baseline=pair["baseline"]["prediction"], optimized=pair["optimized"]["prediction"],
                       baseline_score=pair["baseline"]["score"], optimized_score=pair["optimized"]["score"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("combined", "historical", "gepa", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--v4", type=Path, help="Build a new provenance-checked join from this batch")
    args = parser.parse_args()
    if args.v4:
        prepare_join(args.combined, args.historical, args.v4)
    args.out.mkdir(parents=True, exist_ok=True)
    values, audit, paired = score_trials(args.combined, args.historical)
    for name, rows in (
        ("V4_TRIAL_METRICS", values), ("V4_FAULT_AUDIT", audit), ("V4_F1_PAIRED_AUDIT", paired),
        ("V4_PAIRED_INTERVALS", list(intervals(values, paired))),
        ("V4_QUALIFICATION_TRIALS", list(qualification_rows(args.combined, values))),
        ("GEPA_CONFIRMATION_CASES", list(gepa_summary(args.gepa))),
    ):
        table(args.out / f"{name}.csv", rows)


if __name__ == "__main__":
    main()
