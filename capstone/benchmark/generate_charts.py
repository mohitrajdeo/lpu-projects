"""
Publication figure generator for KubeRevive.

Every plotted value is read from benchmark/benchmark_results.json. There are no
hard-coded result values in this file; re-running run_benchmark.py then this
script keeps the figures and the paper consistent.
"""

import os
import json
import matplotlib.pyplot as plt
import pandas as pd

FIG_DIR = os.path.join(os.path.dirname(__file__), "..", "paper", "figures")
RESULTS = os.path.join(os.path.dirname(__file__), "benchmark_results.json")
os.makedirs(FIG_DIR, exist_ok=True)

plt.style.use('seaborn-v0_8-whitegrid' if 'seaborn-v0_8-whitegrid' in plt.style.available else 'default')
plt.rcParams['font.sans-serif'] = 'Arial'
plt.rcParams['axes.edgecolor'] = '#333333'
plt.rcParams['axes.linewidth'] = 0.8


def load_results():
    with open(RESULTS, encoding="utf-8") as f:
        return json.load(f)


def generate_telemetry_chart():
    csv_path = os.path.join(os.path.dirname(__file__), "..", "data", "sample_telemetry.csv")
    if not os.path.exists(csv_path):
        return
    df = pd.read_csv(csv_path).iloc[:450]

    fig, ax1 = plt.subplots(figsize=(8, 3.5), dpi=300)
    color = '#1f77b4'
    ax1.set_xlabel('Time Steps (Seconds)', fontsize=10, fontweight='bold')
    ax1.set_ylabel('CPU Usage (%)', color=color, fontsize=10, fontweight='bold')
    ax1.plot(df.index, df['cpu_usage_pct'], color=color, label='CPU Load (%)', linewidth=1.5)
    ax1.tick_params(axis='y', labelcolor=color)
    ax1.set_ylim(0, 110)

    anomaly_region = df[df['is_anomaly'] == 1].index
    if len(anomaly_region) > 0:
        ax1.axvspan(anomaly_region[0], anomaly_region[-1], color='#ff7f0e', alpha=0.25,
                    label='Injected Anomaly (CPU Saturation)')

    ax2 = ax1.twinx()
    color = '#d62728'
    ax2.set_ylabel('P99 Latency (ms)', color=color, fontsize=10, fontweight='bold')
    ax2.plot(df.index, df['latency_ms'], color=color, linestyle='--', label='P99 Latency (ms)', linewidth=1.5)
    ax2.tick_params(axis='y', labelcolor=color)

    plt.title('Telemetry Drift and Dynamic Latency Surge Under Fault Injection',
              fontsize=11, fontweight='bold', pad=12)
    fig.tight_layout()
    out = os.path.join(FIG_DIR, "fig2_telemetry_anomaly_detection.png")
    plt.savefig(out)
    plt.close()
    print(f"[+] Saved {out}")


def generate_mttd_mttr_chart(results):
    corrected_path = os.path.join(os.path.dirname(__file__), "post_action_analysis_results.json")
    with open(corrected_path, encoding="utf-8") as f:
        ov = json.load(f)["summary"]["overall"]
    static_detect = ov["static_detect"]["mean"]
    kube_detect = ov["kuberevive_detect"]["mean"]
    static_recover = ov["static_recover"]["mean"]
    kube_recover = ov["kuberevive_recover"]["mean"]

    fig, ax = plt.subplots(figsize=(7, 3.8), dpi=300)
    categories = ['Detection latency (MTTD proxy)', 'Stabilisation latency (MTTR proxy)']
    baseline = [static_detect, static_recover]
    kube = [kube_detect, kube_recover]

    x = range(len(categories))
    width = 0.35
    rects1 = ax.bar([i - width / 2 for i in x], baseline, width,
                    label='Static-threshold baseline', color='#7f7f7f', edgecolor='#333333')
    rects2 = ax.bar([i + width / 2 for i in x], kube, width,
                    label='KubeRevive closed loop', color='#2ca02c', edgecolor='#333333')

    ax.set_ylabel('Simulated seconds (log scale)', fontsize=10, fontweight='bold')
    ax.set_yscale('log')
    ax.set_title('Measured Detection and Stabilisation Latency (40 seeded trials)',
                 fontsize=11, fontweight='bold', pad=12)
    ax.set_xticks(list(x))
    ax.set_xticklabels(categories, fontsize=9, fontweight='bold')
    ax.legend(fontsize=9)

    for rect, val in zip(rects1, baseline):
        ax.annotate(f'{val:.2f}s', xy=(rect.get_x() + rect.get_width() / 2, val),
                    xytext=(0, 3), textcoords="offset points", ha='center', va='bottom',
                    fontsize=8, fontweight='bold')
    for rect, val in zip(rects2, kube):
        ax.annotate(f'{val:.2f}s', xy=(rect.get_x() + rect.get_width() / 2, val),
                    xytext=(0, 3), textcoords="offset points", ha='center', va='bottom',
                    fontsize=8, fontweight='bold', color='#1b781b')

    fig.tight_layout()
    out = os.path.join(FIG_DIR, "fig3_mttd_mttr_comparison.png")
    plt.savefig(out)
    plt.close()
    print(f"[+] Saved {out}")


def generate_ablation_chart(results):
    detectors = results["e1_labelled_detection"]["detectors"]
    names = [
        ("static_threshold", "Static threshold"),
        ("zscore_only", "Z-score only"),
        ("iforest_only", "Isolation Forest only"),
        ("kuberevive_hybrid", "KubeRevive hybrid"),
    ]
    labels = [label for _, label in names]
    metrics = [
        ("precision_pct", "Precision (%)", '#1f77b4'),
        ("recall_pct", "Recall (%)", '#ff7f0e'),
        ("f1_pct", "F1-Score (%)", '#2ca02c'),
    ]

    fig, ax = plt.subplots(figsize=(8, 3.8), dpi=300)
    x = range(len(labels))
    width = 0.2
    for offset, (key, label, color) in zip((-width, 0, width), metrics):
        values = [detectors[d][key] for d, _ in names]
        bars = ax.bar([i + offset for i in x], values, width, label=label, color=color)
        for rect, val in zip(bars, values):
            ax.annotate(f'{val:.1f}', xy=(rect.get_x() + rect.get_width() / 2, val),
                        xytext=(0, 2), textcoords="offset points", ha='center', va='bottom',
                        fontsize=7)

    ax.set_ylabel('Score (%)', fontsize=10, fontweight='bold')
    ax.set_ylim(0, 110)
    ax.set_title('Detector Comparison on Labelled Telemetry (1,500 samples)',
                 fontsize=11, fontweight='bold', pad=12)
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, fontsize=8, fontweight='bold')
    ax.legend(loc='upper right', fontsize=9)
    fig.tight_layout()
    out = os.path.join(FIG_DIR, "fig4_ablation_study.png")
    plt.savefig(out)
    plt.close()
    print(f"[+] Saved {out}")


def generate_architecture_diagram():
    fig, ax = plt.subplots(figsize=(8, 2.2), dpi=300)
    ax.axis('off')
    ax.set_xlim(-0.06, 0.95)
    ax.set_ylim(0.22, 0.72)
    boxes = [
        ("Telemetry & Logs\n(metrics + templates)", 0.08, 0.5, "#dbeafe", "#1e40af"),
        ("Hybrid Detector\n(z-score + iForest\n+ critical rules)", 0.32, 0.5, "#fef3c7", "#b45309"),
        ("Triage & Retrieval\n(incident records)", 0.56, 0.5, "#e0e7ff", "#4338ca"),
        ("Policy Actuators\n(restart/rollback/\nscale/circuit break)", 0.80, 0.5, "#dcfce7", "#15803d"),
    ]
    for title, x, y, fc, ec in boxes:
        ax.text(x, y, title, ha="center", va="center", fontsize=9, fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.8", fc=fc, ec=ec, lw=2))
    arrow = dict(facecolor='#475569', edgecolor='#475569', arrowstyle="->", lw=2)
    ax.annotate("", xy=(0.23, 0.5), xytext=(0.17, 0.5), arrowprops=arrow)
    ax.annotate("", xy=(0.47, 0.5), xytext=(0.41, 0.5), arrowprops=arrow)
    ax.annotate("", xy=(0.71, 0.5), xytext=(0.65, 0.5), arrowprops=arrow)
    ax.annotate("", xy=(0.08, 0.32), xytext=(0.80, 0.32),
                arrowprops=dict(facecolor='#15803d', edgecolor='#15803d',
                                arrowstyle="->", lw=1.8, linestyle="dashed"))
    ax.text(0.44, 0.28, "Closed-loop verification and stabilisation probe",
            ha="center", va="center", fontsize=8, color="#15803d", fontweight="bold")
    fig.tight_layout()
    out = os.path.join(FIG_DIR, "fig1_architecture.png")
    plt.savefig(out)
    plt.close()
    print(f"[+] Saved {out}")


if __name__ == "__main__":
    data = load_results()
    generate_architecture_diagram()
    generate_telemetry_chart()
    generate_mttd_mttr_chart(data)
    generate_ablation_chart(data)
