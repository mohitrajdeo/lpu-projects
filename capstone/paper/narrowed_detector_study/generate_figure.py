"""Generate the paper's recall--false-positive-rate plot from the frozen JSON."""

import json
from pathlib import Path

import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "reproduction" / "validation_only_calibration_results.json"
OUTPUT = ROOT / "figures" / "recall_fpr_tradeoff.png"


def main():
    data = json.loads(RESULTS.read_text(encoding="utf-8"))
    summary = data["frozen"]["summary"]
    policies = [
        ("static_baseline", "Static", "#4263eb"),
        ("uncalibrated_hybrid", "Uncalibrated hybrid", "#e67700"),
        ("c_z4.0_c0.01", "Calibrated hybrid", "#2b8a3e"),
    ]

    fig, ax = plt.subplots(figsize=(3.55, 2.65), constrained_layout=True)
    for key, label, color in policies:
        metrics = summary[key]
        x = metrics["false_alarm_rate_pct"]
        y = metrics["recall_pct"]
        ax.errorbar(
            x["mean"], y["mean"],
            xerr=x["sample_sd"], yerr=y["sample_sd"],
            fmt="o", ms=5, capsize=3, lw=1.1, color=color, label=label,
        )

    ax.annotate("Static", (0, 57.06), xytext=(4, 52), textcoords="data", fontsize=8)
    ax.annotate("Uncalibrated", (53.19, 95.06), xytext=(-60, -17),
                textcoords="offset points", fontsize=8)
    ax.annotate("Calibrated", (36.04, 93.21), xytext=(-52, -19),
                textcoords="offset points", fontsize=8)
    ax.set_xlim(-5, 65)
    ax.set_ylim(48, 101)
    ax.set_xlabel("False-positive rate (%)")
    ax.set_ylabel("Recall (%)")
    ax.grid(True, linestyle=":", linewidth=0.6, alpha=0.7)
    ax.tick_params(labelsize=8)
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(OUTPUT, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(OUTPUT)


if __name__ == "__main__":
    main()
