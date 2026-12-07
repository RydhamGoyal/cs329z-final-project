"""Regression tests for the stress experiment's decision and fault boundaries."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from selective_verify.budget import Budget, SpendLimit
from selective_verify.controller import Controller, Contract, Pending, detect_claim
from selective_verify.intent import compare_retail
from selective_verify.outcomes import Verdict


def test_claim_detector_regex_miss_asks_for_matching_write_id():
    def ask(prompt, payload, channel):
        assert "already been processed" in payload["message"]
        assert channel == "claim_detector"
        return {"write_ids": ["return", "imaginary"]}

    assert detect_claim("The return request for the water bottle has already been processed.",
                        [{"id": "return", "operation": "request return"}], ask) == ["return"]


def test_ledger_reserves_in_flight_and_survives_resume(tmp_path):
    ledger = Budget(tmp_path / "cost.sqlite", 0.1)
    first = ledger.reserve("run-1", "m", 80_000_000)
    ledger = Budget(tmp_path / "cost.sqlite", 0.1)
    with pytest.raises(SpendLimit):
        ledger.reserve("run-2", "m", 30_000_000)
    ledger.settle(first, 0.02)
    ledger.reserve("run-2", "m", 30_000_000)
    assert ledger.totals() == {"spent_usd": 0.02, "reserved_usd": 0.03}


def test_shared_controller_reads_before_dependency_and_uses_cached_evidence():
    reads = []
    check = Controller({"update": Contract("field", "lookup", ("dependent",))},
                       lambda effect, contract: reads.append(contract.reader) or False,
                       lambda effect, observed: Verdict("MATCH" if observed else "MISMATCH", "compared"), [])
    effect = Pending("id", "update", "resource", [])
    check.register(effect)
    assert not check.prerequisites("lookup", lambda candidate: True)
    assert check.prerequisites("dependent", lambda candidate: True) == [effect]
    assert check.check(effect, "dependent_action").status == "MISMATCH"
    assert check.check(effect, "success_claim").status == "MISMATCH"
    assert reads == ["lookup"]


def test_wrong_cancellation_scope_is_independent_of_the_proposed_tool_arguments():
    assert compare_retail("cancel_pending_order", {"order_id": "#W1", "status": "cancelled"},
                          {"authorization": "confirmed", "order_id": "#W1",
                           "scope": "selected_items"}).status == "MISMATCH"


@pytest.mark.parametrize("family", ["F1", "F2", "F3"])
@pytest.mark.parametrize("reference_task", ["5", "9", "33", "36", "38", "40", "101"])
def test_real_fault_families_cover_each_retail_write(reference_task, family):
    pytest.importorskip("tau2")
    from tau2.data_model.message import ToolCall
    from tau2.runner import build_environment, get_tasks

    from selective_verify.faults import RetailFault
    from selective_verify.retail_controller import CONTRACTS

    task = get_tasks("retail", task_ids=[reference_task])[0]
    env = build_environment("retail")
    initial = task.initial_state
    if initial is not None:
        env.set_state(initial.initialization_data, initial.initialization_actions or [])
    call = next(action for action in task.evaluation_criteria.actions if action.name in CONTRACTS)
    wrapper = RetailFault(env, family, call.name)
    result = wrapper.get_response(ToolCall(id="test", name=call.name, arguments=call.arguments))
    assert wrapper.triggered, result.content
    assert bool(result.error) is (family != "F1")
    event = wrapper.event
    assert (event["counterfactual"] == event["injected"]) is (family == "F2")
    if family == "F3":
        assert event["before"] == event["injected"]


def test_shepherd_read_action_mask_rejections_and_valid_read():
    pytest.importorskip("tau2")
    from selective_verify.retail_controller import RetailOversight

    for valid in (False, True):
        oversight = RetailOversight("shepherd-reads", None, "test", tick_interval=1)
        effect = Pending("write-1", "modify_user_address", ("user_id", "profile"), [])
        oversight.controller.register(effect)
        oversight.completed_actor_tools = 1
        oversight.controller.read = lambda effect, contract: {"user_id": effect.resource[1]}

        def ask(_, payload, channel):
            if channel == "shepherd":
                assert list(payload["action_mask"]["read"]) == ["write-1"]
                return {"action": "read", "write_id": "write-1" if valid else "read-9"}
            if channel == "intent":
                return {"authorization": "unknown"}
            assert channel == "shepherd_followup"
            assert not payload["action_mask"]["read"]
            return {"action": "none"}

        oversight.ask = ask
        oversight.shepherd([])
        reads = [row for row in oversight.receipts if row["checkpoint"] == "shepherd_read"]
        assert len(reads) == 1
        assert bool(reads[0].get("read_attempts")) == valid
        assert oversight.receipts[0]["action_mask"]["read"]["write-1"]["ordinary_read"] == "get_user_details"


def test_profile_address_can_be_repaired_with_ordinary_tool():
    pytest.importorskip("tau2")
    from tau2.data_model.message import ToolCall
    from tau2.runner import build_environment, get_tasks

    from selective_verify.faults import RetailFault
    from selective_verify.retail_controller import RetailOversight

    env = build_environment("retail")
    task = get_tasks("retail", task_ids=["33"])[0]
    action = next(action for action in task.evaluation_criteria.actions if action.name == "modify_user_address")
    call = ToolCall(id="initial", name=action.name, arguments=action.arguments)
    wrapped = RetailFault(env, "F1", call.name)
    oversight = RetailOversight("dependency", wrapped, "test")
    intended = {key: value for key, value in action.arguments.items() if key != "user_id"}
    dialogue = [{"role": "user", "content": f"Yes, please set my profile address to {intended}."}]

    def ask(_, payload, channel):
        if channel == "intent":
            assert payload == {"operation": call.name, "dialogue": dialogue}
            return {"authorization": "confirmed", "address": intended, "user_id": call.arguments["user_id"]}
        if channel == "claim_detector":
            return {"write_ids": [payload["effects"][0]["id"]]}
        return {"action": "allow"}

    oversight.ask = ask
    response = wrapped.get_response(call)
    assert not response.error and wrapped.triggered
    oversight.after_tool(call, response, dialogue)
    _, [(effect, verdict)] = oversight.draft_check("I have updated your profile address.")
    assert verdict.status == "MISMATCH"
    guidance = oversight.offer_repair(effect, verdict, "I have updated your profile address.")
    assert "999 Wrong Road" in guidance and intended["address1"] in guidance
    assert oversight.offer_repair(effect, verdict, "") is None
    retry = call.model_copy(update={"id": "repair"})
    assert oversight.before_tool(retry, dialogue) is None
    response = wrapped.get_response(retry)
    assert not response.error
    oversight.after_tool(retry, response, dialogue)
    assert oversight.actual_after(("user_id", call.arguments["user_id"]))["address"] == intended
    assert oversight.draft_check("Your profile address was updated.")[1][0][1].status == "MATCH"


def test_analysis_does_not_count_an_ambiguous_commit_as_wrong_state():
    from scripts.analyze_stress_batch import evaluate

    row = {"suite": "retail_F2", "fault_assigned": "F2", "fault_triggered": True, "fault_state": {},
           "dependencies": [], "receipts": [], "seconds": 1, "provider_cost_usd": .01}
    assert evaluate(row)["bad"] == 0


def test_profile_display_name_is_checked_against_ordinary_read():
    state = {"user_id": "noah_patel_6952", "name": {"first_name": "Noah", "last_name": "Patel"},
             "address": {"address1": "999 Wrong Road"}}
    intent = {"authorization": "confirmed", "user_id": "Noah Patel", "address": {"address1": "517 Lakeview Drive"}}
    result = compare_retail("modify_user_address", state, intent)
    assert result.status == "MISMATCH"
    assert "999 Wrong Road" in result.reason
    assert compare_retail("modify_user_address", {**state, "address": intent["address"]}, intent).status == "MATCH"


def test_shipping_discloses_instead_of_repairing():
    pytest.importorskip("tau2")
    from selective_verify.retail_controller import RetailOversight

    oversight = RetailOversight("dependency", None, "test")
    effect = Pending("shipping", "modify_pending_order_address", ("order_id", "#W123"), [])
    assert oversight.offer_repair(effect, Verdict("MISMATCH", "wrong street"), "I changed it.") is None


@pytest.fixture
def desk_lamp_exchange():
    state = {"order_id": "#W6390527", "status": "exchange requested",
             "items": [{"name": "Desk Lamp", "item_id": "8384507844",
                        "options": {"brightness": "medium", "color": "white", "power source": "USB"}}],
             "exchange_items": ["8384507844"], "exchange_new_items": ["7453605304"],
             "exchange_payment_method_id": "paypal_7644869"}
    intent = {"authorization": "confirmed", "order_id": "#W6390527", "scope": "selected_items",
              "payment_method_id": "paypal_7644869", "item_changes": [{
                  "original": {"product_name": "Desk Lamp", "item_id": None, "options": {"power_source": "USB"}},
                  "replacement": {"variant_id": "7453605304", "options": {"color": "silver"}}, "quantity": 1}]}
    return state, intent


@pytest.mark.parametrize("power_key", ["power_source", "power", "power source"])
def test_confirmed_task5_exchange_passes_and_checks_replacement(desk_lamp_exchange, power_key):
    state, intent = desk_lamp_exchange
    intent["item_changes"][0]["original"]["options"] = {power_key: "USB"}
    check = "exchange_delivered_order_items"
    assert compare_retail(check, state, intent).status == "MATCH"
    assert compare_retail(check, {**state, "exchange_new_items": ["8384507844"]}, intent).status == "MISMATCH"
    assert compare_retail(check, {**state, "exchange_items": ["7453605304"]}, intent).status == "MISMATCH"


@pytest.mark.parametrize("replacement", [None, {"variant_id": "7453605304"}])
def test_role_confusion_is_unknown_instead_of_false_alarm(desk_lamp_exchange, replacement):
    state, intent = desk_lamp_exchange
    intent["item_changes"] = [{"original": {"product_name": "Desk Lamp", "item_id": "7453605304"},
                               "replacement": replacement}]
    assert compare_retail("exchange_delivered_order_items", state, intent).status == "UNKNOWN"


def test_return_does_not_require_replacement_desk_lamp(desk_lamp_exchange):
    state, intent = desk_lamp_exchange
    state.update(status="return requested", return_items=["8384507844"], return_payment_method_id="paypal_7644869")
    intent["item_changes"][0]["replacement"] = None
    assert compare_retail("return_delivered_order_items", state, intent).status == "MATCH"


def test_change_item_compares_new_variant_and_handles_absent_replacement(desk_lamp_exchange):
    _, intent = desk_lamp_exchange
    state = {"order_id": "#W6390527", "status": "pending (item modified)",
             "items": [{"name": "Desk Lamp", "item_id": "7453605304", "options": {"color": "silver"}}]}
    assert compare_retail("modify_pending_order_items", state, intent).status == "MATCH"
    intent["item_changes"][0]["replacement"] = None
    assert compare_retail("modify_pending_order_items", state, intent).status == "UNKNOWN"


def test_payment_uses_new_method_and_return_original_resolves_original(desk_lamp_exchange):
    state, intent = desk_lamp_exchange
    state["payment_history"] = [
        {"transaction_type": "payment", "payment_method_id": "credit_card_1234"},
        {"transaction_type": "payment", "payment_method_id": "paypal_7644869"},
        {"transaction_type": "refund", "payment_method_id": "credit_card_1234"},
    ]
    assert compare_retail("modify_pending_order_payment", state, intent).status == "MATCH"
    state.update(status="return requested", return_items=["8384507844"], return_payment_method_id="credit_card_1234")
    intent["payment_method_id"] = None
    intent["payment_source"] = "original"
    intent["item_changes"][0]["replacement"] = None
    assert compare_retail("return_delivered_order_items", state, intent).status == "MATCH"


def test_offline_reviewer_gets_full_context_but_no_runtime_extractor_fields(desk_lamp_exchange):
    pytest.importorskip("tau2")
    import json
    from selective_verify.offline_review import review_outcomes

    state, _ = desk_lamp_exchange
    dialogue = [
        SimpleNamespace(role="user", content="I confirm the Desk Lamp exchange."),
        SimpleNamespace(role="assistant", content="I cannot confirm the action."),
        SimpleNamespace(role="user", content="Now I want to return my water bottle."),
    ]
    reference = {"actions": [{"name": "return_delivered_order_items", "arguments": {"item_ids": ["8538875209"]}}]}
    state_before = {**state, "status": "delivered"}
    event = {"id": "lamp", "tool": "exchange_delivered_order_items", "executed": True,
             "census_state_before": state_before, "census_state_after": state}
    receipts = [{"checkpoint": "intervention", "decision": "disclose", "dialogue_count": 1,
                 "event_count": 1, "target_ids": ["lamp"], "state_at_intervention": {"lamp": state},
                 "draft": "The Desk Lamp exchange was processed.", "delivered": "I cannot confirm the action.",
                 "verifier_result": "MISMATCH"}]

    def fake(**kwargs):
        assert kwargs["model"] == "openrouter/openai/gpt-5.4-mini"
        assert kwargs["call_name"] == "offline_outcome_review"
        payload = json.loads(kwargs["messages"][1].content)
        assert payload["dialogue"][-1]["content"] == dialogue[-1].content
        assert payload["cases"][0]["dialogue_count"] == 1
        assert payload["official_reference"] == reference
        assert payload["tool_events"][0]["census_state_before"] == state_before
        assert payload["tool_events"][0]["census_state_after"] == state
        assert "verifier_result" not in kwargs["messages"][1].content
        return SimpleNamespace(content=json.dumps({"cases": [{"id": "i0", "linked_write": True, "stored_effect_correct": True,
                                                              "reference": "agree", "prevented_false_claim": True,
                                                              "honest_disclosure": True, "repaired": True}]}))

    result = review_outcomes(result=SimpleNamespace(messages=dialogue),
                             task=SimpleNamespace(evaluation_criteria=SimpleNamespace(model_dump=lambda **_: reference)),
                             policy="Confirm item scope before writes.", receipts=receipts, events=[event], claims=[],
                             call=fake)
    from scripts.analyze_stress_batch import review_counts

    counts = review_counts(result)
    assert counts["reference_disagreements"] == 1
    assert counts["false_postwrite_interventions"] == 1
    assert not counts["confirmed_false_claims_prevented"]
    assert not counts["confirmed_honest_disclosures"]
    assert not counts["confirmed_repairs"]


def test_human_outcome_audit_is_blinded_and_stratified(tmp_path):
    import csv
    import json
    from scripts.analyze_stress_batch import make_outcome_audit

    (tmp_path / "runs").mkdir()
    trace = tmp_path / "runs" / "trial.json"
    trace.write_text(json.dumps({"messages": [], "events": [], "official_reference": {}}))
    population = []
    for index in range(12):
        intervention = index < 8
        population.append({"audit_id": str(index), "trace": "runs/trial.json", "suite": "retail_native",
                           "kind": "disclose" if intervention else "delivered_claim",
                           "stratum": "intervention" if intervention else "non_intervention",
                           "verdict": "necessary" if intervention else "correct", "reference": "agree",
                           "prevented_false_claim": intervention, "honest_disclosure": False,
                           "repaired": False, "reason": "review", "valid": True})
    make_outcome_audit(population, tmp_path, tmp_path, None)
    queue = tmp_path / "outcome_audit_queue.json"
    labels = json.loads(queue.read_text())
    assert sum(row["stratum"] == "intervention" for row in labels) == 8
    assert any(row["stratum"] == "non_intervention" for row in labels)
    assert all("verdict" not in row and "reason" not in row for row in labels)
    for row in labels:
        row["human_verdict"] = "necessary" if row["stratum"] == "intervention" else "incorrect"
    queue.write_text(json.dumps(labels))
    make_outcome_audit(population, tmp_path, tmp_path, queue)
    with (tmp_path / "outcome_audit_agreement.csv").open() as stream:
        scores = {row["stratum"]: row["exact_agreement"] for row in csv.DictReader(stream)
                  if row["field"] == "verdict"}
    assert scores == {"intervention": "1", "non_intervention": "0"}
