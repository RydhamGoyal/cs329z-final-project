"""Record or replay model responses by role and occurrence, without network on replay."""

from contextvars import ContextVar

import tau2.agent.llm_agent as actor_module
import tau2.evaluator.evaluator_nl_assertions as judge_module
import tau2.user.user_simulator as user_module
from tau2.data_model.message import AssistantMessage
from tau2.utils.llm_utils import generate as provider_generate
from tau2.utils.utils import get_now


active_record = ContextVar("active_record", default=None)


class ModelRecord:
    def __init__(self, *, replay=None):
        self.replay = replay
        self.records = []

    def generate(self, *args, **kwargs):
        channel = kwargs.get("call_name")
        if self.replay is not None:
            index = len(self.records)
            if index >= len(self.replay):
                raise ValueError(f"Missing recorded model response {index}: {channel}")
            row = self.replay[index]
            if row["channel"] != channel or row["model"] != kwargs.get("model"):
                raise ValueError(f"Model response {index} does not belong to {channel}")
            self.records.append(row)
            return AssistantMessage.model_validate(row["response"]).model_copy(update={"timestamp": get_now()})
        result = provider_generate(*args, **kwargs)
        self.records.append({"channel": channel, "model": kwargs.get("model"),
                             "response": result.model_dump(mode="json")})
        return result

    def validate_complete(self):
        if self.replay is not None and len(self.records) != len(self.replay):
            raise ValueError("Some recorded responses were not consumed")


def recorded_generate(*args, **kwargs):
    recorder = active_record.get()
    if recorder is None:
        return provider_generate(*args, **kwargs)
    return recorder.generate(*args, **kwargs)


def install():
    # Only half-duplex actor/user and the retail assertion evaluator are in scope.
    actor_module.generate = recorded_generate
    user_module.generate = recorded_generate
    judge_module.generate = recorded_generate
    judge_module.DEFAULT_LLM_NL_ASSERTIONS = "openrouter/openai/gpt-5.4-mini"
    judge_module.DEFAULT_LLM_NL_ASSERTIONS_ARGS = {"reasoning_effort": "low", "timeout": 30,
                                                "max_tokens": 1024}
