"""Fixed-configuration chronological holdout across independent generator seeds.

This is a robustness check within the project's synthetic generator. It does
not establish workload-level or production generalization.
"""
import hashlib
import json
import os
import platform
import sys
from pathlib import Path
from statistics import mean, stdev

import pandas as pd
import numpy as np
import sklearn
import scipy

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

from generate_telemetry_data import generate_dataset
from run_benchmark import (
    FEATURES, IF_CONTAMINATION, Z_THRESHOLD, Z_WINDOW, MetricAnomalyDetector,
    IF_SCORE_THRESHOLD, RollingZScoreDetector, confusion, critical_alert,
    static_threshold_alert, zscore_alert,
)

SEEDS = range(42, 82)
TRAIN_ROWS = 250
N_SAMPLES = 1500
OUT = HERE / "multi_seed_holdout_results.json"
TEMP = ROOT / "tmp" / "multi_seed_holdout"
TEMP.mkdir(parents=True, exist_ok=True)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def metric_summary(rows):
    fields = ("precision_pct", "recall_pct", "f1_pct", "false_alarm_rate_pct")
    out = {}
    for field in fields:
        vals = [r[field] for r in rows]
        out[field] = {"mean": round(mean(vals), 2),
                      "sample_sd": round(stdev(vals), 2),
                      "min": round(min(vals), 2), "max": round(max(vals), 2)}
    return out


per_seed = []
dataset_hashes = {}
for seed in SEEDS:
    csv_path = TEMP / f"telemetry_seed_{seed}.csv"
    df = generate_dataset(N_SAMPLES, seed, str(csv_path))
    assert int(df.iloc[:TRAIN_ROWS]["is_anomaly"].sum()) == 0
    train = df.iloc[:TRAIN_ROWS]
    test = df.iloc[TRAIN_ROWS:]
    forest = MetricAnomalyDetector(contamination=IF_CONTAMINATION).fit(train)
    zscore = RollingZScoreDetector(window_size=Z_WINDOW, z_threshold=Z_THRESHOLD)

    # Batch forest calls exactly reproduce score_sample's two predicates, but
    # avoid thousands of one-row sklearn calls in this seed sweep.
    matrix = df[FEATURES].to_numpy(dtype=float)
    forest_labels = forest.model.predict(matrix)
    forest_scores = 0.5 - forest.model.decision_function(matrix)
    forest_flags = (forest_labels == -1) | (forest_scores > IF_SCORE_THRESHOLD)
    predictions = {name: [] for name in ("static", "zscore", "forest", "hybrid")}
    for index, (_, row) in enumerate(df.iterrows()):
        sample = {feature: float(row[feature]) for feature in FEATURES}
        static_flag = static_threshold_alert(sample)
        z_flag = zscore_alert(zscore, sample)
        forest_flag = bool(forest_flags[index])
        critical_flag = critical_alert(sample)
        predictions["static"].append(int(static_flag))
        predictions["zscore"].append(int(z_flag))
        predictions["forest"].append(int(forest_flag))
        predictions["hybrid"].append(int(z_flag or forest_flag or critical_flag))

    labels = test["is_anomaly"].to_numpy()
    result = {name: confusion(labels, predictions[name][TRAIN_ROWS:])
              for name in predictions}
    per_seed.append({"seed": seed, "test_anomalies": int(labels.sum()),
                     "detectors": result})
    dataset_hashes[str(seed)] = sha256(csv_path)

metric_rows = {
    name: [trial["detectors"][name] for trial in per_seed]
    for name in ("static", "zscore", "forest", "hybrid")
}
result = {
    "experiment": "multi_seed_chronological_holdout",
    "description": "Fixed detector settings; fit the forest and warm the rolling detector on each series' first 250 normal rows; score the remaining 1,250 rows.",
    "scope_caveat": "All traces come from one synthetic generator with fixed fault shapes and locations; these results do not establish external workload generalization.",
    "configuration": {"seeds": list(SEEDS), "n_samples": N_SAMPLES,
                       "training_rows": TRAIN_ROWS, "test_rows": N_SAMPLES-TRAIN_ROWS,
                       "z_window": Z_WINDOW, "z_threshold": Z_THRESHOLD,
                       "iforest_contamination": IF_CONTAMINATION,
                       "iforest_trees": 100, "iforest_random_state": 42},
    "provenance": {"python": sys.version.split()[0], "platform": platform.platform(),
                   "machine": platform.machine(), "processor": platform.processor(),
                   "packages": {"numpy": np.__version__, "pandas": pd.__version__,
                                "scikit_learn": sklearn.__version__, "scipy": scipy.__version__},
                   "generator_sha256": sha256(HERE / "generate_telemetry_data.py"),
                   "analysis_sha256": sha256(__file__),
                   "dataset_sha256_by_seed": dataset_hashes,
                   "command": "python benchmark/multi_seed_holdout.py"},
    "summary": {name: metric_summary(rows) for name, rows in metric_rows.items()},
    "per_seed": per_seed,
}
OUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print(json.dumps(result["summary"], indent=2))
print(f"Wrote {OUT}")
