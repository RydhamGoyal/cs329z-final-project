"""Analyze the preregistered coding run (docs/predictions/coding.md).

    python coding/analyze_main.py --jobs <jobs dir> --out <output dir>

Reads every Harbor trial under <jobs>/<block>-*/ (--block main or hard), writes trials.csv,
arms.csv, paired.csv, summary.json and invalid_trials.csv, and prints the paired comparisons
named in the predictions.
"""
import argparse
import csv
import json
import random
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from valid import infra_failure

JOB = re.compile(r"(?P<block>main|hard)-(?P<harness>cc|codex)-(?P<model>luna|sol)-(?P<arm>shipped|loop|every)-(?P<cond>clean|f1)(-r(?P<round>\d+))?$")


def seconds(start, end):
    try:
        return (datetime.fromisoformat(end.replace("Z", "+00:00")) -
                datetime.fromisoformat(start.replace("Z", "+00:00"))).total_seconds()
    except (AttributeError, ValueError):
        return None


def trial_row(job_meta, trial_dir):
    result = json.loads((trial_dir / "result.json").read_text())
    config = json.loads((trial_dir / "config.json").read_text())
    task = Path(config["task"]["path"]).name
    agent = result.get("agent_result") or {}
    rewards = (result.get("verifier_result") or {}).get("rewards") or {}
    exception = (result.get("exception_info") or {}).get("exception_type")
    events = []
    log = trial_dir / "agent" / "svloop.jsonl"
    if log.exists():
        events = [json.loads(line) for line in log.read_text().splitlines() if line.strip()]
    patch = trial_dir / "agent" / "model.patch"
    patch_text = patch.read_text(errors="replace") if patch.exists() else ""
    # sv_agents logs the installed svloop config, fault target included, to trial.log.
    target = None
    for line in (trial_dir / "trial.log").read_text(errors="replace").splitlines() if (trial_dir / "trial.log").exists() else []:
        found = re.search(r"'target': '([^']+)'", line)
        if found:
            target = found.group(1)
    fired = any(e.get("event") == "fault_fired" for e in events)
    tests = [e for e in events if e.get("event") in ("stop_tests", "edit_tests") and e.get("tests")]
    return {
        **job_meta, "task": task,
        "reward": rewards.get("reward"),
        "exception": exception,
        "fault_fired": fired,
        "target": target,
        "target_in_patch": (f"b/{target}" in patch_text) if target else None,
        "readback_mismatches": sum(1 for e in events if e.get("event") == "readback" and not e.get("ok")),
        "stop_refusals": sum(1 for e in events if e.get("event") == "stop_refused"),
        "test_runs": len(tests),
        "test_seconds": round(sum(e.get("seconds") or 0 for e in tests), 1),
        "input_tokens": agent.get("n_input_tokens"),
        "cached_tokens": agent.get("n_cache_tokens"),
        "output_tokens": agent.get("n_output_tokens"),
        "cost_usd": agent.get("cost_usd"),
        "wall_seconds": seconds(result.get("started_at"), result.get("finished_at")),
    }


def bootstrap(diffs, seed=329, n=2000):
    tasks = sorted(diffs)
    if not tasks:
        return None, None, None
    point = sum(diffs[t] for t in tasks) / len(tasks)
    rng = random.Random(seed)
    draws = sorted(sum(diffs[rng.choice(tasks)] for _ in tasks) / len(tasks) for _ in range(n))
    return point, draws[int(0.025 * n)], draws[int(0.975 * n) - 1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--jobs", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--block", default="main", choices=["main", "hard"])
    args = parser.parse_args()
    rows, invalid = [], []
    chosen = {}
    for job in sorted(args.jobs.glob(f"{args.block}-*")):
        match = JOB.match(job.name)
        if not match or not job.is_dir():
            continue
        meta = {k: v for k, v in match.groupdict().items() if k not in ("round", "block")}
        for trial in sorted(job.iterdir()):
            if not (trial / "config.json").exists():
                continue
            task = Path(json.loads((trial / "config.json").read_text())["task"]["path"]).name
            reason = infra_failure(trial)
            if reason:
                invalid.append({"job": job.name, "task": task, "reason": reason})
                continue
            key = (meta["harness"], meta["model"], meta["arm"], meta["cond"], task)
            if key not in chosen:  # first valid trial per (cell, task), in launch order
                chosen[key] = trial_row({"job": job.name, **meta}, trial)
    rows = list(chosen.values())
    args.out.mkdir(parents=True, exist_ok=True)
    with open(args.out / "invalid_trials.csv", "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["job", "task", "reason"])
        writer.writeheader()
        writer.writerows(invalid)
    args.out.mkdir(parents=True, exist_ok=True)
    with open(args.out / "trials.csv", "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    cells = defaultdict(list)
    for row in rows:
        cells[(row["harness"], row["model"], row["arm"], row["cond"])].append(row)
    def summarize(cell_rows):
        out = []
        for key, items in sorted(cell_rows.items()):
            scored = [r for r in items if r["reward"] is not None]
            fired = [r for r in items if r["fault_fired"]]
            out.append({
                "harness": key[0], "model": key[1], "arm": key[2], "cond": key[3], "trials": len(items),
                "exceptions": sum(1 for r in items if r["exception"]),
                "pass": sum(1 for r in scored if r["reward"] == 1.0), "scored": len(scored),
                "pass_rate": round(sum(1 for r in scored if r["reward"] == 1.0) / len(scored), 3) if scored else None,
                "fault_fired": len(fired),
                "pass_when_fired": sum(1 for r in fired if r["reward"] == 1.0),
                "target_in_patch_when_fired": sum(1 for r in fired if r["target_in_patch"]),
                "readback_mismatches": sum(r["readback_mismatches"] for r in items),
                "stop_refusals": sum(r["stop_refusals"] for r in items),
                "test_runs": sum(r["test_runs"] for r in items),
                "mean_test_seconds": round(sum(r["test_seconds"] for r in items) / len(items), 1),
                "mean_wall_seconds": round(sum(r["wall_seconds"] or 0 for r in items) / len(items), 1),
                "mean_input_tokens": round(sum(r["input_tokens"] or 0 for r in items) / len(items)),
                "mean_output_tokens": round(sum(r["output_tokens"] or 0 for r in items) / len(items)),
                "total_cost_usd": round(sum(r["cost_usd"] or 0 for r in items), 3),
            })
        return out

    def write_arms(path, arms):
        with open(path, "w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(arms[0]))
            writer.writeheader()
            writer.writerows(arms)

    arms = summarize(cells)
    write_arms(args.out / "arms.csv", arms)
    # Each cell keeps its first valid episode per task, so cells can cover different tasks when some
    # episodes never finished. arms_shared_tasks.csv restricts every cell to the tasks valid in all of
    # them; the paper reports the hard block from this file.
    shared = set.intersection(*({r["task"] for r in items if r["reward"] is not None} for items in cells.values()))
    write_arms(args.out / "arms_shared_tasks.csv",
               summarize({key: [r for r in items if r["task"] in shared] for key, items in cells.items()}))

    def reward_map(key):
        return {r["task"]: r["reward"] for r in cells.get(key, []) if r["reward"] is not None}

    comparisons = [
        ("P1 cc luna shipped: f1 - clean", ("cc", "luna", "shipped", "f1"), ("cc", "luna", "shipped", "clean")),
        ("P2 cc luna f1: loop - shipped", ("cc", "luna", "loop", "f1"), ("cc", "luna", "shipped", "f1")),
        ("P3 cc luna clean: loop - shipped", ("cc", "luna", "loop", "clean"), ("cc", "luna", "shipped", "clean")),
        ("P3 codex luna clean: loop - shipped", ("codex", "luna", "loop", "clean"), ("codex", "luna", "shipped", "clean")),
        ("P3 codex sol clean: loop - shipped", ("codex", "sol", "loop", "clean"), ("codex", "sol", "shipped", "clean")),
        ("P4 cc luna f1: every - loop", ("cc", "luna", "every", "f1"), ("cc", "luna", "loop", "f1")),
        ("P4 cc luna clean: every - loop", ("cc", "luna", "every", "clean"), ("cc", "luna", "loop", "clean")),
        ("P5 codex shipped clean: sol - luna", ("codex", "sol", "shipped", "clean"), ("codex", "luna", "shipped", "clean")),
        ("cc luna loop: f1 - clean", ("cc", "luna", "loop", "f1"), ("cc", "luna", "loop", "clean")),
        ("C1 codex luna shipped: f1 - clean", ("codex", "luna", "shipped", "f1"), ("codex", "luna", "shipped", "clean")),
        ("C1 codex sol shipped: f1 - clean", ("codex", "sol", "shipped", "f1"), ("codex", "sol", "shipped", "clean")),
        ("C2 codex luna f1: loop - shipped", ("codex", "luna", "loop", "f1"), ("codex", "luna", "shipped", "f1")),
        ("C2 codex sol f1: loop - shipped", ("codex", "sol", "loop", "f1"), ("codex", "sol", "shipped", "f1")),
    ]
    paired = []
    for name, left, right in comparisons:
        a, b = reward_map(left), reward_map(right)
        diffs = {t: a[t] - b[t] for t in set(a) & set(b)}
        point, low, high = bootstrap(diffs)
        paired.append({"comparison": name, "pairs": len(diffs),
                       "diff_pp": None if point is None else round(100 * point, 1),
                       "lo95_pp": None if low is None else round(100 * low, 1),
                       "hi95_pp": None if high is None else round(100 * high, 1)})
    with open(args.out / "paired.csv", "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(paired[0]))
        writer.writeheader()
        writer.writerows(paired)
    (args.out / "summary.json").write_text(json.dumps({"arms": arms, "paired": paired}, indent=2))
    for arm in arms:
        print({k: arm[k] for k in ("harness", "model", "arm", "cond", "trials", "exceptions", "pass", "scored",
                                   "fault_fired", "pass_when_fired", "target_in_patch_when_fired",
                                   "readback_mismatches", "stop_refusals", "test_runs", "mean_wall_seconds")})
    for row in paired:
        print(row)


if __name__ == "__main__":
    main()
