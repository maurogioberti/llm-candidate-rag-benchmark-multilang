"""Draw the native, Qdrant and delta charts for both reference series.

Run from the repository root: python benchmarks/reference/generate_charts.py [output_dir]
Every number is computed from the CSV files next to this script.
"""
import csv
from collections import defaultdict
from pathlib import Path
from statistics import mean
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
STACKS = ("dotnet", "python")
LABELS = {"dotnet": ".NET", "python": "Python"}
COLORS = {"dotnet": "#257de0", "python": "#f47230"}
TEXT, MUTED, GRID = "#191919", "#666666", "#e5e5e5"
SERIES = {
    "historical-v2": "Historical evaluation v2 · pairwise judge score (0–10)",
    "december-14-pilot": "December 14 pilot · candidate selection score as served (0–10)",
}


def historical_v2():
    scores = defaultdict(dict)
    for row in csv.DictReader((HERE / "historical-v2.csv").open(encoding="utf-8")):
        scores[row["cell"]][row["question"]] = {s: float(row[f"{s}_score"]) for s in STACKS}
    return scores


def december_14_pilot():
    orders = defaultdict(list)
    for row in csv.DictReader((HERE / "december-14-pilot.csv").open(encoding="utf-8")):
        orders[row["cell"], row["question"], row["stack"]].append(float(row["decision"]))
    scores = defaultdict(lambda: defaultdict(dict))
    for (cell, question, stack), values in orders.items():
        if len(values) != 2:
            raise ValueError(f"Expected both call orders for {cell}/{question}/{stack}")
        scores[cell][question][stack] = mean(values)
    return scores


def summarize(cell):
    wins = {"dotnet": 0, "python": 0, "tie": 0}
    for pair in cell.values():
        d, p = pair["dotnet"], pair["python"]
        wins["tie" if d == p else "dotnet" if d > p else "python"] += 1
    return {"averages": {s: mean(pair[s] for pair in cell.values()) for s in STACKS}, **wins}


def style(ax, title, subtitle):
    ax.set_title(title, loc="left", fontsize=15, color=TEXT, pad=26, fontweight="bold")
    ax.text(0, 1.02, subtitle, transform=ax.transAxes, fontsize=10, color=MUTED)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(MUTED)
    ax.tick_params(colors=MUTED, length=0, labelsize=11)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def bars(ax, values, signed=False):
    positions = range(len(STACKS))
    heights = [values[s] for s in STACKS]
    ax.bar(positions, heights, width=0.5, color=[COLORS[s] for s in STACKS],
           edgecolor="white", linewidth=2)
    ax.set_xticks(list(positions), [LABELS[s] for s in STACKS])
    for x, value in zip(positions, heights):
        text = f"{value:+.2f}" if signed and value else f"{value:.2f}"
        offset = 0.15 if value >= 0 else -0.15
        ax.text(x, value + offset, text, ha="center", va="bottom" if value >= 0 else "top",
                fontsize=13, color=TEXT, fontweight="bold")


def draw(name, scores, out):
    native, qdrant = summarize(scores["native"]), summarize(scores["qdrant"])
    delta = {s: qdrant["averages"][s] - native["averages"][s] for s in STACKS}
    for cell, summary in (("native", native), ("qdrant", qdrant)):
        fig, ax = plt.subplots(figsize=(6.4, 4.2), dpi=200)
        bars(ax, summary["averages"])
        ax.set_ylim(0, 10)
        title = "Native Vector Storage Results" if cell == "native" else "Qdrant Vector Storage Results"
        style(ax, title, SERIES[name])
        ax.set_xlabel(f".NET wins {summary['dotnet']} · Python wins {summary['python']} · Ties {summary['tie']}",
                      color=MUTED, fontsize=10, labelpad=10)
        save(fig, out / f"{name}-{cell}")
    fig, ax = plt.subplots(figsize=(6.4, 4.2), dpi=200)
    bars(ax, delta, signed=True)
    limit = max(1.0, max(abs(v) for v in delta.values()) + 0.5)
    ax.set_ylim(-limit, limit)
    ax.axhline(0, color=MUTED, linewidth=1)
    style(ax, "Delta Score", f"{SERIES[name].split(' · ')[0]} · Qdrant average minus native average")
    ax.spines["bottom"].set_visible(False)
    save(fig, out / f"{name}-delta")
    return native, qdrant, delta


def save(fig, stem):
    fig.tight_layout()
    for suffix in (".png", ".svg"):
        fig.savefig(stem.with_suffix(suffix), facecolor="white")
    plt.close(fig)


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "charts"
    out.mkdir(parents=True, exist_ok=True)
    for name, load in (("historical-v2", historical_v2), ("december-14-pilot", december_14_pilot)):
        native, qdrant, delta = draw(name, load(), out)
        print(name)
        for cell, s in (("native", native), ("qdrant", qdrant)):
            print(f"  {cell}: .NET {s['averages']['dotnet']:.2f}, Python {s['averages']['python']:.2f}, "
                  f".NET wins {s['dotnet']}, Python wins {s['python']}, ties {s['tie']}")
        print("  delta: " + ", ".join(f"{LABELS[s]} {delta[s]:+.2f}" if delta[s] else f"{LABELS[s]} 0.00"
                                      for s in STACKS))
    print(f"Charts written to {out}")


if __name__ == "__main__":
    main()
