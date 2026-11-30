"""Post-hoc sensitivity analysis for the synthetic memory-ramp label onset.

Compares the original labels (memory anomaly starts at sample 720) with an
alternative onset at the injection start (sample 650). This is a label
sensitivity analysis, not an independent ground-truth annotation or a
confirmatory experiment. Writes a separate JSON and leaves frozen artifacts
untouched.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, stdev

import numpy as np
import pandas as pd
import scipy
import sklearn

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

from generate_telemetry_data import generate_dataset  # noqa: E402
from validation_only_calibration import (  # noqa: E402
    N_SAMPLES,
    TRAIN_ROWS,
    build_base,
    confusion,
    policy_predict,
    sha256,
)
from ewma_cusum_extension import cusum_alerts, ewma_alerts  # noqa: E402
from iforest_baseline_extension import standalone_if_alerts  # noqa: E402

OUT = HERE / "label_onset_sensitivity_results.json"
PRIMARY_JSON = HERE / "validation_only_calibration_results.json"
CONTROL_JSON = HERE / "ewma_cusum_extension_results.json"
IF_JSON = HERE / "iforest_baseline_extension_results.json"
GENERATOR = HERE / "generate_telemetry_data.py"
CALIBRATION_SCRIPT = HERE / "validation_only_calibration.py"

COHORTS = {
    "primary_102_121": range(102, 122),
    "ewma_cusum_122_141": range(122, 142),
    "iforest_142_161": range(142, 162),
}
CONTAMINATIONS = [0.01, 0.02, 0.05, 0.10, 0.20]
RAMP_START = 650
LABEL_ONSET = 720
FAULT_REGIONS = {
    "cpu_throttling_300_379": (300, 380),
    "memory_ramp_labelled_720_799": (720, 800),
    "error_latency_storm_1050_1149": (1050, 1150),
}


def load_configurations():
    primary = json.loads(PRIMARY_JSON.read_text(encoding="utf-8"))
    control = json.loads(CONTROL_JSON.read_text(encoding="utf-8"))
    iforest = json.loads(IF_JSON.read_text(encoding="utf-8"))
    selected = next(
        item for item in primary["candidate_grid"]
        if item["id"] == primary["selected"]["id"]
    )
    calibrated = {**selected, "id": "calibrated_hybrid"}
    uncalibrated = {
        "id": "uncalibrated_hybrid",
        "z_threshold": 2.75,
        "if_contamination": 0.05,
        "if_score_threshold": 0.65,
        "combine": "z_or_f_or_c",
        "persistence": None,
    }
    return primary, control, iforest, calibrated, uncalibrated


def data_for_seed(seed: int):
    import tempfile

    with tempfile.TemporaryDirectory(prefix="krv_onset_sensitivity_") as temp:
        path = Path(temp) / f"telemetry_seed_{seed}.csv"
        with contextlib.redirect_stdout(io.StringIO()):
            frame = generate_dataset(N_SAMPLES, seed, str(path))
        digest = sha256(path)
        frame = pd.read_csv(path)
    return frame, digest


def metric_summary(rows: list[dict]) -> dict:
    fields = (
        "precision_pct", "recall_pct", "f1_pct", "false_alarm_rate_pct",
        "false_alert_count",
    )
    result = {}
    for field in fields:
        values = [float(row[field]) for row in rows]
        result[field] = {
            "mean": round(mean(values), 4),
            "sample_sd": round(stdev(values), 4),
            "n": len(values),
        }
    return result


def main() -> None:
    primary, control, iforest, calibrated, uncalibrated = load_configurations()
    ewma_threshold = float(control["selection"]["ewma"]["threshold"])
    cusum_threshold = float(control["selection"]["cusum"]["threshold"])
    if_selection = iforest["standalone_iforest"]["selected"]
    all_rows = []
    data_hashes = {}

    for cohort_name, seeds in COHORTS.items():
        for seed in seeds:
            frame, dataset_hash = data_for_seed(seed)
            data_hashes[str(seed)] = dataset_hash
            labels = frame.iloc[TRAIN_ROWS:]["is_anomaly"].to_numpy(dtype=int)

            alternative = labels.copy()
            ramp_lo = RAMP_START - TRAIN_ROWS
            onset_hi = LABEL_ONSET - TRAIN_ROWS
            alternative[ramp_lo:onset_hi] = 1

            base = build_base(frame, CONTAMINATIONS)
            predictions = {
                "static": policy_predict(base, {"id": "static_baseline"}),
                "uncalibrated_hybrid": policy_predict(base, uncalibrated),
                "calibrated_hybrid": policy_predict(base, calibrated),
            }
            if cohort_name == "ewma_cusum_122_141":
                predictions["ewma"] = ewma_alerts(frame, ewma_threshold)
                predictions["cusum"] = cusum_alerts(frame, cusum_threshold)
            elif cohort_name == "iforest_142_161":
                predictions["standalone_iforest"] = standalone_if_alerts(
                    frame,
                    float(if_selection["contamination"]),
                    float(if_selection["score_threshold"]),
                )

            for policy, predicted in predictions.items():
                ramp_alerts = int(np.asarray(predicted[ramp_lo:onset_hi]).sum())
                region_recall = {}
                for region, (start, stop) in FAULT_REGIONS.items():
                    lo, hi = start - TRAIN_ROWS, stop - TRAIN_ROWS
                    region_recall[region] = round(
                        100.0 * float(np.asarray(predicted[lo:hi]).sum()) / (hi - lo),
                        4,
                    )
                all_rows.append({
                    "cohort": cohort_name,
                    "seed": seed,
                    "policy": policy,
                    "negative_label_ramp_alert_ticks_650_719": ramp_alerts,
                    "fault_region_recall_pct": region_recall,
                    "original_labels": confusion(labels, predicted),
                    "alternative_onset_labels_650": confusion(alternative, predicted),
                })

    grouped = {}
    for cohort_name in COHORTS:
        grouped[cohort_name] = {}
        policy_names = sorted({r["policy"] for r in all_rows if r["cohort"] == cohort_name})
        for policy in policy_names:
            rows = [r for r in all_rows if r["cohort"] == cohort_name and r["policy"] == policy]
            ramp_counts = [r["negative_label_ramp_alert_ticks_650_719"] for r in rows]
            grouped[cohort_name][policy] = {
                "original_label_summary": metric_summary([r["original_labels"] for r in rows]),
                "alternative_onset_summary": metric_summary([r["alternative_onset_labels_650"] for r in rows]),
                "mean_alert_ticks_in_negative_labeled_ramp": round(mean(ramp_counts), 4),
                "sample_sd_alert_ticks_in_negative_labeled_ramp": round(stdev(ramp_counts), 4),
                "fault_region_recall_pct": {
                    region: {
                        "mean": round(mean(r["fault_region_recall_pct"][region] for r in rows), 4),
                        "sample_sd": round(stdev(r["fault_region_recall_pct"][region] for r in rows), 4),
                    }
                    for region in FAULT_REGIONS
                },
            }

    result = {
        "experiment": "posthoc_memory_ramp_label_onset_sensitivity",
        "status": "complete",
        "interpretation": (
            "Exploratory relabeling sensitivity only. The alternative onset at sample 650 "
            "matches fault injection start, not independently validated ground truth. "
            "It must not replace the original-label results or be treated as confirmatory."
        ),
        "label_definitions": {
            "original": "memory ramp injected at sample 650; positive label starts at 720",
            "alternative": "samples 650 through 799 are labelled anomalous",
            "alternative_added_positive_samples_per_trace": LABEL_ONSET - RAMP_START,
            "scored_rows": N_SAMPLES - TRAIN_ROWS,
            "original_positive_rows": 260,
            "original_negative_rows": 990,
            "alternative_positive_rows": 330,
            "alternative_negative_rows": 920,
        },
        "fault_regions_for_descriptive_error_analysis": {
            name: {"start_sample_inclusive": bounds[0], "stop_sample_exclusive": bounds[1]}
            for name, bounds in FAULT_REGIONS.items()
        },
        "cohorts": {name: list(seeds) for name, seeds in COHORTS.items()},
        "selected_settings": {
            "primary_calibrated_hybrid": calibrated,
            "uncalibrated_hybrid": uncalibrated,
            "ewma_threshold": ewma_threshold,
            "cusum_threshold": cusum_threshold,
            "standalone_iforest": if_selection,
        },
        "summary_by_cohort_and_policy": grouped,
        "per_seed": all_rows,
        "provenance": {
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "packages": {
                "numpy": np.__version__,
                "pandas": pd.__version__,
                "scikit_learn": sklearn.__version__,
                "scipy": scipy.__version__,
            },
            "generator_sha256": sha256(GENERATOR),
            "analysis_sha256": sha256(Path(__file__)),
            "primary_result_sha256": sha256(PRIMARY_JSON),
            "control_result_sha256": sha256(CONTROL_JSON),
            "iforest_result_sha256": sha256(IF_JSON),
            "calibration_script_sha256": sha256(CALIBRATION_SCRIPT),
            "dataset_sha256_by_seed": data_hashes,
            "command": "python reproduction/label_onset_sensitivity.py",
        },
    }
    OUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["summary_by_cohort_and_policy"], indent=2))
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
