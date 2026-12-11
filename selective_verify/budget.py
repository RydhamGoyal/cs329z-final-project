"""Durable budget shared by concurrent workers and model clients."""

from contextvars import ContextVar
from decimal import Decimal, ROUND_CEILING
import json
import sqlite3


active_budget = ContextVar("active_budget", default=None)
# Dollars per million tokens. These prices are also enforced at routing.
RATES = {"openai/gpt-4.1-mini": (Decimal("0.40"), Decimal("1.60")),
         "openai/gpt-5.4-mini": (Decimal("0.75"), Decimal("4.50"))}
SCALE = 1_000_000_000


class SpendLimit(RuntimeError):
    """A request cannot be dispatched within the reserved budget."""


def units(amount):
    return int((Decimal(str(amount)) * SCALE).to_integral_value(rounding=ROUND_CEILING))


class Budget:
    def __init__(self, path, cap):
        self.path = str(path)
        self.limit = units(cap)
        with self.connect() as connection:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute(
                "CREATE TABLE IF NOT EXISTS requests (id INTEGER PRIMARY KEY, trial TEXT, "
                "model TEXT, reserved INTEGER, actual INTEGER)"
            )

    def connect(self):
        return sqlite3.connect(self.path, timeout=30)

    def reserve(self, trial, model, quote):
        with self.connect() as connection:
            # The write lock serializes concurrent workers. Unsettled requests
            # count at their reserved quote until settle() records the charge.
            connection.execute("BEGIN IMMEDIATE")
            charged = connection.execute("SELECT COALESCE(SUM(COALESCE(actual, reserved)), 0) FROM requests").fetchone()[0]
            if charged + quote > self.limit:
                raise SpendLimit(f"Next request would exceed USD {self.limit / SCALE:.2f}")
            return connection.execute("INSERT INTO requests VALUES (NULL, ?, ?, ?, NULL)",
                                      (trial, model, quote)).lastrowid

    def settle(self, request_id, cost):
        if cost is None:
            return
        with self.connect() as connection:
            connection.execute("UPDATE requests SET actual=? WHERE id=?", (units(cost), request_id))

    def totals(self, trial=None):
        with self.connect() as connection:
            query = ("SELECT COALESCE(SUM(actual), 0), "
                     "COALESCE(SUM(CASE WHEN actual IS NULL THEN reserved ELSE 0 END), 0) FROM requests")
            row = connection.execute(query if trial is None else query + " WHERE trial=?",
                                     () if trial is None else (trial,)).fetchone()
        return {"spent_usd": row[0] / SCALE, "reserved_usd": row[1] / SCALE}

    def call(self, trial, request, send):
        model = request["model"].removeprefix("openrouter/")
        prompt_price, output_price = RATES[model]
        output_limit = request.setdefault("max_tokens", 1024)
        if type(output_limit) is not int or output_limit <= 0:
            raise ValueError("A finite output ceiling is required")
        provider = {"only": ["OpenAI"], "allow_fallbacks": False,
                    "max_price": {"prompt": float(prompt_price), "completion": float(output_price), "request": 0}}
        # Serialized UTF-8 bytes conservatively bound text tokens, with extra
        # allowance for provider framing and tool schema expansion.
        prompt_bytes = len(json.dumps(request, default=str, ensure_ascii=True).encode()) * 2 + 2048
        quote = units((prompt_bytes * prompt_price + output_limit * output_price) / 1_000_000)
        request_id = self.reserve(trial, model, quote)
        response = send(request, provider)
        data = response.model_dump(mode="json")
        usage = data.get("usage") or {}
        raw_usage = getattr(response, "usage", None)
        cost = usage.get("cost", getattr(raw_usage, "cost", None))
        self.settle(request_id, cost)
        if cost is not None and units(cost) > quote:
            raise SpendLimit("Provider reported a charge above the enforced reservation")
        return response


def install_tau_transport():
    from tau2.utils import llm_utils

    if getattr(llm_utils.completion, "_budget_guarded", False):
        return
    completion = llm_utils.completion

    def guarded(**kwargs):
        active = active_budget.get()
        if active is None:
            return completion(**kwargs)
        budget, trial = active

        def send(request, provider):
            request["extra_body"] = {**request.get("extra_body", {}), "provider": provider}
            request["num_retries"] = 0
            return completion(**request)

        return budget.call(trial, kwargs, send)

    guarded._budget_guarded = True
    llm_utils.completion = guarded
