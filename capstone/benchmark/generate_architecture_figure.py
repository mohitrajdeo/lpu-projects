"""Create the scope-explicit system and evaluation diagram used in the paper."""

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch


OUT = Path(__file__).resolve().parents[1] / "paper" / "figures" / "fig1_architecture.png"


def box(ax, x, y, w, h, text, *, edge="#345b8c", face="#f4f7fb", dashed=False,
        fontsize=10, linewidth=1.5):
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.02,rounding_size=0.04",
        linewidth=linewidth,
        edgecolor=edge,
        facecolor=face,
        linestyle="--" if dashed else "-",
    )
    ax.add_patch(patch)
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
            fontsize=fontsize, color="#1f2937", wrap=True)


def arrow(ax, x1, y1, x2, y2, *, color="#53657d", style="-", lw=1.5):
    ax.add_patch(FancyArrowPatch(
        (x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=13,
        linewidth=lw, linestyle=style, color=color,
    ))


def main():
    fig, ax = plt.subplots(figsize=(12, 4.35), dpi=300)
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 4.35)
    ax.axis("off")

    ax.text(0.08, 4.12, "Prototype architecture", fontsize=12, weight="bold",
            color="#26364a", va="center")
    ax.text(11.92, 4.12, "Gray dashed = not evaluated in E1/E2", fontsize=8.5,
            color="#586579", ha="right", va="center")

    y, h = 3.15, 0.66
    xs = [0.10, 2.08, 4.06, 6.04, 8.02, 10.0]
    ws = [1.60, 1.60, 1.60, 1.60, 1.60, 1.82]
    labels = [
        "Telemetry\n(metrics)",
        "Hybrid detector\n(z-score + IF + rules)",
        "Triage\n(deduplicate/group)",
        "Incident retrieval\n(postmortems)",
        "Action planner\n(bounded choices)",
        "Actuator +\nverification probe",
    ]
    box(ax, xs[0], y, ws[0], h, labels[0], face="#e8f0fb")
    box(ax, xs[1], y, ws[1], h, labels[1], edge="#215ca3", face="#e8f0fb")
    for i in range(2, 6):
        box(ax, xs[i], y, ws[i], h, labels[i], edge="#828b98", face="#f6f7f9", dashed=True)
    for i in range(5):
        arrow(ax, xs[i] + ws[i] + 0.02, y + h / 2,
              xs[i + 1] - 0.02, y + h / 2,
              color="#8a94a3" if i >= 1 else "#345b8c",
              style="--" if i >= 1 else "-")

    ax.plot([0.08, 11.92], [2.75, 2.75], color="#d7dce3", linewidth=0.9)
    ax.text(0.08, 2.48, "Measured in E1/E2", fontsize=12, weight="bold",
            color="#26364a", va="center")

    y, h = 1.40, 0.76
    x1, w1 = 0.25, 3.10
    x2, w2 = 4.12, 2.15
    x3, w3 = 7.00, 2.05
    x4, w4 = 9.72, 2.00
    box(ax, x1, y, w1, h, "Separate mock replicas\nmatched initialization seeds", edge="#2468a6", face="#e8f0fb")
    box(ax, x2, y, w2, h, "Static policy\nor hybrid detector", edge="#2468a6", face="#e8f0fb")
    box(ax, x3, y, w3, h, "Scenario-assigned\nmock actuator", edge="#2468a6", face="#e8f0fb")
    box(ax, x4, y, w4, h, "Immediate fault clear;\n3 healthy samples", edge="#a14f19", face="#fff2e8")
    arrow(ax, x1 + w1 + 0.04, y + h / 2, x2 - 0.04, y + h / 2, color="#2468a6")
    arrow(ax, x2 + w2 + 0.04, y + h / 2, x3 - 0.04, y + h / 2, color="#2468a6")
    arrow(ax, x3 + w3 + 0.04, y + h / 2, x4 - 0.04, y + h / 2, color="#2468a6")
    ax.text(6.0, 0.75,
            "Same scenario-to-action mapping; trajectories may diverge after actuation.\n"
            "Post-action timing is mechanically tied to alert time; it is not service-recovery evidence.",
            ha="center", va="center", fontsize=9, color="#374151")

    fig.savefig(OUT, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(OUT)


if __name__ == "__main__":
    main()
