"""Expanded-grid, fresh-seed comparator study for the existing paper."""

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
    TRAIN_ROWS,
    N_SAMPLES,
    MetricAnomalyDetector,
    build_base,
    confusion,
    policy_predict,
    sha256,
)

VALIDATION_SEEDS = list(range(42, 62))
EVALUATION_SEEDS = list(range(182, 202))
RECALL_FLOOR_PCT = 90.0
EWMA_ALPHA = 0.20
EWMA_THRESHOLDS = [1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0, 4.0, 5.0,
                   6.0, 8.0, 10.0, 12.0, 15.0, 20.0, 25.0, 30.0,
                   40.0, 50.0, 75.0, 100.0, 150.0, 200.0]
CUSUM_ALLOWANCE_K = 0.5
CUSUM_THRESHOLDS = [2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 12.0, 16.0,
                    20.0, 25.0, 30.0, 40.0, 50.0, 60.0, 80.0, 100.0,
                    125.0, 150.0, 200.0, 300.0, 500.0]
OUT = HERE / "expanded_control_chart_results.json"
PROTOCOL = HERE / "expanded_control_chart_PROTOCOL.md"
CALIBRATION_RESULT = HERE / "validation_only_calibration_results.json"
IFOREST_RESULT = HERE / "iforest_baseline_extension_results.json"


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def dataset(seed: int) -> tuple[pd.DataFrame, str]:
    with tempfile.TemporaryDirectory(prefix="krv_ewma_cusum_") as temp:
        path = Path(temp) / f"telemetry_seed_{seed}.csv"
        frame = generate_dataset(N_SAMPLES, seed, str(path))
        digest = sha256(path)
        frame = pd.read_csv(path)
    return frame, digest


def standalone_if_alerts(frame: pd.DataFrame, contamination: float,
                         score_threshold: float) -> np.ndarray:
    model = MetricAnomalyDetector(contamination=contamination).fit(
        frame.iloc[:TRAIN_ROWS]
    )
    matrix = frame[FEATURES].to_numpy(dtype=float)
    predicted = model.model.predict(matrix) == -1
    score = np.clip(0.5 - model.model.decision_function(matrix), 0.0, 1.0)
    return np.asarray((predicted | (score > score_threshold))[TRAIN_ROWS:], dtype=bool)


def standardized_matrix(frame: pd.DataFrame) -> np.ndarray:
    normal = frame.iloc[:TRAIN_ROWS][FEATURES].to_numpy(dtype=float)
    values = frame[FEATURES].to_numpy(dtype=float)
    mu = normal.mean(axis=0)
    sd = normal.std(axis=0, ddof=1)
    sd = np.where(sd > 1e-12, sd, 1.0)
    return (values - mu) / sd


def ewma_alerts(frame: pd.DataFrame, threshold: float) -> np.ndarray:
    """One-sided EWMA of per-metric training-standardized residuals, OR fused."""
    z = standardized_matrix(frame)
    state = np.zeros(z.shape[1], dtype=float)
    alerts = np.zeros(len(frame) - TRAIN_ROWS, dtype=bool)
    for t in range(len(frame)):
        state = EWMA_ALPHA * z[t] + (1.0 - EWMA_ALPHA) * state
        if t >= TRAIN_ROWS:
            alerts[t - TRAIN_ROWS] = bool(np.any(state > threshold))
    return alerts


def cusum_alerts(frame: pd.DataFrame, threshold: float) -> np.ndarray:
    """Upper one-sided CUSUM; each metric's state resets after an alarm."""
    z = standardized_matrix(frame)
    state = np.zeros(z.shape[1], dtype=float)
    alerts = np.zeros(len(frame) - TRAIN_ROWS, dtype=bool)
    for t in range(len(frame)):
        state = np.maximum(0.0, state + z[t] - CUSUM_ALLOWANCE_K)
        hit = state > threshold
        if t >= TRAIN_ROWS:
            alerts[t - TRAIN_ROWS] = bool(np.any(hit))
        state[hit] = 0.0
    return alerts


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


def paired_false_alert_tests(per_seed: list[dict]) -> dict:
    """Two-sided paired Wilcoxon tests; Holm correction across five contrasts."""
    comparisons = {}
    for comparator in ("static", "ewma", "cusum", "standalone_iforest", "uncalibrated_hybrid"):
        hybrid_fp = [row["metrics"]["calibrated_hybrid"]["false_alert_count"]
                     for row in per_seed]
        baseline_fp = [row["metrics"][comparator]["false_alert_count"]
                       for row in per_seed]
        result = scipy.stats.wilcoxon(
            hybrid_fp, baseline_fp, alternative="two-sided", method="auto",
            zero_method="wilcox",
        )
        comparisons[comparator] = {
            "n_paired_seeds": len(per_seed),
            "paired_difference_definition": "calibrated hybrid FP ticks minus comparator FP ticks; positive favors comparator",
            "mean_difference_fp_ticks": round(mean(
                h - b for h, b in zip(hybrid_fp, baseline_fp)), 4),
            "median_difference_fp_ticks": round(float(np.median(
                np.asarray(hybrid_fp) - np.asarray(baseline_fp))), 4),
            "wilcoxon_statistic": float(result.statistic),
            "p_value_two_sided": float(result.pvalue),
        }
    order = sorted(comparisons, key=lambda name: comparisons[name]["p_value_two_sided"])
    running_max = 0.0
    m = len(order)
    for rank, name in enumerate(order):
        adjusted = min(1.0, (m - rank) * comparisons[name]["p_value_two_sided"])
        running_max = max(running_max, adjusted)
        comparisons[name]["p_value_holm_adjusted"] = running_max
    return {
        "primary_metric": "per-seed false-alert tick count",
        "method": "two-sided paired Wilcoxon signed-rank test; Holm correction across five contrasts",
        "scope": "inference is only across these noise seeds from the same synthetic generator; it does not support workload-level generalization",
        "comparisons_vs_calibrated_hybrid": comparisons,
    }


def choose_threshold(family: str, threshold_grid: list[float], validation: dict) -> dict:
    eligible = []
    for threshold in threshold_grid:
        rows = validation[family][str(threshold)]
        recall = mean(row["recall_pct"] for row in rows)
        if recall >= RECALL_FLOOR_PCT:
            fp = mean(row["false_alert_count"] for row in rows)
            f1 = mean(row["f1_pct"] for row in rows)
            eligible.append((fp, -recall, -f1, threshold))
    if not eligible:
        return {"selected": False, "reason": "no validation threshold met recall floor"}
    _, _, _, threshold = min(eligible)
    return {
        "selected": True,
        "threshold": threshold,
        "validation_mean_recall_pct": round(mean(
            row["recall_pct"] for row in validation[family][str(threshold)]), 4),
        "validation_mean_false_alert_count": round(mean(
            row["false_alert_count"] for row in validation[family][str(threshold)]), 4),
        "validation_mean_f1_pct": round(mean(
            row["f1_pct"] for row in validation[family][str(threshold)]), 4),
        "selection_rule": "recall >= 90%; minimise mean FP ticks; tie-break higher recall, higher F1, lower threshold",
    }


def main() -> None:
    if PROTOCOL.exists():
        protocol_sha = sha256(PROTOCOL)
    else:
        raise FileNotFoundError(f"Create/freeze protocol before running: {PROTOCOL}")
    calibration = json.loads(CALIBRATION_RESULT.read_text(encoding="utf-8"))
    selected_id = calibration["selected"]["id"]
    selected_config = next(
        c for c in calibration["candidate_grid"] if c["id"] == selected_id
    )
    iforest_result = json.loads(IFOREST_RESULT.read_text(encoding="utf-8"))
    if_config = iforest_result["standalone_iforest"]["selected"]
    hybrid_config = {
        "id": "uncalibrated_hybrid", "z_threshold": 2.75,
        "if_contamination": 0.05, "if_score_threshold": 0.65,
        "combine": "z_or_f_or_c", "persistence": None,
    }
    policy_configs = {
        "static": {"id": "static_baseline"},
        "uncalibrated_hybrid": hybrid_config,
        "calibrated_hybrid": {**selected_config, "id": "calibrated_hybrid"},
        "standalone_iforest": {
            "id": "standalone_iforest",
            "if_contamination": if_config["contamination"],
            "if_score_threshold": if_config["score_threshold"],
            "combine": "predict==-1 OR clipped_anomaly_score > threshold",
        },
    }
    if not selected_config:
        raise ValueError("Calibration result does not record a selected policy")

    h_grid = {"ewma": EWMA_THRESHOLDS, "cusum": CUSUM_THRESHOLDS}
    validation_rows = {
        family: {str(h): [] for h in grid}
        for family, grid in h_grid.items()
    }
    validation_started = utcnow()
    for seed in VALIDATION_SEEDS:
        frame, _ = dataset(seed)
        y = frame.iloc[TRAIN_ROWS:]["is_anomaly"].to_numpy(dtype=int)
        for family, grid in h_grid.items():
            detector = ewma_alerts if family == "ewma" else cusum_alerts
            for threshold in grid:
                p = detector(frame, threshold)
                validation_rows[family][str(threshold)].append(confusion(y, p))
    selected = {
        family: choose_threshold(family, grid, validation_rows)
        for family, grid in h_grid.items()
    }

    if not all(item["selected"] for item in selected.values()):
        raise RuntimeError(f"At least one baseline has no eligible setting: {selected}")

    evaluation_started = utcnow()
    per_seed = []
    dataset_hashes = {}
    for seed in EVALUATION_SEEDS:
        frame, dataset_hash = dataset(seed)
        dataset_hashes[str(seed)] = dataset_hash
        base = build_base(frame, cont_values={0.05, 0.01})
        y = base["labels"]
        metrics = {}
        metrics["static"] = confusion(y, policy_predict(base, policy_configs["static"]))
        metrics["uncalibrated_hybrid"] = confusion(
            y, policy_predict(base, policy_configs["uncalibrated_hybrid"]))
        metrics["calibrated_hybrid"] = confusion(
            y, policy_predict(base, policy_configs["calibrated_hybrid"]))
        metrics["ewma"] = confusion(
            y, ewma_alerts(frame, float(selected["ewma"]["threshold"])))
        metrics["cusum"] = confusion(
            y, cusum_alerts(frame, float(selected["cusum"]["threshold"])))
        metrics["standalone_iforest"] = confusion(
            y, standalone_if_alerts(
                frame, float(if_config["contamination"]),
                float(if_config["score_threshold"]),
            ))
        per_seed.append({"seed": seed, "metrics": metrics})

    summaries = {
        policy: summarize([row["metrics"][policy] for row in per_seed])
        for policy in per_seed[0]["metrics"]
    }
    result = {
        "experiment": "exploratory_expanded_control_chart_shared_cohort",
        "status": "complete",
        "scope": "New noise seeds from the same synthetic generator; not independent workloads.",
        "protocol_sha256": protocol_sha,
        "protocol_sha256_at_evaluation": sha256(PROTOCOL),
        "protocol_unchanged_at_evaluation": protocol_sha == sha256(PROTOCOL),
        "split": {
            "validation_seeds": VALIDATION_SEEDS,
            "evaluation_seeds": EVALUATION_SEEDS,
            "holdout_rows_per_seed": N_SAMPLES - TRAIN_ROWS,
            "recall_floor_pct": RECALL_FLOOR_PCT,
        },
        "baseline_definitions": {
            "ewma": {"alpha": EWMA_ALPHA, "threshold_grid": EWMA_THRESHOLDS,
                     "score": "one-sided EWMA of per-feature z residuals fitted on first 250 rows; OR across features"},
            "cusum": {"allowance_k": CUSUM_ALLOWANCE_K,
                      "threshold_grid": CUSUM_THRESHOLDS,
                      "score": "upper one-sided CUSUM of per-feature z residuals; OR across features; reset feature state after alarm"},
        },
        "selection_context": (
            "Exploratory: prior cohorts and validation results were already inspected. "
            "EWMA/CUSUM thresholds are selected only on seeds 42-61; evaluation uses "
            "fresh seeds 182-201."
        ),
        "selection": selected,
        "policy_configs": policy_configs,
        "validation_started_at_utc": validation_started,
        "evaluation_started_at_utc": evaluation_started,
        "completed_at_utc": utcnow(),
        "summary": summaries,
        "per_seed": per_seed,
        "paired_tests": paired_false_alert_tests(per_seed),
        "provenance": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "machine": platform.machine(),
            "packages": {
                "numpy": np.__version__, "pandas": pd.__version__,
                "scikit_learn": sklearn.__version__, "scipy": scipy.__version__,
            },
            "script_sha256": sha256(Path(__file__)),
            "generator_sha256": sha256(HERE / "generate_telemetry_data.py"),
            "benchmark_sha256": sha256(HERE / "run_benchmark.py"),
            "calibration_analysis_sha256": sha256(HERE / "validation_only_calibration.py"),
            "calibration_result_sha256": sha256(CALIBRATION_RESULT),
            "iforest_analysis_sha256": sha256(HERE / "iforest_baseline_extension.py"),
            "iforest_result_sha256": sha256(IFOREST_RESULT),
            "dataset_sha256_by_seed": dataset_hashes,
            "reproduction_command": "python reproduction/expanded_control_chart_extension.py",
        },
    }
    if not result["protocol_unchanged_at_evaluation"]:
        raise AssertionError("Protocol changed during analysis")
    OUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"selected": selected, "summary": summaries}, indent=2))
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
