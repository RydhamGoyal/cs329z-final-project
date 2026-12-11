"""Figures for the final report.

Inputs are committed result files:
  final_report/data/main_arms.csv      (python -m scripts.report_numbers --out final_report/data)
  outputs/coding_analysis/main/arms.csv (coding/analyze_main.py)
ToolSandbox counts are from docs/results/tables/retail_main_presentation_evidence.json and
docs/results/toolsandbox_direct_api.md.

    python final_report/scripts/make_figures.py
"""
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parent
OUT = HERE / "figures"
OUT.mkdir(exist_ok=True)

BLUE, ORANGE, GRAY = "#2F6FDB", "#E8692D", "#9AA3AF"
TEXT, TEXT2, GRID = "#1a1a1a", "#555555", "#e4e4e4"
plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Times New Roman", "Times", "STIX Two Text", "DejaVu Serif"],
    "mathtext.fontset": "stix", "font.size": 8.5, "axes.titlesize": 9, "axes.labelsize": 8.5,
    "xtick.labelsize": 8, "ytick.labelsize": 8.5, "axes.edgecolor": "#bbbbbb",
    "axes.labelcolor": TEXT2, "xtick.color": TEXT2, "ytick.color": TEXT,
    "axes.spines.top": False, "axes.spines.right": False, "pdf.fonttype": 42,
    "savefig.bbox": "tight", "savefig.pad_inches": 0.02,
})

ARM_LABELS = {
    "none": "No oversight", "auto": "Auto-mode-style preflight", "shepherd": "Shepherd-style supervisor",
    "shepherd-reads": "Shepherd-style, may read", "hermes": "Hermes-style turn-end nudge",
    "hermes-reads": "Hermes-style + state check", "every-write": "Check after every write",
    "dependency": "Check at dependencies (ours)",
}
ORDER = ["none", "auto", "shepherd", "shepherd-reads", "hermes", "hermes-reads", "every-write", "dependency"]
READING = {"hermes-reads", "every-write", "dependency"}


def grid(ax, axis="x"):
    ax.grid(axis=axis, color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)


def retail():
    rows = list(csv.DictReader(open(HERE / "data/main_arms.csv")))
    cell = {(r["suite"], r["arm"], r["metric"]): r for r in rows}
    fig, axes = plt.subplots(1, 2, figsize=(5.5, 2.35), sharey=True, gridspec_kw={"wspace": 0.08})
    for ax, suite, title in ((axes[0], "F1", "(a) Silent wrong write (F1)"),
                             (axes[1], "F3", "(b) Timeout without commit (F3)")):
        for i, arm in enumerate(ORDER[::-1]):
            r = cell[(suite, arm, "bad")]
            n, k = int(r["n"]), int(float(r["sum"]))
            lo, hi = float(r["ci_lo"]) * n, float(r["ci_hi"]) * n
            color = BLUE if arm in READING else ORANGE
            ax.barh(i, k, height=0.62, color=color, zorder=2)
            ax.plot([lo, hi], [i, i], color=TEXT, linewidth=0.8, zorder=3)
            ax.text(hi + 1.2, i, str(k), va="center", fontsize=8, color=TEXT)
        ax.set_xlim(0, 62)
        ax.set_xticks([0, 15, 31, 46, 62])
        ax.set_title(title, loc="left", color=TEXT)
        ax.set_xlabel("Bad outcomes out of 62 runs")
        grid(ax)
    axes[0].set_yticks(range(len(ORDER)), [ARM_LABELS[a] for a in ORDER[::-1]])
    axes[0].tick_params(axis="y", length=0)
    handles = [plt.Rectangle((0, 0), 1, 1, color=ORANGE), plt.Rectangle((0, 0), 1, 1, color=BLUE)]
    fig.legend(handles, ["Relies on the tool's report", "Harness reads the store"], loc="lower center",
               ncol=2, frameon=False, bbox_to_anchor=(0.55, -0.2), fontsize=8)
    fig.savefig(OUT / "retail_faults.pdf")
    plt.close(fig)


def coding():
    rows = list(csv.DictReader(open(ROOT / "outputs/coding_analysis/main/arms.csv")))
    cell = {(r["harness"], r["model"], r["arm"], r["cond"]): r for r in rows}
    groups = [("cc", "luna", "shipped", "Claude Code, shipped"), ("cc", "luna", "loop", "Claude Code, my hooks"),
              ("cc", "luna", "every", "Claude Code, tests every edit"),
              ("codex", "luna", "shipped", "Codex Luna, shipped"), ("codex", "luna", "loop", "Codex Luna, my hooks"),
              ("codex", "sol", "shipped", "Codex Sol, shipped"), ("codex", "sol", "loop", "Codex Sol, my hooks")]
    fig, ax = plt.subplots(figsize=(2.75, 2.35))
    for i, (h, m, a, label) in enumerate(groups[::-1]):
        clean = int(cell[(h, m, a, "clean")]["pass"])
        fault = int(cell[(h, m, a, "f1")]["pass"])
        ax.plot([clean, fault], [i + 0.14, i - 0.14], color=GRID, linewidth=0, zorder=1)
        ax.scatter([clean], [i + 0.14], s=26, color=GRAY, zorder=3, label="No fault" if i == 0 else None)
        ax.scatter([fault], [i - 0.14], s=26, facecolor="white", edgecolor=ORANGE, linewidth=1.4, zorder=4,
                   label="With the fault" if i == 0 else None)
        ax.text(40.6, i, f"{clean} / {fault}", va="center", fontsize=7.5, color=TEXT2)
    ax.set_yticks(range(len(groups)), [g[3] for g in groups[::-1]])
    ax.tick_params(axis="y", length=0)
    ax.set_xlim(34, 40.3)
    ax.set_xticks([34, 36, 38, 40])
    ax.set_xlabel("Tasks passed out of 40")
    ax.axhline(3.5, color="#cccccc", linewidth=0.6)
    grid(ax)
    ax.legend(loc="lower center", bbox_to_anchor=(0.3, -0.42), ncol=2, frameon=False, fontsize=7.5,
              handletextpad=0.2)
    fig.savefig(OUT / "coding_pass.pdf")
    plt.close(fig)


def timing():
    rows = list(csv.DictReader(open(ROOT / "outputs/coding_analysis/main/arms.csv")))
    cell = {(r["harness"], r["model"], r["arm"], r["cond"]): r for r in rows}
    fig, axes = plt.subplots(1, 2, figsize=(5.5, 1.55), gridspec_kw={"wspace": 0.9, "width_ratios": [1.15, 1]})
    ax = axes[0]
    blocks = [("GPT-4.1 mini (224)", 0, 191, 224), ("GPT-4.1 mini, direct (28)", 0, 26, 28),
              ("GPT-6.2 Astra, direct (28)", 0, 20, 28)]
    labels = []
    for i, (name, before, end, n) in enumerate(blocks[::-1]):
        y = i * 1.0
        ax.barh(y + 0.19, end / n * 100, height=0.34, color=ORANGE, zorder=2)
        ax.barh(y - 0.19, max(before / n * 100, 0.4), height=0.34, color=BLUE, zorder=2)
        ax.text(end / n * 100 + 2, y + 0.19, f"{end}/{n}", va="center", fontsize=7.5)
        ax.text(3, y - 0.19, f"{before}/{n}", va="center", fontsize=7.5)
        labels.append(name)
    ax.set_yticks(range(len(blocks)), labels)
    ax.tick_params(axis="y", length=0)
    ax.set_xlim(0, 100)
    ax.set_xlabel("% of faulted runs where the dependent\ncall ran on a bad prerequisite")
    ax.set_title("(a) ToolSandbox: when the read runs", loc="left", color=TEXT)
    grid(ax)
    handles = [plt.Rectangle((0, 0), 1, 1, color=BLUE), plt.Rectangle((0, 0), 1, 1, color=ORANGE)]
    ax.legend(handles, ["Before the dependent call", "At turn end"], frameon=False, fontsize=7,
              loc="upper center", bbox_to_anchor=(0.35, -0.55), ncol=2)
    ax = axes[1]
    arms = [("loop", "At stop (ours)"), ("every", "After every edit")]
    for i, (arm, label) in enumerate(arms[::-1]):
        runs = (int(cell[("cc", "luna", arm, "clean")]["test_runs"]) + int(cell[("cc", "luna", arm, "f1")]["test_runs"])) / 80
        passed = int(cell[("cc", "luna", arm, "clean")]["pass"]) + int(cell[("cc", "luna", arm, "f1")]["pass"])
        ax.barh(i, runs, height=0.5, color=BLUE if arm == "loop" else GRAY, zorder=2)
        ax.text(runs + 0.1, i, f"{runs:.1f} runs, {passed}/80 passed", va="center", fontsize=7.5)
    ax.set_yticks(range(len(arms)), [a[1] for a in arms[::-1]])
    ax.tick_params(axis="y", length=0)
    ax.set_xlim(0, 8.5)
    ax.set_xlabel("Test runs per episode")
    ax.set_title("(b) Claude Code: when tests run", loc="left", color=TEXT)
    grid(ax)
    fig.savefig(OUT / "timing.pdf")
    plt.close(fig)


if __name__ == "__main__":
    retail()
    coding()
    timing()
    print("wrote", sorted(p.name for p in OUT.iterdir()))
