"""
Reproducible empirical evaluation suite for KubeRevive.

This script replaces the earlier version, which synthesised both the KubeRevive
and the "traditional SRE" timings with random draws. Every number produced here
is measured by executing the project's actual detector and actuator code on
identical, seeded fault traces.

Experiments
-----------
E1  Point-wise anomaly detection on the labelled 1,500-sample telemetry file.
    Four detectors are evaluated on the same rows: a conventional static
    threshold baseline, rolling z-score alone, Isolation Forest alone, and the
    KubeRevive hybrid rule (z-score OR Isolation Forest OR critical values).

E2  Deterministic closed-loop fault-response trials. For each of four fault
    scenarios we run 10 seeded trials on the project's MockMicroservice. The
    static-threshold detector and the KubeRevive detector observe the SAME
    telemetry stream; both are coupled to the SAME RemediationEngine and the
    SAME scenario-to-action mapping. The only variable is the detection policy.
    We measure ticks-to-first-alert (MTTD proxy) and ticks-to-stabilisation
    (MTTR proxy) for both policies, plus actuator call duration.

All results, including seeds, software versions and dataset hashes, are written
to benchmark/benchmark_results.json and benchmark/empirical_wallclock_trials.json.
"""

import os
import sys
import json
import random
import platform
import hashlib
import importlib
from datetime import datetime, timezone

import numpy as np
import pandas as pd

# Make the capstone package importable when run as a script.
CAPSTONE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, CAPSTONE_ROOT)

from kuberevive.anomaly_detection import RollingZScoreDetector, MetricAnomalyDetector
from kuberevive.simulation import MockMicroservice, ChaosInjector
from kuberevive.actuators import RemediationEngine

# --------------------------------------------------------------------------- #
# Configuration (all thresholds are fixed a priori in the paper)
# --------------------------------------------------------------------------- #
SEED = 42
N_TRIALS_PER_SCENARIO = 10
MAX_TICKS = 60
WARMUP_TICKS = 30
STABILISATION_TICKS = 3
Z_THRESHOLD = 2.75
IF_SCORE_THRESHOLD = 0.65
IF_CONTAMINATION = 0.05
Z_WINDOW = 30

FEATURES = [
    "cpu_usage_pct",
    "memory_usage_pct",
    "latency_ms",
    "error_rate_pct",
    "request_rate_rps",
]

# Conventional static monitoring rules used as the comparison baseline.
STATIC_THRESHOLDS = {
    "cpu_usage_pct": 85.0,
    "memory_usage_pct": 88.0,
    "latency_ms": 500.0,
    "error_rate_pct": 5.0,
}

# Critical-value rules used by KubeRevive (identical for a fair comparison of
# the statistical / multivariate components on the chaos traces where noted).
CRITICAL_THRESHOLDS = {
    "error_rate_pct": 5.0,
    "memory_usage_pct": 88.0,
    "cpu_usage_pct": 90.0,
    "latency_ms": 1000.0,
}

SCENARIO_ACTION = {
    "cpu_spike": "scale_replicas",
    "memory_leak": "restart_service",
    "http_500_storm": "rollback_deployment",
    "latency_burst": "circuit_breaker_trip",
}
SCENARIOS = list(SCENARIO_ACTION)

NORMAL_BOUNDS = {
    "cpu_usage_pct": (0.0, 60.0),
    "memory_usage_pct": (0.0, 70.0),
    "latency_ms": (0.0, 120.0),
    "error_rate_pct": (0.0, 2.0),
}

DATA_PATH = os.path.join(CAPSTONE_ROOT, "data", "sample_telemetry.csv")
BENCHMARK_DIR = os.path.dirname(os.path.abspath(__file__))


# --------------------------------------------------------------------------- #
# Detector policies
# --------------------------------------------------------------------------- #
def static_threshold_alert(sample):
    """Conventional hand-tuned threshold alerting (the comparison baseline)."""
    return any(float(sample.get(k, 0.0)) > v for k, v in STATIC_THRESHOLDS.items())


def critical_alert(sample):
    return any(float(sample.get(k, 0.0)) > v for k, v in CRITICAL_THRESHOLDS.items())


def zscore_alert(z_detector, sample):
    """Alert when any single metric violates the rolling z-score bound."""
    hits = 0
    for feature in FEATURES:
        is_anom, _, _ = z_detector.update_and_check(feature, float(sample.get(feature, 0.0)))
        if is_anom:
            hits += 1
    return hits > 0


def iforest_alert(if_detector, sample):
    is_anom, score = if_detector.score_sample(sample)
    return is_anom or score > IF_SCORE_THRESHOLD


def hybrid_alert(z_detector, if_detector, sample):
    """KubeRevive Algorithm 1: z-score OR Isolation Forest OR critical rule."""
    return (
        zscore_alert(z_detector, sample)
        or iforest_alert(if_detector, sample)
        or critical_alert(sample)
    )


def confusion(y_true, y_pred):
    y_true = np.asarray(y_true, dtype=int)
    y_pred = np.asarray(y_pred, dtype=int)
    tp = int(np.sum((y_true == 1) & (y_pred == 1)))
    fp = int(np.sum((y_true == 0) & (y_pred == 1)))
    fn = int(np.sum((y_true == 1) & (y_pred == 0)))
    tn = int(np.sum((y_true == 0) & (y_pred == 0)))
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    fpr = fp / (fp + tn) if (fp + tn) else 0.0
    return {
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision_pct": round(precision * 100, 2),
        "recall_pct": round(recall * 100, 2),
        "f1_pct": round(f1 * 100, 2),
        "false_alarm_rate_pct": round(fpr * 100, 2),
    }


def healthy(sample):
    return all(
        low <= float(sample.get(k, 0.0)) <= high for k, (low, high) in NORMAL_BOUNDS.items()
    )


# --------------------------------------------------------------------------- #
# E1: point-wise detection on labelled telemetry
# --------------------------------------------------------------------------- #
def evaluate_labelled_telemetry():
    df = pd.read_csv(DATA_PATH)
    y_true = df["is_anomaly"].values
    train = df.iloc[:250]  # first 250 samples are normal baseline

    results = {}

    def row_sample(row):
        return {f: float(row[f]) for f in FEATURES}

    # Static threshold baseline (no training required).
    results["static_threshold"] = confusion(
        y_true, [1 if static_threshold_alert(row_sample(row)) else 0 for _, row in df.iterrows()]
    )

    # Rolling z-score only.
    z_only = RollingZScoreDetector(window_size=Z_WINDOW, z_threshold=Z_THRESHOLD)
    results["zscore_only"] = confusion(
        y_true, [1 if zscore_alert(z_only, row_sample(row)) else 0 for _, row in df.iterrows()]
    )

    # Isolation Forest only, fitted on the labelled normal baseline.
    if_only = MetricAnomalyDetector(contamination=IF_CONTAMINATION)
    if_only.fit(train)
    results["iforest_only"] = confusion(
        y_true, [1 if iforest_alert(if_only, row_sample(row)) else 0 for _, row in df.iterrows()]
    )

    # KubeRevive hybrid. Fresh instances so ablation results are independent.
    z_hyb = RollingZScoreDetector(window_size=Z_WINDOW, z_threshold=Z_THRESHOLD)
    if_hyb = MetricAnomalyDetector(contamination=IF_CONTAMINATION)
    if_hyb.fit(train)
    results["kuberevive_hybrid"] = confusion(
        y_true,
        [1 if hybrid_alert(z_hyb, if_hyb, row_sample(row)) else 0 for _, row in df.iterrows()],
    )

    return results, int(len(df)), int(np.sum(y_true))


# --------------------------------------------------------------------------- #
# E2: deterministic closed-loop fault-response trials
# --------------------------------------------------------------------------- #
def _run_one_policy(scenario, trial_seed, policy):
    """
    Execute a single policy on a fresh service replica. Both policies receive
    the same seed, so their fault trajectories (including noise) are identical.
    """
    random.seed(trial_seed)
    np.random.seed(trial_seed)

    service = MockMicroservice()
    injector = ChaosInjector(service)

    # Warm-up: collect a real baseline from the healthy service and fit IF.
    baseline_rows = []
    for _ in range(WARMUP_TICKS):
        state = service.step_tick()
        baseline_rows.append({f: float(state[f]) for f in FEATURES})
    baseline_df = pd.DataFrame(baseline_rows)
    if_det = MetricAnomalyDetector(contamination=IF_CONTAMINATION)
    if_det.fit(baseline_df)
    z_det = RollingZScoreDetector(window_size=Z_WINDOW, z_threshold=Z_THRESHOLD)

    # Keep z-statistics warm but do not collect alerts before injection.
    for row in baseline_rows:
        for f in FEATURES:
            z_det.update_and_check(f, row[f])

    engine = RemediationEngine(cooldown_seconds=0, dry_run=False)
    injector.inject_fault(scenario)

    detect_tick = None
    recover_tick = None
    streak = 0
    action_done = False
    actuation_ms = None
    actuation_status = None
    action = SCENARIO_ACTION[scenario]

    for tick in range(1, MAX_TICKS + 1):
        state = service.step_tick()
        sample = {f: float(state[f]) for f in FEATURES}

        if detect_tick is None:
            alert = (
                static_threshold_alert(sample)
                if policy == "static"
                else hybrid_alert(z_det, if_det, sample)
            )
            if alert:
                detect_tick = tick

        if detect_tick is not None and not action_done:
            plan = {
                "plan_id": f"{scenario}-{policy}-{trial_seed}",
                "target_service": service.service_name,
                "primary_action": action,
            }
            result = engine.execute_plan(plan, service_instance=service)
            actuation_ms = result.get("duration_ms")
            actuation_status = result.get("status")
            action_done = True
            # A rejected or unexecuted action cannot be counted as a
            # successful post-action stabilization in this experiment.
            if actuation_status != "SUCCESS":
                break

        # The current sample was collected before execution on the detection
        # tick; only subsequent observations can establish post-action health.
        if action_done and tick > detect_tick and recover_tick is None:
            streak = streak + 1 if healthy(sample) else 0
            if streak >= STABILISATION_TICKS:
                recover_tick = tick

        if recover_tick is not None:
            break

    return {
        "detect_tick": detect_tick,
        "recover_tick": recover_tick,
        "actuation_duration_ms": actuation_ms,
        "actuation_status": actuation_status,
        "action": action,
    }


def run_closed_loop_trials():
    trials = []
    for s_idx, scenario in enumerate(SCENARIOS):
        for trial in range(N_TRIALS_PER_SCENARIO):
            trial_seed = SEED + s_idx * 1000 + trial
            static = _run_one_policy(scenario, trial_seed, "static")
            kube = _run_one_policy(scenario, trial_seed, "kuberevive")
            trials.append({
                "scenario": scenario,
                "trial": trial,
                "seed": trial_seed,
                "static_detect_tick": static["detect_tick"],
                "kuberevive_detect_tick": kube["detect_tick"],
                "static_recover_tick": static["recover_tick"],
                "kuberevive_recover_tick": kube["recover_tick"],
                "action": kube["action"],
                "actuation_duration_ms": kube["actuation_duration_ms"],
                "actuation_status": kube["actuation_status"],
                "static_actuation_duration_ms": static["actuation_duration_ms"],
                "static_actuation_status": static["actuation_status"],
                "max_ticks": MAX_TICKS,
                "healthy_bounds": NORMAL_BOUNDS,
            })
    return trials


def summarise_trials(trials):
    def stats(values):
        clean = [v for v in values if v is not None]
        if not clean:
            return {"n": 0, "mean": None, "std": None, "min": None, "max": None}
        arr = np.asarray(clean, dtype=float)
        return {
            "n": len(clean),
            "mean": round(float(np.mean(arr)), 3),
            "std": round(float(np.std(arr, ddof=1)) if len(arr) > 1 else 0.0, 3),
            "min": round(float(np.min(arr)), 3),
            "max": round(float(np.max(arr)), 3),
        }

    out = {
        "total_trials": len(trials),
        "ticks_are_seconds": True,
        "per_scenario": {},
    }
    for scenario in SCENARIOS:
        subset = [t for t in trials if t["scenario"] == scenario]
        out["per_scenario"][scenario] = {
            "static_detect": stats([t["static_detect_tick"] for t in subset]),
            "kuberevive_detect": stats([t["kuberevive_detect_tick"] for t in subset]),
            "static_recover": stats([t["static_recover_tick"] for t in subset]),
            "kuberevive_recover": stats([t["kuberevive_recover_tick"] for t in subset]),
        }

    out["overall"] = {
        "static_detect": stats([t["static_detect_tick"] for t in trials]),
        "kuberevive_detect": stats([t["kuberevive_detect_tick"] for t in trials]),
        "static_recover": stats([t["static_recover_tick"] for t in trials]),
        "kuberevive_recover": stats([t["kuberevive_recover_tick"] for t in trials]),
        "actuation_duration_ms": stats([t["actuation_duration_ms"] for t in trials]),
    }

    for metric in ("detect", "recover"):
        s = out["overall"][f"static_{metric}"]["mean"]
        k = out["overall"][f"kuberevive_{metric}"]["mean"]
        out["overall"][f"{metric}_reduction_pct"] = (
            round((1 - k / s) * 100, 2) if s else None
        )

    out["detection_rate"] = {
        "static": sum(t["static_detect_tick"] is not None for t in trials),
        "kuberevive": sum(t["kuberevive_detect_tick"] is not None for t in trials),
    }
    out["stabilisation_rate"] = {
        "static": sum(t["static_recover_tick"] is not None for t in trials),
        "kuberevive": sum(t["kuberevive_recover_tick"] is not None for t in trials),
    }
    return out


def provenance():
    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "seed": SEED,
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "packages": {
            name: getattr(importlib.import_module(name), "__version__", "unknown")
            for name in ("numpy", "pandas", "sklearn", "scipy")
        },
        "dataset_sha256": hashlib.sha256(open(DATA_PATH, "rb").read()).hexdigest(),
        "commands": [
            "python benchmark/generate_telemetry_data.py",
            "python benchmark/run_benchmark.py",
            "python benchmark/generate_charts.py",
        ],
        "note": (
            "No random human-response baselines are used. The comparison baseline "
            "is a deterministic static-threshold detector evaluated on identical "
            "seeded fault traces with identical actuators. The optional PyTorch "
            "temporal autoencoder branch was not active in this run."
        ),
    }


def main():
    random.seed(SEED)
    np.random.seed(SEED)

    print("[*] E1: evaluating detectors on labelled telemetry ...")
    labelled, n_samples, n_anomalies = evaluate_labelled_telemetry()

    print("[*] E2: running deterministic closed-loop fault trials ...")
    trials = run_closed_loop_trials()
    trial_summary = summarise_trials(trials)

    results = {
        "schema_version": 2,
        "supersedes": "earlier benchmark_results.json with random human-response draws",
        "provenance": provenance(),
        "configuration": {
            "z_window": Z_WINDOW,
            "z_threshold": Z_THRESHOLD,
            "if_estimators": 100,
            "if_contamination": IF_CONTAMINATION,
            "static_thresholds": STATIC_THRESHOLDS,
            "critical_thresholds": CRITICAL_THRESHOLDS,
            "warmup_ticks": WARMUP_TICKS,
            "stabilisation_ticks": STABILISATION_TICKS,
            "max_ticks": MAX_TICKS,
            "trials_per_scenario": N_TRIALS_PER_SCENARIO,
        },
        "e1_labelled_detection": {
            "dataset": os.path.relpath(DATA_PATH, CAPSTONE_ROOT),
            "total_samples": n_samples,
            "total_anomalies": n_anomalies,
            "detectors": labelled,
        },
        "e2_closed_loop": trial_summary,
    }

    out_json = os.path.join(BENCHMARK_DIR, "benchmark_results.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    trials_json = os.path.join(BENCHMARK_DIR, "empirical_wallclock_trials.json")
    with open(trials_json, "w", encoding="utf-8") as f:
        json.dump({
            "schema_version": 2,
            "supersedes": "earlier 40-trial artifact reporting 39/40 and random timings",
            "description": "Measured ticks-to-detect and ticks-to-stabilise on seeded fault traces.",
            "trials": trials,
        }, f, indent=2)

    print(f"[+] Wrote {out_json}")
    print(f"[+] Wrote {trials_json}")
    ov = trial_summary["overall"]
    print(f"    Detection: static {ov['static_detect']['mean']}s vs "
          f"KubeRevive {ov['kuberevive_detect']['mean']}s "
          f"({trial_summary['overall']['detect_reduction_pct']}% reduction)")
    return results


if __name__ == "__main__":
    main()
