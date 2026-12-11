"""Freeze, resume and run the interleaved matched fault-matrix batches under a dollar cap.

    python -m scripts.run_fault_matrix --timing-eligibility <eligibility.json>   # freeze and estimate
    python -m scripts.run_fault_matrix --manifest <manifest> --out <dir> --code-commit <sha> --detach

A run must start from a frozen code snapshot whose .experiment-commit equals --code-commit. Completed
trials are skipped, so rerunning the same command resumes the batch.
"""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import fcntl
from itertools import zip_longest
import json
import os
import select
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile

from selective_verify.budget import Budget, active_budget


FAULT_ARMS = ("none", "auto", "shepherd", "shepherd-reads", "hermes", "hermes-reads",
               "every-write", "dependency")
NATIVE_ARMS = FAULT_ARMS
TIMING_ARMS = ("hermes-reads", "dependency")
FAMILIES = ("F1", "F2", "F3")
FROZEN = Path("outputs/native_matrix/heldout_manifest.json")
DEFAULT_OUT = Path("outputs/early_fault_matrix")
TIMING_PYTHON = Path("/tmp/cs329z-toolsandbox-env/bin/python")
TIMING_CHECKOUT = Path("/tmp/cs329z-toolsandbox")


def atomic(path, data):
    temporary = path.with_suffix(".partial")
    temporary.write_text(json.dumps(data, indent=2) + "\n")
    temporary.replace(path)


def freeze(out, eligibility):
    from tau2.runner import get_tasks

    from selective_verify.retail_controller import CONTRACTS

    native = json.loads(FROZEN.read_text())
    tasks = get_tasks("retail", task_ids=sorted({case["task_id"] for case in native["cases"]}))
    choices = {task.id: sorted({action.name for action in task.evaluation_criteria.actions or []
                                if action.name in CONTRACTS}) for task in tasks}
    assignment_counts = Counter()
    buckets = defaultdict(list)

    def add(suite, task, seed, fault, target, arms):
        key = f"{suite}__{task}__{seed}__{fault or 'clean'}"
        buckets[suite].append({"key": key, "suite": suite, "task_id": task, "seed": seed,
                               "fault": fault, "assigned_tool": target, "arms": arms})

    # Give each benchmark-supported write family exposure. Assign from the
    # reference action types only, before observing any arm's trajectory.
    ordered = sorted(native["cases"], key=lambda row: (len(choices[row["task_id"]]), row["seed"], int(row["task_id"])))
    for case in ordered:
        task, seed = case["task_id"], case["seed"]
        add("retail_native", task, seed, False, None, NATIVE_ARMS)
        if not choices[task]:
            continue
        target = min(choices[task], key=lambda tool: (assignment_counts[tool], tool))
        assignment_counts[target] += 1
        for family in FAMILIES:
            add(f"retail_{family}", task, seed, family, target, FAULT_ARMS)
    timing = json.loads(eligibility.read_text())
    for scenario, writers in timing["included"].items():
        for seed in sorted({row["seed"] for row in native["cases"]}):
            target = writers[0]
            add("timing_clean", scenario, seed, False, target, TIMING_ARMS)
            add("timing_fault", scenario, seed, "F1", target, TIMING_ARMS)
    # Interleave the suites round-robin so a batch stopped at its cap still covers every suite.
    groups = [group for batch in zip_longest(*(buckets[name] for name in sorted(buckets)))
              for group in batch if group is not None]
    manifest = {"version": 2, "retail_commit": native["benchmark_commit"],
                "timing_commit": "c8571d7854316d2e1c5f288e59fe1e34e53f6dd1", "groups": groups,
                "eligibility": timing, "retail_reference_write_types": choices,
                "retail_assigned_by_tool_per_family": assignment_counts}
    if out.exists() and json.loads(out.read_text()) != manifest:
        raise ValueError("Refusing to replace a different frozen manifest")
    atomic(out, manifest)
    return manifest


def estimate(manifest):
    observations = defaultdict(list)
    for directory in ("heldout_first_launch", "heldout_relaunch"):
        for path in Path("outputs/native_matrix", directory).glob("*_native_*.json"):
            row = json.loads(path.read_text())
            observations[row["arm"]].append((row["provider_cost_usd"], row["seconds"]))
    means = {arm: statistics.mean(cost for cost, _ in rows) for arm, rows in observations.items()}
    durations = {arm: statistics.mean(seconds for _, seconds in rows) for arm, rows in observations.items()}
    suites = defaultdict(lambda: {"runs": 0, "projected_usd": 0.0, "seconds": 0.0})
    for group in manifest["groups"]:
        suite = suites[group["suite"]]
        suite["runs"] += len(group["arms"])
        if group["suite"].startswith("retail"):
            # The native matrix has no Shepherd or Hermes arm without reads; use the reads arm's mean.
            costs = [means.get(arm, means[arm + "-reads"] if arm + "-reads" in means else 0)
                     for arm in group["arms"]]
            # Added detector/extractor/judge calls and fault recovery turns.
            # Include the independent reviewer. The supplemental round uses
            # one prompt about the full completed trajectory in most trials.
            suite["projected_usd"] += sum(costs) * 1.45 + len(costs) * 0.0065
            suite["seconds"] += max(durations.get(arm, durations.get(arm + "-reads", 45))
                                    for arm in group["arms"]) * 1.35 + 6
        else:
            suite["projected_usd"] += len(group["arms"]) * 0.010
            suite["seconds"] += 24
    total = sum(row["projected_usd"] for row in suites.values())
    return {"suites": dict(suites), "runs": sum(row["runs"] for row in suites.values()),
            "projected_usd": round(total, 2),
            "projected_hours": round(sum(row["seconds"] for row in suites.values()) / 3600, 2)}


def target_for(out, group, arm):
    return out / "runs" / f"{group['key']}__{arm}.json"


def run_one(out, group, arm, budget, timing_python, timing_checkout, code_commit):
    from selective_verify.run_trial import run

    target = target_for(out, group, arm)
    trial = f"{group['key']}__{arm}"
    if group["suite"].startswith("timing"):
        with tempfile.TemporaryDirectory(prefix="cs329z-timing-") as temp:
            spec = Path(temp, "trial.json")
            result = Path(temp, "result.json")
            atomic(spec, {**group, "arm": arm, "key": trial})
            env = dict(os.environ, PYTHONPATH=os.pathsep.join((str(Path.cwd()), str(timing_checkout))))
            subprocess.run(
                [str(timing_python), "-m", "scripts.toolsandbox_fault_matrix", "--trial", str(spec),
                 "--out", str(result), "--ledger", budget.path, "--cap", str(budget.limit / 1e9)],
                env=env, check=True,
            )
            row = json.loads(result.read_text())
    else:
        token = active_budget.set((budget, trial))
        try:
            row = run(group["task_id"], arm, group["seed"], fault=group["fault"],
                      target=group["assigned_tool"], advanced=True, offline=True)
        finally:
            active_budget.reset(token)
    row.update({"suite": group["suite"], "group": group["key"], "accounting": budget.totals(trial),
                "code_commit": code_commit})
    row["provider_cost_usd"] = row["accounting"]["spent_usd"]
    atomic(target, row)


def bootstrap_tls(timing_python):
    # Both benchmark virtual environments stay pinned. Borrow the installed
    # truststore module when the retail environment lacks it.
    try:
        import truststore
    except ImportError:
        import importlib.util

        candidates = list(timing_python.resolve().parent.parent.glob("lib/python*/site-packages/truststore"))
        if not candidates:
            candidates = list(timing_python.parent.parent.glob("lib/python*/site-packages/truststore"))
        package = candidates[0]
        spec = importlib.util.spec_from_file_location("truststore", package / "__init__.py",
                                                      submodule_search_locations=[str(package)])
        truststore = importlib.util.module_from_spec(spec)
        sys.modules["truststore"] = truststore
        spec.loader.exec_module(truststore)
    truststore.inject_into_ssl()


def launch(args, manifest):
    from selective_verify.config import load_project_env

    spending = estimate(manifest)
    if spending["projected_usd"] > args.cap or args.cap > 90:
        raise SystemExit("Projected spend is above the cap or the cap exceeds USD 90")
    bootstrap_tls(args.timing_python)
    from selective_verify.budget import install_tau_transport
    from selective_verify.recorded_io import install

    if not os.environ.get("OPENROUTER_API_KEY"):
        load_project_env(args.env_file)
    if not os.environ.get("OPENROUTER_API_KEY"):
        raise SystemExit("OpenRouter credentials are unavailable")
    install()
    install_tau_transport()
    out = args.out.resolve()
    (out / "runs").mkdir(parents=True, exist_ok=True)
    with (out / "runner.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        resolved = out / "manifest.json"
        stamped = {**manifest, "code_commit": args.code_commit}
        if resolved.exists() and json.loads(resolved.read_text()) != stamped:
            raise SystemExit("This output directory belongs to a different frozen commit or matrix")
        atomic(resolved, stamped)
        budget = Budget(out / "budget.sqlite", args.cap)
        groups = manifest["groups"]
        totals = Counter()
        errors = {}
        for group in groups:
            totals[group["suite"]] += sum(target_for(out, group, arm).exists() for arm in group["arms"])

        def progress(status, group=None):
            tiers = {}
            for suite, values in spending["suites"].items():
                tiers[suite] = {"completed": totals[suite], "total": values["runs"]}
            atomic(out / "progress.json", {
                "pid": os.getpid(), "status": status, "group": group,
                "completed": sum(totals.values()), "total": spending["runs"],
                "errors": errors, "count_errors": len(errors),
                **budget.totals(), "cap_usd": args.cap, "suites": tiers,
            })

        progress("running")
        print(f"PID {os.getpid()} started with {sum(totals.values())}/{spending['runs']} trials complete", flush=True)
        if args.startup_fd is not None:
            try:
                os.write(args.startup_fd, b"ready")
            finally:
                os.close(args.startup_fd)
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            for group in groups:
                pending = [arm for arm in group["arms"] if not target_for(out, group, arm).exists()]
                if not pending:
                    continue
                # Each failed arm gets one retry. Arms that still fail, or a budget refusal, pause the batch.
                for attempt in range(2):
                    submitted = {pool.submit(run_one, out, group, arm, budget,
                                             args.timing_python, args.timing_checkout,
                                             args.code_commit): arm for arm in pending}
                    pending = []
                    for future in as_completed(submitted):
                        arm = submitted[future]
                        key = f"{group['key']}__{arm}"
                        try:
                            future.result()
                        except Exception as exc:
                            errors[key] = f"{type(exc).__name__}: {str(exc)[:500]}"
                            print(f"{key} attempt {attempt + 1} failed: {errors[key]}", flush=True)
                            pending.append(arm)
                        else:
                            errors.pop(key, None)
                            totals[group["suite"]] += 1
                        progress("running", group["key"])
                    if not pending or any("would exceed" in errors[f"{group['key']}__{arm}"] for arm in pending):
                        break
                if pending:
                    progress("paused", group["key"])
                    return 1
        progress("complete")
    return 0


def detach(args):
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    pid_file = out / "launch.json"
    log_path = out / "runner.log"
    # The worker writes "ready" on this pipe once it holds the runner lock, so a worker that fails
    # at startup is reported here instead of dying silently in the background.
    read_fd, write_fd = os.pipe()
    argv = [sys.executable, "-m", "scripts.run_fault_matrix",
            *[arg for arg in sys.argv[1:] if arg != "--detach"], "--startup-fd", str(write_fd)]
    with log_path.open("ab") as log, (out / "launch.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if pid_file.exists():
            with (out / "runner.lock").open("a") as worker_lock:
                try:
                    fcntl.flock(worker_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError as error:
                    raise SystemExit("A batch runner is already active") from error
        try:
            worker = subprocess.Popen(argv, start_new_session=True, stdin=subprocess.DEVNULL,
                                      stdout=log, stderr=subprocess.STDOUT, pass_fds=[write_fd])
        finally:
            os.close(write_fd)
        try:
            ready, _, _ = select.select([read_fd], [], [], 20)
            if not ready or os.read(read_fd, 5) != b"ready":
                raise SystemExit(f"Runner PID {worker.pid} did not confirm startup; see {log_path}")
        finally:
            os.close(read_fd)
        details = {"pid": worker.pid, "log": str(log_path), "progress": str(out / "progress.json"),
                   "argv": argv[:-2]}
        atomic(pid_file, details)
        print(json.dumps(details, indent=2))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=Path("docs/manifests/early_fault_matrix.json"))
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--timing-eligibility", type=Path)
    parser.add_argument("--estimate", action="store_true")
    parser.add_argument("--detach", action="store_true")
    parser.add_argument("--startup-fd", type=int, help=argparse.SUPPRESS)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--cap", type=float, default=80)
    parser.add_argument("--code-commit")
    parser.add_argument("--env-file", type=Path)
    parser.add_argument("--timing-python", type=Path, default=TIMING_PYTHON)
    parser.add_argument("--timing-checkout", type=Path, default=TIMING_CHECKOUT)
    args = parser.parse_args()
    if args.workers < 1 or not 0 < args.cap <= 90:
        parser.error("Requires at least one worker and a cap up to USD 90")
    os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
    if args.timing_eligibility:
        manifest = freeze(args.manifest, args.timing_eligibility)
    else:
        manifest = json.loads(args.manifest.read_text())
    if args.estimate or args.timing_eligibility:
        print(json.dumps(estimate(manifest), indent=2))
        return 0
    marker = Path(".experiment-commit")
    if not args.code_commit or not marker.is_file() or marker.read_text().strip() != args.code_commit:
        parser.error("Run from a frozen code snapshot with its matching --code-commit")
    return detach(args) if args.detach else launch(args, manifest)


if __name__ == "__main__":
    sys.exit(main())
