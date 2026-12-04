"""Frozen 100-seed replication of the matched detector comparison."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import platform
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median, stdev

import numpy as np
import pandas as pd
import scipy
import sklearn

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from generate_telemetry_data import generate_dataset  # noqa: E402
from validation_only_calibration import (  # noqa: E402
    N_SAMPLES, TRAIN_ROWS, build_base, confusion, policy_predict, sha256,
)
from expanded_control_chart_extension import (  # noqa: E402
    cusum_alerts, ewma_alerts, standalone_if_alerts,
)

PROTOCOL = HERE / "extended_seed_replication_202_301_PROTOCOL.md"
FROZEN_RESULT = HERE / "expanded_control_chart_results.json"
OUT = HERE / "extended_seed_replication_202_301_results.json"
SEEDS = list(range(202, 302))
BOOTSTRAPS = 20_000
BOOTSTRAP_SEED = 42
FAULT_REGIONS = ((300, 380), (720, 800), (1050, 1150))
SUMMARY_FIELDS = ("precision_pct", "recall_pct", "f1_pct", "false_alarm_rate_pct", "false_alert_count")
POLICY_NAMES = ("static", "uncalibrated_hybrid", "calibrated_hybrid", "ewma", "cusum", "standalone_iforest")


def generate(seed: int):
    with tempfile.TemporaryDirectory(prefix="krv_seed_replication_") as temp:
        csv_path = Path(temp) / f"telemetry_seed_{seed}.csv"
        with contextlib.redirect_stdout(io.StringIO()):
            generate_dataset(N_SAMPLES, seed, str(csv_path))
        digest = sha256(csv_path)
        frame = pd.read_csv(csv_path)
    return frame, digest


def summary(values: list[float], rng: np.random.Generator) -> dict:
    array = np.asarray(values, dtype=float)
    indexes = rng.integers(0, len(array), size=(BOOTSTRAPS, len(array)))
    means = array[indexes].mean(axis=1)
    lo, hi = np.quantile(means, [0.025, 0.975])
    return {
        "n_seeds": int(len(array)),
        "mean": round(float(array.mean()), 4),
        "sample_sd": round(float(array.std(ddof=1)), 4),
        "median": round(float(np.median(array)), 4),
        "q1": round(float(np.quantile(array, 0.25)), 4),
        "q3": round(float(np.quantile(array, 0.75)), 4),
        "seed_bootstrap_95pct_ci_of_mean": [round(float(lo), 4), round(float(hi), 4)],
    }


def event_counts(labels: np.ndarray, predictions: np.ndarray) -> tuple[int, int]:
    rising = predictions & ~np.r_[False, predictions[:-1]]
    detected = 0
    for start, stop in FAULT_REGIONS:
        lo, hi = start - TRAIN_ROWS, stop - TRAIN_ROWS
        if np.any(rising[lo:hi]):
            detected += 1
    false_label_onsets = int(np.sum(rising & (labels == 0)))
    return detected, false_label_onsets


def holm_adjust(pvalues: dict[str, float]) -> dict[str, float]:
    ordered = sorted(pvalues, key=pvalues.get)
    m = len(ordered)
    adjusted, running = {}, 0.0
    for i, key in enumerate(ordered):
        running = max(running, min(1.0, (m - i) * pvalues[key]))
        adjusted[key] = running
    return adjusted


def main() -> None:
    if not PROTOCOL.exists() or not FROZEN_RESULT.exists():
        raise FileNotFoundError("Frozen protocol or source cohort result is missing")
    protocol_hash = sha256(PROTOCOL)
    frozen_hash = sha256(FROZEN_RESULT)
    frozen = json.loads(FROZEN_RESULT.read_text(encoding="utf-8"))
    if frozen.get("status") != "complete":
        raise ValueError("Frozen source result is not complete")
    configs = frozen["policy_configs"]
    required_configs = {"static", "uncalibrated_hybrid", "calibrated_hybrid", "standalone_iforest"}
    if required_configs - set(configs):
        raise ValueError("Frozen source result does not define all four explicit policies")
    thresholds = {k: float(frozen["selection"][k]["threshold"]) for k in ("ewma", "cusum")}
    contaminations = {
        float(configs["calibrated_hybrid"]["if_contamination"]),
        float(configs["uncalibrated_hybrid"]["if_contamination"]),
        float(configs["standalone_iforest"]["if_contamination"]),
    }

    per_seed, data_hashes = [], {}
    for seed in SEEDS:
        frame, data_hash = generate(seed)
        data_hashes[str(seed)] = data_hash
        base = build_base(frame, contaminations)
        labels = np.asarray(base["labels"], dtype=int)
        if len(labels) != N_SAMPLES - TRAIN_ROWS:
            raise AssertionError(f"Unexpected scored length for seed {seed}")
        predictions = {
            "static": policy_predict(base, configs["static"]),
            "uncalibrated_hybrid": policy_predict(base, configs["uncalibrated_hybrid"]),
            "calibrated_hybrid": policy_predict(base, configs["calibrated_hybrid"]),
            "ewma": ewma_alerts(frame, thresholds["ewma"]),
            "cusum": cusum_alerts(frame, thresholds["cusum"]),
            "standalone_iforest": standalone_if_alerts(
                frame, float(configs["standalone_iforest"]["if_contamination"]),
                float(configs["standalone_iforest"]["if_score_threshold"]),
            ),
        }
        row = {"seed": seed, "dataset_sha256": data_hash, "scored_points": int(len(labels)), "policies": {}}
        for policy in POLICY_NAMES:
            prediction = np.asarray(predictions[policy], dtype=bool)
            if len(prediction) != len(labels):
                raise AssertionError(f"Prediction length mismatch for {seed}/{policy}")
            metrics = confusion(labels, prediction)
            detected_regions, false_onsets = event_counts(labels, prediction)
            row["policies"][policy] = {
                "confusion": {k: int(metrics[k]) for k in ("tp", "fp", "fn", "tn")},
                "point_metrics": {k: float(metrics[k]) for k in SUMMARY_FIELDS},
                "label_relative_detected_fault_regions_of_3": detected_regions,
                "negative_label_alert_onsets": false_onsets,
            }
        per_seed.append(row)

    if len(data_hashes) != len(SEEDS) or len(set(data_hashes.values())) != len(SEEDS):
        raise AssertionError("Expected 100 unique seed-specific dataset hashes")

    rng = np.random.default_rng(BOOTSTRAP_SEED)
    policy_summaries = {}
    for policy in POLICY_NAMES:
        policy_summaries[policy] = {
            "point_metrics": {
                field: summary([r["policies"][policy]["point_metrics"][field] for r in per_seed], rng)
                for field in SUMMARY_FIELDS
            },
            "label_relative_detected_fault_regions_of_3": summary(
                [r["policies"][policy]["label_relative_detected_fault_regions_of_3"] for r in per_seed], rng),
            "negative_label_alert_onsets": summary(
                [r["policies"][policy]["negative_label_alert_onsets"] for r in per_seed], rng),
        }

    from scipy.stats import wilcoxon
    raw_p = {}
    comparisons = {}
    for comparator in POLICY_NAMES:
        if comparator == "calibrated_hybrid":
            continue
        diffs = np.asarray([
            r["policies"]["calibrated_hybrid"]["point_metrics"]["false_alert_count"]
            - r["policies"][comparator]["point_metrics"]["false_alert_count"]
            for r in per_seed
        ], dtype=float)
        test = wilcoxon(diffs, alternative="two-sided", method="auto", zero_method="wilcox")
        raw_p[comparator] = float(test.pvalue)
        comparisons[comparator] = {
            "paired_difference_definition": "calibrated hybrid minus comparator false-positive ticks; positive favors comparator",
            "mean_paired_difference_ticks": round(float(diffs.mean()), 4),
            "median_paired_difference_ticks": round(float(np.median(diffs)), 4),
            "wilcoxon_statistic": float(test.statistic),
            "p_value_two_sided": float(test.pvalue),
        }
    adjusted = holm_adjust(raw_p)
    for name in comparisons:
        comparisons[name]["p_value_holm_adjusted"] = adjusted[name]

    result = {
        "experiment": "extended_matched_seed_replication_202_301",
        "status": "complete",
        "scope": "100 additional noise seeds from the same fixed synthetic generator; not independent workloads",
        "selection_status": "all configurations frozen from the existing matched cohort; no test-cohort tuning",
        "seeds": SEEDS,
        "split": {"warmup_fit_rows": TRAIN_ROWS, "scored_rows": N_SAMPLES - TRAIN_ROWS},
        "configs": configs,
        "control_chart_thresholds": thresholds,
        "summary": policy_summaries,
        "paired_tests_primary_false_positive_ticks": {
            "method": "two-sided paired Wilcoxon signed-rank; Holm correction across five comparisons",
            "interpretation_limit": "inference is only over noise seeds from this one generator",
            "comparisons_vs_calibrated_hybrid": comparisons,
        },
        "per_seed": per_seed,
        "provenance": {
            "started_completed_utc": datetime.now(timezone.utc).isoformat(),
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "packages": {"numpy": np.__version__, "pandas": pd.__version__, "scipy": scipy.__version__, "scikit_learn": sklearn.__version__},
            "protocol_sha256": protocol_hash,
            "protocol_sha256_at_completion": sha256(PROTOCOL),
            "source_cohort_sha256": frozen_hash,
            "script_sha256": sha256(Path(__file__)),
            "generator_sha256": sha256(HERE / "generate_telemetry_data.py"),
            "analysis_sha256": sha256(HERE / "validation_only_calibration.py"),
            "control_chart_analysis_sha256": sha256(HERE / "expanded_control_chart_extension.py"),
            "dataset_sha256_by_seed": data_hashes,
            "unique_dataset_hashes": len(set(data_hashes.values())),
            "bootstrap_replicates": BOOTSTRAPS,
            "bootstrap_seed": BOOTSTRAP_SEED,
            "reproduction_command": "python reproduction/extended_seed_replication_202_301.py",
        },
    }
    if result["provenance"]["protocol_sha256"] != result["provenance"]["protocol_sha256_at_completion"]:
        raise AssertionError("Protocol changed during evaluation")
    OUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": result["status"],
        "seeds": [SEEDS[0], SEEDS[-1]],
        "summary": {
            p: {m: vals["mean"] for m, vals in v["point_metrics"].items()}
            for p, v in policy_summaries.items()
        },
        "paired_tests": comparisons,
        "output": str(OUT),
    }, indent=2))


if __name__ == "__main__":
    main()
