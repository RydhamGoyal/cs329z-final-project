"""Run a frozen manifest of paired native-matrix cases with bounded parallelism and spend.

    python -m scripts.run_native_matrix outputs/native_matrix/heldout_manifest.json \
        --out <dir> [--workers 4] [--max-spend 30] [--only-arm <arm>] [--skip-arm <arm>]

Finished cases are skipped, so rerunning the same command resumes the manifest.
"""

import argparse
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
import json
from pathlib import Path

from .policy_comparison import experiment
from selective_verify.run_trial import run


MATCHED_ARMS = ("none", "auto", "shepherd-reads", "hermes-reads", "every-write", "dependency")


def destination(out, case, arm):
    condition = "fault" if case["fault"] else "native"
    return out / f"{case['task_id']}_{case['seed']}_{condition}_{arm}.json"


def run_one(out, case, arm):
    trace = run(case["task_id"], arm, case["seed"], fault=case["fault"])
    target = destination(out, case, arm)
    temp = target.with_suffix(".partial")
    temp.write_text(json.dumps(trace, indent=2) + "\n")
    temp.replace(target)
    return trace


def main():
    from loguru import logger

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--workers", default=4, type=int)
    parser.add_argument("--max-spend", default=30.0, type=float)
    parser.add_argument("--only-arm", choices=MATCHED_ARMS)
    parser.add_argument("--skip-arm", choices=MATCHED_ARMS)
    args = parser.parse_args()
    if args.workers < 1 or args.max_spend <= 0:
        parser.error("Workers and spend cap must be positive")
    logger.remove()
    manifest = json.loads(args.manifest.read_text())
    cases = manifest["cases"]
    arms = manifest.get("arms", MATCHED_ARMS)
    if args.only_arm:
        if args.only_arm not in arms:
            parser.error("Requested arm is out of the frozen manifest")
        arms = (args.only_arm,)
    if args.skip_arm:
        arms = tuple(arm for arm in arms if arm != args.skip_arm)
    if manifest["phase"] == "heldout":
        overlap = set(experiment.SUITES["heldout"]) & {case["task_id"] for case in cases if not case["fault"]}
        if overlap:
            parser.error(f"Midway test IDs cannot be fresh heldout cases: {sorted(overlap)}")
    args.out.mkdir(parents=True, exist_ok=True)
    resolved = args.out / "manifest.json"
    if resolved.exists() and json.loads(resolved.read_text()) != manifest:
        parser.error("Output directory belongs to a different manifest")
    resolved.write_text(json.dumps(manifest, indent=2) + "\n")
    tasks = [(case, arm) for case in cases for arm in arms
             if not destination(args.out, case, arm).exists()]
    spent = sum(json.loads(path.read_text()).get("provider_cost_usd", 0)
                for condition in ("native", "fault") for path in args.out.glob(f"*_{condition}_*.json"))
    errors = []
    suffix = f"_{args.only_arm}" if args.only_arm else f"_skipping_{args.skip_arm}" if args.skip_arm else ""
    progress = args.out / f"progress{suffix}.json"
    completed = 0
    submitted = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        active = {}
        while submitted < len(tasks) or active:
            while submitted < len(tasks) and len(active) < args.workers:
                # Start a run only if the cap leaves USD 0.15 for it and for each run already in flight.
                if spent + .15 * (len(active) + 1) > args.max_spend:
                    break
                case, arm = tasks[submitted]
                submitted += 1
                active[pool.submit(run_one, args.out, case, arm)] = (case, arm)
            if not active:
                print(f"Stopped at USD {spent:.4f} with pending runs.", flush=True)
                break
            finished, _ = wait(active, return_when=FIRST_COMPLETED)
            for future in finished:
                case, arm = active.pop(future)
                try:
                    trace = future.result()
                except Exception as error:
                    errors.append({"case": case, "arm": arm, "error_type": type(error).__name__,
                                   "message": str(error)[:500]})
                    print(f"{case['task_id']} {arm} failed: {type(error).__name__}: {str(error)[:250]}", flush=True)
                    continue
                completed += 1
                spent += trace["provider_cost_usd"]
                print(f"{trace['task_id']} {trace['seed']} {arm} {trace['reward']} "
                      f"fault={trace['fault_triggered']} total USD {spent:.4f}", flush=True)
            progress.write_text(json.dumps({"provider_cost_usd": spent, "failures": errors,
                                           "completed_this_run": completed, "submitted": submitted}, indent=2))
    progress.write_text(json.dumps({"provider_cost_usd": spent, "failures": errors,
                                    "completed_this_run": completed, "unsubmitted": len(tasks) - submitted}, indent=2))


if __name__ == "__main__":
    main()
