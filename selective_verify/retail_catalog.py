"""Compare persisted order-line metadata with independently observed variants."""

from collections import Counter
from decimal import Decimal


CATALOG_CONFLICT = "Stored item metadata differs from the catalog for variant "
CATALOG_MISSING = "Catalog evidence is missing for a changed order item"
EXCHANGE_PRICE_MISSING = "The exchange price difference could not be verified"


def changed_items(before, after):
    """Remove unchanged rows as a multiset, including duplicate variant IDs."""
    remaining = list(before)
    changed = []
    for row in after:
        if row in remaining:
            remaining.remove(row)
        else:
            changed.append(row)
    return changed


def price(value):
    if type(value) not in (int, float):
        return None
    amount = Decimal(str(value))
    return amount if amount.is_finite() else None


def catalog_variant(catalogs, product_id, item_id):
    if not isinstance(item_id, str):
        return None
    variant = catalogs.get(product_id, {}).get(item_id)
    if isinstance(variant, dict) and str(variant.get("item_id")) == item_id:
        return variant
    return None


def catalog_conflicts(rows, catalogs):
    """Return field-level contradictions and variant IDs with unavailable evidence."""
    conflicts = []
    unavailable = []
    for row in rows:
        identifier = row.get("item_id")
        variant = catalog_variant(catalogs, row.get("product_id"), identifier)
        actual_price = price(row.get("price"))
        expected_price = price((variant or {}).get("price"))
        missing = (not variant or not isinstance(row.get("options"), dict)
                   or not isinstance(variant.get("options"), dict)
                   or actual_price is None or expected_price is None)
        if missing:
            unavailable.append(identifier)
        fields = []
        if variant:
            if isinstance(row.get("options"), dict) and isinstance(variant.get("options"), dict):
                if row["options"] != variant["options"]:
                    fields.append("options")
            if actual_price is not None and expected_price is not None and actual_price != expected_price:
                fields.append("price")
        if fields:
            conflicts.append((identifier, tuple(fields)))
    return conflicts, unavailable


def total_original_price(items, quantities):
    total = Decimal(0)
    for identifier, count in quantities.items():
        prices = [price(row.get("price")) for row in items if str(row.get("item_id")) == identifier]
        if len(prices) < count or None in prices or (len(set(prices)) > 1 and len(prices) != count):
            return None
        total += sum(prices[:count])
    return total


def exchange_price_difference(items, original, replacement, catalogs):
    """Price an exchange from original order prices and the selected catalog variants."""
    old_price = total_original_price(items, original)
    if old_price is None:
        return None
    products = {row.get("product_id") for row in items if str(row.get("item_id")) in original}
    new_price = Decimal(0)
    for identifier, count in replacement.items():
        candidates = [variant for product in products
                      if (variant := catalog_variant(catalogs, product, identifier)) is not None]
        if len(candidates) != 1 or (amount := price(candidates[0].get("price"))) is None:
            return None
        new_price += amount * count
    return round(new_price - old_price, 2)


def item_identifiers(items):
    return Counter((item.get("product_id"), str(item.get("item_id"))) for item in items)
