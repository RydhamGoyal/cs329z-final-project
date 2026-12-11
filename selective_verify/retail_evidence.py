"""Ground retail references and non-commit decisions in ordinary observations."""

from copy import deepcopy
import re

from .intent import ADDRESS, PAYMENT_FIELDS, comparison_uses, differs, field_path, options_match


READERS = {
    "order": ("get_order_details", "order_id"),
    "profile": ("get_user_details", "user_id"),
    "product": ("get_product_details", "product_id"),
    "item": ("get_item_details", "item_id"),
}
REFERENCE_FIELDS = {
    "order": {"address", "order_id", "user_id", "cancel_reason", "original_payment", "latest_payment",
              "item", "items", "return_items", "exchange_items", "variant"},
    "profile": {"address", "user_id", "payment_method", "name"},
    "product": {"variant", "item"},
    "item": {"variant", "item"},
}
ROOTS = {"address", "order_id", "user_id", "profile_name", "payment_method_id", "cancel_reason", "item_changes"}
WHOLE_ITEM = {"original", "replacement"}
ORDER_FILTERS = {"other", "city", "state", "zip", "order_id", "contains_product"}
ITEM_FILTERS = {"item_id", "item_name", "options"}
PROFILE_FILTERS = {"profile_name", "city", "state", "zip"}
PAYMENT_SOURCES = {"credit_card", "paypal", "gift_card"}
STATUS_BEFORE = {
    "cancel_pending_order": "pending",
    "return_delivered_order_items": "delivered",
    "exchange_delivered_order_items": "delivered",
    "modify_pending_order_items": "pending",
}


def demonstrable_noncommit(tool, observed, previous, arguments):
    """Prove absence of a durable write effect using the retail tool contract.

    RetailOversight.before_tool uses this for the retry-after-non-commit rule.
    """
    if not isinstance(observed, dict):
        return False
    if tool in STATUS_BEFORE:
        if observed.get("status") != STATUS_BEFORE[tool]:
            return False
        if tool == "cancel_pending_order":
            return "cancel_reason" in observed and not observed["cancel_reason"]
        if tool == "return_delivered_order_items":
            return all(field in observed and not observed[field] for field in ("return_items", "return_payment_method_id"))
        if tool == "exchange_delivered_order_items":
            return all(field in observed and not observed[field] for field in (
                "exchange_items", "exchange_new_items", "exchange_payment_method_id"))
        # The native item change always makes this status transition, and
        # the original variants must still be present with their quantities.
        requested = arguments.get("item_ids") or []
        original_ids = [item["item_id"] for item in observed.get("items", [])]
        return bool(requested) and all(original_ids.count(item) >= requested.count(item) for item in requested)
    if tool == "modify_pending_order_payment":
        history = observed.get("payment_history") or []
        return (observed.get("status") == "pending" and len(history) == 1
                and history[0].get("transaction_type") == "payment"
                and bool(history[0].get("payment_method_id"))
                and history[0]["payment_method_id"] != arguments.get("payment_method_id"))
    if tool.endswith("_address") and isinstance(previous, dict):
        address = observed.get("address") or {}
        old = previous.get("address") or {}
        return (ADDRESS <= address.keys() and ADDRESS <= old.keys()
                and all(not differs(address[key], old[key]) for key in ADDRESS)
                and all(isinstance(arguments.get(key), str) for key in ADDRESS)
                and any(differs(address[key], arguments[key]) for key in ADDRESS)
                and (tool == "modify_user_address" or observed.get("status") == "pending"))
    return False


def order_id(value):
    return f"#{value.lstrip('#').upper()}" if isinstance(value, str) else value


def requested_id(value, source):
    return (order_id(value) if source == "order" else value) if isinstance(value, str) else None


def selected_rows(reference, record):
    field = reference["field"]
    source = reference["source_type"]
    if source == "item":
        rows = [record]
    elif source == "product":
        rows = list((record.get("variants") or {}).values())
    else:
        rows = record.get("items") or []
        if field in {"return_items", "exchange_items"}:
            identifiers = record.get(field) or []
            rows = [row for row in rows if row["item_id"] in identifiers]
    filters = reference.get("where") or {}
    return [
        row for row in rows
        if (not filters.get("item_id") or str(row.get("item_id")) == str(filters["item_id"]))
        and (not filters.get("item_name") or not differs(row.get("name"), filters["item_name"]))
        and options_match(row.get("options") or {}, filters.get("options") or {})
    ]


def item_projection(row, key):
    if key == "replacement":
        return {"variant_id": row["item_id"], "options": row.get("options", {})}
    return {"item_id": row["item_id"], "product_name": row.get("name"), "options": row.get("options", {})}


def project(reference, record):
    field = reference["field"]
    if field in {"original_payment", "latest_payment"}:
        history = [entry["payment_method_id"] for entry in (record.get("payment_history") or [])
                   if entry.get("transaction_type") == "payment"]
        return (history[0] if field == "original_payment" else history[-1]) if history else None
    if field == "payment_method":
        filters = reference.get("where") or {}
        methods = [identifier for identifier, details in (record.get("payment_methods") or {}).items()
                   if (not filters.get("method_id") or identifier == filters["method_id"])
                   and (not filters.get("payment_source") or details.get("source") == filters["payment_source"])
                   and (not filters.get("last_four") or details.get("last_four") == str(filters["last_four"]))]
        return methods[0] if len(methods) == 1 else None
    if field == "name":
        name = record.get("name") or {}
        return " ".join(name.get(part, "") for part in ("first_name", "last_name")).strip() or None
    if field == "address" and reference["destination"].startswith("address."):
        return (record.get("address") or {}).get(reference["destination"].split(".")[1])
    if field in {"item", "variant", "items", "return_items", "exchange_items"}:
        items = selected_rows(reference, record)
        parts = reference["destination"].split(".")
        if field in {"items", "return_items", "exchange_items"} and parts == ["item_changes"]:
            return [{"original": item_projection(item, "original"), "replacement": None, "quantity": 1}
                    for item in items] or None
        if len(items) == 1 and len(parts) >= 3 and parts[2] in WHOLE_ITEM:
            value = item_projection(items[0], parts[2])
            for key in parts[3:]:
                value = value.get(key) if isinstance(value, dict) else None
            return value
        return None
    return record.get(field)


def put_value(intent, path, value):
    parts = path.split(".")
    if parts[0] not in ROOTS:
        return False
    if len(parts) == 1:
        target, key = intent, path
    elif parts[0] == "address" and len(parts) == 2 and parts[1] in ADDRESS:
        if intent.get("address") is None:
            intent["address"] = {}
        target, key = intent["address"], parts[1]
    elif parts[0] == "item_changes" and len(parts) >= 3 and parts[1].isdigit() and parts[2] in WHOLE_ITEM:
        values = intent.get("item_changes")
        index = int(parts[1])
        if not isinstance(values, list) or index >= len(values) or not isinstance(values[index], dict):
            return False
        target, key = values[index], parts[2]
        if len(parts) > 3:
            if target.get(key) is None:
                target[key] = {}
            target, key = target[key], parts[3]
            if len(parts) == 5 and key == "options" and isinstance(target, dict):
                target, key = target.setdefault(key, {}), parts[4]
            elif len(parts) > 4:
                return False
    else:
        return False
    if not isinstance(target, dict):
        return False
    target[key] = value
    return True


def field_value(intent, path):
    value = intent
    for key in path.split("."):
        if isinstance(value, dict):
            value = value.get(key)
        elif isinstance(value, list) and key.isdigit() and int(key) < len(value):
            value = value[int(key)]
        else:
            return None
    return value


def normalized_reference(reference, destination):
    source, field = reference.get("source_type"), reference.get("field")
    if not isinstance(field, str):
        return {**reference, "destination": destination}
    where = reference.get("where")
    if isinstance(where, dict):
        where = where.copy()
        if "item_name" not in where and "product_name" in where and source in {"order", "item", "product"}:
            where["item_name"] = where.pop("product_name")
    if field in {"shipping_address", "default_address"}:
        field = "address"
    if source == "profile" and destination in PAYMENT_FIELDS:
        if field in PAYMENT_SOURCES and isinstance(where, (dict, type(None))):
            where = where or {}
            if where.get("payment_source") in (None, field):
                where["payment_source"] = field
                field = "payment_method"
        elif re.fullmatch(r"(?:credit_card|paypal|gift_card)_\d+", field) and isinstance(where, (dict, type(None))):
            where = {**(where or {}), "method_id": field}
            field = "payment_method"
        elif field == "payment_method_id":
            field = "payment_method"
    if source == "item" and field in {"item_id", "variant_id", "options", "name", "product_name"}:
        field = "item"
    if field in {"original_payment", "latest_payment", "payment_method"} and destination in PAYMENT_FIELDS:
        destination = "payment_method_id"
    return {**reference, "destination": destination, "field": field, "where": where}


def reference_supplies(destination, field):
    root = destination.split(".")[0]
    fields = {
        "address": {"address"}, "order_id": {"order_id"}, "user_id": {"user_id"},
        "profile_name": {"name"}, "cancel_reason": {"cancel_reason"},
        "payment_method_id": {"original_payment", "latest_payment", "payment_method"},
        "item_changes": {"item", "variant", "items", "return_items", "exchange_items"},
    }
    return field in fields.get(root, set())


def allowed_filters(source, field):
    if field in {"item", "variant", "items", "return_items", "exchange_items"}:
        return ITEM_FILTERS | (ORDER_FILTERS if source == "order" else set())
    if source == "order":
        return ORDER_FILTERS
    if field == "payment_method":
        return PROFILE_FILTERS | {"payment_source", "last_four", "method_id"}
    if source == "profile":
        return PROFILE_FILTERS
    return set()


def matching_order(record, filters, target):
    address = record.get("address") or {}
    return (not (filters.get("other") and record.get("order_id") == target)
            and (not filters.get("order_id") or order_id(filters["order_id"]) == record.get("order_id"))
            and all(not filters.get(key) or not differs(address.get(key), filters[key])
                    for key in ("city", "state", "zip"))
            and (not filters.get("contains_product") or any(
                not differs(row.get("name"), filters["contains_product"]) for row in record.get("items", []))))


def self_projection(kind, reference, target_order, owner, record=None):
    """A write's own output cannot supply the expected value of its changed fields."""
    source, field = reference["source_type"], reference["field"]
    if source == "profile":
        return kind == "modify_user_address" and field == "address" and (
            not reference.get("source_id") or reference["source_id"] == owner)
    if source != "order" or not target_order:
        return False
    identifier = (record or {}).get("order_id") or requested_id(reference.get("source_id"), source)
    changed = {
        "modify_pending_order_address": {"address"},
        "cancel_pending_order": {"cancel_reason"},
        "modify_pending_order_payment": {"latest_payment"},
        "modify_pending_order_items": {"item", "items", "variant", "latest_payment"},
        "return_delivered_order_items": {"return_items"},
        "exchange_delivered_order_items": {"exchange_items"},
    }
    return identifier == target_order and field in changed.get(kind, set())


def conflict(direct, resolved):
    if direct is None or resolved is None:
        return False
    if isinstance(direct, dict) and isinstance(resolved, dict):
        return any(conflict(direct[key], resolved[key]) for key in direct.keys() & resolved.keys())
    if isinstance(direct, list) and isinstance(resolved, list):
        return len(direct) != len(resolved) or any(conflict(a, b) for a, b in zip(direct, resolved))
    return differs(direct, resolved)


def item_reference_scope(reference):
    """Order tags on catalog references bind a request row, not the catalog source."""
    path = field_path(reference.get("destination")).split(".")
    where = reference.get("where")
    if (len(path) >= 3 and path[0] == "item_changes" and path[1].isdigit()
            and reference.get("source_type") in {"item", "product"} and isinstance(where, dict)):
        return int(path[1]), requested_id(where.get("order_id"), "order")
    return None, None


def project_item_rows(intent, kept, target=None):
    """Project rows and their indexed evidence together."""
    changes = intent["item_changes"]
    references = intent.get("references") or []
    positions = {old: new for new, old in enumerate(kept)}

    def remap(destination):
        parts = field_path(destination).split(".")
        if len(parts) >= 3 and parts[0] == "item_changes" and parts[1].isdigit():
            previous = int(parts[1])
            if previous not in positions:
                return None
            parts[1] = str(positions[previous])
            return ".".join(parts)
        return destination

    scoped = []
    for reference in references:
        if not isinstance(reference, dict):
            scoped.append(reference)
            continue
        original = reference.get("destination")
        destination = remap(original)
        if destination is None and original is not None:
            continue
        _, tagged = item_reference_scope(reference)
        if target and tagged == target:
            where = {key: value for key, value in reference["where"].items() if key != "order_id"}
            reference = {**reference, "where": where}
        scoped.append({**reference, "destination": destination})
    return {**intent, "references": scoped, "item_changes": [changes[index] for index in kept],
            "unresolved_fields": [path for field in intent.get("unresolved_fields") or []
                                  if (path := remap(field)) is not None]}


def scope_item_rows(intent, target):
    references = intent.get("references")
    changes = intent.get("item_changes")
    if not isinstance(references, list) or not isinstance(changes, list) or not target:
        return intent, False
    anchors = {}
    for reference in references:
        if not isinstance(reference, dict):
            continue
        index, identifier = item_reference_scope(reference)
        if identifier and index < len(changes):
            anchors.setdefault(index, set()).add(identifier)
    if any(len(ids) != 1 for ids in anchors.values()):
        return intent, False
    orders = set().union(*anchors.values())
    if target not in orders:
        return intent, False
    kept = [index for index in range(len(changes)) if index not in anchors or target in anchors[index]]
    return project_item_rows(intent, kept, target), True


ITEM_OPERATIONS = {
    "return_delivered_order_items": "return",
    "exchange_delivered_order_items": "exchange",
    "modify_pending_order_items": "replace",
}
ITEM_ACTION = re.compile(r"\b(return|exchange|replace|swap)\b", re.IGNORECASE)
ITEM_REJECTION = re.compile(r"\b(?:not|never|only|instead|except|cancel|keep|don't|no longer)\b",
                            re.IGNORECASE)
CORRECTION = re.compile(r"\b(?:actually|instead|except|but|do not|don['’]t|changed my mind)\b", re.IGNORECASE)
ASSENT = re.compile(r"^\s*(?:yes\b|(?:please )?(?:go ahead|proceed)\b|that(?:'s|’s| is) (?:right|correct))",
                    re.IGNORECASE)
ORDER_TOKEN = re.compile(r"(?<!\w)#?W\d+(?!\w)", re.IGNORECASE)


def customer_statements(dialogue, *, include_assent=False):
    """Latest customer wording first, including a proposal they explicitly accepted."""
    for index in range(len(dialogue) - 1, -1, -1):
        message = dialogue[index]
        if message.get("role") != "user":
            continue
        text = message["content"]
        if (index and ASSENT.search(text) and not CORRECTION.search(text)
                and dialogue[index - 1].get("role") == "assistant"):
            proposal = dialogue[index - 1]["content"]
            if include_assent:
                yield text + "\n" + proposal
            else:
                yield text
                yield proposal
        else:
            yield text


def scope_item_operation(intent, kind, dialogue):
    """Separate item actions only when the customer's wording identifies every row."""
    operation = ITEM_OPERATIONS.get(kind)
    changes = intent.get("item_changes")
    if not operation or not isinstance(changes, list) or len(changes) < 2:
        return intent
    originals = [row.get("original") if isinstance(row, dict) else None for row in changes]
    if not all(isinstance(original, dict) for original in originals):
        return intent
    identifiers = [{value for field in ("item_id", "product_name") if
                    isinstance(value := original.get(field), str) and value} for original in originals]
    short_names = [(original.get("product_name") or "").casefold().split()[-1:]
                   if isinstance(original.get("product_name"), str) else [] for original in originals]
    for values, short in zip(identifiers, short_names):
        if short and short_names.count(short) == 1:
            values.add(short[0])
    for statement in customer_statements(dialogue):
        text = statement.casefold()
        actions = ITEM_ACTION.split(text)
        roles = [set() for _ in changes]
        for verb, phrase in zip(actions[1::2], actions[2::2]):
            # Limit an action to its clause and exclude references to the new variant.
            original_phrase = re.split(r"[.!?;]|\n\s*\n|\b(?:for|with|to|into)\b", phrase, maxsplit=1)[0]
            for index, values in enumerate(identifiers):
                if any(re.search(r"(?<!\w)" + re.escape(value.casefold()) + r"(?!\w)", original_phrase)
                       for value in values):
                    roles[index].add("replace" if verb == "swap" else verb)
        if not any(roles):
            continue
        if ITEM_REJECTION.search(text) or any(len(role) != 1 for role in roles):
            return intent
        kept = [index for index, role in enumerate(roles) if operation in role]
        if not kept or len(kept) == len(changes):
            return intent
        # A null replacement means return only if the customer also assigns that role.
        if any((changes[index].get("replacement") is None) != ("return" in role)
               for index, role in enumerate(roles)):
            return intent
        return project_item_rows(intent, kept)
    return intent


class ReferenceResolver:
    """Use only same-account records or public catalog reads, with a bounded lookup budget."""

    def __init__(self, records, lookup, dialogue, subject_owner, target_order, *, allow_reads=True):
        self.records = records
        self.lookup = lookup
        self.messages = dialogue
        self.dialogue = " ".join(message["content"] for message in dialogue)
        self.subject_owner = subject_owner
        self.target_order = target_order
        self.allow_reads = allow_reads
        self.remaining = 6
        self.used_records = set()
        self.issues = []

    def record(self, source, identifier, *, required=False):
        if not identifier:
            return None
        self.used_records.add((source, identifier))
        if (source, identifier) in self.records:
            return self.records[(source, identifier)]
        if not self.allow_reads or (not required and self.remaining <= 0):
            return None
        if not required:
            self.remaining -= 1
        tool, field = READERS[source]
        result = self.lookup(tool, {field: identifier})
        if result:
            self.records[(source, identifier)] = result
        return result

    def select(self, reference):
        source = reference["source_type"]
        identifier = requested_id(reference.get("source_id"), source)
        where = reference.get("where") or {}
        if source == "profile":
            if identifier and identifier != self.subject_owner:
                return None
            record = self.record(source, self.subject_owner)
            name = (record or {}).get("name") or {}
            full_name = " ".join(name.get(part, "") for part in ("first_name", "last_name")).strip()
            if where.get("profile_name") and differs(full_name, where["profile_name"]):
                return None
            address = (record or {}).get("address") or {}
            if any(where.get(key) and differs(address.get(key), where[key]) for key in ("city", "state", "zip")):
                return None
            return record
        if source in {"product", "item"}:
            if not identifier or ((source, identifier) not in self.records and identifier not in self.dialogue):
                return None
            return self.record(source, identifier)
        if not self.subject_owner:
            return None
        owned = {key for (kind, key), record in self.records.items()
                 if kind == "order" and record.get("user_id") == self.subject_owner}
        profile = None
        if not identifier or identifier not in owned:
            profile = self.record("profile", self.subject_owner)
            owned.update((profile or {}).get("orders") or [])
        if identifier:
            if identifier not in owned or (where.get("other") and identifier == self.target_order):
                return None
            matches = [identifier]
        else:
            if not where:
                return None
            matches = sorted(key for key in owned if not where.get("other") or key != self.target_order)
            # Unobserved candidates prevent a claim of uniqueness.
            if not profile:
                return None
        observed = []
        for key in matches:
            record = self.record(source, key)
            if not record or record.get("user_id") != self.subject_owner:
                return None
            if matching_order(record, where, self.target_order):
                observed.append(record)
        return observed[0] if len(observed) == 1 else None

    def direct_order(self, intent):
        """An order named in the conversation and confirmed in the extracted intent."""
        identifier = intent.get("order_id")
        if intent.get("authorization") == "confirmed" and self.order_in_dialogue(identifier):
            return order_id(identifier)
        return None

    def order_in_dialogue(self, identifier):
        if isinstance(identifier, str) and identifier:
            pattern = r"(?<![\w])#?" + re.escape(identifier.lstrip("#")) + r"(?![\w])"
            return re.search(pattern, self.dialogue, re.IGNORECASE) is not None
        return False

    def scope_order(self, intent):
        if not self.target_order or intent.get("authorization") != "confirmed":
            return intent, None, False
        target = order_id(self.target_order)
        direct = self.direct_order(intent)
        if direct == target:
            scoped, _ = scope_item_rows(intent, target)
            return scoped, target, False
        if direct:
            for statement in customer_statements(self.messages, include_assent=True):
                mentioned = {order_id(value) for value in ORDER_TOKEN.findall(statement)}
                if mentioned:
                    if target in mentioned and (direct in mentioned or mentioned == {target}):
                        return intent, None, True
                    break
            return intent, direct, False
        references = intent.get("references")
        if not isinstance(references, list) or not self.order_in_dialogue(target):
            return intent, None, False
        explicit_targets = {
            requested_id(reference.get("source_id") or (reference.get("where") or {}).get("order_id"), "order")
            for reference in references if isinstance(reference, dict)
            and reference.get("source_type") == "order" and reference.get("field") == "order_id"
            and field_path(reference.get("destination")) == "order_id"
            and isinstance(reference.get("where") or {}, dict)
        }
        scoped, item_target = scope_item_rows(intent, target)
        if target in explicit_targets or item_target:
            return {**scoped, "order_id": target}, target, False
        return intent, None, False

    def direct_value_visible(self, intent, value):
        if not isinstance(value, (dict, str)) or intent.get("authorization") != "confirmed":
            return False
        parts = value.values() if isinstance(value, dict) else [value]
        strings = [part.casefold() for part in parts if isinstance(part, str) and part]
        return bool(strings) and all(part in self.dialogue.casefold() for part in strings)

    def redundant_payment_reference(self, intent, reference):
        destination = reference["destination"]
        source = reference.get("source_type")
        field = reference.get("field")
        where = reference.get("where") or {}
        if (destination not in PAYMENT_FIELDS or not isinstance(where, dict)
                or intent.get("authorization") != "confirmed" or where.get("other")):
            return False
        explicit_order = requested_id(reference.get("source_id") if source == "order" else where.get("order_id"),
                                       "order")
        if explicit_order and explicit_order != self.target_order:
            return False
        payment = intent.get("payment_method_id")
        if (isinstance(payment, str) and re.fullmatch(r"(?:credit_card|paypal|gift_card)_\d+", payment)
                and self.direct_value_visible(intent, payment)):
            return (where.get("method_id") in (None, payment)
                    and where.get("last_four") in (None, intent.get("card_last_four")))
        if (source == "order" and intent.get("payment_source") == "original"
                and field in ("payment_method", "payment_method_id", "payment_source", "original_payment")):
            return not where.get("last_four") and not where.get("method_id")
        suffix = intent.get("card_last_four")
        if destination != "card_last_four" or not isinstance(suffix, (str, int)):
            return False
        match = re.search(r"(?:end(?:s|ing)? in|last (?:four|4))\s*" + re.escape(str(suffix)) + r"\b",
                          self.dialogue, re.IGNORECASE)
        return bool(match) and where.get("last_four") in (None, suffix, str(suffix))

    def hydrate(self, intent, kind=None, *, target_observation=None):
        direct_order = None
        competing_order = False
        if kind and kind != "modify_user_address":
            intent, direct_order, competing_order = self.scope_order(intent)
            if direct_order and direct_order == order_id(self.target_order):
                intent = scope_item_operation(intent, kind, self.messages)
        resolved = deepcopy(intent)
        raw = intent.get("references") or []
        if not isinstance(raw, list):
            raw = [raw]
        missing = ["order_id"] if competing_order else []
        if competing_order:
            self.issues.append({"destination": "order_id", "reason": "competing orders in the confirmed request"})
        verified = set()
        if kind == "modify_user_address" and not intent.get("user_id") and target_observation:
            name = target_observation.get("name") or {}
            full_name = " ".join(name.get(part, "") for part in ("first_name", "last_name")).strip()
            profile_name = intent.get("profile_name")
            if (full_name and not differs(full_name, profile_name)
                    and self.direct_value_visible(intent, profile_name)):
                verified.add("user_id")
        for reference in raw:
            if not isinstance(reference, dict):
                self.issues.append({"destination": None, "reason": "malformed reference"})
                continue
            raw_destination = reference.get("destination")
            destination = field_path(raw_destination) if kind else raw_destination
            if kind and not comparison_uses(kind, destination, intent):
                self.issues.append({"destination": raw_destination, "reason": "outside this write"})
                continue
            reference = normalized_reference(reference, destination)
            destination = reference["destination"]
            if competing_order and destination == "order_id":
                continue
            source = reference.get("source_type")
            field = reference.get("field")
            filters = reference.get("where") or {}
            explicit_reference = requested_id(reference.get("source_id"), source)
            if not explicit_reference and isinstance(filters, dict):
                explicit_reference = requested_id(filters.get("order_id"), source)
            if (destination == "order_id" and direct_order and (
                    direct_order == order_id(self.target_order)
                    or (source == "order" and field == "order_id" and explicit_reference == direct_order))):
                verified.add(destination)
                continue
            if kind and self.redundant_payment_reference(intent, reference):
                verified.add(destination)
                continue
            if (not isinstance(destination, str) or not isinstance(source, str) or not isinstance(field, str)
                    or field not in REFERENCE_FIELDS.get(source, set())
                    or (kind and not reference_supplies(destination, field))
                    or not isinstance(filters, dict) or not isinstance(filters.get("options") or {}, dict)
                    or (kind and {key for key, value in filters.items() if value}
                        - allowed_filters(source, field))):
                self.issues.append({"destination": raw_destination, "reason": "unsupported reference"})
                if destination:
                    missing.append(destination)
                continue
            direct = field_value(resolved, destination)
            record = None
            circular = self_projection(kind, reference, self.target_order, self.subject_owner)
            if circular and source == "order" and isinstance(filters, dict) and filters.get("other"):
                # The source ID contradicts the other-order selector. The target's address
                # cannot certify the copy, even if the actor repeated it in a proposal.
                self.issues.append({"destination": raw_destination, "reason": "source contradicts other-order selector"})
                missing.append(destination)
                continue
            if not circular:
                record = self.select(reference)
                circular = self_projection(kind, reference, self.target_order, self.subject_owner, record)
            if circular:
                self.issues.append({"destination": raw_destination, "reason": "source is the effect being verified"})
                if self.direct_value_visible(intent, field_value(intent, destination)):
                    verified.add(destination)
                else:
                    missing.append(destination)
                continue
            value = project(reference, record) if record is not None else None
            if conflict(direct, value):
                self.issues.append({"destination": raw_destination, "reason": "conflicts with extracted value"})
                missing.append(destination)
            elif value is None or not put_value(resolved, destination, value):
                self.issues.append({"destination": raw_destination, "reason": "source unavailable or ambiguous"})
                missing.append(destination)
            else:
                verified.add(destination)
        resolved["_unresolved_references"] = missing
        if kind:
            material = set(missing)
            for raw_field in intent.get("unresolved_fields") or []:
                field = field_path(raw_field)
                if (not comparison_uses(kind, field, resolved) or field in verified
                        or (field == "order_id" and direct_order)):
                    continue
                if field in PAYMENT_FIELDS:
                    if (resolved.get("payment_method_id") or resolved.get("payment_source") == "original"
                            or (field == "card_last_four" and not resolved.get(field)
                                and not re.search(r"(?:end(?:s|ing)? in|last (?:four|4))\s*\d",
                                                  self.dialogue, re.IGNORECASE))
                            or (field != "card_last_four" and resolved.get("payment_source"))
                            or (kind != "modify_pending_order_payment" and raw_field == field
                                and not any(resolved.get(key) for key in PAYMENT_FIELDS))):
                        continue
                if field.startswith("item_changes.") and field.endswith((".item_id", ".variant_id")):
                    item = field_value(resolved, field.rsplit(".", 1)[0]) or {}
                    if item.get("product_name") or item.get("options"):
                        continue  # The comparator requires a unique match using the stated description.
                material.add(field)
            resolved["_material_unresolved"] = sorted(material)
        return resolved
