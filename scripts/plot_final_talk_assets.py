"""Create slide exhibits from committed, frozen analysis tables."""

from collections import Counter, defaultdict
import json
from pathlib import Path
from statistics import mean

from scripts.analyze_stress_batch import ci
from scripts.plot_toolsandbox_assets import INK, LIGHT, MUTED, STYLE, csv_rows, save

from matplotlib import pyplot as plt


ANALYSIS = Path("planning/analysis")
SLIDES = Path("planning/presentation")
DEPENDENCY = STYLE["dependency"][1]
TURN_END = STYLE["hermes-reads"][1]


def slide(title, subtitle):
    fig = plt.figure(figsize=(12.8, 7.2), facecolor="white")
    fig.text(.08, .916, title, size=26, weight="bold", color=INK)
    fig.text(.08, .855, subtitle, size=13, color=MUTED)
    return fig


def timing():
    faulted = csv_rows(ANALYSIS / "TOOLSANDBOX_FRONTIER_RUNS.csv")
    clean = csv_rows(ANALYSIS / "TOOLSANDBOX_FRONTIER_CLEAN_RUNS.csv")
    pairs = defaultdict(dict)
    for row in clean:
        pairs[row["task"], row["seed"]][row["arm"]] = float(row["similarity"])
    differences = defaultdict(list)
    for (task, _), pair in pairs.items():
        differences[task].append(pair["dependency"] - pair["hermes-reads"])
    shift, low, high = [100 * value for value in ci(differences)]
    fig = slide("Reading before dispatch blocked calls on bad state",
                "ToolSandbox direct OpenAI pilots · 14 matched scenario strata")
    exposure = fig.add_axes([.08, .28, .52, .45])
    exposure.set_title("Bad prerequisite reached the dependent tool", loc="left", color=INK, pad=14, size=15)
    for index, (model, label) in enumerate((("gpt-4.1-mini", "GPT-4.1 mini"), ("gpt-6.2-astra", "GPT-6.2 Astra"))):
        y = 2 - 1.36 * index
        exposure.text(0, y + .4, label, color=INK, size=13, weight="bold")
        for offset, (arm, color) in enumerate((("hermes-reads", TURN_END), ("dependency", DEPENDENCY))):
            selected = [int(row["bad_dependency"]) for row in faulted if row["actor"] == model and row["arm"] == arm]
            value = 100 * mean(selected)
            level = y - .30 * offset
            exposure.barh(level, 100, color=LIGHT, height=.22)
            exposure.barh(level, value, color=color, height=.22)
            if not value:
                exposure.scatter(0, level, s=42, color=color, zorder=3, clip_on=False)
            exposure.text(value + (2 if value < 60 else -3), level, f"{sum(selected)}/{len(selected)}",
                          color=color if value < 60 else "white", weight="bold", size=12,
                          ha="left" if value < 60 else "right", va="center")
    exposure.set(xlim=(0, 105), ylim=(.1, 2.6), yticks=[])
    exposure.set_xticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
    exposure.tick_params(length=0, labelcolor=MUTED)
    for spine in exposure.spines.values():
        spine.set_visible(False)
    fig.text(.08, .19, "■  Turn-end with reads", color=TURN_END, size=12)
    fig.text(.275, .19, "■  Dependency timing", color=DEPENDENCY, size=12)
    inset = fig.add_axes([.69, .42, .235, .25])
    inset.set_title("Clean Astra similarity", loc="left", color=INK, pad=14, size=15)
    inset.axvline(0, color="#B6C4CA", lw=1)
    inset.errorbar(shift, .55, xerr=[[shift-low], [high-shift]], color=DEPENDENCY,
                   linewidth=3, marker="o", markersize=8, capsize=4)
    inset.set(xlim=(-4.4, 2), ylim=(0, 1), yticks=[])
    inset.set_xticks([-4, -2, 0, 2], ["−4", "−2", "0", "+2"])
    inset.tick_params(length=0, labelcolor=MUTED)
    for spine in inset.spines.values():
        spine.set_visible(False)
    inset.set_xlabel("Dependency minus turn-end (points)", color=MUTED, size=10)
    fig.text(.69, .32, f"{shift:+.2f} points  [{low:+.2f}, {high:+.2f}]", color=INK, size=13, weight="bold")
    fig.text(.69, .27, "Paired 95% interval · 28 pairs", color=MUTED, size=11)
    fig.text(.08, .085, "Exposure counts executed calls with a bad prerequisite. The native tool may still reject the call.",
             color=MUTED, size=11)
    save(fig, SLIDES, "frontier_timing_and_clean")


def retail_replay():
    transitions = csv_rows(ANALYSIS / "V4_CATALOG_GATE_TRANSITIONS.csv")
    native = [row for row in transitions if row["suite"] == "retail_native"
              and row["candidate_local"] != "no structured comparison"]
    fields = ("v2_comparator_shared", "v3", "candidate_local")
    colors = {"MATCH": DEPENDENCY, "MISMATCH": TURN_END, "UNKNOWN": "#AABAC2"}
    fig = slide("V3 over-abstained on retail writes",
                "191 first native checkpoints · same v3 dialogues and tool observations")
    ax = fig.add_axes([.22, .27, .70, .44])
    for pos, field in enumerate(fields):
        totals = Counter()
        for row in native:
            totals[row[field]] += int(row["count"])
        offset = 0
        for verdict, color in colors.items():
            count = totals[verdict]
            ax.barh(2-pos, count, left=offset, height=.38, color=color)
            ax.text(offset+count/2, 2-pos, str(count), va="center", ha="center", size=14, weight="bold",
                    color=INK if verdict == "UNKNOWN" else "white")
            offset += count
    ax.set(xlim=(0, 191), ylim=(-.48, 2.55), xticks=[])
    ax.set_yticks([2, 1, 0], ["Archived v2 comparator", "V3 recorded", "Frozen candidate replay"])
    ax.tick_params(length=0, labelcolor=INK, labelsize=11, pad=12)
    for spine in ax.spines.values():
        spine.set_visible(False)
    for i, (label, color) in enumerate(colors.items()):
        fig.text(.22 + .17*i, .205, "■  " + label, color=color if label != "UNKNOWN" else MUTED, size=12)
    fig.text(.08, .090, "The replay holds actor behavior fixed. Native reward comes from live runs.",
             color=MUTED, size=11)
    save(fig, SLIDES, "retail_verdict_replay")


def store_defect():
    evidence = json.loads((ANALYSIS / "V4_NATURAL_STORE_REWARD_CHECK.json").read_text())
    fig = slide("The store copied the last item’s metadata",
                "τ²-bench retail task 36 · price fields from the order read and each item’s catalog")
    x = [.08, .40, .64]
    for pos, name in zip(x, ["Persisted variant", "Price on order", "Own catalog price"]):
        fig.text(pos, .70, name, color=MUTED, size=14, weight="bold")
    for i, row in enumerate(evidence["persisted_and_catalog_rows"]):
        y = .60 - i * .119
        conflict = row["stored_price"] != row["catalog_price"]
        fig.text(x[0], y, row["name"], color=INK, size=17)
        fig.text(x[1], y, f"${row['stored_price']:.2f}", color=TURN_END if conflict else INK, size=19, weight="bold")
        fig.text(x[2], y, f"${row['catalog_price']:.2f}", color=INK, size=19)
    fig.text(.08, .173, "The camera and lamp also inherited the T-shirt’s options.", color=MUTED, size=13)
    fig.text(.08, .105, f"The run earned {evidence['saved_official_reward']:.1f}. The gold database contained the same defect.",
             color=INK, size=13, weight="bold")
    save(fig, SLIDES, "retail_natural_store_defect")


if __name__ == "__main__":
    timing()
    retail_replay()
    store_defect()
