"""Slide figures from committed result files.

    python slides/make_figures.py --coding <coding analysis dir> --out slides/figures

Inputs: final_report/data/main_arms.csv (retail F1 bad outcomes, corrected scorer, from
scripts/report_numbers.py), outputs/retail_replication_analysis (native rewards and the A/A rerun of the
replication run), and the coding analysis directory written by coding/analyze_main.py (arms.csv, trials.csv).
The re-read figure also needs recovery.csv and clean_first_reaction.json in that directory, written by
coding/recovery_mechanism.py --out <dir>/recovery.csv --sbp <SWE-bench_Pro-os>; it is skipped without them.
"""
import argparse
import csv
import json
import random
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
BLUE, ORANGE, GRAY = "#257de0", "#f47230", "#9c9c9c"
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({
    "font.family": "Arial", "font.size": 13, "axes.edgecolor": GRID, "axes.labelcolor": TEXT2,
    "xtick.color": TEXT2, "ytick.color": TEXT, "axes.spines.top": False, "axes.spines.right": False,
    "figure.dpi": 200, "savefig.bbox": "tight", "savefig.facecolor": "white",
})


def finish(ax, title, subtitle=None):
    ax.set_title(title, loc="left", fontsize=16, color=TEXT, pad=26 if subtitle else 10, fontweight="bold")
    if subtitle:
        ax.text(0, 1.02, subtitle, transform=ax.transAxes, fontsize=12, color=TEXT2, va="bottom")
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def retail_f1(out):
    rows = [{"arm": r["arm"], "trials": r["n"], "bad_outcomes": int(float(r["sum"]))}
            for r in csv.DictReader(open(ROOT / "final_report/data/main_arms.csv"))
            if r["block"] == "main" and r["suite"] == "F1" and r["metric"] == "bad"]
    labels = {
        "none": "No oversight", "auto": "Auto-mode-style preflight", "shepherd": "Shepherd-style supervisor",
        "shepherd-reads": "Shepherd-style supervisor + reads", "hermes": "Hermes-style end-of-turn nudge",
        "hermes-reads": "Hermes-style + outcome check", "every-write": "Ours: check after every write",
        "dependency": "Ours: check before dependent step",
    }
    verifies = {"hermes-reads", "every-write", "dependency"}
    rows = rows[::-1]
    fig, ax = plt.subplots(figsize=(10, 5.2))
    for i, row in enumerate(rows):
        bad = int(row["bad_outcomes"])
        color = BLUE if row["arm"] in verifies else ORANGE
        ax.barh(i, bad, height=0.62, color=color)
        ax.text(bad + 0.8, i, f"{bad}/{row['trials']}", va="center", fontsize=12, color=TEXT)
    ax.set_yticks(range(len(rows)), [labels[r["arm"]] for r in rows])
    ax.set_xlim(0, 62)
    ax.set_xlabel("Bad outcomes out of 62 faulted retail tasks (false success claim or bad dependent action)")
    handles = [plt.Rectangle((0, 0), 1, 1, color=ORANGE), plt.Rectangle((0, 0), 1, 1, color=BLUE)]
    ax.legend(handles, ["Trusts the tool's own report", "Compares real state with the intended write"],
              loc="lower right", frameon=False, fontsize=12)
    finish(ax, "Checking real state is what catches silent write failures",
           "τ²-bench retail, F1 (write reported success but did not persist), GPT-4.1 mini, corrected scorer")
    fig.savefig(out / "retail_f1_bad_outcomes.png")
    plt.close(fig)


def noise_floor(out):
    summary = json.load(open(ROOT / "outputs/retail_replication_analysis/noise_floor_and_p5.json"))["aa_noise_floor"]
    arms = list(csv.DictReader(open(ROOT / "outputs/retail_replication_analysis/matched_summary.csv")))
    native = {r["arm"]: float(r["benchmark_reward"]) for r in arms if r["suite"] == "retail_native"}
    order = ["none", "auto", "hermes-reads", "every-write", "dependency"]
    names = {"none": "No oversight", "auto": "Auto-mode-style", "hermes-reads": "Hermes-style + check",
             "every-write": "Ours: every write", "dependency": "Ours: dependency"}
    fig, ax = plt.subplots(figsize=(10, 4.2))
    for i, arm in enumerate(order[::-1]):
        ax.plot(native[arm] * 100, i, "o", color=BLUE, markersize=10)
        ax.text(native[arm] * 100 + 1.2, i, f"{native[arm] * 100:.1f}%", va="center", fontsize=12)
        if arm in summary:
            rep = summary[arm]["rep2_reward"] * 100
            ax.plot(rep, i, "o", markerfacecolor="white", markeredgecolor=BLUE, markersize=10, markeredgewidth=2)
            ax.plot([min(rep, native[arm] * 100), max(rep, native[arm] * 100)], [i, i], color=BLUE, linewidth=2,
                    zorder=0)
            ax.text(rep - 1.2, i, f"{rep:.1f}%", va="center", ha="right", fontsize=12, color=TEXT2)
    ax.set_yticks(range(len(order)), [names[a] for a in order[::-1]])
    ax.set_xlim(38, 72)
    ax.set_xlabel("Official τ²-bench reward on 62 clean retail tasks (%)")
    filled = plt.Line2D([], [], marker="o", color=BLUE, linestyle="", markersize=9)
    hollow = plt.Line2D([], [], marker="o", markerfacecolor="white", markeredgecolor=BLUE, linestyle="",
                        markersize=9, markeredgewidth=2)
    ax.legend([filled, hollow], ["Run 1", "Run 2, identical configuration"], loc="lower right", frameon=False)
    finish(ax, "Rerunning the same arm moves reward by up to 10 points",
           "Replication run, clean tasks: no between-arm difference passes the preregistered test (interval excludes 0 and exceeds the A/A gap)")
    fig.savefig(out / "retail_noise_floor.png")
    plt.close(fig)


def proportion_ci(values, seed=329, n=2000):
    rng = random.Random(seed)
    draws = sorted(sum(rng.choice(values) for _ in values) / len(values) for _ in range(n))
    return draws[int(0.025 * n)], draws[int(0.975 * n) - 1]


def coding_claude(coding, out):
    trials = list(csv.DictReader(open(coding / "trials.csv")))
    cells = defaultdict(list)
    for t in trials:
        if t["harness"] == "cc" and t["reward"] not in ("", None):
            cells[(t["arm"], t["cond"])].append(float(t["reward"]))
    arms = [("shipped", "Claude Code as shipped"), ("loop", "+ loop: readback, tests at stop"),
            ("every", "+ loop: readback, tests after every edit")]
    fig, ax = plt.subplots(figsize=(10, 4.8))
    for j, (cond, color, label) in enumerate((("clean", GRAY, "Clean"), ("f1", ORANGE, "Silent edit revert (F1)"))):
        for i, (arm, _) in enumerate(arms):
            vals = cells.get((arm, cond), [])
            if not vals:
                continue
            rate = 100 * sum(vals) / len(vals)
            lo, hi = proportion_ci(vals)
            y = i * 1.0 + (0.2 if j == 0 else -0.2)
            ax.barh(y, rate, height=0.36, color=color, label=label if i == 0 else None)
            ax.errorbar(rate, y, xerr=[[rate - 100 * lo], [100 * hi - rate]], color=TEXT2, capsize=3, linewidth=1)
            ax.text(100 * hi + 1.5, y, f"{rate:.0f}% (n={len(vals)})", va="center", fontsize=11)
    ax.set_yticks(range(len(arms)), [a[1] for a in arms])
    ax.invert_yaxis()
    ax.set_xlim(0, 115)
    ax.set_xlabel("Hidden-test pass rate, 40 SWE-bench Pro tasks (%), 95% bootstrap interval")
    ax.legend(loc="upper right", bbox_to_anchor=(1.0, -0.14), ncol=2, frameon=False)
    finish(ax, "In Claude Code, the silent edit revert costs nothing",
           "Real Claude Code 2.1.340 + GPT-6 Luna, SWE-bench Pro grader; no arm differs detectably")
    fig.savefig(out / "coding_claude_pass_rates.png")
    plt.close(fig)


def coding_cost(coding, out):
    arms = {(r["harness"], r["arm"], r["cond"]): r for r in csv.DictReader(open(coding / "arms.csv"))}
    pairs = [("loop", "Tests at stop (selective)"), ("every", "Tests after every edit")]
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.6))
    for ax, (field, label, scale) in zip(axes, (("test_runs", "Test runs per episode", None),
                                               ("mean_test_seconds", "Seconds spent in tests per episode", None))):
        for i, (arm, name) in enumerate(pairs):
            for j, cond in enumerate(("clean", "f1")):
                row = arms.get(("cc", arm, cond))
                if not row:
                    continue
                value = float(row[field]) / int(row["trials"]) if field == "test_runs" else float(row[field])
                y = i + (0.2 if j == 0 else -0.2)
                ax.barh(y, value, height=0.36, color=GRAY if cond == "clean" else ORANGE,
                        label=("Clean" if cond == "clean" else "F1") if i == 0 else None)
                ax.text(value * 1.02, y, f"{value:.1f}", va="center", fontsize=11)
        ax.set_yticks(range(len(pairs)), [p[1] for p in pairs])
        ax.invert_yaxis()
        ax.set_xlabel(label)
        ax.grid(axis="x", color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
    axes[1].legend(loc="lower right", bbox_to_anchor=(1.0, 1.0), ncol=2, frameon=False, fontsize=11)
    fig.suptitle("Same pass rate, about 6x the test runs when testing after every edit", x=0.01, ha="left",
                 fontsize=16, color=TEXT, fontweight="bold")
    fig.tight_layout()
    fig.savefig(out / "coding_test_cost.png")
    plt.close(fig)


def coding_recovery(coding, out):
    """First action on the fault target after the agent's first successful edit to it, shipped Claude Code."""
    rows = list(csv.DictReader(open(coding / "recovery.csv")))
    shipped = [r for r in rows if r["arm"] == "shipped"]
    fault_read = sum(1 for r in shipped if r["first_reaction"] == "read")
    clean = json.load(open(coding / "clean_first_reaction.json"))
    clean_total = sum(v for k, v in clean.items() if k != "no_successful_target_edit")
    bars = [("Clean run: edit persisted", clean.get("read", 0), clean_total),
            ("Fault: edit silently undone", fault_read, len(shipped))]
    fig, ax = plt.subplots(figsize=(10, 2.8))
    for i, (label, k, n) in enumerate(bars):
        ax.barh(i, 100 * k / n, height=0.55, color=GRAY if i == 0 else ORANGE)
        ax.text(100 * k / n + 1.5, i, f"{k}/{n}", va="center", fontsize=12)
    ax.set_yticks(range(2), [b[0] for b in bars])
    ax.invert_yaxis()
    ax.set_xlim(0, 105)
    ax.set_xlabel("Episodes whose next touch of the file is a fresh Read (%)")
    finish(ax, "Claude Code notices the file changed and re-reads it",
           "Shipped Claude Code, first action on the edited file after the edit, 40 SWE-bench Pro tasks")
    fig.savefig(out / "coding_claude_rereads.png")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--coding", type=Path)
    parser.add_argument("--out", type=Path, default=ROOT / "slides/figures")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    retail_f1(args.out)
    noise_floor(args.out)
    if args.coding:
        coding_claude(args.coding, args.out)
        coding_cost(args.coding, args.out)
        if (args.coding / "recovery.csv").exists() and (args.coding / "clean_first_reaction.json").exists():
            coding_recovery(args.coding, args.out)
    print("wrote", sorted(p.name for p in args.out.glob("*.png")))


if __name__ == "__main__":
    main()
