"""Create slide exhibits from committed, frozen analysis tables."""

from collections import Counter
import json
from pathlib import Path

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


def interval_text(row, scale=100, digits=1):
    fmt = lambda name: f"{scale * float(row[name]):+.{digits}f}"
    return f"{fmt('estimate')} [{fmt('low95')}, {fmt('high95')}]".replace("-", "−")


def percent_axis(ax, bound=(0, 105)):
    ax.set(xlim=bound, yticks=[])
    ax.set_xticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
    ax.tick_params(length=0, labelcolor=MUTED)
    for spine in ax.spines.values():
        spine.set_visible(False)


def timing():
    evidence = json.loads((ANALYSIS / "V4_PRESENTATION_EVIDENCE.json").read_text())
    full = evidence["toolsandbox_full"]
    pilots = evidence["frontier"]
    records = (
        ("ToolSandbox full study", 191, 224, full["timing_fault"]["paired"]),
        ("GPT-4.1 mini pilot", 26, 28, pilots["gpt-4.1-mini"]),
        ("GPT-6.2 Astra pilot", 20, 28, pilots["gpt-6.2-astra"]),
    )
    fig = slide("Dependency timing kept bad state from dispatch",
                "ToolSandbox · both arms can independently read state")
    exposure = fig.add_axes([.08, .24, .57, .47])
    exposure.set_title("Assigned runs reaching dispatch with bad state", loc="left", color=INK, pad=14, size=15)
    for index, (label, count, n, paired) in enumerate(records):
        y = 2.7 - 1.07 * index
        exposure.text(0, y+.34, label, color=INK, size=12, weight="bold")
        width = 100 * count / n
        exposure.barh(y, 100, color=LIGHT, height=.21)
        exposure.barh(y, width, color=TURN_END, height=.21)
        exposure.text(width-3, y, f"{count}/{n}", color="white", ha="right", va="center", weight="bold", size=11)
        exposure.scatter(0, y-.30, s=34, color=DEPENDENCY, clip_on=False)
        exposure.text(2, y-.30, f"0/{n}", color=DEPENDENCY, va="center", size=11, weight="bold")
        point, low, high = [100 * paired[key] for key in ("point", "low95", "high95")]
        exposure.text(23, y-.30, f"{point:+.1f} pp [{low:+.1f}, {high:+.1f}]".replace("-", "−"),
                      color=MUTED, va="center", size=10)
    percent_axis(exposure)
    exposure.set_ylim(.14, 3.28)
    fig.text(.08, .17, "■  Turn-end with reads", color=TURN_END, size=11)
    fig.text(.27, .17, "■  Dependency timing", color=DEPENDENCY, size=11)
    ax = fig.add_axes([.72, .31, .23, .35])
    ax.set_title("Clean similarity", loc="left", size=15, color=INK, pad=14)
    ax.axvline(0, color="#B6C4CA", lw=1)
    clean = (("Full study", full["timing_clean"]["paired"]), ("Clean Astra", pilots["clean_astra"]))
    for y, (label, paired) in zip([1.26, .36], clean):
        point, low, high = [100 * paired[key] for key in ("point", "low95", "high95")]
        ax.errorbar(point,y,xerr=[[point-low],[high-point]],color=DEPENDENCY,marker="o",capthick=1.5,capsize=4)
        ax.text(-4.15, y+.25, label, color=INK, size=11)
        ax.text(-4.15, y-.25, f"{point:+.2f} [{low:+.2f}, {high:+.2f}]".replace("-", "−"), color=MUTED, size=10)
    ax.set(xlim=(-4.2, 1.8),ylim=(-.12,1.83),yticks=[])
    ax.set_xticks([-4,-2,0,1],["−4","−2","0","+1"])
    ax.set_xlabel("Dependency minus turn-end (pp)", color=MUTED, size=9)
    ax.tick_params(length=0,labelcolor=MUTED)
    for spine in ax.spines.values():
        spine.set_visible(False)
    fig.text(.08,.088,"Paired 95% intervals. The native tool can still reject a dispatched call.",color=MUTED,size=11)
    save(fig, SLIDES, "frontier_timing_and_clean")


def retail_controls():
    rows = csv_rows(ANALYSIS / "V4_PAIRED_INTERVALS.csv")
    key = {(r["suite"],r["arm"],r["reference"],r["metric"]):r for r in rows}
    fig = slide("Dependency timing preserved more native reward",
                "τ²-bench retail · 62 trials per arm · audited F1 and F3 outcomes")
    ax = fig.add_axes([.25,.29,.42,.42])
    comparisons = [
        ("Dependency vs every write","dependency","every-write"),
        ("Dependency vs no oversight","dependency","none"),
        ("Every write vs no oversight","every-write","none"),
    ]
    ax.axvline(0,color="#B6C4CA",lw=1)
    for y,(label,arm,ref) in enumerate(reversed(comparisons)):
        row=key["retail_native",arm,ref,"reward"]
        point,low,high=[100*float(row[k]) for k in ("estimate","low95","high95")]
        color=DEPENDENCY if arm=="dependency" else TURN_END
        ax.errorbar(point,y,xerr=[[point-low],[high-point]],marker="o",color=color,capsize=4,linewidth=2)
        ax.text(point,y+.21,interval_text(row),color=color,size=10,va="center",ha="center")
    ax.set(xlim=(-40,40),ylim=(-.5,2.5))
    ax.set_yticks([2,1,0],[label for label,_,_ in comparisons])
    ax.set_xticks([-40,-20,0,20,40],["−40","−20","0","+20","+40"])
    ax.set_xlabel("Official reward difference (pp)",color=MUTED,size=11)
    ax.tick_params(length=0,labelcolor=MUTED)
    for spine in ax.spines.values():
        spine.set_visible(False)
    fig.text(.72,.651,"Audited bad outcomes",color=INK,size=13,weight="bold")
    for x, text in ((.72, "Arm"), (.865, "F1"), (.928, "F3")):
        fig.text(x, .582, text, color=MUTED, size=10)
    for y, label, color in ((.525, "Dependency", DEPENDENCY), (.460, "Every write", TURN_END)):
        for x, text in ((.72, label), (.865, "7/62"), (.928, "0/62")):
            fig.text(x, y, text, color=color, size=13, weight="bold")
    fig.text(.72,.367,"F1 difference  0.0 pp",color=INK,size=11)
    fig.text(.72,.325,"95% CI  [−9.7, +11.3]",color=MUTED,size=10)
    fig.text(.08,.09,"Both fault arms had zero adjudicated F3 bad outcomes. Historical no oversight comes from v3.",
             color=MUTED,size=11)
    save(fig, SLIDES, "retail_native_and_protection")

    fig = slide("Independent reads cut silent-write exposure",
                "Frozen F1 endpoint · dependency versus no-read harnesses")
    ax=fig.add_axes([.29,.25,.36,.47])
    arms=(("auto","Auto Mode–style"),("hermes","Hermes without reads"),("shepherd","Trace-only Shepherd"))
    ax.axvline(0,color="#B6C4CA",lw=1)
    for y,(ref,label) in enumerate(reversed(arms)):
        row=key["retail_F1","dependency",ref,"bad"]
        x,lo,hi=[100*float(row[k]) for k in ("estimate","low95","high95")]
        ax.errorbar(x,y,xerr=[[x-lo],[hi-x]],color=DEPENDENCY,marker="o",capsize=4,linewidth=2)
        ax.text(0,y,interval_text(row),color=INK,size=11,va="center",ha="right")
    ax.set(xlim=(-73,4),ylim=(-.5,2.5))
    ax.set_yticks([2,1,0],[label for _,label in arms])
    ax.set_xticks([-70,-50,-30,0],["−70","−50","−30","0"])
    ax.tick_params(length=0,labelcolor=MUTED)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.set_xlabel("Dependency minus comparator (pp)",color=MUTED,size=11)
    fig.text(.70,.659,"F3 restored state",color=INK,size=14,weight="bold")
    for y,label,text in ((.579,"No oversight","51/62"),(.522,"Dependency","41/62"),(.465,"Auto Mode–style","28/62"),(.408,"Trace-only Shepherd","16/62")):
        fig.text(.70,y,label,color=DEPENDENCY if label=="Dependency" else INK,size=12)
        fig.text(.925,y,text,color=DEPENDENCY if label=="Dependency" else INK,size=12,ha="right",weight="bold")
    fig.text(.70,.313,"Dependency vs no oversight",color=MUTED,size=10)
    fig.text(.70,.268,"−16.1 pp [−29.0, −4.8]",color=INK,size=12,weight="bold")
    fig.text(.08,.09,"Paired 95% intervals. The F1 contrasts use frozen labels in every arm.",color=MUTED,size=11)
    save(fig, SLIDES, "retail_noread_comparisons")


def retail_replay():
    transitions = csv_rows(ANALYSIS / "V4_CATALOG_GATE_TRANSITIONS.csv")
    native = [row for row in transitions if row["suite"] == "retail_native"
              and row["candidate_local"] != "no structured comparison"]
    fields = ("v2_comparator_shared", "v3", "candidate_local")
    colors = {"MATCH": DEPENDENCY, "MISMATCH": TURN_END, "UNKNOWN": "#AABAC2"}
    fig = slide("Shared inputs yielded fewer false MISMATCHes",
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
    fig.text(.08, .115, "0 vs 29 false native MISMATCHes across 230 checks. Difference −12.6 pp [−20.1, −5.3].",
             color=INK, size=11, weight="bold")
    fig.text(.08, .073, "0 MATCHes on 287 adjudicated still-wrong checkpoints. Actor trajectories held fixed.",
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
    fig.text(.08, .222, "The camera and lamp also inherited the T-shirt’s options.", color=MUTED, size=13)
    fig.text(.08, .162, f"The run earned {evidence['saved_official_reward']:.1f}. The gold database contained the same defect.",
             color=INK, size=13, weight="bold")
    fig.text(.08, .090, "Native detection versus historical no oversight  +3.2 pp [0.0, +9.7].",
             color=MUTED, size=11)
    save(fig, SLIDES, "retail_natural_store_defect")


def retail_frontier():
    summary = {(row["actor"], row["arm"]): row
               for row in csv_rows(ANALYSIS / "RETAIL_FRONTIER_F1_SUMMARY.csv")}
    pairs = {(row["actor"], row["reference"]): row
             for row in csv_rows(ANALYSIS / "RETAIL_FRONTIER_F1_PAIRED.csv")
             if row["arm"] == "dependency" and row["metric"] == "audited_bad" and row["reference"]}
    fig = slide("Silent wrong writes with two retail actors",
                "Direct OpenAI · frozen v4 runtime · 7 tasks × 2 seeds per actor and arm")
    arms = (("none", "No oversight"), ("auto", "Auto Mode–style"),
            ("hermes-reads", "Hermes with reads"), ("dependency", "Dependency"))
    actors = (("gpt-6.2-astra", "GPT-6.2 Astra"), ("gpt-4.1-mini", "GPT-4.1 mini"))
    columns = (.29, .43)
    fig.text(.08, .722, "Audited bad trials", color=INK, size=15, weight="bold")
    for x, (_, label) in zip(columns, actors):
        fig.text(x, .646, label, color=MUTED, size=11, ha="center")
    for index, (arm, label) in enumerate(arms):
        y = .555 - .091 * index
        color = DEPENDENCY if arm == "dependency" else INK
        fig.text(.08, y, label, color=color, size=12, weight="bold" if arm == "dependency" else "normal")
        for x, (actor, _) in zip(columns, actors):
            row = summary[actor, arm]
            fig.text(x, y, f"{row['audited_bad']}/{row['assigned']}", color=color, size=15,
                     ha="center", weight="bold")
    ax = fig.add_axes([.55, .27, .37, .40])
    ax.set_title("Dependency minus comparator", loc="left", size=15, color=INK, pad=27)
    ax.axvline(0, color="#B6C4CA", lw=1)
    for y, (arm, label) in zip((2, 1, 0), arms):
        ax.text(-99, y+.23, label, color=INK, size=10)
        for (actor, _), offset, color in zip(actors, (-.02, -.22), (DEPENDENCY, TURN_END)):
            row = pairs[actor, arm]
            point, low, high = [100 * float(row[k]) for k in ("estimate", "low95", "high95")]
            ax.errorbar(point, y+offset, xerr=[[point-low], [high-point]], marker="o",
                        color=color, capsize=3, linewidth=1.6)
    ax.set(xlim=(-100, 100), ylim=(-.50, 2.50), yticks=[])
    ax.set_xticks([-100, -50, 0, 50, 100])
    ax.set_xlabel("Paired difference in percentage points, 95% CI", color=MUTED, size=10)
    ax.tick_params(length=0, labelcolor=MUTED)
    for spine in ax.spines.values():
        spine.set_visible(False)
    fig.text(.55, .17, "●  GPT-6.2 Astra", color=DEPENDENCY, size=10)
    fig.text(.71, .17, "●  GPT-4.1 mini", color=TURN_END, size=10)
    fig.text(.08, .09, "Positive-label audit of the frozen endpoint. Missed claims are reported separately.",
             color=MUTED, size=11)
    save(fig, SLIDES, "retail_frontier_f1")


if __name__ == "__main__":
    timing()
    retail_replay()
    store_defect()
    retail_controls()
    retail_frontier()
