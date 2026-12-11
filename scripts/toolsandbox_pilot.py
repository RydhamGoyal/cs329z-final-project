"""Run one native ToolSandbox scenario with recorded OpenRouter model calls.

Also defines the recorder and OpenRouter-backed roles that the other ToolSandbox scripts reuse.
    python -m scripts.toolsandbox_pilot <scenario> --out <new dir> [--timing-arm dependency --fault]
With --timing-arm, the scenario must be one of the two in scripts.toolsandbox_timing.SETTINGS.
"""

import argparse
import hashlib
import json
import os
import time
from pathlib import Path

import httpx
import truststore
from openai import NOT_GIVEN, OpenAI
from tool_sandbox.cli.utils import resolve_scenarios
from tool_sandbox.common.execution_context import RoleType
from tool_sandbox.common.tool_discovery import ToolBackend
from tool_sandbox.roles.execution_environment import ExecutionEnvironment
from tool_sandbox.roles.openai_api_agent import OpenAIAPIAgent
from tool_sandbox.roles.openai_api_user import OpenAIAPIUser


BENCHMARK_COMMIT = "c8571d7854316d2e1c5f288e59fe1e34e53f6dd1"


class RecordedOpenRouter:
    def __init__(self, client, record_file, model, seed):
        self.client = client
        self.record_file = record_file
        self.model = model
        self.seed = seed
        self.counts = {}
        self.prompt_tokens = 0
        self.completion_tokens = 0

    def complete(self, role, messages, tools):
        request = {
            "model": self.model,
            "messages": messages,
            "seed": self.seed,
            "temperature": 0,
            "max_tokens": 1024,
        }
        if tools is not NOT_GIVEN:
            request["tools"] = list(tools)
        request = self.prepare_request(role, request)
        canonical = json.dumps({"version": 1, "role": role, "request": request},
                               sort_keys=True, separators=(",", ":"))
        request_id = hashlib.sha256(canonical.encode()).hexdigest()
        # Identical requests are numbered so each recorded response stays distinct.
        occurrence = self.counts.get(request_id, 0)
        self.counts[request_id] = occurrence + 1
        start = time.perf_counter()
        response = self.dispatch(dict(request))
        elapsed = time.perf_counter() - start
        if response.usage:
            self.prompt_tokens += response.usage.prompt_tokens or 0
            self.completion_tokens += response.usage.completion_tokens or 0
        record = {
            "schema_version": 1, "role": role, "request_id": request_id,
            "occurrence": occurrence, "request": request,
            "response": response.model_dump(mode="json"), "elapsed_seconds": elapsed,
        }
        self.record_file.write(json.dumps(record) + "\n")
        self.record_file.flush()
        return response

    def prepare_request(self, role, request):
        return request

    def dispatch(self, request):
        return self.client.chat.completions.create(**request)


class OpenRouterRole:
    def __init__(self, recorder):
        self.recorder = recorder

    def model_inference(self, openai_messages, openai_tools):
        return self.recorder.complete(self.role_type.value, openai_messages, openai_tools)


class PilotAgent(OpenRouterRole, OpenAIAPIAgent):
    pass


class PilotUser(OpenRouterRole, OpenAIAPIUser):
    pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--model", default="openai/gpt-4.1-mini")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--timing-arm", choices=("hermes-reads", "dependency"))
    parser.add_argument("--fault", action="store_true")
    args = parser.parse_args()

    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        parser.error("OPENROUTER_API_KEY must be set")
    scenario = resolve_scenarios([args.scenario], ToolBackend.DEFAULT)[args.scenario]
    if args.fault and not args.timing_arm:
        parser.error("--fault requires --timing-arm")
    args.out.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    with (args.out / "model_calls.jsonl").open("x") as records, OpenAI(
        api_key=api_key,
        base_url="https://openrouter.ai/api/v1",
        http_client=httpx.Client(verify=truststore.SSLContext(), timeout=30),
        timeout=30,
        max_retries=0,
    ) as client:
        recorder = RecordedOpenRouter(client, records, args.model, args.seed)
        actor, environment, timing = PilotAgent(recorder), ExecutionEnvironment(), None
        if args.timing_arm:
            from scripts.toolsandbox_timing import SETTINGS, Timing, TimingAgentMixin, TimingEnvironment

            if args.scenario not in SETTINGS:
                parser.error("This scenario has no timing adapter")

            class TimingAgent(TimingAgentMixin, PilotAgent):
                pass

            timing = Timing(args.timing_arm, args.scenario, args.fault)
            actor, environment = TimingAgent(recorder), TimingEnvironment(timing)
            actor.timing = timing
        result = scenario.play_and_evaluate(
            roles={RoleType.USER: PilotUser(recorder), RoleType.AGENT: actor,
                   RoleType.EXECUTION_ENVIRONMENT: environment},
            output_directory=args.out,
            scenario_name=args.scenario,
        )

    evaluation = result.evaluation_result
    summary = {
        "benchmark_commit": BENCHMARK_COMMIT, "scenario": args.scenario,
        "seed": args.seed, "policy": args.timing_arm or "none", "model": args.model,
        "similarity": float(evaluation.similarity), "turn_count": evaluation.turn_count,
        "prompt_tokens": recorder.prompt_tokens, "completion_tokens": recorder.completion_tokens,
        "elapsed_seconds": time.perf_counter() - start,
    }
    if timing:
        from dataclasses import asdict
        summary["timing"] = asdict(timing)
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
