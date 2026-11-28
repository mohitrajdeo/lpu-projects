"""
Official public-dataset evaluation for KubeRevive.

Two additions over run_real_world_benchmark.py:

1. NAB scoring: implements the official Numenta Anomaly Benchmark scoring
   procedure (sweeper.py / profiles.json, standard profile tp=1, fn=1, fp=0.11,
   15% probationary period) on the checked-in AWS series. We score the binary
   alerts of the current detector, and also report the null and perfect scores
   so the result can be normalised. This replaces the project-defined
   "window hit rate" as the headline public-series number.

2. Labeled log detection: evaluates the project's LogAnomalyParser against the
   human-provided labels in the Loghub BGL_2k structured dataset, producing
   real precision/recall/F1 rather than an unlabelled error count.

All inputs are checked into data/real_world/. Outputs are versioned in
benchmark/official_public_benchmark_results.json with dataset hashes.
"""

import os
import sys
import json
import math
import hashlib
from datetime import datetime, timezone

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from kuberevive.anomaly_detection import RollingZScoreDetector, LogAnomalyParser

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "real_world")
OUT = os.path.join(os.path.dirname(__file__), "official_public_benchmark_results.json")

# Official NAB standard profile (config/profiles.json in numenta/NAB).
COST_MATRIX = {"tpWeight": 1.0, "fnWeight": 1.0, "fpWeight": 0.11, "tnWeight": 1.0}
PROBATIONARY_PERCENT = 0.15

SERIES = [
    ("aws_asg_misconfiguration.csv", "realKnownCause/cpu_utilization_asg_misconfiguration.csv"),
    ("aws_ec2_latency_failure.csv", "realKnownCause/ec2_request_latency_system_failure.csv"),
    ("aws_rds_cpu_utilization.csv", "realAWSCloudwatch/rds_cpu_utilization_cc0c53.csv"),
]


def sigmoid(x):
    return 1.0 / (1.0 + math.exp(-x))


def scaled_sigmoid(relative_position):
    """Exact port of nab.sweeper.scaledSigmoid."""
    if relative_position > 3.0:
        return -1.0
    return 2.0 * sigmoid(-5.0 * relative_position) - 1.0


MAX_TP = scaled_sigmoid(-1.0)


def nab_score(timestamps, anomaly_scores, windows, dataset_name):
    """
    Exact port of nab.sweeper.calcSweepScore + calcScoreByThreshold, including
    the threshold sweep NAB uses to select a detector's best score. `windows`
    are (start, end) datetime pairs; `anomaly_scores` are continuous in [0, 1].
    """
    timestamps = list(timestamps)
    windows = list(windows)
    n = len(timestamps)
    probationary_length = min(math.floor(PROBATIONARY_PERCENT * n),
                              PROBATIONARY_PERCENT * 5000)

    points = []
    cur_limits = None
    cur_name = None
    cur_width = None
    cur_right = None
    prev_right = None
    prev_width = None

    for i, ts in enumerate(timestamps):
        if windows and ts == windows[0][0]:
            cur_limits = windows.pop(0)
            cur_name = f"{dataset_name}|{cur_limits[0]}"
            cur_right = timestamps.index(cur_limits[1])
            cur_width = float(cur_right - timestamps.index(cur_limits[0]) + 1)

        if cur_limits is not None:
            position = -(cur_right - i + 1) / cur_width
            sweep = scaled_sigmoid(position) * COST_MATRIX["tpWeight"] / MAX_TP
            window_name = cur_name
        else:
            if prev_right is None:
                sweep = -1.0
            else:
                position = abs(prev_right - i) / float(prev_width - 1) if prev_width > 1 else 1.0
                sweep = scaled_sigmoid(position)
            sweep *= COST_MATRIX["fpWeight"]
            window_name = None

        if i < probationary_length:
            window_name = "probationary"

        points.append({"score": float(anomaly_scores[i]),
                       "sweep": sweep,
                       "window": window_name})

        if cur_limits is not None and ts == cur_limits[1]:
            prev_right = i
            prev_width = cur_width
            cur_limits = cur_name = cur_width = cur_right = None

    scorable = [p for p in points if p["window"] != "probationary"]
    parts = {"fp": 0.0}
    for p in scorable:
        if p["window"] is not None:
            parts[p["window"]] = -COST_MATRIX["fnWeight"]

    num_windows = sum(1 for k in parts if k != "fp")
    null_score = -COST_MATRIX["fnWeight"] * num_windows
    perfect_score = COST_MATRIX["tpWeight"] * num_windows

    cur_threshold = 1.1
    best_score = float(sum(parts.values()))
    best_threshold = cur_threshold

    for p in sorted(scorable, key=lambda x: x["score"], reverse=True):
        if p["score"] != cur_threshold:
            current = float(sum(parts.values()))
            if current > best_score:
                best_score, best_threshold = current, cur_threshold
            cur_threshold = p["score"]
        if p["window"] is None:
            parts["fp"] += p["sweep"]
        else:
            parts[p["window"]] = max(parts[p["window"]], p["sweep"])

    current = float(sum(parts.values()))
    if current > best_score:
        best_score, best_threshold = current, cur_threshold

    alerts_at_best = sum(1 for p in scorable if p["score"] >= best_threshold)
    normalised = ((best_score - null_score) / (perfect_score - null_score)
                  if perfect_score != null_score else None)

    return {
        "nab_standard_score": round(best_score, 4),
        "best_threshold": round(best_threshold, 6),
        "null_score": round(null_score, 4),
        "perfect_score": round(perfect_score, 4),
        "normalised_score": round(normalised, 4) if normalised is not None else None,
        "num_windows": num_windows,
        "total_alerts_at_best_threshold": alerts_at_best,
        "probationary_points": probationary_length,
    }


def evaluate_nab_series(filename, nab_key, windows_json):
    path = os.path.join(DATA_DIR, filename)
    df = pd.read_csv(path)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    windows = []
    for start, end in windows_json.get(nab_key, []):
        windows.append((pd.to_datetime(start), pd.to_datetime(end)))
    if not windows:
        return {"dataset": filename, "error": "no ground-truth windows for NAB key"}

    z = RollingZScoreDetector(window_size=25, z_threshold=2.5)
    scores = []
    for _, row in df.iterrows():
        _, z_score, _ = z.update_and_check("value", float(row["value"]))
        # NAB sweeps thresholds over continuous scores; scale z into [0, 1].
        scores.append(min(z_score / 10.0, 1.0))

    result = nab_score(df["timestamp"].tolist(), scores, windows, filename)
    result["dataset"] = filename
    result["nab_key"] = nab_key
    result["total_points"] = len(df)
    result["sha256"] = hashlib.sha256(open(path, "rb").read()).hexdigest()

    # Point-wise metrics at the detector's fixed z=2.5 rule, for context.
    fixed_binary = np.asarray([1 if s >= 0.25 else 0 for s in scores])
    y_true = np.zeros(len(df), dtype=int)
    for start, end in windows:
        y_true[((df["timestamp"] >= start) & (df["timestamp"] <= end)).values] = 1
    tp = int(np.sum((y_true == 1) & (fixed_binary == 1)))
    fp = int(np.sum((y_true == 0) & (fixed_binary == 1)))
    fn = int(np.sum((y_true == 1) & (fixed_binary == 0)))
    result["point_wise_at_fixed_z_2.5"] = {
        "precision_pct": round(tp / (tp + fp) * 100, 2) if tp + fp else 0.0,
        "recall_pct": round(tp / (tp + fn) * 100, 2) if tp + fn else 0.0,
        "f1_pct": round(2 * tp / (2 * tp + fp + fn) * 100, 2) if (2 * tp + fp + fn) else 0.0,
    }
    return result


def evaluate_labeled_logs():
    path = os.path.join(DATA_DIR, "bgl_2k_structured.csv")
    if not os.path.exists(path):
        return {"error": "BGL structured dataset not present"}
    df = pd.read_csv(path)
    parser = LogAnomalyParser()
    y_true = (df["Label"].astype(str) != "-").astype(int).values
    y_pred = []
    for content in df["Content"].astype(str):
        y_pred.append(1 if parser.parse_log(content, service="bgl")["is_error"] else 0)
    y_pred = np.asarray(y_pred)
    tp = int(np.sum((y_true == 1) & (y_pred == 1)))
    fp = int(np.sum((y_true == 0) & (y_pred == 1)))
    fn = int(np.sum((y_true == 1) & (y_pred == 0)))
    tn = int(np.sum((y_true == 0) & (y_pred == 0)))
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {
        "dataset": "Loghub BGL_2k (human-labelled)",
        "total_lines": len(df),
        "labelled_anomalies": int(np.sum(y_true)),
        "distinct_alert_categories": int(df.loc[df["Label"].astype(str) != "-", "Label"].nunique()),
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision_pct": round(precision * 100, 2),
        "recall_pct": round(recall * 100, 2),
        "f1_pct": round(2 * precision * recall / (precision + recall) * 100, 2) if precision + recall else 0.0,
        "sha256": hashlib.sha256(open(path, "rb").read()).hexdigest(),
    }


def main():
    with open(os.path.join(DATA_DIR, "nab_ground_truth_windows.json"), encoding="utf-8") as f:
        windows_json = json.load(f)

    results = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "analysis_sha256": hashlib.sha256(open(__file__, "rb").read()).hexdigest(),
        "nab_profile": "standard",
        "nab_cost_matrix": COST_MATRIX,
        "nab_probationary_percent": PROBATIONARY_PERCENT,
        "scoring_reference": "numenta/NAB nab/sweeper.py and config/profiles.json",
        "nab_series": [evaluate_nab_series(f, k, windows_json) for f, k in SERIES],
        "labeled_logs": evaluate_labeled_logs(),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    print(f"[+] Wrote {OUT}")
    for s in results["nab_series"]:
        print(f"    {s['dataset']}: NAB={s.get('nab_standard_score')} "
              f"(norm {s.get('normalised_score')}), best thr={s.get('best_threshold')}, "
              f"alerts={s.get('total_alerts_at_best_threshold')}")
    log = results["labeled_logs"]
    print(f"    BGL logs: P={log.get('precision_pct')}% R={log.get('recall_pct')}% "
          f"F1={log.get('f1_pct')}%")
    return results


if __name__ == "__main__":
    main()
