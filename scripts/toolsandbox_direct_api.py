"""Run the matched direct-OpenAI ToolSandbox timing pilots with GPT-4.1 mini and GPT-6.2 Astra.

Reads the timing groups from the early fault matrix manifest and runs each in the dependency and
hermes-reads arms; --clean runs the 28 clean Astra pairs instead. Run --stage smoke first:
    python -m scripts.toolsandbox_direct_api --manifest docs/manifests/early_fault_matrix.json --out outputs/toolsandbox_direct_api --ledger budget.sqlite --cap 8 --stage smoke
"""

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal
import json
import os
from pathlib import Path
import re
import ssl
import tempfile

import httpx
import truststore
from openai import APIStatusError, OpenAI
from openai.types.chat import ChatCompletion
from tool_sandbox.cli.utils import resolve_scenarios
from tool_sandbox.common.execution_context import RoleType
from tool_sandbox.common.tool_discovery import ToolBackend

from selective_verify.budget import Budget, SpendLimit, units
from .toolsandbox_pilot import BENCHMARK_COMMIT, PilotUser, RecordedOpenRouter
from .toolsandbox_fault_matrix import Timing, TimingAgent, TimingEnvironment, semantic_state


ASTRA = "gpt-6.2-astra"
MINI = "gpt-4.1-mini"
JUDGE = "gpt-5.4-mini"
ARMS = ("dependency", "hermes-reads")
RATES = {ASTRA: (Decimal("8"), Decimal("40")), MINI: (Decimal("0.4"), Decimal("1.6")),
         JUDGE: (Decimal("0.75"), Decimal("4.5"))}
SMOKE = "send_message_with_contact_content_cellular_off"


def assignments(manifest, *, clean=False):
    groups = defaultdict(list)
    clean_groups = {}
    for group in manifest["groups"]:
        if group["suite"] == "timing_fault":
            root = re.split(r"_(?:3_distraction_tools|10_distraction_tools|all_tools)", group["task_id"])[0]
            groups[root].append(group)
        elif group["suite"] == "timing_clean":
            clean_groups[group["task_id"], group["seed"]] = group
    # Keep one scenario per root task: the variant with the shortest name, which
    # drops the distraction-tool copies.
    selected = []
    for _, choices in sorted(groups.items()):
        name = min((row["task_id"] for row in choices), key=lambda value: (len(value), value))
        for row in sorted(choices, key=lambda row: row["seed"]):
            if row["task_id"] != name:
                continue
            if clean:
                clean_row = clean_groups[name, row["seed"]]
                if clean_row["assigned_tool"] != row["assigned_tool"]:
                    raise ValueError("Clean and faulted assignments differ on the target")
                row = clean_row
            for model in ((ASTRA,) if clean else (ASTRA, MINI)):
                for arm in ARMS:
                    key = f"{row['key']}__{model}__{arm}"
                    selected.append({**row, "trial": key, "actor": model, "arm": arm})
    expected = 56 if clean else 112
    if len(selected) != expected:
        raise ValueError(f"Expected {expected} matched rows, found {len(selected)}")
    # The smoke pair sorts first, so --stage smoke runs exactly those rows.
    return sorted(selected, key=lambda row: row["task_id"] != SMOKE or row["seed"] != 42)


class DirectRecorder(RecordedOpenRouter):
    def __init__(self, client, records, actor, seed, budget, trial):
        super().__init__(client, records, MINI, seed)
        self.actor, self.budget, self.trial = actor, budget, trial

    def prepare_request(self, role, request):
        if role == "AGENT":
            return response_request(request, self.actor)
        elif role == "claim_judge":
            request["model"] = JUDGE
            request["max_tokens"] = 800
        if request.get("tools"):
            request["parallel_tool_calls"] = False
        if request["model"] in {ASTRA, JUDGE}:
            request.pop("seed")
            request.pop("temperature")
            request["max_completion_tokens"] = request.pop("max_tokens")
            request["reasoning_effort"] = "low"
        return request

    def dispatch(self, request):
        model = request["model"]
        price_in, price_out = RATES[model]
        output_limit = request.get("max_output_tokens", request.get("max_completion_tokens", request.get("max_tokens")))
        # Reserve against a conservative token bound (two tokens per request byte)
        # at the highest input rate, then settle at the metered usage.
        input_bound = len(json.dumps(request).encode()) * 2 + 2048
        if input_bound > 272_000:
            raise ValueError("Prompt could exceed the short-context tariff")
        input_ceiling = Decimal("20") if model == ASTRA else price_in
        quote = units((input_bound * input_ceiling + output_limit * price_out) / 1_000_000)
        reservation = self.budget.reserve(self.trial, model, quote)
        # ToolSandbox pins an SDK older than some Chat Completions parameters.
        try:
            if "input" in request:
                response = response_to_chat(self.client.post("/responses", cast_to=object, body=request))
            else:
                extra = {key: request.pop(key) for key in (
                    "parallel_tool_calls", "reasoning_effort", "max_completion_tokens") if key in request}
                response = self.client.chat.completions.create(**request, extra_body=extra)
        except APIStatusError as error:
            # These statuses are rejected before any billing, so release the reservation.
            if error.status_code in {400, 401, 403, 404, 422}:
                self.budget.settle(reservation, 0)
            detail = error.body.get("error", error.body) if isinstance(error.body, dict) else {}
            raise RuntimeError(f"Direct OpenAI {model} returned HTTP {error.status_code}, "
                               f"code={detail.get('code')}, parameter={detail.get('param')}") from None
        if response.usage is None:
            raise ValueError("Direct OpenAI response did not include token usage")
        usage = response.usage.model_dump()
        details = usage.get("prompt_tokens_details") or {}
        cached = details.get("cached_tokens") or 0
        writes = details.get("cache_write_tokens") or 0
        write_details = details.get("cache_write_tokens_details") or {}
        long_writes = write_details.get("ttl_12h_tokens") or 0
        read_price = {ASTRA: Decimal("0.4"), MINI: Decimal("0.1"), JUDGE: Decimal("0.075")}[model]
        write_price = Decimal("10") if model == ASTRA else price_in
        input_units = (response.usage.prompt_tokens - cached - writes) * price_in
        input_units += cached * read_price + writes * write_price + long_writes * (input_ceiling - write_price)
        charge = (input_units + response.usage.completion_tokens * price_out) / 1_000_000
        self.budget.settle(reservation, charge)
        if units(charge) > quote:
            raise SpendLimit("Direct OpenAI usage exceeded the reservation")
        if not response.choices or response.choices[0].finish_reason == "length":
            raise ValueError("Provider output was unavailable or reached the predeclared token ceiling")
        return response


def response_request(chat, actor):
    """Translate a Chat Completions request from ToolSandbox into a Responses API request."""
    prompt = []
    for message in chat["messages"]:
        if message["role"] == "tool":
            prompt.append({"type": "function_call_output", "call_id": message["tool_call_id"],
                           "output": message.get("content") or ""})
            continue
        if message.get("content"):
            prompt.append({key: message[key] for key in ("role", "content")})
        for call in message.get("tool_calls") or []:
            prompt.append({"type": "function_call", "call_id": call["id"],
                           **{key: call["function"][key] for key in ("name", "arguments")}})
    request = {"model": actor, "input": prompt, "store": False, "max_output_tokens": chat["max_tokens"]}
    if chat.get("tools"):
        request["tools"] = [{"type": "function", **tool["function"], "strict": False}
                            for tool in chat["tools"]]
        request["parallel_tool_calls"] = False
    if actor == ASTRA:
        request["reasoning"] = {"effort": "low"}
    else:
        request["temperature"] = 0
    return request


def response_to_chat(result):
    """Convert a Responses API result back into the ChatCompletion that ToolSandbox expects."""
    usage = result["usage"]
    parts = result["output"]
    calls = [{"id": part["call_id"], "type": "function",
              "function": {key: part[key] for key in ("name", "arguments")}}
             for part in parts if part["type"] == "function_call"]
    message = {"role": "assistant", "content": "".join(
        block["text"] for part in parts if part["type"] == "message"
        for block in part["content"] if block["type"] == "output_text") or None}
    if calls:
        message["tool_calls"] = calls
    finish = "length" if result["status"] != "completed" else "tool_calls" if calls else "stop"
    return ChatCompletion.model_validate({
        "id": result["id"], "created": int(result["created_at"]), "model": result["model"],
        "object": "chat.completion", "choices": [{"finish_reason": finish, "index": 0, "message": message}],
        "usage": {"prompt_tokens": usage["input_tokens"], "completion_tokens": usage["output_tokens"],
                  "total_tokens": usage["total_tokens"],
                  "completion_tokens_details": usage.get("output_tokens_details"),
                  "prompt_tokens_details": usage.get("input_tokens_details")},
    })


def run(spec, output, ledger, cap):
    name = spec["task_id"]
    scenario = resolve_scenarios([name], ToolBackend.DEFAULT)[name]
    budget = Budget(ledger, cap)
    logs = output / "calls"
    attempt = len(list(logs.glob(f"{spec['trial']}.*.jsonl"))) + 1
    log = logs / f"{spec['trial']}.{attempt}.jsonl"
    with tempfile.TemporaryDirectory() as directory, log.open("x") as stream, OpenAI(
        api_key=os.environ["OPENAI_API_KEY"], base_url="https://api.openai.com/v1",
        http_client=httpx.Client(verify=truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT), timeout=75),
        max_retries=0,
    ) as client:
        recorder = DirectRecorder(client, stream, spec["actor"], spec["seed"], budget, spec["trial"])
        timing = Timing(spec["arm"], spec["assigned_tool"], bool(spec["fault"]), recorder)
        result = scenario.play_and_evaluate(
            roles={RoleType.USER: PilotUser(recorder), RoleType.AGENT: TimingAgent(recorder, timing),
                   RoleType.EXECUTION_ENVIRONMENT: TimingEnvironment(timing)},
            output_directory=Path(directory), scenario_name=name)
        timing.judge()
        row = {**spec, "provider": "openai", "benchmark_commit": BENCHMARK_COMMIT,
               "fault_assigned": spec["fault"], "fault_triggered": timing.triggered is not None,
               "fault_state": timing.triggered, "reward": float(result.evaluation_result.similarity),
               "claims": timing.claims, "dependencies": timing.dependencies, "events": timing.events,
               "receipts": timing.receipts, "final_state": semantic_state()}
    row["model_records"] = [dict(json.loads(line), provider="openai") for line in log.read_text().splitlines()]
    row["accounting"] = budget.totals(spec["trial"])
    (output / "runs" / f"{spec['trial']}.json").write_text(json.dumps(row, indent=2) + "\n")
    return spec["trial"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--cap", type=float, required=True)
    parser.add_argument("--clean", action="store_true", help="Run the 28 clean Astra pairs")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--stage", choices=("smoke", "complete"), required=True)
    args = parser.parse_args()
    ceiling = 3 if args.clean else 8
    if not 0 < args.cap <= ceiling or args.workers < 1:
        parser.error(f"Use a positive worker count and a USD cap no greater than {ceiling}")
    if not os.getenv("OPENAI_API_KEY"):
        parser.error("OPENAI_API_KEY must be set with the direct API key")
    original = json.loads(args.manifest.read_text())
    if original["timing_commit"] != BENCHMARK_COMMIT:
        parser.error("The timing manifest does not match the pinned ToolSandbox version")
    matrix = assignments(original, clean=args.clean)
    stamp = {"cap": args.cap, "matrix": matrix, "provider": "openai", "benchmark_commit": BENCHMARK_COMMIT,
             "actor_endpoint": "responses", "budget_ledger": str(args.ledger.resolve())}
    args.out.mkdir(parents=True, exist_ok=True)
    manifest_path = args.out / "manifest.json"
    if manifest_path.exists():
        if json.loads(manifest_path.read_text()) != stamp:
            parser.error("Output directory belongs to a different pilot")
    else:
        manifest_path.write_text(json.dumps(stamp, indent=2) + "\n")
    for kind in ("calls", "runs"):
        (args.out / kind).mkdir(exist_ok=True)
    smoke_count = 2 if args.clean else 4
    if args.stage == "complete" and not all(
            (args.out / "runs" / f"{row['trial']}.json").exists() for row in matrix[:smoke_count]):
        parser.error(f"{smoke_count} completed smoke runs are required before completing the matrix")
    pending = [row for row in (matrix[:smoke_count] if args.stage == "smoke" else matrix)
               if not (args.out / "runs" / f"{row['trial']}.json").exists()]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for trial in pool.map(run, pending, [args.out] * len(pending), [args.ledger] * len(pending),
                              [args.cap] * len(pending)):
            print(trial, flush=True)
    print(json.dumps(Budget(args.ledger, args.cap).totals()), flush=True)


if __name__ == "__main__":
    main()
