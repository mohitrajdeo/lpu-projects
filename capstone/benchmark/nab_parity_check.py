"""
Read-only reproducibility check: project NAB scoring vs. official numenta/NAB.

This script:
  1. Downloads the official `nab/sweeper.py` and `config/profiles.json` from
     numenta/NAB@master into the OS temp directory (never into the repo).
  2. Loads the official `Sweeper` class directly from that file.
  3. Recomputes the same anomaly scores the project benchmark feeds to its
     scorer (RollingZScoreDetector(window_size=25, z_threshold=2.5), z/10
     clipped at 1.0) for the three checked-in AWS CSVs.
  4. Scores those exact scores with BOTH the project's `nab_score()` and the
     official `Sweeper` (standard profile, 15% probation), applying the
     official optimizer's best-threshold rule
     (`sorted(scoresByThreshold, key=x.score, reverse=True)[0]`).
  5. Writes only `benchmark/nab_parity_results.json`.

No existing project file is modified.
"""

import sys

sys.dont_write_bytecode = True  # avoid creating __pycache__ in the repo

import os
import json
import math
import hashlib
import tempfile
import urllib.request
import importlib.util
from datetime import datetime, timezone

import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
CAPSTONE = os.path.abspath(os.path.join(BASE, ".."))
DATA_DIR = os.path.join(CAPSTONE, "data", "real_world")
PROJECT_SCRIPT = os.path.join(BASE, "run_official_public_benchmark.py")
ARCHIVED_RESULTS = os.path.join(BASE, "official_public_benchmark_results.json")
OUT = os.path.join(BASE, "nab_parity_results.json")

SWEEPER_URL = "https://raw.githubusercontent.com/numenta/NAB/master/nab/sweeper.py"
PROFILES_URL = "https://raw.githubusercontent.com/numenta/NAB/master/config/profiles.json"
OPTIMIZER_URL = "https://raw.githubusercontent.com/numenta/NAB/master/nab/optimizer.py"

TMP_DIR = os.path.join(tempfile.gettempdir(), "kuberevive_nab_parity")
os.makedirs(TMP_DIR, exist_ok=True)

SERIES = [
    ("aws_asg_misconfiguration.csv",
     "realKnownCause/cpu_utilization_asg_misconfiguration.csv"),
    ("aws_ec2_latency_failure.csv",
     "realKnownCause/ec2_request_latency_system_failure.csv"),
    ("aws_rds_cpu_utilization.csv",
     "realAWSCloudwatch/rds_cpu_utilization_cc0c53.csv"),
]


def fetch(url, filename):
    path = os.path.join(TMP_DIR, filename)
    data = urllib.request.urlopen(url, timeout=60).read()
    with open(path, "wb") as f:
        f.write(data)
    return path, hashlib.sha256(data).hexdigest(), data.decode("utf-8")


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ---- Fetch and load official code -------------------------------------------------
sweeper_path, sweeper_sha, sweeper_src = fetch(SWEEPER_URL, "official_sweeper.py")
profiles_path, profiles_sha, profiles_src = fetch(PROFILES_URL, "official_profiles.json")
optimizer_path, optimizer_sha, optimizer_src = fetch(OPTIMIZER_URL, "official_optimizer.py")

official = load_module("official_nab_sweeper", sweeper_path)
project = load_module("project_nab_benchmark", PROJECT_SCRIPT)

profiles = json.loads(profiles_src)
standard_matrix = profiles["standard"]["CostMatrix"]
matrix_matches = (
    float(standard_matrix["tpWeight"]) == float(project.COST_MATRIX["tpWeight"])
    and float(standard_matrix["fnWeight"]) == float(project.COST_MATRIX["fnWeight"])
    and float(standard_matrix["fpWeight"]) == float(project.COST_MATRIX["fpWeight"])
    and float(standard_matrix["tnWeight"]) == float(project.COST_MATRIX["tnWeight"])
)

# Confirm the official source really contains the functions we rely on.
required_functions = [
    "def sigmoid(", "def scaledSigmoid(", "class Sweeper",
    "def calcSweepScore(", "def calcScoreByThreshold(", "def scoreDataSet(",
]
missing_functions = [f for f in required_functions if f not in sweeper_src]
optimizer_rule = (
    "scoresByThreshold = sorted(" in optimizer_src
    and "key=lambda x: x.score, reverse=True" in optimizer_src
    and "bestParams = scoresByThreshold[0]" in optimizer_src
)

with open(ARCHIVED_RESULTS, encoding="utf-8") as f:
    archived = json.load(f)
archived_by_name = {s["dataset"]: s for s in archived["nab_series"]}

with open(os.path.join(DATA_DIR, "nab_ground_truth_windows.json"), encoding="utf-8") as f:
    windows_json = json.load(f)


def compute_scores(df):
    """Exactly the score pipeline used by run_official_public_benchmark.py."""
    z = project.RollingZScoreDetector(window_size=25, z_threshold=2.5)
    scores = []
    for _, row in df.iterrows():
        _, z_score, _ = z.update_and_check("value", float(row["value"]))
        scores.append(min(z_score / 10.0, 1.0))
    return scores


def project_points_debug(timestamps, scores, windows, dataset_name):
    """
    Local mirror of the point construction inside project `nab_score`, used
    ONLY to diagnose sweep-score differences. Uses the project's own functions
    and constants; it does not alter the project result.
    """
    timestamps = list(timestamps)
    windows = list(windows)
    n = len(timestamps)
    probationary_length = min(
        math.floor(project.PROBATIONARY_PERCENT * n),
        project.PROBATIONARY_PERCENT * 5000,
    )
    out = []
    cur_limits = cur_name = cur_width = cur_right = prev_right = prev_width = None
    for i, ts in enumerate(timestamps):
        if windows and ts == windows[0][0]:
            cur_limits = windows.pop(0)
            cur_name = f"{dataset_name}|{cur_limits[0]}"
            cur_right = timestamps.index(cur_limits[1])
            cur_width = float(cur_right - timestamps.index(cur_limits[0]) + 1)
        if cur_limits is not None:
            position = -(cur_right - i + 1) / cur_width
            sweep = project.scaled_sigmoid(position) * project.COST_MATRIX["tpWeight"] / project.MAX_TP
            window_name = cur_name
        else:
            if prev_right is None:
                sweep = -1.0
            else:
                position = abs(prev_right - i) / float(prev_width - 1) if prev_width > 1 else 1.0
                sweep = project.scaled_sigmoid(position)
            sweep *= project.COST_MATRIX["fpWeight"]
            window_name = None
        if i < probationary_length:
            window_name = "probationary"
        out.append((float(scores[i]), float(sweep), window_name))
        if cur_limits is not None and ts == cur_limits[1]:
            prev_right = i
            prev_width = cur_width
            cur_limits = cur_name = cur_width = cur_right = None
    return out


comparisons = []
for filename, nab_key in SERIES:
    path = os.path.join(DATA_DIR, filename)
    df = pd.read_csv(path)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    timestamps = df["timestamp"].tolist()
    windows = [(pd.to_datetime(s), pd.to_datetime(e)) for s, e in windows_json[nab_key]]
    scores = compute_scores(df)

    # ---- project scorer (called directly, unmodified) ----
    proj = project.nab_score(list(timestamps), scores, list(windows), filename)

    # ---- official scorer (exact upstream implementation) ----
    sweeper = official.Sweeper(probationPercent=0.15, costMatrix=standard_matrix)
    anomaly_list = sweeper.calcSweepScore(
        list(timestamps), scores, list(windows), filename
    )
    by_threshold = sweeper.calcScoreByThreshold(anomaly_list)
    # Official optimizer.py: stable sort by score descending, first row wins.
    best = sorted(by_threshold, key=lambda x: x.score, reverse=True)[0]
    same_threshold_rows = [r for r in by_threshold if r.threshold == best.threshold]
    chosen_index = next(
        i for i, r in enumerate(by_threshold)
        if r is best
    )

    num_windows = proj["num_windows"]
    null_score = -float(standard_matrix["fnWeight"]) * num_windows
    perfect_score = float(standard_matrix["tpWeight"]) * num_windows
    official_normalised = (
        (best.score - null_score) / (perfect_score - null_score)
        if perfect_score != null_score else None
    )

    # Point-level sweep diagnostic: official AnomalyPoint vs project's math.
    dbg = project_points_debug(timestamps, scores, list(windows), filename)
    official_points = [
        (p.anomalyScore, p.sweepScore, p.windowName) for p in anomaly_list
    ]
    max_sweep_diff = max(
        (abs(float(a[1]) - float(b[1])) for a, b in zip(dbg, official_points)),
        default=0.0,
    )
    window_names_match = all(
        (a[2] == b[2]) for a, b in zip(dbg, official_points)
    ) and len(dbg) == len(official_points)
    scores_match = all(
        (a[0] == b[0]) for a, b in zip(dbg, official_points)
    ) and len(dbg) == len(official_points)

    archived = archived_by_name.get(filename, {})
    archived_matches_project = all(
        abs(float(proj[k]) - float(archived[k])) < 1e-9
        for k in ("nab_standard_score", "null_score", "perfect_score", "normalised_score")
    ) and abs(float(proj["best_threshold"]) - float(archived["best_threshold"])) < 1e-6

    comparisons.append({
        "dataset": filename,
        "nab_key": nab_key,
        "total_points": len(timestamps),
        "num_windows": num_windows,
        "probationary_points": proj["probationary_points"],
        "project": {
            "nab_standard_score": proj["nab_standard_score"],
            "best_threshold": proj["best_threshold"],
            "null_score": proj["null_score"],
            "perfect_score": proj["perfect_score"],
            "normalised_score": proj["normalised_score"],
            "total_alerts_at_best_threshold": proj["total_alerts_at_best_threshold"],
        },
        "official": {
            "nab_standard_score": round(best.score, 4),
            "best_threshold": round(best.threshold, 6),
            "null_score": round(null_score, 4),
            "perfect_score": round(perfect_score, 4),
            "normalised_score": round(official_normalised, 4),
            "optimizer_row_index": chosen_index,
            "num_threshold_rows": len(by_threshold),
            "rows_with_same_threshold": len(same_threshold_rows),
            "optimizer_chose_final_duplicate_threshold_row":
                chosen_index == len(by_threshold) - 1 and len(same_threshold_rows) > 1,
        },
        # The project stores its score rounded to 4 dp and threshold to 6 dp,
        # so compare at the same precision it reports.
        "delta": {
            "score": round(float(proj["nab_standard_score"]) - float(round(best.score, 4)), 10),
            "best_threshold": round(float(proj["best_threshold"]) - float(round(best.threshold, 6)), 10),
            "normalised": round(
                float(proj["normalised_score"]) - float(round(official_normalised, 4)), 10
            ),
        },
        "point_level_diagnostics": {
            "max_abs_sweep_score_difference": max_sweep_diff,
            "sweep_scores_identical": max_sweep_diff == 0.0,
            "window_names_identical": window_names_match,
            "anomaly_scores_identical": scores_match,
        },
        "archived_json_matches_recomputed_project": archived_matches_project,
        "csv_sha256": hashlib.sha256(open(path, "rb").read()).hexdigest(),
    })

all_scores_match = all(
    c["delta"]["score"] == 0.0 for c in comparisons
)
all_thresholds_match = all(
    c["delta"]["best_threshold"] == 0.0 for c in comparisons
)
all_points_match = all(
    c["point_level_diagnostics"]["sweep_scores_identical"]
    and c["point_level_diagnostics"]["window_names_identical"]
    and c["point_level_diagnostics"]["anomaly_scores_identical"]
    for c in comparisons
)

results = {
    "generated_at_utc": datetime.now(timezone.utc).isoformat(),
    "purpose": "Parity audit: project NAB reimplementation vs official numenta/NAB",
    "official_sources": {
        "sweeper.py": {
            "url": SWEEPER_URL,
            "sha256": sweeper_sha,
            "functions_verified": required_functions,
            "missing_functions": missing_functions,
            "constants": {
                "scaledSigmoid_cutoff": 3.0,
                "sigmoid_slope": -5.0,
                "maxTP": "scaledSigmoid(-1.0)",
                "probationPercent_default": 0.15,
                "probation_cap": "probationPercent * 5000",
                "initial_threshold": 1.1,
            },
        },
        "profiles.json": {
            "url": PROFILES_URL,
            "sha256": profiles_sha,
            "standard_CostMatrix": standard_matrix,
            "project_cost_matrix_matches_standard": matrix_matches,
        },
        "optimizer.py": {
            "url": OPTIMIZER_URL,
            "sha256": optimizer_sha,
            "best_threshold_rule_verified": optimizer_rule,
        },
    },
    "settings": {
        "profile": "standard",
        "probationary_percent": 0.15,
        "anomaly_scores": "RollingZScoreDetector(window_size=25, z_threshold=2.5), min(z/10, 1.0)",
        "threshold_selection": "official optimizer.py stable sort of calcScoreByThreshold by score desc, first row",
    },
    "comparisons": comparisons,
    "verdict": {
        "all_raw_scores_match_exactly": all_scores_match,
        "all_best_thresholds_match_exactly": all_thresholds_match,
        "all_point_level_sweep_scores_match_exactly": all_points_match,
        "parity_established": all_scores_match and all_thresholds_match and all_points_match,
    },
}

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2)

print("[+] Wrote", OUT)
for c in comparisons:
    p, o, d = c["project"], c["official"], c["delta"]
    print(
        f"    {c['dataset']}: project={p['nab_standard_score']} official={o['nab_standard_score']} "
        f"delta={d['score']} | thr project={p['best_threshold']} official={o['best_threshold']} "
        f"| norm project={p['normalised_score']} official={o['normalised_score']} "
        f"| sweep_diff={c['point_level_diagnostics']['max_abs_sweep_score_difference']}"
    )
print("    parity_established =", results["verdict"]["parity_established"])
