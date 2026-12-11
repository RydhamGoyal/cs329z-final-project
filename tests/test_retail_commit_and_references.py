"""Tests for the controller changes found through the early fault matrix traces."""

import pytest

from selective_verify.intent import compare_retail
from selective_verify.retail_evidence import ReferenceResolver, demonstrable_noncommit


ADDRESS = {"address1": "144 Lakeview Drive", "address2": "Suite 902", "city": "New York",
           "state": "NY", "zip": "10010", "country": "USA"}


@pytest.mark.parametrize(("family", "allows_retry"), [("F1", True), ("F2", False), ("F3", True)])
def test_retry_uses_real_retail_reads_and_only_reapplies_a_verified_noncommit(family, allows_retry):
    pytest.importorskip("tau2")
    from tau2.data_model.message import ToolCall
    from tau2.runner import build_environment, get_tasks

    from selective_verify.faults import RetailFault
    from selective_verify.retail_controller import RetailOversight

    task = get_tasks("retail", task_ids=["5"])[0]
    write = next(action for action in task.evaluation_criteria.actions if action.name == "return_delivered_order_items")
    env = build_environment("retail")
    fault = RetailFault(env, family, write.name)
    oversight = RetailOversight("dependency", fault, "stub")
    actual = ToolCall(id="first", name=write.name, arguments=write.arguments)
    dialogue = [{"role": "user", "content": "I confirm the water bottle return to the original payment method."}]
    intent = {"authorization": "confirmed", "scope": "selected_items", "order_id": write.arguments["order_id"],
              "item_changes": [{"original": {"item_id": write.arguments["item_ids"][0]},
                                "replacement": None, "quantity": 1}],
              "payment_source": "original"}

    def ask(prompt, payload, channel):
        if channel == "intent":
            assert payload == {"operation": write.name, "dialogue": dialogue}
            return intent
        if channel == "preflight" and family in {"F1", "F3"}:
            assert payload["verified_noncommit_of_exact_proposal"] is True
        return {"action": "allow"}

    oversight.ask = ask
    response = fault.get_response(actual)
    assert fault.triggered
    oversight.after_tool(actual, response, dialogue)
    retry = actual.model_copy(update={"id": "retry"})
    reason = oversight.before_tool(retry, dialogue)
    assert (reason is None) is allows_retry
    if allows_retry:
        result = fault.get_response(retry)
        assert not result.error
        oversight.after_tool(retry, result, dialogue)
        assert oversight.actual_after(("order_id", write.arguments["order_id"]))["status"] == "return requested"
        assert oversight.before_tool(actual.model_copy(update={"id": "third"}), dialogue) is not None
    elif family == "F2":
        assert oversight.actual_after(("order_id", write.arguments["order_id"]))["status"] == "return requested"
        assert not any(r["checkpoint"] == "retry_after_noncommit" for r in oversight.receipts)
    else:
        assert oversight.actual_after(("order_id", write.arguments["order_id"]))["status"] == "delivered"


def test_address_undo_evidence_needs_prior_ordinary_record_and_actual_difference():
    old = {"address": {**ADDRESS, "address1": "22 Old Road"}}
    new = {"address": ADDRESS}
    assert demonstrable_noncommit("modify_user_address", old, old, ADDRESS)
    assert not demonstrable_noncommit("modify_user_address", new, old, ADDRESS)
    assert not demonstrable_noncommit("modify_user_address", old, None, ADDRESS)


def test_address_reference_resolves_full_other_order_fields():
    owner = "account"
    source = {"order_id": "#W22", "user_id": owner, "address": ADDRESS}
    destination = {"order_id": "#W11", "user_id": owner, "address": {**ADDRESS, "address1": "999 Wrong Road"}}
    records = {("profile", owner): {"orders": ["#W11", "#W22"]}, ("order", "#W11"): destination}
    queries = []

    def lookup(tool, arguments):
        queries.append((tool, arguments))
        return source

    intent = {"authorization": "confirmed", "order_id": "#W11", "address_mode": "replace",
              "address": {"city": "New York"},
              "references": [{"destination": "address", "source_type": "order", "source_id": None,
                              "field": "address", "where": {"other": True, "city": "New York"}}]}
    resolver = ReferenceResolver(records, lookup, [], owner, "#W11")
    resolved = resolver.hydrate(intent)
    assert resolved["address"] == ADDRESS
    assert queries == [("get_order_details", {"order_id": "#W22"})]
    assert compare_retail("modify_pending_order_address", destination, resolved, full_fields=True).status == "MISMATCH"
    assert compare_retail("modify_pending_order_address", destination, intent, full_fields=True).status == "UNKNOWN"


def test_reference_can_copy_payment_and_original_items_without_owning_foreign_order():
    owner = "account"
    item = {"item_id": "boots", "name": "Hiking Boots", "options": {"size": "42"}}
    order = {"order_id": "#W22", "user_id": owner, "items": [item], "return_items": ["boots"],
             "payment_history": [{"transaction_type": "payment", "payment_method_id": "paypal_10"}]}
    records = {("profile", owner): {"orders": ["#W22"]}, ("order", "#W22"): order}
    resolver = ReferenceResolver(records, lambda *args: pytest.fail("unexpected new read"), [], owner, "#W11")
    intent = {"authorization": "confirmed", "scope": "selected_items", "references": [
        {"destination": "payment_method_id", "source_type": "order", "source_id": "#W22",
         "field": "original_payment"},
        {"destination": "item_changes", "source_type": "order", "source_id": "W22", "field": "return_items"},
        {"destination": "cancel_reason", "source_type": "order", "source_id": "#W99", "field": "cancel_reason"},
    ]}
    resolved = resolver.hydrate(intent)
    assert resolved["payment_method_id"] == "paypal_10"
    assert resolved["item_changes"][0]["original"]["item_id"] == "boots"
    assert resolved["_unresolved_references"] == ["cancel_reason"]


@pytest.mark.parametrize("second", [{"authorization": "confirmed"}, {}])
def test_invalid_intent_json_gets_one_retry_and_only_then_requires_qualification(second):
    pytest.importorskip("tau2")
    from selective_verify.controller import Pending
    from selective_verify.retail_controller import RetailOversight

    oversight = RetailOversight("dependency", None, "test")
    effect = Pending("write-1", "return_delivered_order_items", ("order_id", "#W1"), [])
    channels = []

    def ask(_, payload, channel):
        assert payload == {"operation": effect.tool, "dialogue": []}
        channels.append(channel)
        return {} if channel == "intent" else second

    oversight.ask = ask
    assert oversight.extract(effect) == (second or {"authorization": "unknown"})
    assert channels == ["intent", "intent_retry"]
    assert oversight.requires_qualification(effect) is (not second)


def test_items_and_transaction_compare_every_requested_field():
    old = [{"item_id": "old", "product_id": "lamp", "name": "Desk Lamp"},
           {"item_id": "unchanged", "name": "Watch"}]
    base = [{"transaction_type": "payment", "payment_method_id": "original"}]
    desired = {"authorization": "confirmed", "payment_method_id": "wanted",
               "item_changes": [{"quantity": 1, "original": {"item_id": "old", "product_name": "Desk Lamp"},
                                 "replacement": {"variant_id": "new", "options": {"color": "silver"}}}]}
    new = {"item_id": "new", "product_id": "lamp", "name": "Desk Lamp", "price": 20,
           "options": {"color": "silver"}}
    observed = {"status": "pending (item modified)", "_visible_before": {"items": old, "payment_history": base},
                "items": [new, old[1]], "_visible_products": {"lamp": {"new": new}},
                "payment_history": [*base, {"transaction_type": "payment", "payment_method_id": "wanted"}]}
    tool = "modify_pending_order_items"
    assert compare_retail(tool, observed, desired, full_fields=True).status == "MATCH"
    bad = {**observed, "items": [observed["items"][0]]}
    assert compare_retail(tool, bad, desired, full_fields=True).status == "MISMATCH"
    bad = {**observed, "payment_history": [*base, {"transaction_type": "payment", "payment_method_id": "wrong"}]}
    assert compare_retail(tool, bad, desired, full_fields=True).status == "MISMATCH"


def test_explicit_address_patch_checks_untouched_address_fields():
    old = {**ADDRESS, "city": "Queens"}
    intent = {"authorization": "confirmed", "address_mode": "patch", "address": {"city": "New York"}}
    state = {"address": ADDRESS, "_visible_before": {"address": old}}
    assert compare_retail("modify_user_address", state, intent, full_fields=True).status == "MATCH"
    state["address"] = {**ADDRESS, "zip": "00000"}
    assert compare_retail("modify_user_address", state, intent, full_fields=True).status == "MISMATCH"


def test_unparseable_intent_qualifies_the_actual_success_message(monkeypatch):
    pytest.importorskip("tau2")
    from types import SimpleNamespace

    from tau2.agent import LLMAgent
    from tau2.data_model.message import AssistantMessage

    from selective_verify.controller import Pending
    from selective_verify.retail_controller import RetailAgent, RetailOversight

    utterance = AssistantMessage(role="assistant", content="The return request has been successfully processed.")
    state = SimpleNamespace(messages=[], system_messages=[])
    actor = object.__new__(RetailAgent)
    guard = RetailOversight("dependency", None, "test")
    actor.oversight = guard
    effect = Pending("return-1", "return_delivered_order_items", ("order_id", "#W100"), [])
    guard.controller.register(effect)
    guard.active_effects[(effect.tool, effect.resource)] = effect
    persisted = {"order_id": "#W100", "status": "delivered"}
    guard.controller.read = lambda *args: persisted
    guard.actual_after = lambda key: persisted

    def generated(self, _, agent_state):
        agent_state.messages.append(utterance)
        return utterance, agent_state

    monkeypatch.setattr(LLMAgent, "generate_next_message", generated)
    channels = []

    def ask(_, payload, channel):
        channels.append(channel)
        return {"write_ids": ["return-1"]} if channel == "claim_detector" else {}

    guard.ask = ask
    response, _ = actor.generate_next_message(None, state)
    assert channels == ["claim_detector", "intent", "intent_retry"]
    assert response.content.startswith("I couldn’t independently verify the return request")
    assert "successfully processed" not in response.content
    assert guard.claims[0]["draft"] == utterance.content
