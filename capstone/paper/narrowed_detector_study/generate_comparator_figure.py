"""Generate the EWMA/CUSUM comparison figure from its result artifact."""

import json
from pathlib import Path

import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "reproduction" / "ewma_cusum_extension_results.json"
OUT = ROOT / "figures" / "ewma_cusum_tradeoff.png"

data = json.loads(RESULTS.read_text(encoding="utf-8"))
summary = data["summary"]
labels = {
    "static": "Static",
    "uncalibrated_hybrid": "Hybrid",
    "calibrated_hybrid": "Calibrated hybrid",
    "ewma": "EWMA",
    "cusum": "CUSUM",
}
colors = {
    "static": "#4c78a8",
    "uncalibrated_hybrid": "#f58518",
    "calibrated_hybrid": "#e45756",
    "ewma": "#54a24b",
    "cusum": "#7a5195",
}

fig, ax = plt.subplots(figsize=(6.3, 4.0))
for name in labels:
    row = summary[name]
    x = row["false_alarm_rate_pct"]["mean"]
    y = row["recall_pct"]["mean"]
    xerr = row["false_alarm_rate_pct"]["sample_sd"]
    yerr = row["recall_pct"]["sample_sd"]
    ax.errorbar(
        x, y, xerr=xerr, yerr=yerr, fmt="o", capsize=3,
        color=colors[name], markersize=6, label=labels[name],
    )

ax.set_xlabel("False-positive rate (%)")
ax.set_ylabel("Recall (%)")
ax.set_xlim(-1, 60)
ax.set_ylim(50, 102)
ax.grid(True, linestyle=":", alpha=0.65)
ax.legend(frameon=False, fontsize=8, loc="lower right")
fig.tight_layout()
fig.savefig(OUT, dpi=220, bbox_inches="tight")
print(f"Wrote {OUT}")
