"""Validation-calibrated standalone Isolation Forest baseline extension."""

from __future__ import annotations

import hashlib
import json
import platform
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, stdev

import numpy as np
import pandas as pd
import scipy
import sklearn

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from generate_telemetry_data import generate_dataset  # noqa: E402
from validation_only_calibration import (  # noqa: E402
    FEATURES,
    N_SAMPLES,
    TRAIN_ROWS,
    MetricAnomalyDetector,
    build_base,
    confusion,
    policy_predict,
    sha256,
)
from ewma_cusum_extension import cusum_alerts, ewma_alerts  # noqa: E402

VALIDATION_SEEDS = list(range(42, 62))
EVALUATION_SEEDS = list(range(142, 162))
RECALL_FLOOR_PCT = 90.0
CONTAMINATION_GRID = [0.01, 0.05, 0.10]
SCORE_THRESHOLD_GRID = [0.55, 0.65, 0.75, 0.85]
OUT = HERE / "iforest_baseline_extension_results.json"
PROTOCOL = HERE / "iforest_baseline_extension_PREREGISTRATION.md"
CALIBRATION_RESULT = HERE / "validation_only_calibration_results.json"
CONTROL_RESULT = HERE / "ewma_cusum_extension_results.json"


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def dataset(seed: int) -> tuple[pd.DataFrame, str]:
    with tempfile.TemporaryDirectory(prefix="krv_iforest_extension_") as temp:
        path = Path(temp) / f"telemetry_seed_{seed}.csv"
        generate_dataset(N_SAMPLES, seed, str(path))
        digest = sha256(path)
        frame = pd.read_csv(path)
    return frame, digest


def standalone_if_alerts(frame: pd.DataFrame, contamination: float,
                         score_threshold: float) -> np.ndarray:
    model = MetricAnomalyDetector(contamination=contamination).fit(
        frame.iloc[:TRAIN_ROWS]
    )
    matrix = frame[FEATURES].to_numpy(dtype=float)
    prediction = model.model.predict(matrix) == -1
    normalized_score = np.clip(
        0.5 - model.model.decision_function(matrix), 0.0, 1.0
    )
    alerts = prediction | (normalized_score > score_threshold)
    return np.asarray(alerts[TRAIN_ROWS:], dtype=bool)


def summarize(rows: list[dict]) -> dict:
    fields = (
        "precision_pct", "recall_pct", "f1_pct", "false_alarm_rate_pct",
        "false_alert_count", "false_alert_episodes",
    )
    result = {}
    for field in fields:
        values = [float(row[field]) for row in rows]
        result[field] = {
            "mean": round(mean(values), 4),
            "sample_sd": round(stdev(values), 4),
            "min": round(min(values), 4),
            "max": round(max(values), 4),
        }
    return result


def main() -> None:
    if not PROTOCOL.exists():
        raise FileNotFoundError(f"Freeze protocol before running: {PROTOCOL}")
    protocol_sha = sha256(PROTOCOL)
    calibration = json.loads(CALIBRATION_RESULT.read_text(encoding="utf-8"))
    control = json.loads(CONTROL_RESULT.read_text(encoding="utf-8"))
    selected_id = calibration["selected"]["id"]
    selected_config = next(
        item for item in calibration["candidate_grid"] if item["id"] == selected_id
    )
    hybrid_config = {
        "id": "uncalibrated_hybrid", "z_threshold": 2.75,
        "if_contamination": 0.05, "if_score_threshold": 0.65,
        "combine": "z_or_f_or_c", "persistence": None,
    }
    calibrated_config = {**selected_config, "id": "calibrated_hybrid"}

    validation_rows = {
        f"{contamination}|{score_threshold}": []
        for contamination in CONTAMINATION_GRID
        for score_threshold in SCORE_THRESHOLD_GRID
    }
    validation_started = utcnow()
    for seed in VALIDATION_SEEDS:
        frame, _ = dataset(seed)
        labels = frame.iloc[TRAIN_ROWS:]["is_anomaly"].to_numpy(dtype=int)
        for contamination in CONTAMINATION_GRID:
            for score_threshold in SCORE_THRESHOLD_GRID:
                pred = standalone_if_alerts(frame, contamination, score_threshold)
                key = f"{contamination}|{score_threshold}"
                validation_rows[key].append(confusion(labels, pred))

    eligible = []
    for contamination in CONTAMINATION_GRID:
        for score_threshold in SCORE_THRESHOLD_GRID:
            key = f"{contamination}|{score_threshold}"
            rows = validation_rows[key]
            recall = mean(row["recall_pct"] for row in rows)
            if recall >= RECALL_FLOOR_PCT:
                fp = mean(row["false_alert_count"] for row in rows)
                f1 = mean(row["f1_pct"] for row in rows)
                eligible.append((fp, -recall, -f1, contamination, score_threshold))
    if not eligible:
        raise RuntimeError("Standalone Isolation Forest had no validation setting at the recall floor")
    _, _, _, chosen_contamination, chosen_threshold = min(eligible)
    chosen_key = f"{chosen_contamination}|{chosen_threshold}"
    selection = {
        "contamination": chosen_contamination,
        "score_threshold": chosen_threshold,
        "validation_mean_recall_pct": round(mean(
            row["recall_pct"] for row in validation_rows[chosen_key]), 4),
        "validation_mean_false_alert_count": round(mean(
            row["false_alert_count"] for row in validation_rows[chosen_key]), 4),
        "validation_mean_f1_pct": round(mean(
            row["f1_pct"] for row in validation_rows[chosen_key]), 4),
        "selection_rule": "recall >= 90%; minimize mean FP ticks; tie-break higher recall, higher F1, lower contamination, lower score threshold",
    }

    ewma_h = float(control["selection"]["ewma"]["threshold"])
    cusum_h = float(control["selection"]["cusum"]["threshold"])
    eval_started = utcnow()
    per_seed, dataset_hashes = [], {}
    for seed in EVALUATION_SEEDS:
        frame, digest = dataset(seed)
        dataset_hashes[str(seed)] = digest
        base = build_base(frame, cont_values={0.01, 0.05})
        labels = base["labels"]
        metrics = {
            "static": confusion(labels, policy_predict(base, {"id": "static_baseline"})),
            "uncalibrated_hybrid": confusion(labels, policy_predict(base, hybrid_config)),
            "calibrated_hybrid": confusion(labels, policy_predict(base, calibrated_config)),
            "ewma": confusion(labels, ewma_alerts(frame, ewma_h)),
            "cusum": confusion(labels, cusum_alerts(frame, cusum_h)),
            "standalone_iforest": confusion(labels, standalone_if_alerts(
                frame, chosen_contamination, chosen_threshold)),
        }
        per_seed.append({"seed": seed, "metrics": metrics})

    hybrid_fp = [row["metrics"]["calibrated_hybrid"]["false_alert_count"]
                 for row in per_seed]
    iforest_fp = [row["metrics"]["standalone_iforest"]["false_alert_count"]
                  for row in per_seed]
    wilcoxon = scipy.stats.wilcoxon(
        hybrid_fp, iforest_fp, alternative="two-sided", method="auto",
        zero_method="wilcox",
    )
    paired_test = {
        "comparison": "calibrated hybrid versus standalone Isolation Forest",
        "primary_metric": "per-seed false-positive tick count",
        "n_paired_seeds": len(per_seed),
        "difference_definition": "calibrated hybrid FP ticks minus standalone Isolation Forest FP ticks; positive favors Isolation Forest",
        "mean_difference_fp_ticks": round(mean(h - f for h, f in zip(hybrid_fp, iforest_fp)), 4),
        "median_difference_fp_ticks": round(float(np.median(
            np.asarray(hybrid_fp) - np.asarray(iforest_fp))), 4),
        "wilcoxon_statistic": float(wilcoxon.statistic),
        "p_value_two_sided": float(wilcoxon.pvalue),
        "scope": "paired inference applies only to noise seeds from this one generator",
    }
    summaries = {
        policy: summarize([row["metrics"][policy] for row in per_seed])
        for policy in per_seed[0]["metrics"]
    }
    result = {
        "experiment": "exploratory_standalone_iforest_extension",
        "status": "complete",
        "scope": "Standalone Isolation Forest is calibrated on seeds 42--61 and evaluated on new seeds 142--161 from the same generator.",
        "protocol_sha256": protocol_sha,
        "protocol_sha256_at_evaluation": sha256(PROTOCOL),
        "protocol_unchanged_at_evaluation": protocol_sha == sha256(PROTOCOL),
        "split": {"validation_seeds": VALIDATION_SEEDS,
                  "evaluation_seeds": EVALUATION_SEEDS,
                  "recall_floor_pct": RECALL_FLOOR_PCT,
                  "holdout_rows_per_seed": N_SAMPLES - TRAIN_ROWS},
        "standalone_iforest": {
            "contamination_grid": CONTAMINATION_GRID,
            "score_threshold_grid": SCORE_THRESHOLD_GRID,
            "score_definition": "Isolation Forest predict==-1 OR clip(0.5 - decision_function, 0, 1) > threshold",
            "selected": selection,
        },
        "comparators": {
            "calibrated_hybrid": selected_config,
            "ewma_threshold": ewma_h,
            "cusum_threshold": cusum_h,
            "other_hybrid_and_static_settings": "unchanged from their existing result artifacts",
        },
        "validation_started_at_utc": validation_started,
        "evaluation_started_at_utc": eval_started,
        "completed_at_utc": utcnow(),
        "summary": summaries,
        "per_seed": per_seed,
        "paired_test": paired_test,
        "provenance": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "machine": platform.machine(),
            "packages": {"numpy": np.__version__, "pandas": pd.__version__,
                         "scikit_learn": sklearn.__version__, "scipy": scipy.__version__},
            "script_sha256": sha256(Path(__file__)),
            "generator_sha256": sha256(HERE / "generate_telemetry_data.py"),
            "benchmark_sha256": sha256(HERE / "run_benchmark.py"),
            "calibration_result_sha256": sha256(CALIBRATION_RESULT),
            "control_extension_result_sha256": sha256(CONTROL_RESULT),
            "dataset_sha256_by_seed": dataset_hashes,
            "reproduction_command": "python reproduction/iforest_baseline_extension.py",
        },
    }
    if not result["protocol_unchanged_at_evaluation"]:
        raise AssertionError("Protocol changed during evaluation")
    OUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"selection": selection, "summary": summaries,
                      "paired_test": paired_test}, indent=2))
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
