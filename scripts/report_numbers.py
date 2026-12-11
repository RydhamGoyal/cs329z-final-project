"""Every retail number quoted in the final report, from the saved traces.

Applies the corrected scorer (scripts/analyze_fault_matrix.evaluate) to:
  * the main matrix: the arms in outputs/retail_main plus the none, auto and Shepherd
    controls from outputs/retail_controls, joined as in scripts/analyze_retail_main, and
  * the replication run in outputs/retail_replication.

Intervals are task-clustered percentile bootstraps (2,000 resamples, seed 329); both seeds of a
task stay together and the same resampled tasks are used for every arm, so differences are paired.

    python -m scripts.report_numbers --out final_report/data
"""
import argparse
import collections
import csv
import glob
import json
import random
from pathlib import Path

from scripts.analyze_fault_matrix import evaluate

ARMS = ["none", "auto", "shepherd", "shepherd-reads", "hermes", "hermes-reads", "every-write", "dependency"]
READING = {"hermes-reads", "every-write", "dependency"}


def load(blocks):
    trials = collections.defaultdict(dict)  # (suite, arm) -> {(task, seed): metric}
    for source, keep in blocks:
        for path in glob.glob(f"{source}/runs/retail_*.json"):
            row = json.load(open(path))
            if keep and row["arm"] not in keep:
                continue
            suite = row["suite"].replace("retail_", "")
            if "__rep2__" in path:  # A/A repeat, reported separately in docs/results/retail_replication.md
                continue
            metric = evaluate(row)
            trials[(suite, row["arm"])][(str(row["task_id"]), int(row["seed"]))] = metric
    return trials


def boot(trials, suite, key, arms, n=2000, seed=329):
    tasks = sorted({task for arm in arms for task, _ in trials[(suite, arm)]})
    rng = random.Random(seed)
    draws = [[rng.choice(tasks) for _ in tasks] for _ in range(n)]

    def stat(arm, sample):
        # Pool every trial of each drawn task; a task drawn twice counts twice. A missing value
        # (an unscored reward, say) counts as 0, as in the point estimates.
        cells = trials[(suite, arm)]
        values = [float(m[key] or 0) for t in sample for (tk, _), m in cells.items() if tk == t]
        return sum(values) / len(values) if values else float("nan")

    return draws, stat


def pct(values, lo=0.025, hi=0.975):
    values = sorted(values)
    return values[int(lo * len(values))], values[min(len(values) - 1, int(hi * len(values)))]


def summarize(trials, suites, arms, label, out):
    rows, diffs = [], []
    for suite in suites:
        present = [arm for arm in arms if (suite, arm) in trials]
        for key in (["reward", "reads", "cost_usd"] if suite == "native"
                    else ["bad", "bad_claim", "bad_dependency", "triggered", "repaired_to_counterfactual",
                          "reads", "cost_usd"]):
            draws, stat = boot(trials, suite, key, present)
            for arm in present:
                cells = trials[(suite, arm)].values()
                total = sum(float(m[key] or 0) for m in cells)
                lo, hi = pct([stat(arm, d) for d in draws])
                rows.append({"block": label, "suite": suite, "arm": arm, "metric": key, "n": len(cells),
                             "sum": round(total, 4), "mean": round(total / len(cells), 4),
                             "ci_lo": round(lo, 4), "ci_hi": round(hi, 4)})
            if key in {"bad", "reward", "reads", "cost_usd", "repaired_to_counterfactual"} and "dependency" in present:
                for other in present:
                    if other == "dependency":
                        continue
                    base_d = [float(m[key] or 0) for m in trials[(suite, "dependency")].values()]
                    base_o = [float(m[key] or 0) for m in trials[(suite, other)].values()]
                    point = sum(base_d) / len(base_d) - sum(base_o) / len(base_o)
                    lo, hi = pct([stat("dependency", d) - stat(other, d) for d in draws])
                    diffs.append({"block": label, "suite": suite, "metric": key, "contrast": f"dependency - {other}",
                                  "diff": round(point, 4), "ci_lo": round(lo, 4), "ci_hi": round(hi, 4)})
    with open(out / f"{label}_arms.csv", "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    with open(out / f"{label}_contrasts.csv", "w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(diffs[0]))
        writer.writeheader()
        writer.writerows(diffs)
    return rows, diffs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="final_report/data")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    main_trials = load([("outputs/retail_main", None),
                        ("outputs/retail_controls", {"none", "auto", "shepherd"})])
    replication_trials = load([("outputs/retail_replication", None)])
    for label, trials in (("main", main_trials), ("replication", replication_trials)):
        rows, diffs = summarize(trials, ["native", "F1", "F3"], ARMS, label, out)
        print(f"== {label}")
        for row in rows:
            if row["metric"] in {"bad", "reward"}:
                print(row["suite"], row["arm"], row["metric"], row["sum"], "/", row["n"],
                      f"[{row['ci_lo']:.3f}, {row['ci_hi']:.3f}]")
        for diff in diffs:
            if diff["metric"] in {"bad", "reward"}:
                print(diff["suite"], diff["contrast"], diff["metric"], diff["diff"], [diff["ci_lo"], diff["ci_hi"]])


if __name__ == "__main__":
    main()
