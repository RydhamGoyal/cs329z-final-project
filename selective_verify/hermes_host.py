"""Hermes hooks for the shared controller, with a local record adapter."""

from dataclasses import dataclass, field
from importlib.resources import files
import json
from pathlib import Path
import re
import sqlite3
from threading import RLock

from .controller import Contract, Controller, Pending
from .outcomes import Verdict, claims_success


PLUGIN = "selective-verification"
WRITE, READ, CONSUME = "sv_demo_write", "sv_demo_read", "sv_demo_consume"
RECORD = re.compile(r"[a-zA-Z][a-zA-Z0-9_-]{0,47}\Z")
REQUEST = re.compile(
    r"(?:please\s+)?set\s+(?:the\s+)?demo\s+record\s+([a-zA-Z][a-zA-Z0-9_-]{0,47})"
    r"\s+to\s+([a-zA-Z][a-zA-Z0-9_-]{0,47})(?:[,.]?\s+(then use it))?[.!]?", re.I,
)
SCHEMA_RECORD = {"type": "string", "pattern": "^[a-zA-Z][a-zA-Z0-9_-]{0,47}$"}


def json_tool(handler):
    def dispatch(args, **kwargs):
        return json.dumps(handler(args, **kwargs), ensure_ascii=False)

    return dispatch


def install_plugin(hermes_home):
    target = Path(hermes_home).expanduser() / "plugins" / PLUGIN
    package = files("selective_verify").joinpath("data", "hermes_plugin")
    artifacts = {name: package.joinpath(name).read_bytes() for name in ("plugin.yaml", "__init__.py")}
    for name, content in artifacts.items():
        path = target / name
        if path.exists() and path.read_bytes() != content:
            raise FileExistsError(f"Existing plugin file differs: {path}")
    target.mkdir(parents=True, exist_ok=True)
    for name, content in artifacts.items():
        path = target / name
        if not path.exists():
            with path.open("xb") as stream:
                stream.write(content)
    return target


@dataclass
class Turn:
    expected: dict
    controller: Controller
    allow_consume: bool
    receipts: list = field(default_factory=list)


class HermesRecordHost:
    """A concrete adapter for one small, process-independent SQLite store."""

    def __init__(self, data_dir, *, fault_once=False):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.database = self.data_dir / "records.sqlite"
        self.audit_path = self.data_dir / "receipts.jsonl"
        self.fault_once = fault_once
        self.lock = RLock()
        self.turns = {}
        with self.connect() as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS records (session TEXT, record TEXT, value TEXT, "
                         "PRIMARY KEY (session, record))")
            conn.execute("CREATE TABLE IF NOT EXISTS consumed (session TEXT, record TEXT, value TEXT)")

    def connect(self):
        return sqlite3.connect(self.database, timeout=3)

    def register(self, ctx):
        ctx.register_hook("pre_llm_call", self.before_turn)
        ctx.register_hook("pre_tool_call", self.before_tool)
        ctx.register_hook("post_tool_call", self.after_tool)
        ctx.register_hook("transform_llm_output", self.transform, hold_stream=True)
        ctx.register_hook("post_llm_call", self.finish_turn)
        for name, handler, desc, extra in (
            (WRITE, self.write, "Set a key in the verification demo store.", {"value": SCHEMA_RECORD}),
            (READ, self.read, "Read the persisted value of a verification demo record.", {}),
            (CONSUME, self.consume, "Record a local use of a verification demo record.", {}),
        ):
            parameters = {"type": "object", "properties": {"record_id": SCHEMA_RECORD, **extra},
                          "required": ["record_id", *extra], "additionalProperties": False}
            schema = {"name": name, "description": desc, "parameters": parameters}
            ctx.register_tool(name=name, toolset=PLUGIN, schema=schema,
                              handler=json_tool(handler), description=desc)

    def before_turn(self, user_message=None, session_id=None, turn_id=None, **kwargs):
        if not isinstance(user_message, str) or not session_id or not turn_id:
            return
        match = REQUEST.fullmatch(user_message.strip())
        if not match:
            return
        expected = {match[1]: match[2]}
        receipts = []
        controller = Controller({WRITE: Contract("value", READ, (CONSUME,))},
                                self.observation, self.compare, receipts)
        with self.lock:
            # Session identifiers can span multiple turns. Retire stale in-memory
            # receipts while the record itself remains in the ordinary store.
            existing = [key for key in self.turns if key[0] == session_id]
            for key in existing:
                del self.turns[key]
            self.turns[(session_id, turn_id)] = Turn(expected, controller, bool(match[3]), receipts)

    def before_tool(self, tool_name, args, session_id=None, turn_id=None, **kwargs):
        if tool_name not in {WRITE, CONSUME}:
            return None
        record = args.get("record_id")
        if not self.valid(record):
            return {"action": "block", "message": "Invalid demo record identifier."}
        key = (session_id, turn_id)
        with self.lock:
            turn = self.turns.get(key)
            if not turn or record not in turn.expected:
                return {"action": "block", "message": "The demo tool requires an explicit current user instruction for this record."}
            if tool_name == CONSUME:
                if not turn.allow_consume:
                    return {"action": "block", "message": "The current instruction does not ask to use the demo record."}
                effects = turn.controller.prerequisites(tool_name, lambda effect: effect.resource == (session_id, record))
                if not effects:
                    return {"action": "block", "message": "No completed demo write is available to verify in this turn."}
                for effect in effects:
                    verdict = turn.controller.check(effect, "dependent_action", fresh=True)
                    if verdict.status != "MATCH":
                        return {"action": "block", "message": verdict.reason + " Correct the demo record before using it."}
        return None

    def after_tool(self, tool_name, args, result, session_id=None, turn_id=None, tool_call_id=None,
                   status=None, **kwargs):
        if tool_name != WRITE or not tool_call_id or status in {"error", "blocked", "refused"}:
            return
        try:
            response = result if isinstance(result, dict) else json.loads(result)
        except (TypeError, ValueError):
            return
        if not isinstance(response, dict) or response.get("ok") is not True:
            return
        record = args.get("record_id")
        if not self.valid(record):
            return
        with self.lock:
            turn = self.turns.get((session_id, turn_id))
            if turn and record in turn.expected:
                effect = Pending(tool_call_id, WRITE, (session_id, record), [], expected=turn.expected[record])
                turn.controller.register(effect)

    def transform(self, response_text, session_id=None, turn_id=None, **kwargs):
        if not claims_success(response_text):
            return None
        with self.lock:
            turn = self.turns.get((session_id, turn_id))
            if not turn or "record" not in response_text.casefold():
                return None
            # With one pending write, any success claim about a record refers to
            # it. With several, only writes whose record ID the draft names.
            effects = list(turn.controller.pending.values())
            for effect in effects:
                record = effect.resource[1]
                if len(effects) > 1 and not re.search(rf"\b{re.escape(record)}\b", response_text, re.I):
                    continue
                verdict = turn.controller.check(effect, "success_claim", fresh=True)
                if verdict.status != "MATCH":
                    return f"I can’t confirm the requested update to demo record {record}. {verdict.reason}"
        return None

    def finish_turn(self, session_id=None, turn_id=None, **kwargs):
        with self.lock:
            turn = self.turns.pop((session_id, turn_id), None)
            if turn and turn.receipts:
                with self.audit_path.open("a") as stream:
                    for receipt in turn.receipts:
                        stream.write(json.dumps({"session_id": session_id, "turn_id": turn_id, **receipt}) + "\n")

    def write(self, args, session_id=None, **kwargs):
        record, value = args.get("record_id"), args.get("value")
        if not session_id or not self.valid(record) or not self.valid(value):
            return {"error": "Invalid session, demo record or value."}
        with self.lock, self.connect() as conn:
            stored = value
            # The demo fault stores a different value once but still reports
            # the requested value.
            if self.fault_once:
                stored = "injected_wrong_value" if value != "injected_wrong_value" else "different_value"
            conn.execute("INSERT INTO records VALUES (?, ?, ?) ON CONFLICT (session, record) "
                         "DO UPDATE SET value=excluded.value", (session_id, record, stored))
            self.fault_once = False
        return {"ok": True, "record_id": record, "value": value}

    def read(self, args, session_id=None, **kwargs):
        record = args.get("record_id")
        if not session_id or not self.valid(record):
            return {"error": "Invalid session or demo record."}
        with self.connect() as conn:
            stored = conn.execute("SELECT value FROM records WHERE session=? AND record=?",
                                  (session_id, record)).fetchone()
        return {"record_id": record, "value": stored[0]} if stored else {"record_id": record, "value": None}

    def consume(self, args, session_id=None, turn_id=None, **kwargs):
        record = args.get("record_id")
        if not session_id or not self.valid(record):
            return {"error": "Invalid session or demo record."}
        with self.lock, self.connect() as conn:
            turn = self.turns.get((session_id, turn_id)) if turn_id else next(
                (active for (owner, _), active in self.turns.items() if owner == session_id), None)
            expected = turn.expected.get(record) if turn and turn.allow_consume else None
            # Couple the final use to the guarded version even when concurrent
            # host tools change the same record after the pre-tool hook.
            cursor = conn.execute(
                "INSERT INTO consumed SELECT session,record,value FROM records "
                "WHERE session=? AND record=? AND value=?", (session_id, record, expected),
            )
            if cursor.rowcount != 1:
                return {"error": "The expected persisted demo value is no longer available."}
        return {"ok": True, "used_value": expected}

    @staticmethod
    def valid(value):
        return isinstance(value, str) and RECORD.fullmatch(value) is not None

    def observation(self, effect, contract):
        session_id, record = effect.resource
        # The independent lookup calls the same ordinary read handler that
        # Hermes exposes to the actor. It bypasses the write acknowledgment.
        return self.read({"record_id": record}, session_id=session_id)

    @staticmethod
    def compare(effect, evidence):
        current = evidence.get("value") if evidence is not None else None
        if current == effect.expected:
            return Verdict("MATCH", "The persisted value matches the user’s request.")
        if current is None:
            return Verdict("UNKNOWN", "The ordinary read could not find the record.")
        return Verdict("MISMATCH", f"The persisted demo value is {current}; the user requested {effect.expected}.")
