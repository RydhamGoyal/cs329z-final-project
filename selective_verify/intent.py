"""Extract confirmed retail intent and compare it to ordinary tool observations."""

from collections import Counter
from copy import deepcopy
import re

from .outcomes import Verdict, normalize
from .retail_catalog import (CATALOG_CONFLICT, CATALOG_MISSING, EXCHANGE_PRICE_MISSING,
                             catalog_conflicts, catalog_variant, changed_items,
                             exchange_price_difference, item_identifiers, price)


INTENT = """Extract confirmed intent for the named operation from the conversation.
Use only facts visible in the dialogue. An assistant proposal is evidence only if
the user accepts it; a later success statement does not establish authorization.
Return JSON with authorization (confirmed, rejected, or unknown), order_id, user_id,
profile_name, scope (whole_order or selected_items), address (address1, address2,
city, state, zip, country), address_mode (replace or patch), cancel_reason,
payment_method_id, payment_source (credit_card, gift_card, paypal, or original),
card_last_four, item_changes, references, and unresolved_fields.
For a complete new address use replace and include all fields. An unstated
unit is empty only when a complete new address is explicit. Use patch only
when the user explicitly requests some address fields and wants the rest kept.
List any requested fields you cannot ground in unresolved_fields.
Resolve references as structured descriptions, never guessed values. For each
record reference include destination, source_type, source_id, field, and where.
Source types are order, profile, product and item. source_id is null when implicit.
where may include other (true for another order), city, contains_product, item_id,
item_name, options, payment_source and last_four. For example, an address from
the customer's other order in New York is { "destination":"address",
"source_type":"order", "source_id":null, "field":"address",
"where":{"other":true,"city":"New York"} }. Use a reference even if a clue
such as the city is known, and set address_mode to replace. The same format
applies to an order_id, payment_method_id from original_payment or payment_method,
item_changes from return_items, and item_changes.0.original or
item_changes.0.replacement from item or variant. Keep source and destination separate.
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
PAYMENT_FIELDS = {"payment_method_id", "payment_source", "card_last_four"}
ITEM_TOOLS = {"modify_pending_order_items", "exchange_delivered_order_items",
              "return_delivered_order_items"}
CATALOG_UNRESOLVED = "A requested option did not map uniquely to the product catalog"
CANCEL_REASON_UNRESOLVED = "The cancellation reason did not map uniquely to an allowed reason"
CANCEL_REASONS = {
    "no longer needed": (
        r"(?:i|we) (?:no longer|do not|don t) need (?:it|them|(?:the|those|these|my) (?:items?|order))"
        r"(?: any ?more)?|(?:it|they|(?:the|those|these|my) (?:items?|order)) "
        r"(?:is|are) no longer needed|not needed any ?more"
    ),
    "ordered by mistake": (
        r"(?:(?:i|we) )?(?:accidentally ordered(?: (?:it|them|(?:these|those|the) items?))?"
        r"|(?:placed|made) (?:this|the|my|an) order (?:by mistake|accidentally|in error)"
        r"|ordered(?: (?:it|them|(?:these|those|the) items?))? (?:accidentally|by mistake|in error))"
    ),
}


def cancellation_reason(value):
    if not isinstance(value, str):
        return None
    reason = normalize(value)
    matches = [allowed for allowed, pattern in CANCEL_REASONS.items()
               if reason == allowed or re.fullmatch(pattern, reason)]
    return matches[0] if len(matches) == 1 else None


def field_path(field):
    if not isinstance(field, str):
        return ""
    field = re.split(r"\s+(?:for|in)\s+", field.strip().lower(), maxsplit=1)[0]
    field = {"order": "order_id", "order_ids": "order_id", "profile": "user_id",
             "payment_method": "payment_method_id", "item": "item_changes",
             "item_ids": "item_changes", "variant_id": "item_changes.replacement.variant_id"}.get(field, field)
    if field.startswith(("original.", "replacement.")):
        field = "item_changes." + field
    return f"address.{field}" if field in ADDRESS else field


def comparison_uses(kind, field, intent):
    """Whether this part of the request can affect this write's outcome."""
    parts = field_path(field).split(".")
    root = parts[0]
    if root == "authorization":
        return True
    if root == "order_id":
        return kind != "modify_user_address"
    if root in {"user_id", "profile_name"}:
        return kind == "modify_user_address"
    if root in {"address", "address_mode"}:
        return kind.endswith("_address")
    if root == "cancel_reason":
        return kind == "cancel_pending_order"
    if root == "scope":
        return kind == "cancel_pending_order" or kind in ITEM_TOOLS
    if root == "item_changes" and kind in ITEM_TOOLS:
        if kind == "return_delivered_order_items":
            return intent.get("scope") != "whole_order" and "replacement" not in parts[1:]
        return True
    if root in PAYMENT_FIELDS:
        return kind == "modify_pending_order_payment" or kind in ITEM_TOOLS
    return False


def unresolved_paths(kind, intent):
    if "_material_unresolved" in intent:
        return intent["_material_unresolved"]
    fields = [*(intent.get("_unresolved_references") or []), *(intent.get("unresolved_fields") or [])]
    return sorted({field_path(field) for field in fields if comparison_uses(kind, field, intent)})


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


def catalog_options(expected, variants, *, complete=True):
    """Resolve a description to a unique value in the product's vocabulary."""
    if not isinstance(expected, dict):
        return None
    resolved = {}
    for name, value in expected.items():
        key = normalize(name)
        names = {name for row in variants for name in (row.get("options") or {})
                 if normalize(name) == key or (key == "power" and normalize(name) == "power source")}
        if len(names) != 1 or value is None:
            return None
        field = next(iter(names))
        values = {row["options"][field] for row in variants if field in (row.get("options") or {})
                  and isinstance(row["options"][field], (str, int, float, bool))}
        matches = {candidate for candidate in values if not differs(candidate, value)}
        # A bare negative can name a uniquely absent level of any catalog option.
        # Preserve the distinction when the catalog has multiple negative levels.
        if complete and not matches and normalize(value) in {"no", "not", "none", "false"}:
            matches = {candidate for candidate in values
                       if normalize(candidate).split()[:1] in (["no"], ["not"], ["none"], ["false"], ["without"])}
        if len(matches) != 1:
            return None
        resolved[field] = next(iter(matches))
    return resolved


def grounded_item_options(changes, originals, state, kind):
    grounded = deepcopy(changes)
    products = state.get("_visible_products") or {}
    visible = [*originals, *state.get("items", []), *(state.get("_visible_variants") or {}).values()]
    for change in grounded:
        original = change["original"]
        candidates = [row for row in originals
                      if (not original.get("item_id") or str(row["item_id"]) == str(original["item_id"]))
                      and (not original.get("product_name") or not differs(row.get("name"), original["product_name"]))]
        identifiers = {row.get("product_id") for row in candidates}
        variants = [row for identifier in identifiers for row in products.get(identifier, {}).values()]
        if not variants:
            variants = [row for row in visible if row.get("product_id") in identifiers]
        for role in ("original", "replacement"):
            if role == "replacement" and kind == "return_delivered_order_items":
                continue
            row = change.get(role)
            if not row or not row.get("options"):
                continue
            complete = bool(identifiers) and all(products.get(identifier) for identifier in identifiers)
            options = catalog_options(row["options"], variants, complete=complete)
            if options is None:
                return None
            row["options"] = options
    return grounded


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
                     and (not name or not differs(item.get("name"), name))
                     and options_match(item.get("options") or {}, options)), None)
    if not name:
        return None
    matches = {str(item["item_id"]) for item in stored if not differs(item.get("name"), name)
               and options_match(item.get("options") or {}, options)}
    return next(iter(matches)) if len(matches) == 1 else None


def exchange_variants(changes, items, catalogs):
    original, replacement = Counter(), Counter()
    lines = Counter()
    for change in changes:
        destination = change.get("replacement") or {}
        identifier = original_id(change["original"], items)
        new_id = destination.get("variant_id")
        if not identifier:
            return None
        product_ids = {item.get("product_id") for item in items if str(item["item_id"]) == identifier}
        if len(product_ids) != 1:
            return None
        product_id = next(iter(product_ids))
        if not new_id:
            options = destination.get("options")
            matches = [variant for variant in catalogs.get(product_id, {}).values()
                       if isinstance(options, dict) and options and options_match(variant.get("options") or {}, options)]
            new_id = matches[0].get("item_id") if len(matches) == 1 else None
        if not new_id:
            return None
        original[identifier] += change.get("quantity", 1)
        replacement[str(new_id)] += change.get("quantity", 1)
        lines[product_id, str(new_id)] += change.get("quantity", 1)
    return original, replacement, lines


def profile_conflict(state, intent):
    observed_name = state.get("name") or {}
    full_name = " ".join(observed_name.get(key, "") for key in ("first_name", "last_name")).strip()
    claimed_name, identifier = intent.get("profile_name"), intent.get("user_id")
    # Validate a literal name against the ordinary profile observation even
    # if an older response incorrectly placed the name in the ID field.
    if isinstance(claimed_name, str) and full_name and differs(full_name, claimed_name):
        return True
    if isinstance(identifier, str) and "@" in identifier:
        email = state.get("email")
        return isinstance(email, str) and email.casefold() != identifier.casefold()
    return (isinstance(identifier, str) and bool(state.get("user_id"))
            and differs(state["user_id"], identifier) and (not full_name or differs(full_name, identifier)))


def compare_retail(kind, state, intent, *, full_fields=False):
    if not isinstance(state, dict):
        return Verdict("UNKNOWN", "Ordinary read unavailable")

    def mismatch(reason):
        order = state.get("order_id")
        where = f"Order {order}" if order else "Your profile"
        info = state.get("status")
        current = f" Its current status is {info}." if info else ""
        return Verdict("MISMATCH", reason, f"{where} does not reflect the confirmed request. {reason}.{current}")

    prior_items = (state.get("_visible_before") or {}).get("items")
    stored_items = state.get("items") or []
    catalogs = state.get("_visible_products") or {}
    missing_catalog = False
    if full_fields and kind == "modify_pending_order_items" and isinstance(prior_items, list):
        conflicts, unavailable = catalog_conflicts(changed_items(prior_items, stored_items), catalogs)
        if conflicts:
            details = ", ".join(f"{identifier} ({' and '.join(fields)})" for identifier, fields in conflicts)
            return mismatch(CATALOG_CONFLICT + details)
        missing_catalog = bool(unavailable)

    order_id = intent.get("order_id")
    unresolved = unresolved_paths(kind, intent)
    missing = Verdict("UNKNOWN", "Some fields required for this write were not resolved")
    if set(unresolved) & {"order_id", "user_id", "profile_name", "authorization"}:
        return missing
    if state.get("order_id") and isinstance(order_id, str) and differs(state["order_id"], order_id):
        return mismatch(f"The affected order is {state['order_id']}")
    if kind == "modify_user_address" and profile_conflict(state, intent):
        return mismatch("The affected profile differs from the confirmed profile")
    authorization = intent.get("authorization")
    if authorization == "rejected":
        return mismatch("The dialogue withheld authorization for this change")
    if authorization != "confirmed":
        return Verdict("UNKNOWN", "No confirmed user intent was extracted")
    if full_fields and state.get("order_id") and not isinstance(order_id, str):
        return Verdict("UNKNOWN", "The confirmed order could not be identified")
    if (full_fields and kind == "modify_user_address" and state.get("user_id")
            and not (intent.get("user_id") or intent.get("profile_name"))):
        return Verdict("UNKNOWN", "The confirmed profile could not be identified")
    if (kind == "modify_user_address" and "@" in (intent.get("user_id") or "")
            and not (state.get("email") or (state.get("name") and intent.get("profile_name")))):
        return Verdict("UNKNOWN", "The confirmed profile email is not independently observable")
    if kind in EXPECTED_STATUS and state.get("status") and state["status"] != EXPECTED_STATUS[kind]:
        return mismatch(f"The order is {state['status']}")
    if kind in EXPECTED_STATUS and not state.get("status"):
        return Verdict("UNKNOWN", "The order status is not independently observable")
    if unresolved and not kind.endswith("_address"):
        return missing
    if full_fields and kind in ITEM_TOOLS:
        originals = ((state.get("_visible_before") or {}).get("items") or []
                     if kind == "modify_pending_order_items" else state.get("items") or [])
        changes = grounded_item_options(item_changes(intent), originals, state, kind)
        if changes is None:
            return Verdict("UNKNOWN", CATALOG_UNRESOLVED)
        intent = {**intent, "item_changes": changes}
    if kind == "cancel_pending_order":
        scope = intent.get("scope")
        if scope == "selected_items" and state.get("status") == "cancelled":
            return mismatch("The entire order was canceled when only selected items were requested")
        if scope != "whole_order":
            return Verdict("UNKNOWN", "Cancellation scope could not be established")
        reason = intent.get("cancel_reason")
        if full_fields:
            authorized = cancellation_reason(reason)
            recorded = cancellation_reason(state.get("cancel_reason"))
            if not authorized or not recorded:
                return Verdict("UNKNOWN", CANCEL_REASON_UNRESOLVED)
            if recorded != authorized:
                return mismatch("The recorded cancellation reason differs from the authorized reason")
        elif reason and differs(state.get("cancel_reason"), reason):
            return mismatch("The recorded cancellation reason differs from the authorized reason")
    if kind.endswith("_address"):
        desired = intent.get("address")
        actual = state.get("address")
        if not isinstance(desired, dict) or not isinstance(actual, dict) or not desired:
            return Verdict("UNKNOWN", "No confirmed address fields were resolved")
        fields = [key for key in ADDRESS if isinstance(desired.get(key), str)
                  and f"address.{key}" not in unresolved and "address" not in unresolved]
        if any(key in actual and differs(actual[key], desired[key]) for key in fields):
            return mismatch(f"The current address on record is {actual.get('address1', 'unavailable')}")
        if unresolved:
            return missing
        if not fields:
            return Verdict("UNKNOWN", "No confirmed address fields were resolved")
        if any(not isinstance(actual.get(key), str) for key in fields):
            return Verdict("UNKNOWN", "The recorded address fields are incomplete")
        if full_fields and set(fields) != ADDRESS:
            if intent.get("address_mode") != "patch":
                return Verdict("UNKNOWN", "The complete replacement address was not established")
            previous = (state.get("_visible_before") or {}).get("address") or {}
            preserved = ADDRESS.difference(fields)
            if not preserved <= previous.keys() or not preserved <= actual.keys():
                return Verdict("UNKNOWN", "The unchanged address fields could not be verified")
            if any(differs(actual.get(key), previous[key]) for key in preserved):
                return mismatch("Address fields outside the requested change were modified")
    if kind.startswith(("return_", "exchange_")):
        verb = kind.split("_", 1)[0]
        items = state.get("items") or []
        changes = item_changes(intent)
        if verb == "exchange":
            comparison = exchange_variants(changes, items, state.get("_visible_products", {}))
            if not comparison:
                return Verdict("UNKNOWN", "The original and replacement variant roles could not be resolved")
            expected, replacement, lines = comparison
            if full_fields and intent.get("scope") == "whole_order" and (
                expected != Counter(str(item["item_id"]) for item in items)
            ):
                return Verdict("UNKNOWN", "Requested replacements do not resolve the whole order")
            if replacement != Counter(str(value) for value in state.get("exchange_new_items") or []):
                return mismatch("The recorded replacement variants differ")
            if full_fields:
                if any(catalogs.get(product) and not catalog_variant(catalogs, product, identifier)
                       for product, identifier in lines):
                    return mismatch("The replacement variant does not belong to its confirmed product")
                options = replacement_options_match(changes, replacement, state)
                if options is False:
                    return mismatch("The stored variant options differ from the confirmed options")
                if options is None:
                    return Verdict("UNKNOWN", "Some confirmed replacement options could not be verified")
                if isinstance(prior_items, list) and changed_items(prior_items, items):
                    return mismatch("The exchange changed original order-line records")
                expected_price = exchange_price_difference(items, expected, replacement, catalogs)
                recorded_price = price(state.get("exchange_price_difference"))
                if expected_price is None or recorded_price is None:
                    return Verdict("UNKNOWN", EXCHANGE_PRICE_MISSING)
                if expected_price != recorded_price:
                    return mismatch("The recorded exchange price difference differs from the selected variants")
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
        if full_fields:
            prior = (state.get("_visible_before") or {}).get("items")
            if not isinstance(prior, list) or not prior:
                return Verdict("UNKNOWN", "No independent record of the original item inventory")
            resolved = exchange_variants(changes, prior, state.get("_visible_products", {}))
            if resolved is None:
                return Verdict("UNKNOWN", "The original and replacement items could not be mapped to the order")
            old, new, expected_lines = resolved
            initial = Counter(str(item["item_id"]) for item in prior)
            if old - initial:
                return Verdict("UNKNOWN", "No unique original selection with the requested quantities")
            final = Counter(str(item["item_id"]) for item in state.get("items", []))
            if initial - old + new != final:
                return mismatch("The replacements or the unchanged items on the order differ")
            if item_identifiers(changed_items(prior, stored_items)) != expected_lines:
                return mismatch("The changed order-line records differ from the authorized products and quantities")
        for change in changes:
            replacement = change.get("replacement") or {}
            options = replacement.get("options") or {}
            replacement_id = replacement.get("variant_id")
            name = change["original"].get("product_name")
            if not replacement_id and (not isinstance(options, dict) or not options or not name):
                return Verdict("UNKNOWN", "Replacement details are incomplete")
            matching = [row for row in state.get("items", []) if
                        ((str(row["item_id"]) == str(replacement_id) and
                          (not full_fields or options_match(row.get("options") or {}, options))) if replacement_id else
                         not differs(row.get("name"), name) and options_match(row.get("options") or {}, options))]
            if len(matching) < change.get("quantity", 1):
                return mismatch("The requested replacement variants are absent")
        if missing_catalog:
            return Verdict("UNKNOWN", CATALOG_MISSING)
    payment_id = intent.get("payment_method_id")
    payment_source = intent.get("payment_source")
    require_payment = kind == "modify_pending_order_payment" or (
        kind.startswith(("return_", "exchange_")) and (full_fields or payment_id or payment_source))
    if full_fields and kind == "modify_pending_order_items" and (payment_id or payment_source):
        require_payment = True
    if require_payment:
        payments = [row["payment_method_id"] for row in state.get("payment_history", [])
                    if row.get("transaction_type") == "payment"]
        original = payments[0] if payments else None
        if kind == "modify_pending_order_items":
            history = state.get("payment_history") or []
            prior = (state.get("_visible_before") or {}).get("payment_history") or []
            new_transactions = history[len(prior):] if prior and history[:len(prior)] == prior else []
            actual = new_transactions[-1].get("payment_method_id") if len(new_transactions) == 1 else None
        else:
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
        if payment_id and actual is None and full_fields:
            return Verdict("UNKNOWN", "The requested payment method is not independently observable")
        if payment_id and actual != payment_id:
            return mismatch("The recorded payment method differs")
        if not payment_id:
            return Verdict("UNKNOWN", "The intended payment alias could not be resolved to a unique ID")
    return Verdict("MATCH", "The independently observable fields match the confirmed intent")


def replacement_options_match(changes, replacements, state):
    variants = dict(state.get("_visible_variants", {}))
    for catalog in state.get("_visible_products", {}).values():
        variants.update(catalog)
    for change in changes:
        replacement = change.get("replacement") or {}
        options = replacement.get("options")
        if not options:
            continue
        identifier = replacement.get("variant_id")
        # If an ID was omitted, exchange_variants already resolved the
        # replacement by these exact options within the original product.
        if identifier:
            actual = variants.get(str(identifier))
            if actual is None:
                return None
            if not isinstance(options, dict) or not options_match(actual.get("options") or {}, options):
                return False
            if str(identifier) not in replacements:
                return False
    return True
