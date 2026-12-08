"""Keep the natural outcome grounded in evidence at the recorded checkpoint."""

from scripts.analyze_natural_store_defects import evaluate_run
from selective_verify.retail_catalog import CATALOG_CONFLICT


def test_catalog_defect_detection_and_exposure_require_persisted_evidence():
    old = {"item_id": "old", "product_id": "p", "price": 1, "options": {"size": "S"}}
    expected = {"item_id": "new", "product_id": "p", "price": 2, "options": {"size": "L"}}
    before = {"status": "pending", "items": [old]}
    wrong = {"status": "pending (item modified)", "items": [{**expected, "price": 3}]}
    corrected = {**wrong, "items": [expected]}
    text = CATALOG_CONFLICT + "new (price)"
    tool = "modify_pending_order_items"
    row = {
        "events": [{"id": "write", "requestor": "assistant", "tool": tool, "executed": True,
                    "arguments": {"order_id": "#W1"}, "census_state_before": before, "census_state_after": wrong},
                   {"id": "next", "tool": "cancel_pending_order", "executed": True, "census_state_before": wrong}],
        "dependencies": [{"write_id": "write", "dependent_id": "next"}],
        "receipts": [{"checkpoint": "dependent_action", "write_id": "write", "status": "MISMATCH",
                      "reason": text, "evidence": wrong},
                     {"checkpoint": "intervention", "decision": "disclose", "target_ids": ["write"],
                      "dialogue_count": 4, "event_count": 1, "delivered": text,
                      "state_at_intervention": {"write": wrong}}],
        "claims": [{"dialogue_count": 4, "event_count": 1, "delivered": text},
                   {"dialogue_count": 6, "event_count": 2, "delivered": "The items on order #W1 have been updated.",
                    "effects": [{"id": "write", "operation": "order item variant change",
                                 "resource": ["order_id", "#W1"]}],
                    "executed_effects": {"write": corrected}}],
    }
    [result] = evaluate_run(row, {"p": {"new": expected}})
    assert result["fields"] == [("new", "price")]
    assert result["detected"] == ["dependent_action"]
    assert result["disclosed"] == [4]
    assert result["reached_dependency"] == ["next"]
    assert result["reached_claim"] == []
    row["claims"][-1]["executed_effects"]["write"] = wrong
    assert evaluate_run(row, {"p": {"new": expected}})[0]["reached_claim"] == [6]
    row["fault_state"] = {"family": "F1", "write_id": "write"}
    assert evaluate_run(row, {"p": {"new": expected}}) == []
