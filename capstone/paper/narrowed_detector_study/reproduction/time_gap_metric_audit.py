#!/usr/bin/env python3
"""Audit sample-index vs elapsed-time event evaluation on AIOps18.

Requires numpy, pandas, scikit-learn, and h5py. It does not download or copy
source data. The HDF reader targets the official pandas fixed-format file.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import pickle
import platform
import sys
import zipfile
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

import h5py
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import IsolationForest


GAP_MULTIPLIER = 1.5
FIT_FRACTION = 0.20
WINDOW = 30
MIN_HISTORY = 10
Z_THRESHOLD = 4.0
EWMA_ALPHA = 0.20
EWMA_THRESHOLD = 5.0
CUSUM_K = 0.5
CUSUM_H = 20.0
IF_CONTAMINATION = 0.01
IF_TREES = 100
RANDOM_STATE = 42
METHODS = (
    "static_3sigma",
    "prior_rolling_z4",
    "ewma_a0.20_h5",
    "cusum_k0.5_h20",
    "isolation_forest_c0.01",
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def mode_positive_delta(timestamps: np.ndarray) -> int:
    delta = np.diff(timestamps.astype(np.int64, copy=False))
    positive = delta[delta > 0]
    if positive.size == 0:
        raise ValueError("No positive timestamp differences in training series")
    values, counts = np.unique(positive, return_counts=True)
    return int(values[np.argmax(counts)])


def load_train_zip(path: Path) -> dict[str, dict[str, np.ndarray]]:
    series: dict[str, dict[str, list]] = {}
    with zipfile.ZipFile(path) as archive:
        csv_members = [name for name in archive.namelist()
                       if Path(name).name == "phase2_train.csv" and "__MACOSX" not in name]
        if len(csv_members) != 1:
            raise ValueError(f"Expected one phase2_train.csv member; found {csv_members}")
        with archive.open(csv_members[0]) as raw:
            reader = csv.DictReader(line.decode("utf-8") for line in raw)
            expected = {"timestamp", "value", "label", "KPI ID"}
            if set(reader.fieldnames or ()) != expected:
                raise ValueError(f"Unexpected train columns: {reader.fieldnames}")
            for row in reader:
                key = row["KPI ID"]
                bucket = series.setdefault(key, {"timestamps": [], "values": [], "labels": []})
                bucket["timestamps"].append(int(row["timestamp"]))
                bucket["values"].append(float(row["value"]))
                bucket["labels"].append(int(row["label"]))
    return {
        key: {name: np.asarray(values, dtype=np.int64 if name != "values" else np.float64)
              for name, values in row.items()}
        for key, row in series.items()
    }


def load_test_hdf(path: Path) -> dict[str, dict[str, np.ndarray]]:
    """Read values/timestamps/labels/IDs from the official HDF in bounded chunks."""
    with h5py.File(path, "r") as hdf:
        required = ("data/block0_values", "data/block1_values", "data/block2_values")
        if any(key not in hdf for key in required):
            raise ValueError("HDF structure differs from the pinned official fixed-format archive")
        timestamps_labels = hdf["data/block1_values"]
        values_ds = hdf["data/block0_values"]
        id_payload = hdf["data/block2_values"][0]
        ids = pickle.loads(np.asarray(id_payload, dtype=np.uint8).tobytes()).reshape(-1)
        if len(ids) != timestamps_labels.shape[0]:
            raise ValueError("HDF IDs and timestamp/label row counts differ")
        # The ID array is dataset metadata; decode it once, then read numeric blocks.
        test_values = values_ds[:, 0]
        ts_labels = timestamps_labels[:, :]

    series: dict[str, dict[str, list]] = {}
    for item in dict.fromkeys(ids.tolist()):
        key = str(item)
        # Equality on the object array runs in NumPy rather than a Python row loop.
        positions = np.flatnonzero(ids == item)
        series[key] = {
            "timestamps": ts_labels[positions, 0].astype(np.int64, copy=False),
            "labels": ts_labels[positions, 1].astype(np.int64, copy=False),
            "values": test_values[positions].astype(np.float64, copy=False),
        }
    return series


def finite_sample_sd(values: np.ndarray) -> float:
    if len(values) < 2:
        return 0.0
    return float(np.std(values, ddof=1))


def predict_one(train: np.ndarray, test: np.ndarray, method: str) -> np.ndarray:
    """Produce predictions without receiving labels or timestamps."""
    train = np.asarray(train, dtype=np.float64)
    test = np.asarray(test, dtype=np.float64)
    if not np.all(np.isfinite(train)) or not np.all(np.isfinite(test)):
        raise ValueError("Non-finite values require an explicit missingness protocol")
    mean = float(np.mean(train))
    sd = finite_sample_sd(train)
    flags = np.zeros(len(test), dtype=bool)

    if method == "static_3sigma":
        if sd > 0:
            flags = np.abs((test - mean) / sd) > 3.0
    elif method == "prior_rolling_z4":
        history = deque(float(x) for x in train[-WINDOW:])
        for i, value in enumerate(test):
            if len(history) >= MIN_HISTORY:
                local = np.fromiter(history, dtype=np.float64)
                local_sd = finite_sample_sd(local)
                if local_sd > 0 and abs(value - float(np.mean(local))) / local_sd > Z_THRESHOLD:
                    flags[i] = True
            history.append(float(value))
            if len(history) > WINDOW:
                history.popleft()
    elif method == "ewma_a0.20_h5":
        if sd > 0:
            state = 0.0
            standardized = (test - mean) / sd
            for i, value in enumerate(standardized):
                state = EWMA_ALPHA * float(value) + (1.0 - EWMA_ALPHA) * state
                flags[i] = abs(state) > EWMA_THRESHOLD
    elif method == "cusum_k0.5_h20":
        if sd > 0:
            positive = negative = 0.0
            for i, value in enumerate((test - mean) / sd):
                positive = max(0.0, positive + float(value) - CUSUM_K)
                negative = max(0.0, negative - float(value) - CUSUM_K)
                if positive > CUSUM_H or negative > CUSUM_H:
                    flags[i] = True
                    positive = negative = 0.0
    elif method == "isolation_forest_c0.01":
        model = IsolationForest(n_estimators=IF_TREES, contamination=IF_CONTAMINATION,
                                random_state=RANDOM_STATE, n_jobs=1)
        model.fit(train.reshape(-1, 1))
        flags = model.predict(test.reshape(-1, 1)) == -1
    else:
        raise ValueError(f"Unknown method: {method}")
    return flags


def runs(flags: np.ndarray, timestamps: np.ndarray, cadence: int, gap_aware: bool):
    active = np.flatnonzero(flags)
    if active.size == 0:
        return []
    events = []
    start = previous = int(active[0])
    for raw_index in active[1:]:
        index = int(raw_index)
        split = index != previous + 1
        if gap_aware and index == previous + 1:
            split = (int(timestamps[index]) - int(timestamps[previous])) > GAP_MULTIPLIER * cadence
        if split:
            events.append((start, previous))
            start = index
        previous = index
    events.append((start, previous))
    return events


def interval(events, timestamps, cadence, gap_aware):
    if gap_aware:
        return [(int(timestamps[start]), int(timestamps[end]) + cadence, start, end)
                for start, end in events]
    # Index intervals use row coordinates; the time fields are unused by the matcher.
    return [(start, end + 1, start, end) for start, end in events]


def match_events(pred_events, true_events, timestamps, cadence, gap_aware):
    pred = interval(pred_events, timestamps, cadence, gap_aware)
    truth = interval(true_events, timestamps, cadence, gap_aware)
    i = j = 0
    matches = []
    while i < len(pred) and j < len(truth):
        p_start, p_end, p_i, p_j = pred[i]
        t_start, t_end, t_i, t_j = truth[j]
        if max(p_start, t_start) < min(p_end, t_end):
            matches.append((i, j, p_i, p_j, t_i, t_j))
            i += 1
            j += 1
        elif p_end <= t_start:
            i += 1
        else:
            j += 1
    return matches


def event_metrics(flags, labels, timestamps, cadence, gap_aware):
    alert_events = runs(flags, timestamps, cadence, gap_aware)
    true_events = runs(labels.astype(bool), timestamps, cadence, gap_aware)
    matches = match_events(alert_events, true_events, timestamps, cadence, gap_aware)
    tp = len(matches)
    precision = tp / len(alert_events) if alert_events else None
    recall = tp / len(true_events) if true_events else None
    if not true_events and not alert_events:
        f1 = None
    elif tp == 0:
        f1 = 0.0
    else:
        f1 = 2 * precision * recall / (precision + recall)
    delays = []
    for _, _, p_start, p_end, t_start, _ in matches:
        alert_idx = next((k for k in range(p_start, p_end + 1) if flags[k]), None)
        if alert_idx is not None:
            delays.append(max(0, int(timestamps[alert_idx]) - int(timestamps[t_start])))
    false_events = len(alert_events) - tp
    exposure_h = len(labels) * cadence / 3600.0
    return {
        "n_true_events": len(true_events),
        "n_alert_events": len(alert_events),
        "matched_events": tp,
        "false_alert_episodes": false_events,
        "event_precision": precision,
        "event_recall": recall,
        "event_f1": f1,
        "median_detected_event_delay_seconds": float(np.median(delays)) if delays else None,
        "false_alert_episodes_per_1000_observed_hours": false_events / exposure_h * 1000.0 if exposure_h else None,
    }


def summarize(rows, method, view, metric):
    values = [row["methods"][method][view][metric] for row in rows
              if row["methods"][method][view][metric] is not None]
    if not values:
        return {"n_streams": 0, "mean": None, "median": None, "q1": None, "q3": None}
    return {
        "n_streams": len(values),
        "mean": float(np.mean(values)),
        "median": float(np.median(values)),
        "q1": float(np.quantile(values, 0.25)),
        "q3": float(np.quantile(values, 0.75)),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--train-zip", type=Path, required=True)
    parser.add_argument("--test-hdf", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    protocol_path = Path(__file__).with_name("time_gap_metric_audit_PROTOCOL.md")

    train = load_train_zip(args.train_zip)
    test = load_test_hdf(args.test_hdf)
    if set(train) != set(test) or len(train) != 29:
        raise ValueError(f"Expected matching 29 KPI IDs, got train={len(train)} test={len(test)}")

    per_stream = []
    for key in sorted(train):
        tr = train[key]
        te = test[key]
        if len(tr["timestamps"]) < 30 or len(te["timestamps"]) < 1:
            raise ValueError(f"Insufficient rows for KPI {key}")
        if np.any(np.diff(tr["timestamps"]) < 0) or np.any(np.diff(te["timestamps"]) < 0):
            raise ValueError(f"Source order is not chronological for KPI {key}")
        cadence = mode_positive_delta(tr["timestamps"])
        fit_n = max(30, int(np.floor(len(tr["values"]) * FIT_FRACTION)))
        fit_values = tr["values"][:fit_n]
        test_values = te["values"]
        test_times = te["timestamps"]
        test_labels = te["labels"].astype(bool)
        test_deltas = np.diff(test_times)
        long_gaps = test_deltas > GAP_MULTIPLIER * cadence
        gap_excess_seconds = float(np.sum(np.maximum(0, test_deltas[long_gaps] - cadence)))
        exposure_hours = len(test_times) * cadence / 3600.0

        # Generate and hash all predictions before any evaluation-label scoring.
        predictions = {}
        prediction_hashes = {}
        for method in METHODS:
            flags = predict_one(fit_values, test_values, method)
            predictions[method] = flags
            prediction_hashes[method] = hashlib.sha256(flags.tobytes()).hexdigest()

        method_rows = {}
        for method, flags in predictions.items():
            point = {
                "tp": int(np.sum(flags & test_labels)),
                "fp": int(np.sum(flags & ~test_labels)),
                "fn": int(np.sum(~flags & test_labels)),
                "tn": int(np.sum(~flags & ~test_labels)),
            }
            denom = point["tp"] + point["fp"]
            point["precision"] = point["tp"] / denom if denom else None
            denom = point["tp"] + point["fn"]
            point["recall"] = point["tp"] / denom if denom else None
            p, r = point["precision"], point["recall"]
            if point["tp"] + point["fn"] == 0 and point["tp"] + point["fp"] == 0:
                point["f1"] = None
            elif point["tp"] == 0:
                point["f1"] = 0.0
            else:
                point["f1"] = 2 * p * r / (p + r)
            denom = point["fp"] + point["tn"]
            point["fpr"] = point["fp"] / denom if denom else None
            method_rows[method] = {
                "prediction_sha256": prediction_hashes[method],
                "pointwise": point,
                "index_contiguous": event_metrics(flags, test_labels, test_times, cadence, False),
                "gap_aware": event_metrics(flags, test_labels, test_times, cadence, True),
            }
        per_stream.append({
            "kpi_id": key,
            "n_fit_rows": fit_n,
            "n_test_rows": len(test_times),
            "n_test_positive_labels": int(test_labels.sum()),
            "training_modal_cadence_seconds": cadence,
            "test_timestamp_gaps_over_1_5x_cadence": int(long_gaps.sum()),
            "total_excess_gap_duration_seconds": gap_excess_seconds,
            "test_max_timestamp_gap_seconds": int(np.diff(test_times).max(initial=0)),
            "test_observed_exposure_hours": exposure_hours,
            "methods": method_rows,
        })

    summary = {}
    metric_names = (
        "false_alert_episodes_per_1000_observed_hours",
        "event_precision", "event_recall", "event_f1",
        "median_detected_event_delay_seconds",
    )
    for method in METHODS:
        summary[method] = {}
        for view in ("index_contiguous", "gap_aware"):
            summary[method][view] = {metric: summarize(per_stream, method, view, metric)
                                     for metric in metric_names}
        summary[method]["gap_aware_minus_index_median"] = {}
        for metric in metric_names:
            paired = [(row["methods"][method]["gap_aware"][metric],
                       row["methods"][method]["index_contiguous"][metric])
                      for row in per_stream]
            deltas = [a - b for a, b in paired if a is not None and b is not None]
            summary[method]["gap_aware_minus_index_median"][metric] = {
                "n_paired_streams": len(deltas),
                "median_delta": float(np.median(deltas)) if deltas else None,
                "mean_delta": float(np.mean(deltas)) if deltas else None,
            }

    result = {
        "experiment": "AIOps18 sample-index versus elapsed-time event metric audit",
        "status": "complete",
        "protocol_sha256": sha256_file(protocol_path),
        "protocol_unchanged": True,
        "data": {
            "train_archive_sha256": sha256_file(args.train_zip),
            "test_hdf_sha256": sha256_file(args.test_hdf),
            "n_kpis": len(per_stream),
            "train_label_access_for_fit": False,
            "test_labels_used_for_prediction_or_selection": False,
            "test_labels_used_only_for_final_scoring": True,
        },
        "settings": {
            "fit_fraction": FIT_FRACTION,
            "gap_multiplier": GAP_MULTIPLIER,
            "methods": list(METHODS),
            "event_match": "one-to-one chronological overlap; sample spans for index view, [t,t+cadence) intervals for gap-aware view",
            "exposure": "test row count x training modal cadence; long unobserved gaps excluded",
        },
        "summary_descriptive_only": summary,
        "per_stream": per_stream,
        "provenance": {
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "python": sys.version,
            "platform": platform.platform(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scikit_learn": sklearn.__version__,
            "script_sha256": sha256_file(Path(__file__)),
            "reproduction_command": "python reproduction/time_gap_metric_audit.py --train-zip <phase2_train.csv.zip> --test-hdf <phase2_ground_truth.hdf> --output reproduction/time_gap_metric_audit_results.json",
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
