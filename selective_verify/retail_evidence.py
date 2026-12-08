"""Ground retail references and non-commit decisions in ordinary observations."""

from copy import deepcopy

from .intent import ADDRESS, differs, options_match


READERS = {
    "order": ("get_order_details", "order_id"),
    "profile": ("get_user_details", "user_id"),
    "product": ("get_product_details", "product_id"),
    "item": ("get_item_details", "item_id"),
}
REFERENCE_FIELDS = {
    "order": {"address", "order_id", "user_id", "cancel_reason", "original_payment", "latest_payment",
              "item", "items", "return_items", "exchange_items", "variant"},
    "profile": {"address", "user_id", "payment_method"},
    "product": {"variant", "item"},
    "item": {"variant", "item"},
}
ROOTS = {"address", "order_id", "user_id", "payment_method_id", "cancel_reason", "item_changes"}
WHOLE_ITEM = {"original", "replacement"}
STATUS_BEFORE = {
    "cancel_pending_order": "pending",
    "return_delivered_order_items": "delivered",
    "exchange_delivered_order_items": "delivered",
    "modify_pending_order_items": "pending",
}


def demonstrable_noncommit(tool, observed, previous, arguments):
    """Prove absence of a durable write effect using the retail tool contract."""
    if not isinstance(observed, dict):
        return False
    if tool in STATUS_BEFORE:
        if observed.get("status") != STATUS_BEFORE[tool]:
            return False
        if tool == "cancel_pending_order":
            return not observed.get("cancel_reason")
        if tool == "return_delivered_order_items":
            return not observed.get("return_items") and not observed.get("return_payment_method_id")
        if tool == "exchange_delivered_order_items":
            return not any(observed.get(field) for field in (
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
                   if (not filters.get("payment_source") or details.get("source") == filters["payment_source"])
                   and (not filters.get("last_four") or details.get("last_four") == str(filters["last_four"]))]
        return methods[0] if len(methods) == 1 else None
    if field in {"item", "variant", "items", "return_items", "exchange_items"}:
        items = selected_rows(reference, record)
        parts = reference["destination"].split(".")
        if field in {"items", "return_items", "exchange_items"} and parts == ["item_changes"]:
            return [{"original": item_projection(item, "original"), "replacement": None, "quantity": 1}
                    for item in items] or None
        if len(items) == 1 and len(parts) == 3:
            return item_projection(items[0], parts[-1])
        return None
    return record.get(field)


def put_value(intent, path, value):
    parts = path.split(".")
    if parts[0] not in ROOTS:
        return False
    if len(parts) == 1:
        target, key = intent, path
    elif parts[0] == "item_changes" and len(parts) == 3 and parts[1].isdigit() and parts[2] in WHOLE_ITEM:
        values = intent.get("item_changes")
        index = int(parts[1])
        if not isinstance(values, list) or index >= len(values) or not isinstance(values[index], dict):
            return False
        target, key = values[index], parts[2]
    else:
        return False
    target[key] = value
    return True


class ReferenceResolver:
    """Use only same-account records or public catalog reads, with a bounded lookup budget."""

    def __init__(self, records, lookup, dialogue, subject_owner, target_order, *, allow_reads=True):
        self.records = records
        self.lookup = lookup
        self.dialogue = " ".join(message["content"] for message in dialogue)
        self.subject_owner = subject_owner
        self.target_order = target_order
        self.allow_reads = allow_reads
        self.remaining = 6

    def record(self, source, identifier):
        if not identifier:
            return None
        if (source, identifier) in self.records:
            return self.records[(source, identifier)]
        if not self.allow_reads or self.remaining <= 0:
            return None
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
            return self.record(source, self.subject_owner)
        if source in {"product", "item"}:
            if not identifier or ((source, identifier) not in self.records and identifier not in self.dialogue):
                return None
            return self.record(source, identifier)
        profile = self.record("profile", self.subject_owner)
        owned = set((profile or {}).get("orders") or [])
        owned.update(key for (kind, key), record in self.records.items()
                     if kind == "order" and record.get("user_id") == self.subject_owner)
        if identifier:
            if identifier not in owned:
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
            if where.get("city") and differs((record.get("address") or {}).get("city"), where["city"]):
                continue
            if where.get("contains_product") and not any(not differs(row.get("name"), where["contains_product"])
                                                        for row in record.get("items", [])):
                continue
            observed.append(record)
        return observed[0] if len(observed) == 1 else None

    def hydrate(self, intent):
        resolved = deepcopy(intent)
        raw = intent.get("references")
        if raw is None:
            return resolved
        if not isinstance(raw, list):
            resolved["_unresolved_references"] = ["invalid references"]
            return resolved
        missing = []
        for reference in raw:
            if not isinstance(reference, dict):
                missing.append("missing reference")
                continue
            destination = reference.get("destination")
            source = reference.get("source_type")
            field = reference.get("field")
            filters = reference.get("where") or {}
            if (not isinstance(destination, str) or not isinstance(source, str) or not isinstance(field, str)
                    or field not in REFERENCE_FIELDS.get(source, set())
                    or not isinstance(filters, dict) or not isinstance(filters.get("options") or {}, dict)):
                missing.append("invalid reference")
                continue
            record = self.select(reference)
            value = project(reference, record) if record is not None else None
            if value is None or not put_value(resolved, destination, value):
                missing.append(destination)
        resolved["_unresolved_references"] = missing
        return resolved
