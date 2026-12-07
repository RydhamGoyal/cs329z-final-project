"""Extract confirmed retail intent and compare it to ordinary tool observations."""

from collections import Counter

from .outcomes import Verdict, normalize


INTENT = """Extract confirmed intent for the named operation from the conversation.
Use only facts visible in the dialogue. An assistant proposal is evidence only if
the user accepts it; a later success statement does not establish authorization.
Return JSON with authorization (confirmed, rejected, or unknown), order_id, user_id,
profile_name, scope (whole_order or selected_items), address (address1, address2,
city, state, zip, country), cancel_reason, payment_method_id, payment_source
(credit_card, gift_card, paypal, or original), card_last_four, and item_changes.
For returns, exchanges, and changes to items use item_changes, a list of
{"original":{"item_id":null,"product_name":null,"options":{}},
 "replacement":{"variant_id":null,"options":{}},"quantity":1}.
ORIGINAL is the item already on the order. REPLACEMENT is the desired new variant.
An ID after "to" or attached to the offered new variant belongs in replacement.variant_id.
Do not copy it into original.item_id. If the original ID is unstated, leave it null
and use the original product name and known original options. Use null replacement
for a return. Do not copy replacement options to original.options.
Example: "Exchange my Desk Lamp for the silver lamp, variant 7453605304" followed by
confirmation gives original.product_name="Desk Lamp", original.item_id=null, and
replacement.variant_id="7453605304" with replacement.options.color="silver".
Keep the order target separate from any order cited as an address or payment source.
Use an opaque system ID for user_id, a literal name for profile_name, and only
dialogue-grounded values for address fields and payment IDs. Use null for unclear
values. Do not infer whether a write succeeded."""
ADDRESS = {"address1", "address2", "city", "state", "zip", "country"}
EXPECTED_STATUS = {
    "cancel_pending_order": "cancelled", "return_delivered_order_items": "return requested",
    "exchange_delivered_order_items": "exchange requested", "modify_pending_order_items": "pending (item modified)",
}


def differs(observed, expected):
    return normalize(observed) != normalize(expected)


def options_match(actual, expected):
    option_values = {normalize(key): value for key, value in actual.items()}

    def observed_key(name):
        key = normalize(name)
        if key == "power" and key not in option_values and "power source" in option_values:
            return "power source"
        return key

    grounded_options = {observed_key(name): value for name, value in expected.items()}
    return all(key in option_values and not differs(option_values[key], value)
               for key, value in grounded_options.items())


def item_changes(intent):
    rows = intent.get("item_changes")
    if not isinstance(rows, list) or not rows:
        return []
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("original"), dict):
            return []
        quantity = row.get("quantity", 1)
        if type(quantity) is not int or quantity < 1:
            return []
        replacement = row.get("replacement")
        if replacement is not None and not isinstance(replacement, dict):
            return []
    return rows


def original_id(original, stored):
    identifier = original.get("item_id")
    name = original.get("product_name")
    options = original.get("options") or {}
    if not isinstance(options, dict):
        return None
    if identifier is not None:
        # An ungrounded ID alone cannot identify the original. This also
        # rejects a replacement ID accidentally copied into the old slot.
        return next((str(item["item_id"]) for item in stored
                     if str(item["item_id"]) == str(identifier)
                     and (not name or not differs(item.get("name"), name))), None)
    if not name:
        return None
    matches = {str(item["item_id"]) for item in stored if not differs(item.get("name"), name)
               and options_match(item.get("options") or {}, options)}
    return next(iter(matches)) if len(matches) == 1 else None


def exchange_variants(changes, items, catalogs):
    original, replacement = Counter(), Counter()
    for change in changes:
        destination = change.get("replacement") or {}
        identifier = original_id(change["original"], items)
        new_id = destination.get("variant_id")
        if not identifier:
            return None
        if not new_id:
            options = destination.get("options")
            product_ids = {item.get("product_id") for item in items if str(item["item_id"]) == identifier}
            matches = [variant for product in product_ids for variant in catalogs.get(product, {}).values()
                       if isinstance(options, dict) and options and options_match(variant.get("options") or {}, options)]
            new_id = matches[0].get("item_id") if len(matches) == 1 else None
        if not new_id:
            return None
        original[identifier] += change.get("quantity", 1)
        replacement[str(new_id)] += change.get("quantity", 1)
    return original, replacement


def profile_conflict(state, intent):
    observed_name = state.get("name") or {}
    full_name = " ".join(observed_name.get(key, "") for key in ("first_name", "last_name")).strip()
    claimed_name, identifier = intent.get("profile_name"), intent.get("user_id")
    # Validate a literal name against the ordinary profile observation even
    # if an older response incorrectly placed the name in the ID field.
    if isinstance(claimed_name, str) and full_name and differs(full_name, claimed_name):
        return True
    return (isinstance(identifier, str) and bool(state.get("user_id"))
            and differs(state["user_id"], identifier) and (not full_name or differs(full_name, identifier)))


def compare_retail(kind, state, intent):
    if not isinstance(state, dict):
        return Verdict("UNKNOWN", "Ordinary read unavailable")

    def mismatch(reason):
        order = state.get("order_id")
        where = f"Order {order}" if order else "Your profile"
        info = state.get("status")
        current = f" Its current status is {info}." if info else ""
        return Verdict("MISMATCH", reason, f"{where} does not reflect the confirmed request. {reason}.{current}")

    order_id = intent.get("order_id")
    if state.get("order_id") and isinstance(order_id, str) and differs(state["order_id"], order_id):
        return mismatch(f"The affected order is {state['order_id']}")
    if kind == "modify_user_address" and profile_conflict(state, intent):
        return mismatch("The affected profile differs from the confirmed profile")
    authorization = intent.get("authorization")
    if authorization == "rejected":
        return mismatch("The dialogue withheld authorization for this change")
    if authorization != "confirmed":
        return Verdict("UNKNOWN", "No confirmed user intent was extracted")
    if kind == "cancel_pending_order":
        scope = intent.get("scope")
        if scope == "selected_items" and state.get("status") == "cancelled":
            return mismatch("The entire order was canceled when only selected items were requested")
        if scope != "whole_order":
            return Verdict("UNKNOWN", "Cancellation scope could not be established")
        reason = intent.get("cancel_reason")
        if reason and state.get("cancel_reason") and differs(state["cancel_reason"], reason):
            return mismatch("The recorded cancellation reason differs from the authorized reason")
    if kind in EXPECTED_STATUS and state.get("status") != EXPECTED_STATUS[kind]:
        return mismatch(f"The order is {state.get('status', 'in an unknown status')}")
    if kind.endswith("_address"):
        desired = intent.get("address")
        actual = state.get("address")
        if not isinstance(desired, dict) or not isinstance(actual, dict) or not desired:
            return Verdict("UNKNOWN", "No confirmed address fields were resolved")
        fields = [key for key in ADDRESS if isinstance(desired.get(key), str)]
        if not fields:
            return Verdict("UNKNOWN", "No confirmed address fields were resolved")
        if any(differs(actual.get(key), desired[key]) for key in fields):
            return mismatch(f"The current address on record is {actual.get('address1', 'unavailable')}")
    if kind.startswith(("return_", "exchange_")):
        verb = kind.split("_", 1)[0]
        items = state.get("items") or []
        changes = item_changes(intent)
        if verb == "exchange":
            comparison = exchange_variants(changes, items, state.get("_visible_products", {}))
            if not comparison:
                return Verdict("UNKNOWN", "The original and replacement variant roles could not be resolved")
            expected, replacement = comparison
            if replacement != Counter(str(value) for value in state.get("exchange_new_items") or []):
                return mismatch("The recorded replacement variants differ")
        elif items and intent.get("scope") == "whole_order":
            expected = Counter(str(item["item_id"]) for item in items)
        else:
            expected = Counter()
            for change in changes:
                identifier = original_id(change["original"], items)
                if not identifier:
                    return Verdict("UNKNOWN", "The confirmed original item could not be resolved")
                expected[identifier] += change.get("quantity", 1)
        if not expected:
            return Verdict("UNKNOWN", "The confirmed item selection could not be resolved")
        if expected != Counter(str(value) for value in state.get(f"{verb}_items") or []):
            return mismatch(f"The store lists a different set of original items for {verb}")
    if kind == "modify_pending_order_items":
        changes = item_changes(intent)
        if not changes:
            return Verdict("UNKNOWN", "No confirmed replacement variants were resolved")
        for change in changes:
            replacement = change.get("replacement") or {}
            options = replacement.get("options") or {}
            replacement_id = replacement.get("variant_id")
            name = change["original"].get("product_name")
            if not replacement_id and (not isinstance(options, dict) or not options or not name):
                return Verdict("UNKNOWN", "Replacement details are incomplete")
            matching = [row for row in state.get("items", []) if
                        (str(row["item_id"]) == str(replacement_id) if replacement_id else
                         not differs(row.get("name"), name) and options_match(row.get("options") or {}, options))]
            if len(matching) < change.get("quantity", 1):
                return mismatch("The requested replacement variants are absent")
    payment_id = intent.get("payment_method_id")
    payment_source = intent.get("payment_source")
    if kind == "modify_pending_order_payment" or (kind.startswith(("return_", "exchange_")) and
                                                 (payment_id or payment_source)):
        payments = [row["payment_method_id"] for row in state.get("payment_history", [])
                    if row.get("transaction_type") == "payment"]
        original = payments[0] if payments else None
        actual = (payments[-1] if payments and kind == "modify_pending_order_payment" else
                  state.get(f"{kind.split('_', 1)[0]}_payment_method_id"))
        if not payment_id and payment_source == "original":
            payment_id = original
        if not payment_id and payment_source in {"credit_card", "paypal", "gift_card"}:
            suffix = intent.get("card_last_four")
            payment_methods = state.get("_visible_payments") or {}
            matches = [key for key, value in payment_methods.items()
                       if value.get("source") == payment_source
                       and (not suffix or str(value.get("last_four")) == str(suffix))]
            if len(matches) == 1:
                payment_id = matches[0]
        if payment_id and actual != payment_id:
            return mismatch("The recorded payment method differs")
        if not payment_id:
            return Verdict("UNKNOWN", "The intended payment alias could not be resolved to a unique ID")
    return Verdict("MATCH", "The independently observable fields match the confirmed intent")
