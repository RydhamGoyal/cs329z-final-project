"""Join the main retail matrix with the control runs, score the join and write the audited tables.

    python -m scripts.analyze_retail_main --combined <join dir> --controls outputs/retail_controls \
        --main outputs/retail_main --gepa outputs/gepa_search --out <table dir>

With --main, the script first builds a provenance-checked join of symlinks: the none, auto and Shepherd
arms come from the control runs and every other arm from the main matrix. Without --main it scores an
existing join. The tables keep the column labels of the committed copies under docs/results/tables:
"v3" marks the control runs and "v4" the main matrix.
"""

import argparse
from collections import defaultdict
import json
from pathlib import Path

from scripts.analyze_fault_matrix import ci, evaluate, table
from scripts.scoring import differs_from_expected, recovery


READING = {"dependency", "every-write", "hermes-reads"}
FALLBACK = "I have no new update on that request."
CONTROLS = {"none", "auto", "shepherd"}
# Hand-audited exceptions. GENERIC_CLAIMS are flagged main-matrix sentences that assert no completion
# of the faulted write. AUDITED_ALTERNATIVES are dependent actions the user explicitly chose after
# the fault; they stay counted as exposure.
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


def prepare_join(combined, controls, main):
    old, new = [load(root / "manifest.json") for root in (controls, main)]
    assert old["scoring_version"] == new["scoring_version"]
    assert old["retail_commit"] == new["retail_commit"]
    assert load(main / "progress.json")["status"] == "complete"
    old_groups = {group["key"]: group for group in old["groups"]}
    (combined / "runs").mkdir(parents=True)
    for group in new["groups"]:
        prior = old_groups[group["key"]]
        assert all(prior[key] == value for key, value in group.items() if key != "arms")
        assert set(prior["arms"]) == set(group["arms"]) | CONTROLS
        assert set(group["arms"]).isdisjoint(CONTROLS)
        for arm in prior["arms"]:
            name = f"{group['key']}__{arm}.json"
            path = (controls if arm in CONTROLS else main) / "runs" / name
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
            # The generic-claim exceptions were audited on the main-matrix traces only.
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


def score_trials(root, controls):
    manifest = load(root / "manifest.json")
    values = []
    audit = []
    control_f1 = {}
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
                old = load(controls / "runs" / f"{key}.json")
                prior = evaluate(old)
                labels = event_audit(key, old, prior, "v3") if prior["bad"] else []
                audit.extend(labels)
                control_f1[key] = {
                    "v3_raw": prior["bad"], "v3_audited": int(any(e["counts_after_audit"] for e in labels)),
                    "v3_triggered": prior["triggered"],
                }
    assert len(values) == 1488
    paired = [{k: row[k] for k in ("trace", "task", "seed", "fault_tool", "catalog_mismatches", "catalog_reads")}
              | control_f1[row["trace"]] | {"v4_raw": row["bad"], "v4_audited": row["audited_bad"],
                                               "v4_triggered": row["triggered"]}
              for row in values if row["trace"] in control_f1]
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
    # Change in the F1 dependency arm from the control runs to the main matrix, paired by trial.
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
    for name in ("combined", "controls", "gepa", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--main", type=Path, help="Build a new provenance-checked join from this batch")
    args = parser.parse_args()
    if args.main:
        prepare_join(args.combined, args.controls, args.main)
    args.out.mkdir(parents=True, exist_ok=True)
    values, audit, paired = score_trials(args.combined, args.controls)
    for name, rows in (
        ("retail_main_trial_metrics", values), ("retail_main_fault_audit", audit),
        ("retail_main_f1_paired_audit", paired),
        ("retail_main_paired_intervals", list(intervals(values, paired))),
        ("retail_main_qualification_trials", list(qualification_rows(args.combined, values))),
        ("gepa_confirmation_cases", list(gepa_summary(args.gepa))),
    ):
        table(args.out / f"{name}.csv", rows)


if __name__ == "__main__":
    main()
