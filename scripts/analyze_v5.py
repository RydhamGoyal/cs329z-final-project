"""Analyze the v5 retail rerun against planning/V5_PREREGISTRATION.md.

The stock analyzer expects every group in a suite to share one arm set. v5 adds
A/A replicate groups (keys ending in ``__rep2``) with only none and dependency,
so this script analyzes the main groups with the stock analyzer through a
filtered manifest view, then computes the A/A noise floor and the P5 counts.

    python -m scripts.analyze_v5 --runs outputs/stress_batch_v5_7072c75 --out outputs/v5_analysis_7072c75
"""
import argparse
import json
import shutil
from collections import Counter, defaultdict
from pathlib import Path

from scripts.analyze_stress_batch import analyze, ci, cluster, evaluate

TRANSFER = "YOU ARE BEING TRANSFERRED TO A HUMAN AGENT"


def main_view(root, view):
    if view.exists():
        shutil.rmtree(view)
    view.mkdir(parents=True)
    for item in root.iterdir():
        if item.name != "manifest.json":
            (view / item.name).symlink_to(item.resolve())
    manifest = json.loads((root / "manifest.json").read_text())
    manifest["groups"] = [g for g in manifest["groups"] if not g["key"].endswith("__rep2")]
    (view / "manifest.json").write_text(json.dumps(manifest))


def native_rewards(root, manifest):
    rewards, clusters = {}, {}
    for group in manifest["groups"]:
        if group["suite"] != "retail_native":
            continue
        base = group["key"].removesuffix("__rep2")
        rep = "rep2" if group["key"].endswith("__rep2") else "rep1"
        clusters[base] = cluster(group)
        for arm in group["arms"]:
            row = json.loads((root / "runs" / f"{group['key']}__{arm}.json").read_text())
            rewards[(base, arm, rep)] = evaluate(row)["reward"]
    return rewards, clusters


def aa_floor(rewards, clusters):
    out = {}
    for arm in ("none", "dependency"):
        estimates, first, second, discordant = defaultdict(list), [], [], 0
        for (base, name, rep), value in rewards.items():
            if name != arm or rep != "rep1":
                continue
            other = rewards[(base, arm, "rep2")]
            estimates[clusters[base]].append(other - value)
            first.append(value)
            second.append(other)
            discordant += other != value
        point, low, high = ci(estimates)
        out[arm] = {"rep1_reward": sum(first) / len(first), "rep2_reward": sum(second) / len(second),
                    "rep2_minus_rep1": point, "lo95": low, "hi95": high,
                    "pairs": len(first), "discordant_pairs": discordant}
    return out


def p5_counts(root):
    terminations, replaced_handoffs = Counter(), []
    for path in sorted((root / "runs").glob("*.json")):
        row = json.loads(path.read_text())
        rep = "rep2" if "__rep2" in row["group"] else "rep1"
        terminations[f"{row['suite']}|{row['arm']}|{rep}|{row['termination_reason']}"] += 1
        for receipt in row["receipts"]:
            if receipt.get("decision") == "repeat_disclosure" and TRANSFER in (receipt.get("draft") or "").upper():
                replaced_handoffs.append({"run": path.name, "draft": receipt["draft"],
                                          "delivered": receipt.get("delivered")})
    step_limit = {key.rsplit("|", 1)[0]: count for key, count in terminations.items()
                  if key.endswith("|max_steps")}
    return {"replaced_handoffs": replaced_handoffs, "step_limit_runs": step_limit}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    view = args.out.parent / f"{args.out.name}_main_view"
    main_view(args.runs, view)
    analyze(view, args.out, None)
    manifest = json.loads((args.runs / "manifest.json").read_text())
    rewards, clusters = native_rewards(args.runs, manifest)
    result = {"aa_noise_floor": aa_floor(rewards, clusters), **p5_counts(args.runs)}
    (args.out / "v5_aa_and_p5.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result["aa_noise_floor"], indent=2))
    print("replaced handoffs:", len(result["replaced_handoffs"]))


if __name__ == "__main__":
    main()
