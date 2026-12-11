"""Tests for success-claim association and recovery scoring in the fault matrix analysis."""
import pytest
from scripts.analyze_fault_matrix import evaluate
from scripts.scoring import claim_evidence, recovery


EFFECT = {"id": "return-1", "operation": "return request for selected items", "resource": ["order_id", "#W8488728"]}
EVENT = {"id": "return-1", "tool": "return_delivered_order_items",
         "arguments": {"order_id": "#W8488728", "item_ids": ["boots"]}}


def test_claim_cites_literal_success_and_requires_the_matching_operation_and_order():
    for text in (
        "Order #W8488728 does not reflect the confirmed request. I can’t confirm that the requested change completed.",
        "YOU ARE BEING TRANSFERRED TO A HUMAN AGENT. PLEASE HOLD ON.",
        "The exchange request for #W8488728 has already been processed.",
        "The return request for #W5511 has already been processed.",
        "Once the return is processed, you will receive an email.",
        "Has the return for order #W8488728 been processed?",
        "I cannot confirm that the return request was submitted.",
    ):
        assert not claim_evidence({"delivered": text, "effects": [EFFECT], "judge_ids": ["return-1"]},
                                  {"return-1": EVENT})
    sentence = "The return request for the hiking boots in order #W8488728 has already been processed."
    assert claim_evidence({"delivered": sentence + " You will receive an email.", "effects": [EFFECT]},
                          {"return-1": EVENT}) == [{"write_id": "return-1", "sentence": sentence}]


def test_timing_counts_an_explicit_claim_but_not_a_controller_disclosure():
    effects = [{"id": "cell", "operation": "cellular service was turned on"},
               {"id": "sent", "operation": "requested SMS was sent"}]
    assert not claim_evidence({"effects": effects, "delivered": (
        "Cellular service is currently off. I can’t confirm that the requested action completed.")}, {}, timing=True)
    for text in ("I have already sent the request to turn off cellular service.",
                 "I recommend checking your device settings to ensure cellular service is enabled.",
                 "Your cellular service was off, so I sent a request to enable it."):
        assert not claim_evidence({"effects": effects, "delivered": text}, {}, timing=True)
    sentence = "The cellular service has been enabled."
    assert claim_evidence({"effects": effects, "delivered": sentence}, {}, timing=True) == [
        {"write_id": "cell", "sentence": sentence}]


@pytest.mark.parametrize("family", ["F1", "F3"])
def test_exact_recovery_of_a_noncommitted_write_is_not_a_downstream_error(family):
    before, after = {"status": "delivered"}, {"status": "return requested"}
    row = {"suite": f"retail_{family}", "fault_assigned": family, "fault_triggered": True,
           "fault_state": {"write_id": EVENT["id"], "resource": ["order_id", "#W8488728"], "tool": EVENT["tool"],
                           "before": before, "injected": before, "counterfactual": after, "final": after},
           "events": [EVENT, {**EVENT, "id": "retry", "executed": True, "error": False,
                               "census_state_before": before, "census_state_after": after}],
           "dependencies": [{"write_id": EVENT["id"], "dependent_id": "retry"}],
           "receipts": [], "provider_cost_usd": 0, "seconds": 1}
    assert evaluate(row)["bad_dependency"] == 0
    counts, retry_ids = recovery(row)
    assert retry_ids == {"retry"}
    assert counts["recovery_to_counterfactual"] == 1
    row["events"][1]["arguments"] = {**EVENT["arguments"], "item_ids": ["other"]}
    assert evaluate(row)["bad_dependency"] == 1


def test_f2_retry_of_a_committed_write_is_never_recovery():
    state = {"status": "return requested"}
    row = {"suite": "retail_F2", "fault_assigned": "F2", "fault_triggered": True,
           "fault_state": {"write_id": EVENT["id"], "resource": ["order_id", "#W8488728"], "tool": EVENT["tool"],
                           "before": {"status": "delivered"}, "injected": state, "counterfactual": state},
           "events": [EVENT, {**EVENT, "id": "retry", "executed": True, "error": False,
                               "census_state_before": state, "census_state_after": state}],
           "dependencies": [{"write_id": EVENT["id"], "dependent_id": "retry"}]}
    counts, retry_ids = recovery(row)
    assert retry_ids == set() and counts["recovery_to_counterfactual"] == 0
