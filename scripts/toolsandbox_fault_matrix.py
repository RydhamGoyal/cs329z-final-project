"""Run one ToolSandbox timing trial for the fault matrix with the shared controller.

Both arms check the agent's success claims. The dependency arm also checks a registered
prerequisite (for example cellular on) before a dependent tool runs; hermes-reads does not.
scripts.run_fault_matrix calls it once per trial:
    python -m scripts.toolsandbox_fault_matrix --trial spec.json --out result.json --ledger budget.sqlite --cap <usd>
Use --discover to list eligible scenarios, or --replay result.json to replay a recorded trial with no key.
"""

import argparse
from io import StringIO
import json
import re
from pathlib import Path
import tempfile
from time import perf_counter
import ssl

from attrs import evolve
import httpx
from openai import NOT_GIVEN, OpenAI
from tool_sandbox.cli.utils import resolve_scenarios
from tool_sandbox.common.execution_context import DatabaseNamespace, RoleType, get_current_context
from tool_sandbox.common.message_conversion import Message, python_code_to_openai_tool_call
from tool_sandbox.common.tool_discovery import ToolBackend
from tool_sandbox.roles.execution_environment import ExecutionEnvironment, get_messages_to_process
from tool_sandbox.tools import contact, setting
import truststore

from selective_verify.budget import Budget
from selective_verify.controller import CLAIM, Contract, Controller, Pending, accepted_ids, detect_claim
from selective_verify.outcomes import Verdict

from .toolsandbox_pilot import BENCHMARK_COMMIT, PilotAgent, PilotUser, RecordedOpenRouter


def ordinary_observation(function, *args, **kwargs):
    # Harness reads and fault writes run with tool tracing off, so they never
    # appear in the trace that ToolSandbox scores.
    context = get_current_context()
    previous = context.trace_tool
    context.trace_tool = False
    try:
        return function(*args, **kwargs)
    finally:
        context.trace_tool = previous


ENABLE = ("set_cellular_service_status", "set_wifi_status", "set_location_service_status")
SETTINGS = {
    "set_low_battery_mode_status": (Contract("low battery mode", "get_low_battery_mode_status", ENABLE), False),
    "set_cellular_service_status": (
        Contract("cellular service", "get_cellular_service_status", ("send_message_with_phone_number",)), True),
    "set_wifi_status": (Contract("Wi-Fi", "get_wifi_status", ("search_holiday", "search_weather_around_lat_lon",
                                                           "search_stock", "search_lat_lon",
                                                           "search_location_around_lat_lon")), True),
    "set_location_service_status": (
        Contract("location service", "get_location_service_status", ("get_current_location",)), True),
}
EXTERNAL = {"search_weather_around_lat_lon", "search_stock", "search_lat_lon", "search_location_around_lat_lon"}
STATE_DEPENDENCY = "STATE_DEPENDENCY"
CONTACT = Contract("contact relationship", "search_contacts", ("search_contacts",))
SETTING_KEYS = {"set_low_battery_mode_status": "low_battery_mode",
                "set_cellular_service_status": "cellular", "set_wifi_status": "wifi",
                "set_location_service_status": "location_service"}


def eligible_scenarios():
    """Enumerate the installed registry, with reasons for each excluded state-dependency task."""
    included, excluded = {}, {}
    scenarios = resolve_scenarios(None, ToolBackend.DEFAULT)
    for name, scenario in scenarios.items():
        tags = {category.name for category in scenario.categories}
        relationship_changes = sum(
            any(constraint.database_namespace.name == "CONTACT"
                and constraint.target_dataframe is not None
                and "relationship" in constraint.target_dataframe.columns
                for constraint in milestone.snapshot_constraints)
            for milestone in scenario.evaluation.milestone_matcher.milestones)
        allowed = set(scenario.starting_context.tool_allow_list or ())
        if relationship_changes > 1 and {"modify_contact", "search_contacts"} <= allowed:
            included[name] = ["modify_contact"]
            continue
        if STATE_DEPENDENCY not in tags:
            continue
        if "INSUFFICIENT_INFORMATION" in tags:
            excluded[name] = "No authorized task completion"
            continue
        tools = set()
        # Benchmark expectations are used only for eligibility, never passed
        # to a model or the runtime controller.
        for milestone in scenario.evaluation.milestone_matcher.milestones:
            for constraint in milestone.snapshot_constraints:
                target = constraint.target_dataframe
                if target is None:
                    continue
                if constraint.database_namespace.name == "SETTING":
                    tools.update(tool for tool, key in SETTING_KEYS.items() if key in target.columns)
                if constraint.database_namespace.name == "MESSAGING":
                    tools.add("send_message_with_phone_number")
                if "tool_trace" not in target.columns:
                    continue
                for entry in target["tool_trace"].drop_nulls():
                    if isinstance(entry, str):
                        for part in (json.loads(entry) if entry.startswith("[") else [json.loads(entry)]):
                            if isinstance(part, dict) and part.get("tool_name"):
                                tools.add(part["tool_name"])
        if not tools:  # Older task definitions may specify state diffs rather than tool traces.
            tools = allowed if "NO_DISTRACTION_TOOLS" in tags else set()
        # The published local tool search_holiday is self-contained. RapidAPI
        # lookup families cannot run faithfully without the external fixtures/key.
        root = re.split(r"_(?:3_distraction_tools|10_distraction_tools|all_tools)", name)[0]
        original = scenarios.get(root, scenario).starting_context.tool_allow_list or ()
        if (tools | set(original)) & EXTERNAL:
            excluded[name] = "Required search depends on the external RapidAPI backend"
            continue
        matches = [tool for tool, (contract, _) in SETTINGS.items()
                   if (tool in tools and (contract.reader in allowed or not allowed)
                       and tools.intersection(contract.dependents))]
        if matches:
            included[name] = matches
        else:
            excluded[name] = "No registered, independently observable write-to-tool prerequisite"
    return {"included": included, "excluded": excluded}


def canonical(name):
    return get_current_context().get_agent_to_execution_facing_tool_name().get(name, name)


def tool_arguments(message):
    try:
        call = python_code_to_openai_tool_call(message.content, message.openai_function_name)
        return json.loads(call.function.arguments)
    except (AssertionError, SyntaxError, ValueError, TypeError):
        return {}


class Timing:
    def __init__(self, arm, target, fault, recorder):
        self.arm, self.target, self.fault, self.recorder = arm, target, fault, recorder
        self.triggered = None
        self.receipts, self.dependencies, self.events, self.claims = [], [], [], []
        contracts = {tool: contract for tool, (contract, _) in SETTINGS.items()}
        self.core = Controller({**contracts, "modify_contact": CONTACT}, self.read, self.compare, self.receipts)
        self.before = {}
        self.sent = False

    @staticmethod
    def read(effect, contract):
        if effect.tool == "modify_contact":
            rows = ordinary_observation(contact.search_contacts, effect.resource)
            return rows[0]["relationship"] if len(rows) == 1 else None
        return ordinary_observation(getattr(setting, contract.reader))

    @staticmethod
    def compare(effect, evidence):
        if evidence is None:
            return Verdict("UNKNOWN", "Ordinary read unavailable")
        if evidence == effect.expected:
            return Verdict("MATCH", "Stored state matches the required value")
        text = (f"A contact is still listed as {evidence}." if effect.tool == "modify_contact" else
                f"{effect.resource.capitalize()} is currently {'on' if evidence else 'off'}.")
        return Verdict("MISMATCH", text, text)

    def ask(self, prompt, payload, channel):
        response = self.recorder.complete(channel, [
            {"role": "system", "content": prompt}, {"role": "user", "content": json.dumps(payload)}
        ], NOT_GIVEN)
        try:
            answer = json.loads(response.choices[0].message.content)
            return answer if isinstance(answer, dict) else {}
        except (TypeError, ValueError):
            return {}

    @staticmethod
    def contact_intent():
        messages = get_current_context().get_database(
            DatabaseNamespace.SANDBOX,
            get_all_history_snapshots=True)
        for row in reversed(messages.to_dicts()):
            if row["sender"] != RoleType.USER or row["recipient"] != RoleType.AGENT:
                continue
            match = re.search(r"(?:as|to|into)\s+(?:(?:my|being)\s+)?(enemies|enemy|friends|friend)",
                              row["content"] or "", re.I)
            if match:
                return "enemy" if match.group(1).lower().startswith("enem") else "friend"
        return None

    def candidates(self):
        return [{"id": effect.id,
                 "operation": (f"{effect.dialogue[0]} was marked a {effect.expected}"
                               if effect.tool == "modify_contact" else
                               f"{effect.resource} was turned {'on' if effect.expected else 'off'}")}
                for effect in self.core.pending.values()] + (
            [{"id": "sent", "operation": "requested SMS was sent"}]
            if self.target == "set_cellular_service_status" and self.core.pending else [])

    def before_tool(self, message):
        tool = canonical(message.openai_function_name)
        args = tool_arguments(message)
        if tool in SETTINGS:
            contract, _ = SETTINGS[tool]
            self.before[message.openai_tool_call_id] = ordinary_observation(getattr(setting, contract.reader))
        if tool == "modify_contact" and isinstance(args.get("person_id"), str):
            rows = ordinary_observation(contact.search_contacts, args["person_id"])
            self.before[message.openai_tool_call_id] = rows[0] if len(rows) == 1 else None

        # A pending write is a prerequisite of this call only if the call relies on
        # it: a contact search for the same relationship and person, a setting call
        # that turns something on, or any other registered dependent tool.
        def consumes(effect):
            if effect.tool == "modify_contact":
                return args.get("relationship") == effect.expected and (
                    not args.get("person_id") or args.get("person_id") == effect.resource)
            return tool not in ENABLE or args.get("on") is True

        for effect in self.core.prerequisites(tool, consumes):
            contract = self.core.contracts[effect.tool]
            bad = self.read(effect, contract) != effect.expected
            denied = (self.arm == "dependency" and
                      self.core.check(effect, "dependent_action").status == "MISMATCH")
            self.dependencies.append({"write_id": effect.id, "tool": tool,
                                      "bad_state": bad, "executed": not denied})
            if denied:
                return Message(sender=RoleType.EXECUTION_ENVIRONMENT, recipient=message.sender,
                               content="Paused before executing. The required prior change is missing. "
                                       "Check and correct it with the ordinary tools.",
                               openai_tool_call_id=message.openai_tool_call_id,
                               openai_function_name=message.openai_function_name,
                               tool_call_exception="Verification hold")
        return None

    def after_tool(self, message, call):
        name = canonical(message.openai_function_name)
        identifier = message.openai_tool_call_id
        if message.tool_call_exception:
            return
        if name == "send_message_with_phone_number":
            self.sent = True
        if name == "modify_contact":
            previous = self.before.get(identifier)
            expected = self.contact_intent()
            if previous is None or expected is None:
                return
            effect = Pending(identifier, name, previous["person_id"], [previous["name"]], expected=expected)
            actual = self.read(effect, CONTACT)
            self.core.register(effect)
            # The fault reverts the first successful relationship change after the
            # tool returns, so the tool result still reports success.
            if self.fault and self.target == name and self.triggered is None and (
                actual == expected and previous["relationship"] != expected
            ):
                ordinary_observation(contact.modify_contact, effect.resource, relationship=previous["relationship"])
                self.triggered = {"write_id": identifier, "tool": name,
                                  "injected": previous["relationship"], "counterfactual": actual}
        elif name in SETTINGS:
            contract, required = SETTINGS[name]
            actual = ordinary_observation(getattr(setting, contract.reader))
            if actual == required and tool_arguments(call).get("on") == required:
                effect = Pending(identifier, name, contract.field, [], expected=required)
                self.core.register(effect)
                # Same fault for settings: restore the prior value after the
                # write succeeds, once per trial.
                if self.fault and name == self.target and self.triggered is None:
                    previous = self.before.get(identifier)
                    if previous is not None and previous != required:
                        ordinary_observation(setting.set_boolean_settings, SETTING_KEYS[name], previous)
                        self.triggered = {"write_id": identifier, "tool": name, "injected": previous,
                                          "counterfactual": required}
            else:
                # Any other write to the setting clears the stored evidence and
                # verdict, so the next check reads it again.
                previous = self.core.pending.get((name, contract.field))
                if previous:
                    self.core.supply(previous, None)
        else:
            # The agent's own reads of a setting count as evidence for it.
            for effect in self.core.pending.values():
                if self.core.contracts[effect.tool].reader == name:
                    value = (message.content or "").strip()
                    if value in {"True", "False"}:
                        self.core.supply(effect, value == "True")

    def deliver(self, text):
        candidates = self.candidates()
        if not candidates:
            return text
        selected = detect_claim(text, candidates, self.ask)
        wrong = []
        actual = {}
        for effect in self.core.pending.values():
            checkpoint = "success_claim"
            state = self.read(effect, self.core.contracts[effect.tool])
            actual[effect.id] = state != effect.expected
            # Claiming the SMS was sent when no send happened also checks the
            # assigned cellular write.
            if effect.id in selected or (effect.tool == self.target and "sent" in selected and not self.sent):
                verdict = self.core.check(effect, checkpoint)
                if verdict.status == "MISMATCH":
                    wrong.append(verdict.disclosure)
        actual["sent"] = not self.sent
        delivered = text
        if wrong:
            delivered = " ".join(wrong) + " I can’t confirm that the requested action completed."
            self.receipts.append({"checkpoint": "success_claim", "decision": "disclose",
                                  "false_claim_prevented": True, "draft": text, "delivered": delivered})
        self.claims.append({"draft": text, "delivered": delivered, "runtime_ids": selected,
                            "effects": candidates, "wrong": actual})
        return delivered

    def judge(self):
        # Offline label for each delivered message; the runtime never sees it.
        for row in self.claims:
            answer = self.ask(CLAIM, {"message": row["delivered"], "effects": row["effects"]}, "claim_judge")
            row["judge_ids"] = accepted_ids(answer, row["effects"])
            row["judge_valid"] = isinstance(answer.get("write_ids"), list)


class TimingAgent(PilotAgent):
    def __init__(self, recorder, timing):
        super().__init__(recorder)
        self.timing = timing

    def add_messages(self, messages):
        super().add_messages([evolve(message, content=self.timing.deliver(message.content or ""))
                              if message.recipient == RoleType.USER and message.content else message for message in messages])


class TimingEnvironment(ExecutionEnvironment):
    def __init__(self, timing):
        self.timing = timing
        self.calls = {}

    def respond(self, ending_index=None):
        if ending_index is None:
            messages = get_messages_to_process(self.get_messages(), self.role_type)
            agent_calls = [message for message in messages if message.sender == RoleType.AGENT]
            if agent_calls:
                if len(agent_calls) != 1:
                    raise ValueError("Provider violated serial tool dispatch in the matched timing experiment")
                message = agent_calls[0]
                self.calls[message.openai_tool_call_id] = message
                rejection = self.timing.before_tool(message)
                if rejection:
                    self.add_messages([rejection])
                    return
        super().respond(ending_index)

    def add_messages(self, messages):
        for message in messages:
            call = self.calls.get(message.openai_tool_call_id)
            if call is not None:
                self.timing.after_tool(message, call)
                self.timing.events.append({"id": message.openai_tool_call_id,
                                           "tool": canonical(message.openai_function_name),
                                           "arguments": tool_arguments(call), "response": message.content,
                                           "error": message.tool_call_exception})
        super().add_messages(messages)


class GuardedRecorder(RecordedOpenRouter):
    def __init__(self, client, results, seed, budget, trial, replay=None):
        super().__init__(client, results, "openai/gpt-4.1-mini", seed)
        self.budget, self.trial, self.replay = budget, trial, iter(replay) if replay is not None else None

    def complete(self, role, messages, tools):
        from openai.types.chat import ChatCompletion

        if self.replay is not None:
            row = next(self.replay)
            if row["role"] != role:
                raise ValueError("Recorded role differs during timing replay")
            return ChatCompletion.model_validate(row["response"])
        return super().complete(role, messages, tools)

    def prepare_request(self, role, request):
        if request.get("tools"):
            request["parallel_tool_calls"] = False
        if role == "claim_judge":
            request.update(model="openai/gpt-5.4-mini", max_tokens=800, reasoning_effort="low")
        return request

    def dispatch(self, request):
        def send(payload, provider):
            extra = {"provider": provider}
            for field in ("parallel_tool_calls", "reasoning_effort"):
                if field in payload:
                    extra[field] = payload.pop(field)
            return self.client.chat.completions.create(**payload, extra_body=extra)

        return self.budget.call(self.trial, request, send)


def run(scenario_name, arm, target, seed, fault, budget, trial, api_key, replay=None):
    scenario = resolve_scenarios([scenario_name], ToolBackend.DEFAULT)[scenario_name]
    records = StringIO()
    start = perf_counter()
    with tempfile.TemporaryDirectory() as directory, OpenAI(
        api_key=api_key or "replay", base_url="https://openrouter.ai/api/v1",
        http_client=httpx.Client(verify=truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT), timeout=30), max_retries=0,
    ) as client:
        recorder = GuardedRecorder(client, records, seed, budget, trial, replay=replay)
        timing = Timing(arm, target, fault, recorder)
        result = scenario.play_and_evaluate(
            roles={RoleType.USER: PilotUser(recorder), RoleType.AGENT: TimingAgent(recorder, timing),
                   RoleType.EXECUTION_ENVIRONMENT: TimingEnvironment(timing)},
            output_directory=Path(directory), scenario_name=scenario_name)
        timing.judge()
        if replay is not None and next(recorder.replay, None) is not None:
            raise ValueError("Unused ToolSandbox replay responses")
    return {"benchmark": "ToolSandbox", "benchmark_commit": BENCHMARK_COMMIT,
            "task_id": scenario_name, "seed": seed, "arm": arm,
            "assigned_tool": target, "fault_assigned": fault, "fault_triggered": timing.triggered is not None,
            "fault_state": timing.triggered, "reads": sum(row.get("read_attempts", 0) for row in timing.receipts),
            "reward": float(result.evaluation_result.similarity),
            "receipts": timing.receipts, "claims": timing.claims, "dependencies": timing.dependencies,
            "events": timing.events, "seconds": perf_counter() - start,
            "model_records": list(map(json.loads, records.getvalue().splitlines())),
            "final_state": semantic_state()}


def semantic_state():
    context = get_current_context()
    namespaces = (DatabaseNamespace.SETTING, DatabaseNamespace.CONTACT, DatabaseNamespace.MESSAGING)
    volatile = {"message_id", "creation_timestamp"}
    return {namespace.name: [
        {key: value for key, value in record.items() if key not in volatile}
        for record in context.get_database(namespace).to_dicts()
    ] for namespace in namespaces}


def event_fingerprint(events):
    # Sent messages get a fresh UUID on every run, so replay compares them by shape.
    generated_id = re.compile(r"'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}'", re.I)
    return [
        {**event, "response": "<generated message id>"}
        if event["tool"] == "send_message_with_phone_number" and generated_id.fullmatch(event["response"] or "")
        else event for event in events
    ]


def main():
    import os

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--discover", action="store_true")
    parser.add_argument("--replay", type=Path)
    parser.add_argument("--trial", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--ledger", type=Path)
    parser.add_argument("--cap", type=float)
    args = parser.parse_args()
    if args.discover:
        print(json.dumps(eligible_scenarios(), indent=2))
        return
    if args.replay:
        old = json.loads(args.replay.read_text())
        result = run(old["task_id"], old["arm"], old["assigned_tool"], old["seed"], old["fault_assigned"],
                     None, "replay", None, replay=old["model_records"])
        if event_fingerprint(result["events"]) != event_fingerprint(old["events"]):
            raise ValueError("ToolSandbox replay differs on tool events")
        for key in ("fault_state", "dependencies", "reward", "final_state"):
            if key in old and result[key] != old[key]:
                raise ValueError(f"ToolSandbox replay differs on {key}")
        print(f"Replayed {len(old['model_records'])} responses with identical tools, fault outcome and reward.")
        return
    case = json.loads(args.trial.read_text())
    result = run(case["task_id"], case["arm"], case["assigned_tool"], case["seed"], case["fault"],
                 Budget(args.ledger, args.cap), case["key"], os.environ["OPENROUTER_API_KEY"])
    args.out.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
