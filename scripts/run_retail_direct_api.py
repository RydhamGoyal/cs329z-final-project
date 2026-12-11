"""Run the capped direct-OpenAI retail F1 replication (112 trials) on frozen retail code.

Run it from a code snapshot of the main retail matrix runtime (RUNTIME_COMMIT), whose
.frontier-snapshot.json names that runtime and the transport commit. Run --stage smoke first,
then --stage complete, which can also run with --detach:
    python -m scripts.run_retail_direct_api --out outputs/retail_direct_api --env-file .env --timing-python ../toolsandbox-env/bin/python --stage smoke
"""

import argparse
from collections import Counter
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextvars import ContextVar
from decimal import Decimal
import fcntl
import hashlib
import json
import os
from pathlib import Path
import select
import ssl
import subprocess
import sys
from time import sleep

from selective_verify.budget import Budget, SpendLimit, units

RUNTIME_COMMIT = "da01f8e4df38696fc9fad7664bd155025c4da9db"
FROZEN_TAU2 = "033bf082f48e4a3c6a1256208e93cf2ce9c3bb6f"
ACTORS = ("gpt-6.2-astra", "gpt-4.1-mini")
MINI, JUDGE = "gpt-4.1-mini", "gpt-5.4-mini"
ARMS = ("none", "auto", "hermes-reads", "dependency")
RATES = {
    ACTORS[0]: ("8", "40", "0.4", "10", "20"),
    MINI: ("0.4", "1.6", "0.1", "0.4", "0.4"),
    JUDGE: ("0.75", "4.5", "0.075", "0.75", "0.75"),
}
SMOKE_PAIR = ("33", 42)
CAP = 60
CHANNEL = ContextVar("retail_direct_api_channel")
ACTIVE = ContextVar("retail_direct_api_trial")


class TransportError(RuntimeError):
    pass


def read(path):
    return json.loads(path.read_text())


def atomic(path, value):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, indent=2) + "\n")
    tmp.replace(path)


def assignments(manifest):
    assert manifest["retail_commit"] == FROZEN_TAU2
    candidates = {}
    for group in manifest["groups"]:
        if group["suite"] == "retail_F1":
            tool = group["assigned_tool"]
            task = int(group["task_id"])
            candidates[tool] = min(task, candidates.get(tool, task))
    # Each assigned tool keeps its lowest-numbered F1 task, crossed with both actors and all four arms.
    assert set(candidates.values()) == {5, 9, 32, 33, 36, 40, 101} and len(candidates) == 7
    rows = [{**group, "actor": actor, "arm": arm, "trial": f"{group['key']}__{actor}__{arm}"}
            for group in manifest["groups"] if group["suite"] == "retail_F1"
            and int(group["task_id"]) == candidates[group["assigned_tool"]]
            for actor in ACTORS for arm in ARMS]
    assert len(rows) == len({row["trial"] for row in rows}) == 112
    assert Counter((row["task_id"], row["seed"]) for row in rows) == {
        (str(task), seed): 8 for task in candidates.values() for seed in (42, 43)}
    return rows


def request_for(channel, actor, kwargs):
    """Map a tau2 completion call to a direct OpenAI request: Responses for the actor, Chat Completions otherwise."""
    messages = kwargs["messages"]
    tools = kwargs.get("tools")
    if channel == "agent_response":
        payload = []
        for message in messages:
            if message["role"] == "tool":
                payload.append({"type": "function_call_output", "call_id": message["tool_call_id"],
                                "output": message["content"]})
                continue
            if isinstance(message.get("content"), str) and message["content"]:
                payload.append({"role": message["role"], "content": message["content"]})
            elif message.get("content"):
                raise TransportError("The retail actor adapter expects text messages")
            for call in message.get("tool_calls") or ():
                payload.append({"type": "function_call", "call_id": call["id"], **call["function"]})
        request = {"model": actor, "input": payload, "max_output_tokens": 1024,
                   "store": False, "service_tier": "default"}
        if tools:
            request["tools"] = [{"type": "function", **tool["function"], "strict": False} for tool in tools]
            request["parallel_tool_calls"] = False
            request["tool_choice"] = kwargs.get("tool_choice") or "auto"
        if actor == ACTORS[0]:
            request["reasoning"] = {"effort": "low"}
        else:
            request["temperature"] = 0
        return "/responses", request

    model = kwargs["model"].split("/")[-1]
    if model not in {MINI, JUDGE}:
        raise TransportError(f"Unapproved support model for {channel}: {model}")
    output_limit = kwargs.get("max_tokens") or 1024
    if channel == "offline_outcome_review":
        # Direct reasoning tokens count against the shared text output limit.
        # The offline review never supplies a runtime decision or frozen label.
        output_limit = 4800
    request = {"model": model, "messages": messages, "store": False, "service_tier": "default"}
    if tools:
        request.update(tools=tools, tool_choice=kwargs.get("tool_choice") or "auto", parallel_tool_calls=False)
    if model == JUDGE:
        request.update(max_completion_tokens=output_limit, reasoning_effort=kwargs.get("reasoning_effort", "low"))
    else:
        request.update(max_tokens=output_limit, temperature=kwargs.get("temperature", 0))
        if kwargs.get("seed") is not None:
            request["seed"] = kwargs["seed"]
    return "/chat/completions", request


def chat_response(raw, endpoint):
    if endpoint == "/chat/completions":
        return raw
    parts = raw["output"]
    calls = [{"id": part["call_id"], "type": "function",
              "function": {k: part[k] for k in ("name", "arguments")}}
             for part in parts if part["type"] == "function_call"]
    content = "".join(block["text"] for part in parts if part["type"] == "message"
                      for block in part["content"] if block["type"] == "output_text") or None
    usage = raw["usage"]
    return {"id": raw["id"], "model": raw["model"], "created": int(raw["created_at"]),
            "choices": [{"index": 0, "finish_reason": "tool_calls" if calls else "stop",
                         "message": {"role": "assistant", "content": content, "tool_calls": calls or None}}],
            "usage": {"prompt_tokens": usage["input_tokens"], "completion_tokens": usage["output_tokens"],
                      "total_tokens": usage["total_tokens"], "prompt_tokens_details": usage.get("input_tokens_details"),
                      "completion_tokens_details": usage.get("output_tokens_details")}}


def usage_charge(usage, model):
    price_in, price_out, cached_price, short_price, long_price = map(Decimal, RATES[model])
    details = usage.get("prompt_tokens_details") or {}
    hits = details.get("cached_tokens") or 0
    writes = details.get("cache_write_tokens") or 0
    retention = details.get("cache_write_tokens_details") or {}
    long = retention.get("ttl_12h_tokens") or 0
    tokens = usage["prompt_tokens"]
    if not 0 <= long <= writes <= tokens - hits or not 0 <= hits <= tokens:
        raise TransportError("Invalid cache token accounting")
    return ((tokens - hits - writes) * price_in + hits * cached_price + (writes - long) * short_price
            + long * long_price + usage["completion_tokens"] * price_out) / 1_000_000


class Transport:
    def __init__(self, client, ledger, output, actor, trial):
        self.client, self.ledger, self.output, self.actor, self.trial = client, ledger, output, actor, trial

    def log(self, row):
        with self.output.open("a") as stream:
            stream.write(json.dumps(row) + "\n")

    def completion(self, kwargs):
        from litellm import ModelResponse

        channel = CHANNEL.get()
        endpoint, body = request_for(channel, self.actor, kwargs)
        model = body["model"]
        price_out, ceiling = map(Decimal, (RATES[model][1], RATES[model][-1]))
        max_output = body.get("max_output_tokens") or body.get("max_completion_tokens") or body["max_tokens"]
        # Reserve against a conservative token bound (two tokens per request byte)
        # at the highest input rate, then settle at the metered usage.
        bound = 2 * len(json.dumps(body, ensure_ascii=True).encode()) + 2048
        if bound > 272_000:
            raise TransportError("Prompt exceeds the bound for the declared short-context tariff")
        quote = units((bound * ceiling + max_output * price_out) / 1_000_000)
        record = {"provider": "openai", "endpoint": endpoint, "channel": channel, "model": model,
                  "request_sha256": hashlib.sha256(
                      json.dumps(body, sort_keys=True).encode()).hexdigest(),
                  "seed": body.get("seed"), "max_output_tokens": max_output,
                  "parallel_tool_calls": body.get("parallel_tool_calls")}
        response, reservation = self.post(endpoint, body, record, quote)
        record["reservation"] = reservation
        raw = response.json()
        normalized = chat_response(raw, endpoint)
        usage = normalized["usage"]
        cost = usage_charge(usage, model)
        self.ledger.settle(reservation, cost)
        self.log({**record, "status": "completed", "response_model": raw["model"], "usage": usage,
                  "cost_usd": float(cost), "response_id": raw["id"], "request_id": response.headers.get("x-request-id")})
        if units(cost) > quote:
            raise SpendLimit("Direct response exceeded the reserved amount")
        if endpoint == "/responses" and raw["status"] != "completed":
            raise TransportError(f"Incomplete Responses output: {raw.get('incomplete_details')}")
        choice = normalized["choices"][0]
        if choice["finish_reason"] == "length" and channel != "offline_outcome_review":
            raise TransportError(f"{channel} exceeded its output limit")
        result = ModelResponse(**normalized)
        result.usage.cost = float(cost)
        result.direct_provider = "openai"
        result.direct_endpoint = endpoint
        result.direct_model = raw["model"]
        result.direct_usage = usage
        return result

    def post(self, endpoint, body, record, quote):
        # Up to three attempts. Connection errors, 429 and 5xx are retried; other
        # HTTP errors raise at once. Statuses that are never billed release their
        # reservation, and the rest stay reserved because the charge is unknown.
        import httpx

        for attempt in range(3):
            reservation = self.ledger.reserve(self.trial, body["model"], quote)
            logged = {**record, "reservation": reservation, "request_attempt": attempt + 1}
            try:
                response = self.client.post(endpoint, json=body)
            except httpx.TransportError as exc:
                self.log({**logged, "status": type(exc).__name__})
                error = TransportError(f"{record['channel']} request {type(exc).__name__}")
            else:
                if not response.is_error:
                    return response, reservation
                status = response.status_code
                if status in {400, 401, 403, 404, 422, 429}:
                    self.ledger.settle(reservation, 0)
                is_json = "application/json" in response.headers.get("content-type", "")
                err = response.json().get("error", {}) if is_json else {}
                self.log({**logged, "status": status, "parameter": err.get("param"), "code": err.get("code")})
                error = TransportError(f"{record['channel']} HTTP {status}: {err.get('message', '')}"[:500])
                if status not in {429, 500, 502, 503, 504}:
                    raise error
            if attempt < 2:
                sleep(2 ** attempt)
        raise error


def install():
    # Route every tau2 completion through the active trial's Transport, and tag
    # each call with the channel name that recorded_io passes in.
    from tau2.utils import llm_utils
    from selective_verify import recorded_io

    original_generate = recorded_io.provider_generate

    def generate(*args, **kwargs):
        token = CHANNEL.set(kwargs["call_name"])
        try:
            return original_generate(*args, **kwargs)
        finally:
            CHANNEL.reset(token)

    def price(response):
        return response.usage.cost

    recorded_io.provider_generate = generate
    llm_utils.completion = lambda **kwargs: ACTIVE.get().completion(kwargs)
    llm_utils.get_response_cost = price


def run_one(client, ledger, out, row, revision):
    from selective_verify.run_trial import run

    name = row["trial"]
    attempt = len(list((out / "calls").glob(f"{name}.*.jsonl"))) + 1
    transport = Transport(client, ledger, out / "calls" / f"{name}.{attempt}.jsonl", row["actor"], name)
    token = ACTIVE.set(transport)
    try:
        trace = run(row["task_id"], row["arm"], row["seed"], fault="F1", target=row["assigned_tool"],
                    advanced=True, offline=True)
    finally:
        ACTIVE.reset(token)
    if trace["termination_reason"] in {"agent_error", "user_error", "timeout", "too_many_errors"}:
        raise TransportError("Runtime terminated with " + trace["termination_reason"])
    trace.update(suite="retail_F1", group=row["key"], actor=row["actor"], trial=name,
                 code_commit=RUNTIME_COMMIT, transport_revision=revision, provider="openai",
                 accounting=ledger.totals(name))
    atomic(out / "runs" / f"{name}.json", trace)
    return name


def check_smoke(out, rows, ledger, revision, *, replay):
    """Check provider provenance and metered cost of the smoke traces, then optionally replay them with no key."""
    from selective_verify.run_trial import run

    for row in rows:
        name = row["trial"]
        path = out / "runs" / f"{name}.json"
        trace = read(path)
        assert trace["transport_revision"] == revision and trace["code_commit"] == RUNTIME_COMMIT
        assert trace["provider"] == "openai" and trace["trial"] == name
        records = trace["model_records"] + trace["offline_review_records"]
        transcript_cost = 0
        had_tool = False
        for entry in records:
            raw = entry["response"]["raw_data"]
            assert raw["direct_provider"] == "openai"
            direct = raw["direct_model"]
            if entry["channel"] == "agent_response":
                assert direct.startswith(row["actor"]) and raw["direct_endpoint"] == "/responses"
                had_tool |= bool(entry["response"].get("tool_calls"))
            else:
                assert direct.startswith(entry["model"].split("/")[-1])
            transcript_cost += float(raw["usage"]["cost"])
        assert had_tool and transcript_cost > 0
        charges = ledger.totals(name)
        assert charges["spent_usd"] + 1e-6 >= transcript_cost
        assert abs(trace["provider_cost_usd"] - transcript_cost) < 1e-6
        if replay:
            run(row["task_id"], row["arm"], row["seed"], fault="F1", target=row["assigned_tool"],
                advanced=True, offline=True, replay=trace)
    if replay:
        atomic(out / "smoke.json", {"runtime": RUNTIME_COMMIT, "transport_revision": revision,
                                   "count": len(rows), "paired_task_seed": SMOKE_PAIR,
                                   "keyless_replay": "pass", **ledger.totals()})


def run_matrix(args, out):
    import httpx
    from dotenv import dotenv_values
    from loguru import logger
    from scripts.run_fault_matrix import bootstrap_tls

    rows = assignments(read(args.manifest))
    digest = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    revision = read(Path(".frontier-snapshot.json"))["transport_commit"]
    if read(Path(".frontier-snapshot.json"))["runtime"] != RUNTIME_COMMIT:
        raise ValueError("Expected a snapshot of the main-matrix runtime")
    logger.remove()
    logger.add(sys.stderr, level="WARNING")
    key = dotenv_values(args.env_file)["OPENAI_API_KEY"]
    if not key:
        raise ValueError("The direct OpenAI credential is missing")
    bootstrap_tls(args.timing_python)
    out.mkdir(parents=True, exist_ok=True)
    with (out / "runner.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        ledger = Budget(out / "budget.sqlite", CAP)
        for folder in ("runs", "calls"):
            (out / folder).mkdir(exist_ok=True)
        pinned = {"runtime": RUNTIME_COMMIT, "benchmark": FROZEN_TAU2, "cap_usd": CAP, "matrix": rows, "provider": "openai"}
        manifest = out / "manifest.json"
        if manifest.exists() and read(manifest) != pinned:
            raise ValueError("Output directory belongs to another experiment")
        if not manifest.exists():
            atomic(manifest, pinned)
        smoke = [row for row in rows if (row["task_id"], row["seed"]) == SMOKE_PAIR]
        if args.stage == "complete":
            if read(out / "smoke.json")["transport_revision"] != revision:
                raise ValueError("This transport revision must pass the matched smoke first")
            check_smoke(out, smoke, ledger, revision, replay=False)
        status = out / "progress.json"
        errors = []

        def completed():
            return len(list((out / "runs").glob("*.json")))

        def progress(state):
            atomic(status, dict(status=state, completed=completed(), total=len(rows), cap_usd=CAP,
                                transport_revision=revision, transport_sha256=digest, errors=errors,
                                **ledger.totals()))

        work = smoke if args.stage == "smoke" else rows
        if args.stage == "smoke":
            # Smoke traces from an older transport revision move aside so the smoke reruns.
            archive = out / "diagnostic-trials"
            for row in work:
                path = out / "runs" / f"{row['trial']}.json"
                if path.exists() and read(path)["transport_revision"] != revision:
                    old = read(path)["transport_revision"]
                    (archive / old).mkdir(parents=True, exist_ok=True)
                    path.rename(archive / old / path.name)
        pending = iter(row for row in work if not (out / "runs" / f"{row['trial']}.json").exists())
        install()
        progress("smoke" if args.stage == "smoke" else "running")
        if args.ready_fd is not None:
            os.write(args.ready_fd, b"ready")
            os.close(args.ready_fd)
        with httpx.Client(base_url="https://api.openai.com/v1", verify=ssl.create_default_context(),
                          headers={"Authorization": f"Bearer {key}"}, timeout=45) as client, \
                ThreadPoolExecutor(max_workers=args.workers) as pool:
            def submit(row):
                return pool.submit(run_one, client, ledger, out, row, revision)
            inflight = {submit(row): row for _, row in zip(range(args.workers), pending)}
            while inflight:
                done, _ = wait(inflight, return_when=FIRST_COMPLETED)
                for job in done:
                    row = inflight.pop(job)
                    try:
                        name = job.result()
                    except Exception as error:
                        errors.append({"trial": row["trial"], "error": type(error).__name__ + ": " + str(error)[:400]})
                    else:
                        print(name, flush=True)
                    # After the first error, no new trials start and the run pauses.
                    if not errors and (next_row := next(pending, None)) is not None:
                        inflight[submit(next_row)] = next_row
                if errors:
                    progress("paused")
                else:
                    progress("smoke" if args.stage == "smoke" else "running")
        if errors:
            print(json.dumps(errors), flush=True)
            return 1
        if args.stage == "smoke":
            check_smoke(out, smoke, ledger, revision, replay=True)
            progress("smoke_passed")
        else:
            assert completed() == len(rows)
            progress("complete")
        return 0


def detach(out):
    """Start the runner in a new session and wait for it to report ready through a pipe."""
    read_fd, write_fd = os.pipe()
    out.mkdir(parents=True, exist_ok=True)
    with (out / "runner.log").open("ab") as log:
        argv = [sys.executable, "-m", "scripts.run_retail_direct_api",
                *[arg for arg in sys.argv[1:] if arg != "--detach"], "--ready-fd", str(write_fd)]
        try:
            child = subprocess.Popen(argv, start_new_session=True, stdin=subprocess.DEVNULL,
                                     stdout=log, stderr=log, pass_fds=(write_fd,))
        finally:
            os.close(write_fd)
        try:
            if not select.select([read_fd], [], [], 20)[0] or os.read(read_fd, 5) != b"ready":
                raise RuntimeError(f"Detached startup did not confirm. See {out / 'runner.log'}")
        finally:
            os.close(read_fd)
    receipt = {"pid": child.pid, "progress": str(out / "progress.json"), "log": str(out / "runner.log"),
               "cap_usd": CAP}
    atomic(out / "launch.json", receipt)
    print(json.dumps(receipt))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=Path("docs/manifests/retail_main.json"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--env-file", type=Path, required=True)
    parser.add_argument("--timing-python", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--stage", choices=("smoke", "complete"), required=True)
    parser.add_argument("--detach", action="store_true")
    parser.add_argument("--ready-fd", type=int)
    args = parser.parse_args()
    if args.workers < 1 or (args.detach and args.stage != "complete"):
        parser.error("Use positive workers. The complete stage can run detached.")
    if args.detach:
        detach(args.out.resolve())
    else:
        sys.exit(run_matrix(args, args.out.resolve()))


if __name__ == "__main__":
    main()
