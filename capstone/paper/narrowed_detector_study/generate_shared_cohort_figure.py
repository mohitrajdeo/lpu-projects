"""Plot recall against false-positive rate for the 100-seed replication cohort."""

import json
from pathlib import Path

import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "reproduction" / "extended_seed_replication_202_301_results.json"
OUTPUT = ROOT / "figures" / "shared_cohort_tradeoff.png"

POLICIES = {
    "static": ("Static", "#4263eb"),
    "uncalibrated_hybrid": ("Uncal.", "#e67700"),
    "calibrated_hybrid": ("Cal.", "#2b8a3e"),
    "ewma": ("EWMA", "#0b7285"),
    "cusum": ("CUSUM", "#7048e8"),
    "standalone_iforest": ("IF", "#c2255c"),
}


def main() -> None:
    data = json.loads(RESULTS.read_text(encoding="utf-8"))
    summary = {key: value["point_metrics"] for key, value in data["summary"].items()}
    fig, ax = plt.subplots(figsize=(3.55, 2.65), constrained_layout=True)

    for key, (label, color) in POLICIES.items():
        metrics = summary[key]
        ax.errorbar(
            metrics["false_alarm_rate_pct"]["mean"],
            metrics["recall_pct"]["mean"],
            xerr=metrics["false_alarm_rate_pct"]["sample_sd"],
            yerr=metrics["recall_pct"]["sample_sd"],
            fmt="o", ms=5, capsize=2.5, lw=1.0, color=color, label=label,
        )

    offsets = {
        "static": (7, -8),
        "uncalibrated_hybrid": (4, 7),
        "calibrated_hybrid": (8, -16),
        "ewma": (7, 3),
        "cusum": (8, -15),
        "standalone_iforest": (10, 3),
    }
    for key, (label, _) in POLICIES.items():
        metrics = summary[key]
        ax.annotate(
            label,
            (metrics["false_alarm_rate_pct"]["mean"], metrics["recall_pct"]["mean"]),
            xytext=offsets[key], textcoords="offset points", fontsize=7,
        )

    ax.set_xlim(-4, 64)
    ax.set_ylim(50, 103)
    ax.set_xlabel("False-positive rate (%)")
    ax.set_ylabel("Recall (%)")
    ax.grid(True, linestyle=":", linewidth=0.6, alpha=0.7)
    ax.tick_params(labelsize=7)
    ax.spines[["top", "right"]].set_visible(False)
    fig.savefig(OUTPUT, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(OUTPUT)


if __name__ == "__main__":
    main()
