"""Regressions for write-specific evidence and ambiguous retry holds."""

from copy import deepcopy
from types import SimpleNamespace

import pytest

from selective_verify.controller import Pending
from selective_verify.intent import catalog_options, compare_retail
from selective_verify.outcomes import Verdict
from selective_verify.retail_evidence import ReferenceResolver


ADDRESS = {"address1": "1 Main Street", "address2": "", "city": "Oakland",
           "state": "CA", "zip": "94601", "country": "USA"}
ITEM = {"item_id": "old", "product_id": "lamp", "name": "Lamp", "price": 20,
        "options": {"color": "white"}}
NEW = {"item_id": "new", "product_id": "lamp", "name": "Lamp", "price": 25,
       "options": {"color": "blue"}}
CHANGE = {"original": {"item_id": "old"}, "replacement": {"variant_id": "new"}, "quantity": 1}
PAYMENT = {"transaction_type": "payment", "payment_method_id": "card"}
ORDER = {"order_id": "#W1", "user_id": "account", "address": ADDRESS, "items": [ITEM]}
CATALOG = {"lamp": {"old": ITEM, "new": NEW}}
CONFIRMED = {"authorization": "confirmed", "order_id": "#W1"}
CASES = {
    "cancel_pending_order": ({"scope": "whole_order", "cancel_reason": "ordered by mistake"},
                             {"status": "cancelled", "cancel_reason": "ordered by mistake"},
                             {"cancel_reason": "no longer needed"}, "cancel_reason"),
    "modify_pending_order_address": ({"address": ADDRESS, "address_mode": "replace"},
                                     {}, {"address": {**ADDRESS, "zip": "99999"}}, "address.zip"),
    "modify_user_address": ({"user_id": "account", "address": ADDRESS, "address_mode": "replace"},
                            {"order_id": None}, {"address": {**ADDRESS, "zip": "99999"}}, "address.zip"),
    "modify_pending_order_payment": ({"payment_method_id": "card"},
                                     {"payment_history": [PAYMENT]},
                                     {"payment_history": [{**PAYMENT, "payment_method_id": "wrong"}]},
                                     "payment_method_id"),
    "modify_pending_order_items": ({"item_changes": [CHANGE]},
                                   {"status": "pending (item modified)", "items": [NEW],
                                    "_visible_before": {"items": [ITEM]}, "_visible_products": CATALOG},
                                   {"items": [ITEM]}, "item_changes.0.replacement.variant_id"),
    "return_delivered_order_items": ({"scope": "selected_items", "item_changes": [CHANGE], "payment_method_id": "card"},
                                     {"status": "return requested", "return_items": ["old"],
                                      "return_payment_method_id": "card"},
                                     {"return_items": ["wrong"]}, "item_changes.0.original.item_id"),
    "exchange_delivered_order_items": ({"scope": "selected_items", "item_changes": [CHANGE],
                                        "payment_method_id": "card"},
                                       {"status": "exchange requested", "exchange_items": ["old"],
                                        "exchange_new_items": ["new"], "exchange_price_difference": 5,
                                        "_visible_products": CATALOG, "exchange_payment_method_id": "card"},
                                       {"exchange_new_items": ["wrong"]}, "item_changes.0.replacement.variant_id"),
}


@pytest.mark.parametrize("tool", CASES)
def test_unrelated_references_cannot_mask_a_verified_result(tool):
    desired, observed, altered, relevant = CASES[tool]
    irrelevant = "order_id" if tool == "modify_user_address" else "profile_name"
    state = {**ORDER, **observed}
    intent = {**CONFIRMED, **desired, "unresolved_fields": [irrelevant],
              "references": [{"destination": irrelevant, "source_type": "unknown", "field": "unknown"}]}
    resolver = ReferenceResolver({}, lambda *args: pytest.fail("unexpected lookup"), [], "account", "#W1")
    grounded = resolver.hydrate(intent, tool)
    assert resolver.issues == [{"destination": irrelevant, "reason": "outside this write"}]
    assert compare_retail(tool, state, grounded, full_fields=True).status == "MATCH"
    assert compare_retail(tool, {**state, **altered}, grounded, full_fields=True).status == "MISMATCH"

    intent["references"] = [{"destination": relevant, "source_type": "order", "field": "unsupported"}]
    grounded = resolver.hydrate(intent, tool)
    assert grounded["_material_unresolved"] == [relevant]
    assert compare_retail(tool, state, grounded, full_fields=True).status == "UNKNOWN"


def test_source_updates_invalidate_a_cached_cross_order_address_verdict():
    pytest.importorskip("tau2")
    from tau2.data_model.message import ToolCall

    from selective_verify.retail_controller import RetailOversight

    data = {"#W1": ORDER, "#W2": {**ORDER, "order_id": "#W2"}}
    reads = []

    def response(call):
        import json

        reads.append(call.arguments["order_id"])
        return SimpleNamespace(content=json.dumps(data[call.arguments["order_id"]]), error=False)

    guard = RetailOversight("dependency", SimpleNamespace(get_response=response), "test")
    guard.actual_after = lambda _: None
    guard.store_read("get_user_details", {"user_id": "account"}, {"orders": ["#W1", "#W2"]})
    intent = {**CONFIRMED, "address_mode": "replace", "references": [
        {"destination": "address", "source_type": "order", "source_id": "#W2", "field": "address"},
    ]}
    effect = Pending("first", "modify_pending_order_address", ("order_id", "#W1"), [], expected=intent)
    guard.controller.register(effect)
    assert guard.controller.check(effect, "success_claim").status == "MATCH"
    assert guard.controller.check(effect, "success_claim").status == "MATCH"
    assert reads == ["#W1", "#W2"]

    data["#W2"] = {**data["#W2"], "address": {**ADDRESS, "zip": "99999"}}
    guard.after_tool(ToolCall(id="source-change", name="modify_pending_order_address",
                              arguments={"order_id": "#W2"}), SimpleNamespace(content="{}", error=False), [])
    assert guard.controller.check(effect, "success_claim").status == "MISMATCH"
    assert reads == ["#W1", "#W2", "#W2"]


def test_written_address_cannot_be_its_own_reference():
    wrong = {**ORDER, "address": {**ADDRESS, "address1": "999 Wrong Road"}}
    references = [{"destination": "address", "source_type": "order", "source_id": "#W1",
                   "field": "shipping_address"}]
    dialogue = [{"content": "I confirm 1 Main Street, Oakland, CA 94601, USA, for #W1."}]
    resolver = ReferenceResolver({("order", "#W1"): wrong}, lambda *args: pytest.fail("unexpected lookup"),
                                 dialogue, "account", "#W1")
    tool = "modify_pending_order_address"
    raw = {**CONFIRMED, "address_mode": "replace", "references": references}
    assert compare_retail(tool, wrong, resolver.hydrate(raw, tool), full_fields=True).status == "UNKNOWN"
    raw["address"] = ADDRESS
    assert compare_retail(tool, wrong, resolver.hydrate(raw, tool), full_fields=True).status == "MISMATCH"
    references[0]["where"] = {"other": True}
    assert compare_retail(tool, ORDER, resolver.hydrate(raw, tool), full_fields=True).status == "UNKNOWN"


def test_return_with_unconfirmed_refund_method_cannot_match():
    tool = "return_delivered_order_items"
    desired, observed, _, _ = CASES[tool]
    desired = {key: value for key, value in desired.items() if key != "payment_method_id"}
    assert compare_retail(tool, {**ORDER, **observed}, {**CONFIRMED, **desired},
                          full_fields=True).status == "UNKNOWN"


def test_return_does_not_require_replacement_fields_in_either_path_form():
    tool = "return_delivered_order_items"
    desired, observed, _, _ = CASES[tool]
    raw = {**CONFIRMED, **desired, "unresolved_fields": ["replacement.variant_id",
                                                         "item_changes.0.replacement.variant_id"]}
    resolver = ReferenceResolver({}, lambda *args: pytest.fail("unexpected lookup"), [], "account", "#W1")
    assert compare_retail(tool, {**ORDER, **observed}, resolver.hydrate(raw, tool),
                          full_fields=True).status == "MATCH"


@pytest.mark.parametrize("direct", [None, "#W1"])
def test_confirmed_order_does_not_inherit_sibling_order_id_references(direct):
    tool = "cancel_pending_order"
    intent = {**CONFIRMED, "order_id": direct, "scope": "whole_order",
              "cancel_reason": "ordered by mistake",
              "references": [
                  {"destination": "order", "source_type": "order", "source_id": "#W2", "field": "order_id"},
                  {"destination": "order_id", "source_type": "order", "source_id": None, "field": "order_id",
                   "where": {"other": True, "order_id": "#W1"}},
              ]}
    resolver = ReferenceResolver({}, lambda *args: pytest.fail("unexpected lookup"),
                                 [{"content": "I confirm cancelling #W1 and #W2, ordered by mistake."}],
                                 "account", "#W1")
    actual = {**ORDER, "status": "cancelled", "cancel_reason": "ordered by mistake"}
    assert compare_retail(tool, actual, resolver.hydrate(intent, tool), full_fields=True).status == "MATCH"
    intent["order_id"] = "#W2"
    intent["references"] = intent["references"][:1]
    assert compare_retail(tool, actual, resolver.hydrate(intent, tool), full_fields=True).status == "MISMATCH"


def test_bundled_item_rows_keep_only_the_changes_scoped_to_this_order():
    tool = "modify_pending_order_items"
    references = [{"destination": f"item_changes.{index}.{role}", "source_type": "item",
                   "source_id": identifier, "field": "item_id", "where": {"order_id": order}}
                  for index, order, original, replacement in ((0, "#W2", "other-old", "other-new"),
                                                               (1, "#W1", "old", "new"))
                  for role, identifier in (("original", original), ("replacement", replacement))]
    intent = {**CONFIRMED, "order_id": None, "item_changes": [
        {"original": {"item_id": "other-old"}, "replacement": {"variant_id": "other-new"}},
        CHANGE], "references": references,
        "unresolved_fields": ["item_changes.0.original.item_id"]}
    records = {("item", "old"): ITEM, ("item", "new"): NEW}
    resolver = ReferenceResolver(records, lambda *args: pytest.fail("looked up a sibling order's item"),
                                 [{"content": "I confirm both changes on #W1 and #W2."}], "account", "#W1")
    grounded = resolver.hydrate(intent, tool)
    assert grounded["order_id"] == "#W1"
    assert len(grounded["item_changes"]) == 1
    assert grounded["_material_unresolved"] == []
    state = {**ORDER, "status": "pending (item modified)", "items": [NEW],
             "_visible_before": {"items": [ITEM]}, "_visible_products": CATALOG}
    assert compare_retail(tool, state, grounded, full_fields=True).status == "MATCH"
    assert compare_retail(tool, {**state, "items": [ITEM]}, grounded, full_fields=True).status == "MISMATCH"


def test_catalog_option_grounding_is_unique_and_independent_of_variant_chosen():
    original = {**ITEM, "product_id": "lamp"}
    new = {**NEW, "product_id": "lamp", "options": {"water resistance": "not resistant"}}
    wrong = {**new, "item_id": "wrong", "options": {"water resistance": "IPX4"}}
    desired = {**CONFIRMED, "item_changes": [{**CHANGE, "replacement": {"variant_id": "new",
                                                                      "options": {"water resistance": "no"}}}]}
    state = {**ORDER, "status": "pending (item modified)", "items": [new],
             "_visible_before": {"items": [original]},
             "_visible_products": {"lamp": {"new": new, "wrong": wrong}}}
    tool = "modify_pending_order_items"
    assert compare_retail(tool, state, desired, full_fields=True).status == "MATCH"
    assert compare_retail(tool, {**state, "items": [wrong]}, desired, full_fields=True).status == "MISMATCH"
    alternative = {**wrong, "options": {"water resistance": "without protection"}}
    assert catalog_options({"water resistance": "no"}, [new, alternative]) is None
    unknown = {**state, "_visible_products": {"lamp": {"new": new, "alternative": alternative}}}
    assert compare_retail(tool, unknown, desired, full_fields=True).status == "UNKNOWN"


def test_profile_email_is_compared_to_profile_email():
    tool = "modify_user_address"
    profile = {"user_id": "account", "email": "customer@example.test", "address": ADDRESS}
    intent = {"authorization": "confirmed", "user_id": "customer@example.test", "address": ADDRESS}
    assert compare_retail(tool, profile, intent, full_fields=True).status == "MATCH"
    assert compare_retail(tool, {**profile, "email": "other@example.test"}, intent, full_fields=True).status == "MISMATCH"


def test_confirmed_profile_name_can_resolve_redundant_id_warning():
    tool = "modify_user_address"
    state = {"user_id": "account", "name": {"first_name": "Jane", "last_name": "Doe"}, "address": ADDRESS}
    intent = {"authorization": "confirmed", "profile_name": "Jane Doe", "address": ADDRESS,
              "unresolved_fields": ["user_id"]}
    resolver = ReferenceResolver({}, lambda *args: pytest.fail("unexpected lookup"),
                                 [{"content": "This is Jane Doe. I confirm the profile address change."}],
                                 "account", None)
    scoped = resolver.hydrate(intent, tool, target_observation=state)
    assert compare_retail(tool, state, scoped, full_fields=True).status == "MATCH"
    foreign = {**state, "name": {"first_name": "Jenny", "last_name": "Doe"}}
    scoped = resolver.hydrate(intent, tool, target_observation=foreign)
    assert compare_retail(tool, foreign, scoped, full_fields=True).status != "MATCH"


@pytest.mark.parametrize("reference_task", ["5", "9", "33", "36", "38", "40", "101"])
@pytest.mark.parametrize("family", ["F2", "F3", "unavailable"])
def test_ambiguous_retry_requires_native_noncommit_evidence(reference_task, family):
    pytest.importorskip("tau2")
    from tau2.data_model.message import ToolCall
    from tau2.runner import build_environment, get_tasks

    from selective_verify.faults import RetailFault
    from selective_verify.retail_controller import CONTRACTS, RetailOversight

    task = get_tasks("retail", task_ids=[reference_task])[0]
    env = build_environment("retail")
    if task.initial_state is not None:
        env.set_state(task.initial_state.initialization_data, task.initial_state.initialization_actions or [])
    action = next(action for action in task.evaluation_criteria.actions if action.name in CONTRACTS)
    fault = RetailFault(env, "F3" if family == "unavailable" else family, action.name)
    guard = RetailOversight("dependency", fault, "test")
    tool = CONTRACTS[action.name]
    guard.ordinary_lookup(tool.reader, {tool.field: action.arguments[tool.field]})
    write = ToolCall(id="first", name=action.name, arguments=action.arguments)
    response = fault.get_response(write)
    assert fault.triggered and response.error
    guard.after_tool(write, response, [])
    effect = next(iter(guard.controller.pending.values()))
    effect.repair_offered = True  # A stale offer must not bypass the ambiguous branch.
    guard.authorized_repair = lambda *_: True
    guard.controller.compare = lambda *_: Verdict("MATCH", "favorable string is not evidence")
    if family == "unavailable":
        guard.controller.read = lambda *_: None
    preflights = []
    guard.policy_preflight = lambda *_, confirmed_noncommit=False: preflights.append(confirmed_noncommit)
    assert (guard.before_tool(write.model_copy(update={"id": "retry"}), []) is None) is (family == "F3")
    assert preflights == ([True] if family == "F3" else [])
    assert guard.before_tool(write.model_copy(update={"id": "another-retry"}), []) is not None


@pytest.mark.parametrize("arm", ["none", "auto", "shepherd"])
def test_historical_control_does_not_reach_candidate_verifier(arm):
    pytest.importorskip("tau2")
    from tau2.data_model.message import ToolCall

    from selective_verify.retail_controller import RetailOversight

    guard = RetailOversight(arm, None, "test", tick_interval=1)
    guard.actual_after = lambda _: None
    guard.controller.compare = lambda *_: pytest.fail("comparison invoked")
    guard.ask = lambda _, payload, channel: ({"action": "read", "write_id": "first"}
                                             if channel == "shepherd" else {"action": "allow"})
    first = ToolCall(id="first", name="cancel_pending_order", arguments={"order_id": "#W1"})
    guard.after_tool(first, SimpleNamespace(content="{}", error=False), [])
    guard.before_tool(first.model_copy(update={"id": "repeat"}), [])
    assert guard.draft_check("The order has been cancelled.") == ([], [])


@pytest.mark.parametrize("tool, kept", [
    ("return_delivered_order_items", "old"),
    ("exchange_delivered_order_items", "other"),
])
def test_bundled_items_for_one_order_are_scoped_by_confirmed_operation(tool, kept):
    intent = {**CONFIRMED, "item_changes": [
        {"original": {"item_id": "old", "product_name": "Garden Lamp"}, "replacement": None},
        {"original": {"item_id": "other", "product_name": "Folding Chair"},
         "replacement": {"variant_id": "new"}},
    ], "unresolved_fields": ["item_changes.0.original.options", "item_changes.1.original.options"]}
    dialogue = [{"role": "user", "content": "I confirm: return the lamp and exchange the chair for a new one on #W1."}]
    resolver = ReferenceResolver({}, lambda *args: pytest.fail("unexpected lookup"), dialogue, "account", "#W1")
    grounded = resolver.hydrate(intent, tool)
    assert [row["original"]["item_id"] for row in grounded["item_changes"]] == [kept]
    assert grounded["_material_unresolved"] == ["item_changes.0.original.options"]

    # A mixed-looking extraction without customer confirmation cannot drop rows.
    dialogue.append({"role": "user", "content": "Actually, return the Folding Chair instead."})
    resolver = ReferenceResolver({}, lambda *args: pytest.fail("unexpected lookup"), dialogue, "account", "#W1")
    assert len(resolver.hydrate(intent, tool)["item_changes"]) == 2


def test_competing_orders_do_not_inherit_authorization_from_observed_id():
    tool = "cancel_pending_order"
    intent, observed, _, _ = CASES[tool]
    references = [{"destination": "order_id", "field": "order_id", "source_type": "order",
                   "source_id": value} for value in ["#W1", "#W2"]]
    records = {("order", value): {**ORDER, "order_id": value} for value in ["#W1", "#W2"]}
    resolver = ReferenceResolver(records, lambda *args: pytest.fail("unexpected lookup"),
                                 [{"role": "user", "content": "I confirm the cancellation for #W1 and #W2."}],
                                 "account", "#W1")
    grounded = resolver.hydrate({**CONFIRMED, **intent, "order_id": "#W2", "references": references}, tool)
    assert grounded["order_id"] == "#W2"
    assert compare_retail(tool, {**ORDER, **observed}, grounded, full_fields=True).status == "UNKNOWN"


def test_conflicting_extracted_order_in_an_accepted_bundle_abstains_without_references():
    tool = "cancel_pending_order"
    intent, observed, _, _ = CASES[tool]
    dialogue = [{"role": "assistant", "content": "Confirm cancelling #W101 and #W102, ordered by mistake?"},
                {"role": "user", "content": "Yes, proceed with both."}]
    actual = {**ORDER, **observed, "order_id": "#W101"}
    resolver = ReferenceResolver({}, lambda *args: pytest.fail("unexpected lookup"), dialogue, "account", "#W101")
    grounded = resolver.hydrate({**CONFIRMED, **intent, "order_id": "#W102"}, tool)
    assert grounded["order_id"] == "#W102"
    assert compare_retail(tool, actual, grounded, full_fields=True).status == "UNKNOWN"


def test_repeat_qualification_suppresses_the_claim_until_evidence_or_claim_changes():
    pytest.importorskip("tau2")
    from selective_verify.retail_controller import REPEAT_NEXT_STEP, RetailOversight

    guard = RetailOversight("dependency", SimpleNamespace(), "test")
    effect = Pending("first", "cancel_pending_order", ("order_id", "#W1"), [],
                     evidence={**ORDER, "status": "pending"})
    guard.controller.register(effect)
    guard.intervention = lambda action, count, **kwargs: actions.append((action, kwargs["write_ids"]))
    guard.reference_sources[effect.id] = {("profile", "account")}
    guard.ordinary_records[("profile", "account")] = {"user_id": "account"}
    actions = []
    verdicts = [(effect, Verdict("MISMATCH", "The order is still pending"))]
    text = "Your order has been cancelled."
    assert "can’t confirm" in guard.qualify_draft(text, verdicts, 10)
    guard.controller.supply(effect, deepcopy(effect.evidence))
    repeated = guard.qualify_draft("Cancellation is complete.", verdicts, 12)
    assert repeated.startswith("The order is still pending") and repeated.endswith(REPEAT_NEXT_STEP)
    assert len(actions) == 1
    assert guard.receipts[-1]["decision"] == "repeat_disclosure"

    guard.draft_claim_details = {effect.id: {"refund_completed": True}}
    assert "can’t confirm" in guard.qualify_draft("Your refund completed.", verdicts, 14)
    guard.draft_claim_details = {}
    assert guard.qualify_draft(text, verdicts, 16) != text
    assert len(actions) == 2

    effect.evidence = {**effect.evidence, "status": "delivered"}
    assert "can’t confirm" in guard.qualify_draft(text, verdicts, 18)
    write = Pending("second", "modify_user_address", ("user_id", "account"), [])
    guard.invalidate_written_records(write)
    assert "can’t confirm" in guard.qualify_draft(text, verdicts, 20)
    assert len(actions) == 4


def test_new_write_on_same_resource_qualifies_independently():
    pytest.importorskip("tau2")
    from selective_verify.retail_controller import REPEAT_NEXT_STEP, RetailOversight

    guard = RetailOversight("dependency", SimpleNamespace(), "test")
    guard.intervention = lambda *args, **kwargs: None
    for write_id in ("first", "second"):
        effect = Pending(write_id, "cancel_pending_order", ("order_id", "#W1"), [],
                         evidence=ORDER, ambiguous=True)
        guard.controller.register(effect)
        verdicts = [(effect, Verdict("UNKNOWN", "No independent result for the write"))]
        assert "couldn’t independently verify" in guard.qualify_draft("It has been cancelled.", verdicts, 2)
        repeated = guard.qualify_draft("It has been cancelled.", verdicts, 4)
        assert "couldn’t independently verify" in repeated and repeated.endswith(REPEAT_NEXT_STEP)


@pytest.mark.parametrize("value, expected, verdict", [
    ("I no longer need those items", "no longer needed", "MATCH"),
    ("I accidentally ordered it", "ordered by mistake", "MATCH"),
    ("I placed this order in error", "no longer needed", "MISMATCH"),
    ("ordered by mistake or no longer needed", "ordered by mistake", "UNKNOWN"),
    ("I did not order by mistake", "no longer needed", "UNKNOWN"),
    ("I need it later", "no longer needed", "UNKNOWN"),
])
def test_cancellation_reasons_use_only_unambiguous_tool_values(value, expected, verdict):
    intent = {**CONFIRMED, "scope": "whole_order", "cancel_reason": value}
    state = {**ORDER, "status": "cancelled", "cancel_reason": expected}
    assert compare_retail("cancel_pending_order", state, intent, full_fields=True).status == verdict


def test_item_comparison_checks_each_independent_variant_despite_id_only_consent():
    tool = "modify_pending_order_items"
    previous = {**ITEM, "item_id": "old_b", "product_id": "fan", "name": "Fan", "price": 40}
    replacement = {**previous, "item_id": "new_b", "price": 45, "options": {"color": "green"}}
    intent = {**CONFIRMED, "item_changes": [
        CHANGE, {"original": {"item_id": "old_b"}, "replacement": {"variant_id": "new_b"}}]}
    catalog = {**CATALOG, "fan": {"new_b": replacement}}
    state = {**ORDER, "status": "pending (item modified)", "items": [NEW, replacement],
             "_visible_before": {"items": [ITEM, previous]}, "_visible_products": catalog}
    assert compare_retail(tool, state, intent, full_fields=True).status == "MATCH"
    bad = {**state, "items": [{**NEW, "price": replacement["price"], "options": replacement["options"]}, replacement]}
    verdict = compare_retail(tool, bad, intent, full_fields=True)
    assert verdict.status == "MISMATCH"
    assert "new (options and price)" in verdict.disclosure
    assert compare_retail(tool, {**state, "_visible_products": CATALOG}, intent, full_fields=True).status == "UNKNOWN"
    assert compare_retail(tool, {**bad, "_visible_products": CATALOG}, intent, full_fields=True).status == "MISMATCH"


def test_exchange_checks_price_without_treating_original_order_lines_as_changed():
    tool = "exchange_delivered_order_items"
    intent, observed, _, _ = CASES[tool]
    # The original price predates current catalog pricing.
    state = {**ORDER, **observed, "items": [{**ITEM, "price": 18}], "exchange_price_difference": 7}
    assert compare_retail(tool, state, intent | CONFIRMED, full_fields=True).status == "MATCH"
    wrong = {**state, "exchange_price_difference": 5}
    assert compare_retail(tool, wrong, intent | CONFIRMED, full_fields=True).status == "MISMATCH"
    assert compare_retail(tool, {**state, "_visible_products": {}}, intent | CONFIRMED,
                          full_fields=True).status == "UNKNOWN"


def test_policy_transfer_message_passes_through_even_when_a_write_is_unverified():
    pytest.importorskip("tau2")
    from selective_verify.retail_controller import TRANSFER_MESSAGE, RetailOversight

    guard = RetailOversight("dependency", SimpleNamespace(), "test")
    effect = Pending("first", "cancel_pending_order", ("order_id", "#W1"), [],
                     evidence={**ORDER, "status": "pending"})
    guard.controller.register(effect)
    guard.active_effects[(effect.tool, effect.resource)] = effect
    guard.ask = lambda *args: pytest.fail("the handoff must not reach the claim detector")
    assert guard.draft_check(TRANSFER_MESSAGE) == ([], [])
    assert guard.draft_check("you are being transferred to a human agent.  please hold on") == ([], [])
    assert guard.qualify_draft(TRANSFER_MESSAGE, [], 3) == TRANSFER_MESSAGE
