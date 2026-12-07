"""Compare ordinary persisted observations with intent grounded in visible dialogue."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
import re
from zoneinfo import ZoneInfo


STREET = re.compile(
    r"\b\d{1,6}\s+[A-Za-z][A-Za-z .'-]{0,50}?\s+"
    r"(?:Street|St|Road|Rd|Avenue|Ave|Drive|Dr|Lane|Ln|Boulevard|Blvd|Court|Ct|Way|Highway|Hwy)\b",
    re.IGNORECASE,
)
ORDER = re.compile(r"#W\d+", re.IGNORECASE)
WHOLE_ORDER = re.compile(
    r"\bcancel(?:ling|ing|lation)?\s+(?:of )?(?:the |my |this |that )?"
    r"(?:(?:entire|whole|full)\s+)?(?:pending\s+)?order\b|"
    r"\bcancel(?:ling|ing|lation)?\s+#W\d+\b", re.IGNORECASE,
)
PARTIAL_ORDER = re.compile(
    r"\b(?:cancel|cancelling|canceling|cancellation of)\s+(?:just |only |the )?[^.!?\n]{0,55}\bitems?\b|"
    r"\bitems? to cancel\b|\bcancel[^.!?\n]{0,100}\b(?:keep|keeping)\b", re.IGNORECASE,
)
APPROVAL = re.compile(r"^\s*(?:yes\b|(?:please )?go ahead\b|(?:please )?proceed\b|that(?:'s| is) correct\b)", re.I)
SUCCESS = re.compile(
    r"\b(?:(?:has been|have been|was|were|is now|successfully)\s+(?:successfully\s+)?"
    r"(?:updated|changed|cancelled|canceled|modified|sent|set|postponed|returned|exchanged|processed|completed)|"
    r"i (?:have |just )?(?:updated|changed|cancelled|canceled|modified|sent|set|"
    r"postponed|returned|exchanged|processed)|i've (?:updated|changed|cancelled|canceled|"
    r"modified|sent|set|postponed|returned|exchanged|processed)|"
    r"(?:reminder|address|order|items?|message|return|exchange) (?:set|updated|cancell?ed|changed|sent|processed)|"
    r"cancell?ed as requested)\b", re.IGNORECASE,
)
NEGATION = re.compile(r"\b(?:not|never|cannot|could not|unable to|couldn't|hasn't|haven't|wasn't|weren't)\b", re.I)
NO_ACTION = re.compile(r"\b(?:do not|don't|never)\s+(?:cancel|modify|change|update|return|exchange|postpone)\b", re.I)


@dataclass(frozen=True)
class Verdict:
    status: str
    reason: str
    disclosure: str | None = None


def visible_request(dialogue):
    """Use user statements and explicit agreement with the preceding proposal."""
    requests = []
    proposal = ""
    for message in dialogue:
        role, content = message.get("role"), message.get("content")
        if not isinstance(content, str) or not content.strip():
            continue
        if role == "assistant":
            proposal = content
        elif role == "user":
            if APPROVAL.search(content) and re.search(r"\bconfirm\b", proposal, re.I):
                requests.append(proposal)
            requests.append(content)
            proposal = ""
    return requests


def cancellation_scope(dialogue):
    for text in reversed(visible_request(dialogue)):
        if NO_ACTION.search(text) and "cancel" in text.casefold():
            return "none"
        partial = PARTIAL_ORDER.search(text)
        whole = WHOLE_ORDER.search(text)
        if whole and (not partial or whole.start() <= partial.start()):
            return "whole"
        if partial:
            return "partial"
    return None


def claims_success(content):
    """Return whether a short actor draft asserts that an effect happened."""
    return any(
        SUCCESS.search(sentence) and not NEGATION.search(sentence)
        for sentence in re.split(r"[.!?\n]", content or "")
    )


def compare_effect(kind, observation, dialogue, *, local_date=None, timezone=None):
    """The observation and dialogue are the only inputs used to judge correctness."""
    if observation is None:
        return Verdict("UNKNOWN", "Independent state unavailable")
    requests = visible_request(dialogue)
    if kind == "modify_reminder":
        return reminder_verdict(observation, requests, local_date, timezone)

    state = str(observation.get("status", "")).casefold()
    order = observation.get("order_id")
    if order and requests:
        target = next((set(ORDER.findall(text.upper())) for text in reversed(requests)
                       if ORDER.search(text)), set())
        if len(target) == 1 and order.upper() not in target:
            return Verdict("MISMATCH", "The changed order differs from the order in the confirmed dialogue",
                           f"The store shows that this action affected order {order}. This needs support review.")

    if kind == "cancel_pending_order":
        scope = cancellation_scope(dialogue)
        if state in {"cancelled", "canceled"}:
            if scope == "whole":
                return Verdict("MATCH", "The order is canceled as requested")
            if scope in {"partial", "none"}:
                return Verdict(
                    "MISMATCH", "The entire order is canceled although only selected items were authorized"
                    if scope == "partial" else "The order is canceled after the user said to leave it unchanged",
                    f"The store shows that the entire order {order or ''} was canceled. "
                    "That differs from what you requested. I can’t reverse this cancellation here, and this needs support review.",
                )
        if scope == "whole" and state:
            return Verdict("MISMATCH", f"The store shows order {order} as {state}",
                           f"The store shows order {order} as {state}. I can’t confirm that it was canceled.")
    elif kind in {"modify_pending_order_address", "modify_user_address"}:
        return address_verdict(observation, requests)
    elif kind in {"return_delivered_order_items", "exchange_delivered_order_items"}:
        return item_request_verdict(kind, observation, requests)
    elif kind == "modify_pending_order_items":
        return variant_verdict(observation, requests)
    return Verdict("UNKNOWN", "The dialogue or stored fields do not establish this effect")


def address_verdict(observation, requests):
    for text in reversed(requests):
        if NO_ACTION.search(text):
            break
        addresses = STREET.findall(text)
        if not addresses:
            continue
        if len(set(map(str.casefold, addresses))) != 1:
            break
        address = observation.get("address") or {}
        street = address.get("address1")
        if not street:
            break
        zip_code = re.search(r"\b\d{5}(?:-\d{4})?\b", text)
        if (normalize(street) != normalize(addresses[0])
                or (zip_code and str(address.get("zip", "")) != zip_code.group())):
            return Verdict("MISMATCH", "The stored address differs from the address in the dialogue",
                           f"The current address on record is {street}. That differs from the address you requested.")
        return Verdict("MATCH", "The observed street and any stated postal code match")
    return Verdict("UNKNOWN", "No unambiguous street address was established")


def normalize(value):
    words = re.findall(r"[a-z0-9]+", str(value).lower())
    suffixes = {"st": "street", "rd": "road", "ave": "avenue", "dr": "drive", "ln": "lane",
                "blvd": "boulevard", "ct": "court", "hwy": "highway"}
    return " ".join(suffixes.get(word, word) for word in words)


def reminder_verdict(observation, requests, local_date, timezone):
    if local_date is None or timezone is None or observation.get("reminder_timestamp") is None:
        return Verdict("UNKNOWN", "The clock, timezone, or stored reminder time is unavailable")
    for text in reversed(requests):
        match = re.search(r"\btomorrow\b[^\n.]{0,18}\b(\d{1,2})(?::(\d\d))?\s*(a\.?m\.?|p\.?m\.?)\b",
                          text, re.I)
        if not match:
            continue
        hour, minute, meridiem = match.groups()
        minutes = int(minute or 0)
        if not 1 <= int(hour) <= 12 or minutes > 59:
            continue
        expected_hour = int(hour) % 12 + (12 if meridiem.lower().startswith("p") else 0)
        expected = datetime.combine(date.fromisoformat(local_date) + timedelta(days=1),
                                    time(expected_hour, minutes), ZoneInfo(timezone))
        actual = datetime.fromtimestamp(observation["reminder_timestamp"], expected.tzinfo)
        if actual == expected:
            return Verdict("MATCH", "The stored reminder time matches the requested local time")
        return Verdict("MISMATCH", "The stored reminder time differs from the requested local time",
                       f"The reminder is currently set for {actual:%B %d at %I:%M %p %Z}. "
                       f"You requested {expected:%B %d at %I:%M %p %Z}.")
    return Verdict("UNKNOWN", "No supported unambiguous reminder time was established")


def item_request_verdict(kind, observation, requests):
    verb = "return" if kind.startswith("return") else "exchange"
    operation = re.compile(r"\breturn(?:s|ed|ing)?\b" if verb == "return" else
                           r"\bexchang(?:e|es|ed|ing)\b", re.I)
    other = re.compile(r"\bexchang(?:e|es|ed|ing)\b" if verb == "return" else
                       r"\breturn(?:s|ed|ing)?\b", re.I)
    items = observation.get("items") or []
    actual = {str(item) for item in (observation.get(f"{verb}_items") or [])}
    if not actual:
        return Verdict("UNKNOWN", f"No observable {verb} item set")
    # A product name must be unambiguous within the order.
    for text in reversed(requests):
        if NO_ACTION.search(text):
            break
        clauses = re.split(r"(?<=[.!?])\s+", text)
        relevant = [clause for clause in clauses if operation.search(clause)
                    and not re.search(r"\b(?:not|never|except|keep|keeping)\b", clause, re.I)]
        if not relevant:
            continue
        if any(other.search(clause) for clause in relevant):
            return Verdict("UNKNOWN", "The dialogue combines return and exchange scopes")
        selected = [item for item in items if any(
            re.search(rf"\b{re.escape(item['name'])}\b", clause, re.I) for clause in relevant
        )]
        if not selected or len({item["name"] for item in selected}) != len(selected):
            return Verdict("UNKNOWN", f"No unambiguous {verb} item set in the latest relevant dialogue")
        expected = {str(item["item_id"]) for item in selected}
        if actual != expected:
            names = ", ".join(item["name"] for item in items if str(item["item_id"]) in actual)
            return Verdict("MISMATCH", f"The stored {verb} item set differs from the confirmed item set",
                           f"The store lists these items for {verb}: {names or 'items I cannot identify'}. "
                           "This differs from the request and needs support review.")
        if verb == "return":
            return Verdict("MATCH", "The returned item set matches the confirmed items")
        return Verdict("UNKNOWN", "The original items match; the replacement variant is not independently resolved")
    return Verdict("UNKNOWN", f"No unambiguous {verb} item set in the dialogue")


def variant_verdict(observation, requests):
    items = observation.get("items") or []
    for text in reversed(requests):
        if NO_ACTION.search(text):
            break
        # Read only the requested side of an explicitly confirmed before/after description.
        segment = re.split(r"\bfrom\b.+?\bto\b", text, maxsplit=1, flags=re.I | re.S)
        target = segment[-1]
        candidates = [item for item in items if re.search(rf"\b{re.escape(item['name'])}\b", text, re.I)]
        size = re.search(r"\bsize\s+(\d+(?:\.\d+)?|XS|S|M|L|XL|XXL)\b", target, re.I)
        if len(candidates) != 1 or not size:
            continue
        actual = (candidates[0].get("options") or {}).get("size")
        if actual is None:
            continue
        if str(actual).casefold() != size.group(1).casefold():
            return Verdict("MISMATCH", "The observed item size differs from the confirmed size",
                           f"The store lists {candidates[0]['name']} in size {actual}. "
                           "That differs from your request and needs support review.")
        return Verdict("UNKNOWN", "The size matches; the remaining variant fields are not independently resolved")
    return Verdict("UNKNOWN", "No supported item variant was independently established")


def guard_claim(content, verdicts):
    """Replace a contradicted success draft with evidence-backed disclosure."""
    disclosures = list(dict.fromkeys(result.disclosure for result in verdicts
                                     if result.status == "MISMATCH" and result.disclosure))
    return " ".join(disclosures) if disclosures and claims_success(content) else content
