"""Evaluate all frozen detector settings on the same fresh seeds 162--181.

Exploratory common-cohort comparison; not an external-workload evaluation.
"""

from __future__ import annotations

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
sys.path.insert(0, str(HERE))

from generate_telemetry_data import generate_dataset  # noqa: E402
from validation_only_calibration import (  # noqa: E402
    FEATURES,
    N_SAMPLES,
    TRAIN_ROWS,
    build_base,
    confusion,
    policy_predict,
    sha256,
)
from ewma_cusum_extension import cusum_alerts, ewma_alerts  # noqa: E402
from iforest_baseline_extension import standalone_if_alerts  # noqa: E402

SEEDS = list(range(162, 182))
PROTOCOL = HERE / "shared_cohort_162_181_PROTOCOL.md"
CALIBRATION_RESULT = HERE / "validation_only_calibration_results.json"
EWMA_CUSUM_RESULT = HERE / "ewma_cusum_extension_results.json"
IFOREST_RESULT = HERE / "iforest_baseline_extension_results.json"
OUT = HERE / "shared_cohort_162_181_results.json"


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def dataset(seed: int) -> tuple[pd.DataFrame, str]:
    with tempfile.TemporaryDirectory(prefix="krv_shared_cohort_") as temp:
        path = Path(temp) / f"telemetry_seed_{seed}.csv"
        generate_dataset(N_SAMPLES, seed, str(path))
        digest = sha256(path)
        frame = pd.read_csv(path)
    return frame, digest


def scored_metrics(labels: np.ndarray, predicted: np.ndarray) -> dict:
    result = confusion(labels, predicted)
    # This inherited field counts runs in (alert AND negative-label), not
    # operational alert episodes; rename it so downstream users cannot mistake it.
    result["false_positive_label_runs"] = result.pop("false_alert_episodes")
    result["false_positive_ticks"] = result.pop("false_alert_count")
    return result


def summarize(rows: list[dict]) -> dict:
    fields = (
        "precision_pct", "recall_pct", "f1_pct", "false_alarm_rate_pct",
        "false_positive_ticks", "false_positive_label_runs",
    )
    summary = {}
    for policy in rows[0]["metrics"]:
        summary[policy] = {}
        for field in fields:
            values = [float(row["metrics"][policy][field]) for row in rows]
            summary[policy][field] = {
                "mean": round(mean(values), 4),
                "sample_sd": round(stdev(values), 4),
                "min": round(min(values), 4),
                "max": round(max(values), 4),
            }
    return summary


def paired_tests(rows: list[dict]) -> dict:
    comparisons = {}
    reference = "calibrated_hybrid"
    alternatives = [name for name in rows[0]["metrics"] if name != reference]
    for name in alternatives:
        ref = [row["metrics"][reference]["false_positive_ticks"] for row in rows]
        alt = [row["metrics"][name]["false_positive_ticks"] for row in rows]
        test = scipy.stats.wilcoxon(
            ref, alt, alternative="two-sided", method="auto", zero_method="wilcox"
        )
        diffs = np.asarray(ref, dtype=float) - np.asarray(alt, dtype=float)
        comparisons[name] = {
            "n_paired_seeds": len(rows),
            "difference_definition": "calibrated hybrid FP ticks minus comparator FP ticks; positive favors comparator",
            "mean_difference_fp_ticks": round(float(np.mean(diffs)), 4),
            "median_difference_fp_ticks": round(float(np.median(diffs)), 4),
            "wilcoxon_statistic": float(test.statistic),
            "p_value_two_sided": float(test.pvalue),
        }
    order = sorted(comparisons, key=lambda name: comparisons[name]["p_value_two_sided"])
    running_max = 0.0
    for rank, name in enumerate(order):
        adjusted = min(1.0, (len(order) - rank) * comparisons[name]["p_value_two_sided"])
        running_max = max(running_max, adjusted)
        comparisons[name]["p_value_holm_adjusted"] = running_max
    return {
        "primary_metric": "false-positive sample ticks per trace",
        "reference_policy": reference,
        "method": "paired two-sided Wilcoxon signed-rank tests; Holm correction across five contrasts",
        "scope": "noise seeds from one fixed synthetic generator only",
        "comparisons": comparisons,
    }


def main() -> None:
    if not PROTOCOL.is_file():
        raise FileNotFoundError(f"Freeze protocol before running: {PROTOCOL}")
    protocol_hash = sha256(PROTOCOL)
    calibration = json.loads(CALIBRATION_RESULT.read_text(encoding="utf-8"))
    control = json.loads(EWMA_CUSUM_RESULT.read_text(encoding="utf-8"))
    iforest = json.loads(IFOREST_RESULT.read_text(encoding="utf-8"))

    selected_id = calibration["selected"]["id"]
    calibrated_config = next(
        item for item in calibration["candidate_grid"] if item["id"] == selected_id
    )
    uncalibrated_config = {
        "id": "uncalibrated_hybrid", "z_threshold": 2.75,
        "if_contamination": 0.05, "if_score_threshold": 0.65,
        "combine": "z_or_f_or_c", "persistence": None,
    }
    calibrated_config = {**calibrated_config, "id": "calibrated_hybrid"}
    ewma_threshold = float(control["selection"]["ewma"]["threshold"])
    cusum_threshold = float(control["selection"]["cusum"]["threshold"])
    if_selection = iforest["standalone_iforest"]["selected"]
    if_contamination = float(if_selection["contamination"])
    if_score_threshold = float(if_selection["score_threshold"])

    started = utcnow()
    per_seed = []
    dataset_hashes = {}
    for seed in SEEDS:
        frame, data_hash = dataset(seed)
        dataset_hashes[str(seed)] = data_hash
        base = build_base(frame, cont_values={0.01, 0.05})
        labels = np.asarray(base["labels"], dtype=int)
        policies = {
            "static": policy_predict(base, {"id": "static_baseline"}),
            "uncalibrated_hybrid": policy_predict(base, uncalibrated_config),
            "calibrated_hybrid": policy_predict(base, calibrated_config),
            "ewma": ewma_alerts(frame, ewma_threshold),
            "cusum": cusum_alerts(frame, cusum_threshold),
            "standalone_iforest": standalone_if_alerts(
                frame, if_contamination, if_score_threshold
            ),
        }
        metrics = {name: scored_metrics(labels, pred) for name, pred in policies.items()}
        per_seed.append({"seed": seed, "metrics": metrics})

    result = {
        "experiment": "exploratory_shared_cohort_detector_comparison",
        "status": "complete",
        "scope": "All six frozen policies evaluated on the same fresh seeds from one synthetic generator; not independent workloads.",
        "protocol_sha256": protocol_hash,
        "protocol_sha256_at_evaluation_end": sha256(PROTOCOL),
        "protocol_unchanged": protocol_hash == sha256(PROTOCOL),
        "split": {
            "selection_validation_seeds": list(range(42, 62)),
            "evaluation_seeds": SEEDS,
            "train_rows_per_seed": TRAIN_ROWS,
            "holdout_rows_per_seed": N_SAMPLES - TRAIN_ROWS,
        },
        "frozen_configs": {
            "static": {"policy": "existing static thresholds"},
            "uncalibrated_hybrid": uncalibrated_config,
            "calibrated_hybrid": calibrated_config,
            "ewma": {"alpha": 0.20, "threshold": ewma_threshold},
            "cusum": {"allowance_k": 0.5, "threshold": cusum_threshold,
                      "state_reset": "reset feature state after that feature crosses threshold"},
            "standalone_iforest": {
                "contamination": if_contamination,
                "score_threshold": if_score_threshold,
                "rule": "predict == -1 OR normalized_score > threshold; score branch redundant for threshold > 0.5",
            },
        },
        "summary": summarize(per_seed),
        "paired_tests": paired_tests(per_seed),
        "per_seed": per_seed,
        "provenance": {
            "generated_at_utc": utcnow(),
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "packages": {"numpy": np.__version__, "pandas": pd.__version__,
                         "scikit_learn": sklearn.__version__, "scipy": scipy.__version__},
            "analysis_sha256": sha256(Path(__file__)),
            "generator_sha256": sha256(HERE / "generate_telemetry_data.py"),
            "benchmark_sha256": sha256(HERE / "run_benchmark.py"),
            "ewma_cusum_script_sha256": sha256(HERE / "ewma_cusum_extension.py"),
            "iforest_script_sha256": sha256(HERE / "iforest_baseline_extension.py"),
            "calibration_result_sha256": sha256(CALIBRATION_RESULT),
            "ewma_cusum_result_sha256": sha256(EWMA_CUSUM_RESULT),
            "iforest_result_sha256": sha256(IFOREST_RESULT),
            "dataset_sha256_by_seed": dataset_hashes,
            "reproduction_command": "python reproduction/shared_cohort_162_181.py",
        },
    }
    if not result["protocol_unchanged"]:
        raise AssertionError("Protocol changed during evaluation")
    OUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"summary": result["summary"],
                      "paired_tests": result["paired_tests"]}, indent=2))
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
