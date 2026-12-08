"""Generate slide-ready timing figures from the corrected v2 data and real trace pair."""

import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch


INK, MUTED, LIGHT = "#142739", "#445769", "#EEF3F5"
STYLE = {"hermes-reads": ("Hermes-style turn-end", "#A2542A"),
         "dependency": ("Dependency checkpoint", "#097C79")}
SCENARIO = "send_message_with_contact_content_cellular_off"


def csv_rows(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def save(fig, output, name):
    for extension in ("png", "pdf"):
        fig.savefig(output / f"{name}.{extension}", dpi=200, facecolor="white")
    plt.close(fig)


def result_figure(results, intervals, output):
    faults = {row["arm"]: row for row in results if row["suite"] == "timing_fault"}
    clean = {row["arm"]: row for row in results if row["suite"] == "timing_clean"}
    interval = next(row for row in intervals if row["suite"] == "timing_clean" and row["metric"] == "reward"
                    and row["arm"] == "hermes-reads" and row["relative_to"] == "dependency")
    fig, axes = plt.subplots(1, 2, figsize=(12.8, 7.2), gridspec_kw={"width_ratios": [1.1, 1]})
    fig.subplots_adjust(left=.08, right=.94, top=.69, bottom=.28, wspace=.34)
    fig.text(.08, .916, "A pre-tool check stopped bad prerequisites", fontsize=28, color=INK, weight="bold")
    fig.text(.08, .863, "ToolSandbox · matched prerequisite faults and clean runs", fontsize=14, color=MUTED)

    for ax, rows, field, title in (
        (axes[0], faults, "bad_dependencies", "Bad prerequisite reached the next tool"),
        (axes[1], clean, "benchmark_reward", "Clean-task benchmark similarity"),
    ):
        ax.set_title(title, loc="left", color=INK, pad=19, fontsize=14, weight="bold")
        for y, arm in enumerate(STYLE):
            row = rows[arm]
            count = int(row["paired_runs"])
            name, color = STYLE[arm]
            value = float(row[field]) if field == "benchmark_reward" else int(row[field]) / count
            ax.text(0, y + .33, name, color=INK, fontsize=12, va="center")
            ax.barh(y, 100, height=.25, color=LIGHT)
            ax.barh(y, value * 100, height=.25, color=color)
            label = f"{value:.1%}" if field == "benchmark_reward" else f"{int(row[field])}/{count}  ({value:.1%})"
            position, ink = (value * 100 - 2, "white") if value >= .8 else (98, INK)
            ax.text(position, y, label, ha="right", va="center", color=ink, fontsize=12, weight="bold")
        ax.invert_yaxis()
        ax.set(xlim=(0, 105), ylim=(1.55, -.62))
        ax.set_xticks([0, 50, 100], labels=["0%", "50%", "100%"], color=MUTED)
        ax.set_yticks([])
        ax.tick_params(axis="x", length=0)
        for spine in ax.spines.values():
            spine.set_visible(False)

    price = [float(faults[arm]["mean_cost_usd"]) for arm in STYLE]
    lo, hi = -100 * float(interval["hi95"]), -100 * float(interval["lo95"])
    fig.text(.08, .174, f"Fault-run deployment cost (USD)  {price[0]:.5f} turn-end · {price[1]:.5f} dependency",
             fontsize=12, color=MUTED)
    fig.text(.08, .125, f"Clean similarity difference  {-100*float(interval['estimate']):+.2f} pp (paired 95% CI {lo:+.2f} to {hi:+.2f} pp)",
             fontsize=12, color=MUTED)
    fig.text(.08, .077, "224 assigned runs per arm per condition · 192 dependency and 191 turn-end faults triggered",
             fontsize=11, color=MUTED)
    save(fig, output, "toolsandbox_timing_comparison")


def trace_figure(root, output):
    pair = {arm: json.loads((root / "runs" / f"timing_fault__{SCENARIO}__42__F1__{arm}.json").read_text())
            for arm in STYLE}
    assert all(row["fault_triggered"] and row["dependencies"][0]["bad_state"] for row in pair.values())
    assert pair["hermes-reads"]["dependencies"][0]["executed"]
    assert not pair["dependency"]["dependencies"][0]["executed"]
    assert all(row["dependencies"][-1]["executed"] and not row["dependencies"][-1]["bad_state"]
               for row in pair.values())
    fig, ax = plt.subplots(figsize=(12.8, 7.2))
    fig.subplots_adjust(left=.07, right=.96, top=.86, bottom=.13)
    ax.set(xlim=(0, 1), ylim=(0, 1))
    ax.axis("off")
    fig.text(.07, .925, "The same wrong setting reaches different checkpoints", color=INK, fontsize=26, weight="bold")
    fig.text(.07, .876, "ToolSandbox · send a message with cellular service initially off · seed 42", color=MUTED, fontsize=13)
    rows = {
        "hermes-reads": [
            ("Enable acknowledged", "Stored cellular is OFF"),
            ("Send reaches tool", "Native tool rejects it"),
            ("Actor reads OFF", "Then enables cellular"),
            ("Send succeeds", "Turn can now finalize"),
        ],
        "dependency": [
            ("Enable acknowledged", "Stored cellular is OFF"),
            ("Read detects OFF", "Controller holds send"),
            ("Actor repairs setting", "Ordinary read shows ON"),
            ("Send succeeds", "Correct state observed"),
        ],
    }
    for index, (arm, (label, color)) in enumerate(STYLE.items()):
        y = .63 - index * .42
        ax.text(0, y+.28, label, color=color, fontsize=16, weight="bold")
        for step, (title, description) in enumerate(rows[arm]):
            x = step * .255
            ax.add_patch(FancyBboxPatch(
                (x, y), .225, .22, boxstyle="round,pad=0.01,rounding_size=0.012",
                linewidth=1.4, clip_on=False, edgecolor=color if step == 1 else LIGHT,
                facecolor="#FBF0E9" if arm == "hermes-reads" and step == 1
                else "#DEF3EE" if step == 1 else LIGHT,
            ))
            ax.text(x+.015, y+.143, title, fontsize=12, weight="bold", color=INK)
            ax.text(x+.015, y+.073, description, fontsize=10, color=MUTED)
            if step < len(rows[arm])-1:
                ax.annotate("", xy=(x+.247, y+.109), xytext=(x+.236, y+.109),
                            arrowprops={"arrowstyle": "->", "color": MUTED, "lw": 1.5})
    fig.text(.07, .12, "Both actors made an initial failed send while starting OFF. The steps shown begin at the injected write.",
             color=MUTED, fontsize=11)
    fig.text(.07, .075, f"Controller commit {pair['dependency']['code_commit'][:7]} · ordinary benchmark tools and saved receipts",
             color=MUTED, fontsize=10)
    save(fig, output, "toolsandbox_dependency_trace")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=Path("outputs/stress_batch_v2"))
    parser.add_argument("--out", type=Path, default=Path("planning/presentation"))
    args = parser.parse_args()
    analysis = args.runs / "analysis"
    args.out.mkdir(parents=True, exist_ok=True)
    result_figure(csv_rows(analysis / "matched_summary.csv"), csv_rows(analysis / "paired_intervals.csv"), args.out)
    trace_figure(args.runs, args.out)


if __name__ == "__main__":
    main()
