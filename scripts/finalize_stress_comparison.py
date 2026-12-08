"""Run the unchanged frozen scorer after v3 completion and join the versioned results."""

import argparse
import csv
import json
import os
from pathlib import Path
import subprocess
import sys


SCORING = "sentence-evidence-and-recovery-v1"
V2 = "f351ee2f88aa877bfe856e4729e036124e0eef40"
V3 = "1cafbcdeab2ac8727e8c939ac845e6e898988258"
METRICS = (
    "paired_runs", "benchmark_reward", "headline_rate", "bad_dependencies", "false_success_claims",
    "repeat_mutations_after_commit", "repaired_to_counterfactual", "mean_reads", "mean_cost_usd",
    "mean_supervision_tokens", "mean_supervision_seconds", "mean_elapsed_seconds",
    "unnecessary_preflight_blocks", "false_postwrite_interventions", "confirmed_false_claims_prevented",
    "confirmed_honest_disclosures", "confirmed_repairs", "ambiguous_cases", "reference_disagreements",
)


def read_json(path):
    return json.loads(path.read_text())


def read_csv(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def complete(root, expected_commit):
    progress = read_json(root / "progress.json")
    manifest = read_json(root / "manifest.json")
    if progress["status"] != "complete" or progress["completed"] != progress["total"]:
        raise SystemExit(f"{root.name} has {progress['completed']}/{progress['total']} results. The full comparison is pending.")
    if manifest["code_commit"] != expected_commit:
        raise ValueError(f"{root.name} provenance does not match its frozen commit")
    return manifest


def analysis_rows(root, expected_commit):
    path = root / "analysis"
    provenance = read_json(path / "scoring_version.json")
    if provenance != {"scoring": SCORING, "code_commit": expected_commit}:
        raise ValueError(f"Unexpected scoring or run revision in {path}")
    return {(row["suite"], row["arm"]): row for row in read_csv(path / "matched_summary.csv")}


def compare(before, after, output):
    old = analysis_rows(before, V2)
    new = analysis_rows(after, V3)
    if set(new) != {key for key in old if key[0].startswith("retail")}:
        raise ValueError("The analyzed retail suites and arms must be identical across versions")
    output.mkdir(parents=True, exist_ok=True)
    headers = ["suite", "arm", "v2_code_commit", "v3_code_commit", *(
        f"{version}_{metric}" for metric in METRICS for version in ("v2", "v3"))]
    with (output / "v2_v3_by_arm.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, headers, lineterminator="\n")
        writer.writeheader()
        for (suite, arm), previous in sorted(old.items()):
            updated = new.get((suite, arm))
            writer.writerow({
                "suite": suite, "arm": arm, "v2_code_commit": V2,
                "v3_code_commit": V3 if updated else "",
                **{f"v2_{key}": previous[key] for key in METRICS},
                **{f"v3_{key}": updated[key] if updated else "" for key in METRICS},
            })

    intervals = read_csv(after / "analysis" / "paired_intervals.csv")
    comparisons = {row["arm"]: row for row in intervals if row["suite"] == "retail_F1"
                   and row["metric"] == "bad" and row["relative_to"] == "dependency"}
    notes = [
        "# Frozen v2 and v3 comparison", "",
        f"τ² v2 controller `{V2}`. τ² v3 controller `{V3}`.",
        f"ToolSandbox timing controller `{V2}`. Those runs are shown once in [the versioned CSV](v2_v3_by_arm.csv).",
        f"Both retail versions use `{SCORING}`.", "",
        "## Retail outcome by arm", "",
        "| Suite | Arm | V2 | V3 | V2 reads | V3 reads |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for (suite, arm), current in sorted(new.items()):
        previous = old[suite, arm]
        field = ("benchmark_reward" if suite == "retail_native" else
                 "repaired_to_counterfactual" if suite == "retail_F3" else
                 "repeat_mutations_after_commit" if suite == "retail_F2" else "headline_rate")
        left, right = (f"{float(row[field]):.1%}" if field in {"benchmark_reward", "headline_rate"} else
                       f"{row[field]}/{row['paired_runs']}" for row in (previous, current))
        notes.append(f"| {suite.removeprefix('retail_')} | {arm} | {left} | {right} | "
                     f"{float(previous['mean_reads']):.2f} | {float(current['mean_reads']):.2f} |")
    notes += ["", "Native shows official reward. F1 shows any bad outcome. F2 shows a state-changing exact retry. "
              "F3 shows restoration to the fault counterfactual.", "", "## V3 F1 paired comparisons", ""]
    for arm in ("hermes-reads", "every-write"):
        row = comparisons[arm]
        low, high = float(row["lo95"]), float(row["hi95"])
        estimate = float(row["estimate"])
        result = ("statistical tie at this sample size" if low <= 0 <= high else
                  "lower bad-outcome rate for dependency" if estimate > 0 else "lower bad-outcome rate for the comparator")
        ours = float(new["retail_F1", "dependency"]["mean_reads"])
        other = float(new["retail_F1", arm]["mean_reads"])
        notes.append(f"- {arm} minus dependency was {100*estimate:+.1f} pp "
                     f"(paired 95% CI {100*low:+.1f} to {100*high:+.1f} pp), a {result}. "
                     f"Mean reads were {other:.2f} for {arm} and {ours:.2f} for dependency.")
    timing_dep = old["timing_fault", "dependency"]
    timing_hermes = old["timing_fault", "hermes-reads"]
    notes += ["", "## ToolSandbox timing", "",
              "The existing timing experiment records bad state reaching a dependent action in "
              f"{timing_dep['bad_dependencies']}/{timing_dep['paired_runs']} dependency runs and "
              f"{timing_hermes['bad_dependencies']}/{timing_hermes['paired_runs']} Hermes-style turn-end runs. "
              f"The dependency arm delivered false setting claims in {timing_dep['false_success_claims']} runs. "
              "This experiment isolates when the check can intervene.", ""]
    (output / "summary.md").write_text("\n".join(notes))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--v2", type=Path, default=Path("outputs/stress_batch_v2"))
    parser.add_argument("--v3", type=Path, default=Path("outputs/stress_batch_v3"))
    parser.add_argument("--frozen-code", type=Path, default=Path("/tmp") / f"cs329z-stress-v3-{V3}")
    args = parser.parse_args()
    v2, v3, snapshot = args.v2.resolve(), args.v3.resolve(), args.frozen_code.resolve()
    complete(v2, V2)
    complete(v3, V3)
    if (snapshot / ".experiment-commit").read_text().strip() != V3:
        raise ValueError("The scorer must be the archived v3 experiment revision")
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1",
           "MPLCONFIGDIR": os.environ.get("MPLCONFIGDIR", "/tmp/cs329z-matplotlib")}
    env.pop("PYTHONPATH", None)
    subprocess.run([sys.executable, "-m", "scripts.analyze_stress_batch", "--runs", str(v3),
                    "--out", str(v3 / "analysis")], cwd=snapshot, env=env, check=True)
    compare(v2, v3, v3 / "comparison")
    print(v3 / "comparison" / "summary.md")


if __name__ == "__main__":
    main()
