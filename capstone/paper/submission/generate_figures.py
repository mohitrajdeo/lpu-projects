"""Generate evidence-aligned figures from the checked-in benchmark outputs."""

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "figures"
OUT.mkdir(exist_ok=True)

with (ROOT / "benchmark" / "benchmark_results.json").open(encoding="utf-8") as f:
    results = json.load(f)

detectors = results["e1_labelled_detection"]["detectors"]
names = ["Static", "Z-score", "Isolation\nForest", "Hybrid"]
keys = ["static_threshold", "zscore_only", "iforest_only", "kuberevive_hybrid"]
x = np.arange(len(names))
width = 0.23

fig, ax = plt.subplots(figsize=(7.1, 3.4), layout="constrained")
for i, (metric, label, color) in enumerate([
    ("precision_pct", "Precision", "#4477AA"),
    ("recall_pct", "Recall", "#228833"),
    ("f1_pct", "F1", "#CC6677"),
]):
    values = [detectors[k][metric] for k in keys]
    rects = ax.bar(x + (i - 1) * width, values, width, label=label, color=color)
    ax.bar_label(rects, fmt="%.0f", padding=2, fontsize=7)
ax.set_ylabel("Score (%)")
ax.set_ylim(0, 115)
ax.set_xticks(x, names)
ax.grid(axis="y", color="#dddddd", linewidth=0.6)
ax.set_axisbelow(True)
ax.legend(ncols=3, frameon=False, loc="upper center")
fig.savefig(OUT / "detection_metrics.png", dpi=300, bbox_inches="tight")
plt.close(fig)

scenario_results = results["e2_closed_loop"]["per_scenario"]
scenarios = ["cpu_spike", "memory_leak", "http_500_storm", "latency_burst"]
labels = ["CPU spike", "Memory leak", "HTTP 500", "Latency burst"]
series = [
    ("static_detect", "kuberevive_detect", "Detection", "Detection ticks"),
    ("static_recover", "kuberevive_recover", "Stabilization", "Stabilization ticks"),
]
fig, axes = plt.subplots(1, 2, figsize=(7.1, 3.15), layout="constrained")
for ax, (static_key, hybrid_key, title, ylabel) in zip(axes, series):
    for key, label, color, marker in [
        (static_key, "Static thresholds", "#4477AA", "o"),
        (hybrid_key, "KubeRevive hybrid", "#CC6677", "s"),
    ]:
        means = [scenario_results[s][key]["mean"] for s in scenarios]
        stds = [scenario_results[s][key]["std"] for s in scenarios]
        ax.errorbar(
            np.arange(len(labels)), means, yerr=stds, label=label,
            color=color, marker=marker, linewidth=1.3, capsize=3,
        )
    ax.set_title(title)
    ax.set_ylabel(ylabel)
    ax.set_xticks(np.arange(len(labels)), labels, rotation=18, ha="right")
    ax.grid(axis="y", color="#dddddd", linewidth=0.6)
    ax.set_axisbelow(True)
axes[0].legend(frameon=False, fontsize=8)
fig.savefig(OUT / "closed_loop_trials.png", dpi=300, bbox_inches="tight")
plt.close(fig)

print(f"Wrote figures to {OUT}")
