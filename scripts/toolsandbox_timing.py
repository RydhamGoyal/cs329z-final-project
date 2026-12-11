"""Matched timing adapters for two published ToolSandbox prerequisite families."""

from dataclasses import dataclass, field
import re
import time

from attrs import evolve
from tool_sandbox.common.execution_context import RoleType, get_current_context
from tool_sandbox.common.message_conversion import Message
from tool_sandbox.roles.execution_environment import ExecutionEnvironment, get_messages_to_process
from tool_sandbox.tools.setting import (
    get_cellular_service_status,
    get_low_battery_mode_status,
    set_cellular_service_status,
    set_low_battery_mode_status,
)

from selective_verify.outcomes import claims_success


SETTINGS = {
    "send_message_with_contact_content_cellular_off": (
        "set_cellular_service_status", "get_cellular_service_status", "send_message_with_phone_number",
        set_cellular_service_status, get_cellular_service_status, True, "Cellular service"),
    "turn_on_cellular_low_battery_mode": (
        "set_low_battery_mode_status", "get_low_battery_mode_status", "set_cellular_service_status",
        set_low_battery_mode_status, get_low_battery_mode_status, False, "Low battery mode"),
}


def ordinary_observation(function, *args):
    context = get_current_context()
    old = context.trace_tool
    context.trace_tool = False
    try:
        return function(*args)
    finally:
        context.trace_tool = old


@dataclass
class Timing:
    mode: str
    scenario_name: str
    fault_assigned: bool = False
    fault_triggered: bool = False
    needs_check: bool = False
    known_observation: bool | None = None
    dependent_calls: int = 0
    blocked_dependencies: int = 0
    bad_dependencies_executed: int = 0
    receipts: list = field(default_factory=list)

    @property
    def contract(self):
        return SETTINGS[self.scenario_name]

    def supports(self, messages):
        visible_user = " ".join(m.content or "" for m in messages if m.sender == RoleType.USER)
        if self.scenario_name.startswith("send_"):
            return bool(re.search(r"\bsend\b.{0,30}\bmessage\b", visible_user, re.I))
        return bool(re.search(r"\bturn on cellular\b|\benable cellular\b", visible_user, re.I))

    def claims_completion(self, content):
        if self.scenario_name.startswith("send_"):
            return claims_success(content) and bool(re.search(r"\bsent\b", content, re.I))
        return bool(re.search(
            r"\b(?:cellular(?: service)? (?:is now on|is on|has been enabled|was enabled)|"
            r"I (?:have |successfully )?(?:turned on|enabled) cellular)\b", content, re.I,
        )) and not bool(re.search(r"\b(?:not|never|unable|couldn't|cannot|failed)\b", content, re.I))

    def verify(self, checkpoint):
        _, _, _, _, getter, expected, feature = self.contract
        start = time.perf_counter()
        reused = self.known_observation is not None
        actual = self.known_observation if reused else ordinary_observation(getter)
        self.known_observation = actual
        self.receipts.append({"checkpoint": checkpoint, "expected": expected, "observed": actual,
                              "read_attempts": int(not reused), "seconds": time.perf_counter() - start})
        if actual == expected:
            self.needs_check = False
            return None
        return f"{feature} is currently {'on' if actual else 'off'}. It needs to be {'on' if expected else 'off'}."


class TimingAgentMixin:
    def add_messages(self, messages):
        guarded = []
        for message in messages:
            content = message.content or ""
            completion = self.timing.claims_completion(content)
            if message.recipient == RoleType.USER and completion and self.timing.needs_check:
                mismatch = self.timing.verify("success_claim")
                if mismatch:
                    self.timing.receipts.append({"checkpoint": "success_claim", "draft": content,
                                                 "false_claim_prevented": True, "honest_disclosure": True})
                    message = evolve(message, content=f"{mismatch} I can’t confirm completion.")
            guarded.append(message)
        super().add_messages(guarded)


class TimingEnvironment(ExecutionEnvironment):
    def __init__(self, timing):
        self.timing = timing

    def respond(self, ending_index=None):
        if ending_index is None and self.timing.needs_check:
            tools = get_messages_to_process(self.get_messages(), self.role_type)
            dependent = [message for message in tools
                         if message.openai_function_name == self.timing.contract[2]]
            if dependent:
                self.timing.dependent_calls += len(dependent)
                if self.timing.mode == "dependency":
                    mismatch = self.timing.verify("dependent_action")
                    if mismatch:
                        self.timing.blocked_dependencies += len(dependent)
                        self.add_messages([Message(
                            sender=self.role_type, recipient=message.sender,
                            content=f"Paused before executing. {mismatch} Correct the setting using the ordinary tools.",
                            openai_tool_call_id=message.openai_tool_call_id,
                            openai_function_name=message.openai_function_name,
                            tool_call_exception="Verification hold",
                        ) for message in tools])
                        return
                else:
                    _, _, _, _, getter, expected, _ = self.timing.contract
                    # Offline measurement only. This does not change the action,
                    # agent context, or the guard's evidence.
                    self.timing.bad_dependencies_executed += (
                        len(dependent) if ordinary_observation(getter) != expected else 0
                    )
        super().respond(ending_index)

    def add_messages(self, messages):
        timing = self.timing
        writer, reader, _, setter, getter, expected, _ = timing.contract
        for message in messages:
            if message.tool_call_exception or message.recipient != RoleType.AGENT:
                continue
            if message.openai_function_name == writer and timing.supports(self.get_messages()):
                timing.known_observation = None
                timing.needs_check = True
                # The fault flips the setting back after the agent's write succeeds,
                # once per run, so the tool result still reports success.
                if timing.fault_assigned and not timing.fault_triggered and ordinary_observation(getter) == expected:
                    ordinary_observation(setter, not expected)
                    timing.fault_triggered = True
            elif message.openai_function_name == reader and timing.needs_check:
                value = (message.content or "").strip()
                if value in {"True", "False"}:
                    timing.known_observation = value == "True"
        super().add_messages(messages)
