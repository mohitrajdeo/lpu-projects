"""Evaluate fixed univariate detectors on Microsoft's public cloud telemetry."""

from __future__ import annotations

import hashlib
import json
import platform
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median

import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import IsolationForest


HERE = Path(__file__).resolve().parent
DATA = HERE / "datasets" / "microsoft_cloud_monitoring" / "data"
LICENSE = DATA.parent / "LICENSE"
README = DATA.parent / "README.md"
SOURCE_MANIFEST = DATA.parent / "SOURCE_MANIFEST.json"
PROTOCOL = HERE / "microsoft_cloud_monitoring_external_eval_PROTOCOL.md"
OUT = HERE / "microsoft_cloud_monitoring_external_eval_results.json"
SEED = 42


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def contiguous_runs(values: np.ndarray) -> int:
    x = np.asarray(values, dtype=bool)
    return int(np.sum(x & ~np.r_[False, x[:-1]]))


def regions(labels: np.ndarray) -> list[tuple[int, int]]:
    x = np.asarray(labels, dtype=bool)
    starts = np.flatnonzero(x & ~np.r_[False, x[:-1]])
    ends = np.flatnonzero(x & ~np.r_[x[1:], False])
    return list(zip(starts.tolist(), ends.tolist()))


def metric_row(labels: np.ndarray, predictions: np.ndarray) -> dict:
    y = np.asarray(labels, dtype=bool)
    p = np.asarray(predictions, dtype=bool)
    tp = int(np.sum(y & p))
    fp = int(np.sum(~y & p))
    fn = int(np.sum(y & ~p))
    tn = int(np.sum(~y & ~p))
    precision = tp / (tp + fp) if tp + fp else (0.0 if fn > 0 else None)
    recall = tp / (tp + fn) if tp + fn else None
    f1 = (2 * precision * recall / (precision + recall)
          if precision is not None and recall is not None and precision + recall else
          (0.0 if precision is not None and recall is not None else None))
    delays = []
    covered = 0
    for start, end in regions(y):
        hits = np.flatnonzero(p[start:end + 1])
        if len(hits):
            covered += 1
            delays.append(int(hits[0]))
    fp_mask = p & ~y
    return {
        "n_scored_points": int(len(y)),
        "positive_label_points": int(np.sum(y)),
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision_pct": None if precision is None else round(100 * precision, 4),
        "recall_pct": None if recall is None else round(100 * recall, 4),
        "f1_pct": None if f1 is None else round(100 * f1, 4),
        "false_positive_rate_pct": round(100 * fp / (fp + tn), 4) if fp + tn else None,
        "false_positive_ticks": fp,
        "contiguous_alert_runs": contiguous_runs(p),
        "false_positive_label_runs": contiguous_runs(fp_mask),
        "positive_label_regions": len(regions(y)),
        "covered_positive_label_regions": covered,
        "mean_detection_delay_samples": round(float(np.mean(delays)), 4) if delays else None,
        "max_detection_delay_samples": max(delays) if delays else None,
    }


def detectors(train: np.ndarray, values: np.ndarray) -> dict[str, np.ndarray]:
    mu = float(np.mean(train))
    sd = float(np.std(train, ddof=1))
    if not np.isfinite(sd) or sd <= 1e-12:
        sd = 1.0
    standardized = (values - mu) / sd

    static = np.abs(standardized) > 3.0

    history = list(train[-30:])
    rolling = np.zeros(len(values), dtype=bool)
    for i, value in enumerate(values):
        prior = np.asarray(history[-30:], dtype=float)
        if len(prior) >= 10:
            prior_sd = float(np.std(prior, ddof=1))
            if not np.isfinite(prior_sd) or prior_sd <= 1e-12:
                prior_sd = 1e-12
            prior_z = abs((float(value) - float(np.mean(prior))) / prior_sd)
            rolling[i] = prior_z > 4.0
        history.append(float(value))

    ewma = np.zeros(len(values), dtype=bool)
    state = 0.0
    for i, z_value in enumerate(standardized):
        state = 0.20 * float(z_value) + 0.80 * state
        ewma[i] = abs(state) > 5.0

    cusum = np.zeros(len(values), dtype=bool)
    positive = negative = 0.0
    for i, z_value in enumerate(standardized):
        positive = max(0.0, positive + float(z_value) - 0.5)
        negative = max(0.0, negative - float(z_value) - 0.5)
        if positive > 20.0 or negative > 20.0:
            cusum[i] = True
            positive = negative = 0.0

    forest = IsolationForest(
        n_estimators=100, contamination=0.01, random_state=SEED
    )
    forest.fit(np.asarray(train, dtype=float).reshape(-1, 1))
    if_alert = forest.predict(np.asarray(values, dtype=float).reshape(-1, 1)) == -1

    return {
        "static_3sigma": static,
        "prior_rolling_z4": rolling,
        "two_sided_ewma_a0.20_h5": ewma,
        "two_sided_cusum_k0.5_h20": cusum,
        "isolation_forest_c0.01": if_alert,
        "rolling_z4_or_iforest": rolling | if_alert,
    }


def summarize(rows: list[dict]) -> dict:
    methods = list(rows[0]["metrics"])
    fields = (
        "precision_pct", "recall_pct", "f1_pct", "false_positive_rate_pct",
        "false_positive_ticks", "contiguous_alert_runs", "false_positive_label_runs",
        "mean_detection_delay_samples",
    )
    out = {}
    for method in methods:
        out[method] = {}
        for field in fields:
            vals = [r["metrics"][method][field] for r in rows]
            numeric = [float(v) for v in vals if v is not None]
            out[method][field] = {
                "n_series_with_value": len(numeric),
                "mean": round(mean(numeric), 4) if numeric else None,
                "median": round(median(numeric), 4) if numeric else None,
                "q1": round(float(np.percentile(numeric, 25)), 4) if numeric else None,
                "q3": round(float(np.percentile(numeric, 75)), 4) if numeric else None,
            }
    return out


def pooled(rows: list[dict]) -> dict:
    out = {}
    for method in rows[0]["metrics"]:
        counts = {key: sum(r["metrics"][method][key] for r in rows)
                  for key in ("tp", "fp", "fn", "tn", "n_scored_points", "positive_label_points")}
        tp, fp, fn, tn = counts["tp"], counts["fp"], counts["fn"], counts["tn"]
        precision = tp / (tp + fp) if tp + fp else (0.0 if fn > 0 else None)
        recall = tp / (tp + fn) if tp + fn else None
        f1 = (2 * precision * recall / (precision + recall)
              if precision is not None and recall is not None and precision + recall else
              (0.0 if precision is not None and recall is not None else None))
        out[method] = {
            **counts,
            "precision_pct": None if precision is None else round(100 * precision, 4),
            "recall_pct": None if recall is None else round(100 * recall, 4),
            "f1_pct": None if f1 is None else round(100 * f1, 4),
            "false_positive_rate_pct": round(100 * fp / (fp + tn), 4) if fp + tn else None,
        }
    return out


def main() -> None:
    if not PROTOCOL.is_file() or not DATA.is_dir() or not SOURCE_MANIFEST.is_file():
        raise FileNotFoundError("Dataset and frozen protocol must exist before evaluation")
    protocol_hash = sha256(PROTOCOL)
    source_manifest = json.loads(SOURCE_MANIFEST.read_text(encoding="utf-8"))
    if source_manifest.get("source_revision") != "6a07a53c2fac495fb6831811df4c980d6c04bd10":
        raise ValueError("Dataset snapshot revision does not match the frozen source")
    files = sorted(DATA.rglob("*.csv"), key=lambda p: p.relative_to(DATA).as_posix())
    if len(files) != 60:
        raise ValueError(f"Expected 60 CSV files in the pinned snapshot, found {len(files)}")

    per_series = []
    raw_rows = total_labels = total_missing_values = total_train_labels = 0
    domain_rows: dict[str, list[dict]] = defaultdict(list)
    dataset_hashes = {}
    for path in files:
        relative = path.relative_to(DATA).as_posix()
        domain = Path(relative).parts[0]
        frame = pd.read_csv(path)
        required = {"TimeStamp", "Value", "Label"}
        if not required.issubset(frame.columns):
            raise ValueError(f"Unexpected schema in {relative}: {list(frame.columns)}")
        timestamps = pd.to_datetime(frame["TimeStamp"], utc=True, errors="coerce")
        if timestamps.isna().any() or (timestamps.diff().dropna().dt.total_seconds() < 0).any():
            raise ValueError(f"Invalid or nonmonotone timestamps in source order: {relative}")
        if not set(frame["Label"].dropna().astype(int).unique()).issubset({0, 1}):
            raise ValueError(f"Nonbinary labels in {relative}")

        values = pd.to_numeric(frame["Value"], errors="coerce").to_numpy(dtype=float)
        labels = frame["Label"].fillna(0).to_numpy(dtype=int)
        n = len(frame)
        split = max(30, int(np.floor(0.20 * n)))
        train_mask = np.isfinite(values[:split])
        test_mask = np.isfinite(values[split:])
        train = values[:split][train_mask]
        test_values = values[split:][test_mask]
        test_labels = labels[split:][test_mask]
        if len(train) < 30 or len(test_values) == 0:
            raise ValueError(f"Insufficient finite observations in {relative}")

        preds = detectors(train, test_values)
        metrics = {name: metric_row(test_labels, pred) for name, pred in preds.items()}
        row = {
            "series": relative,
            "domain": domain,
            "n_source_rows": n,
            "split_index_raw_rows": split,
            "n_training_finite_points": int(len(train)),
            "n_scored_finite_points": int(len(test_values)),
            "n_missing_values_total": int(np.sum(~np.isfinite(values))),
            "n_training_positive_labels_posthoc_only": int(np.sum(labels[:split] == 1)),
            "n_scored_positive_labels": int(np.sum(test_labels == 1)),
            "duplicate_timestamp_rows": int(timestamps.duplicated().sum()),
            "metrics": metrics,
        }
        per_series.append(row)
        domain_rows[domain].append(row)
        dataset_hashes[relative] = sha256(path)
        raw_rows += n
        total_labels += int(np.sum(labels == 1))
        total_missing_values += int(np.sum(~np.isfinite(values)))
        total_train_labels += row["n_training_positive_labels_posthoc_only"]

    result = {
        "experiment": "microsoft_cloud_monitoring_fixed_univariate_external_evaluation",
        "status": "complete",
        "scope": "Fixed univariate detectors on Microsoft production-derived telemetry; does not evaluate the full multivariate hybrid.",
        "protocol_sha256": protocol_hash,
        "protocol_sha256_at_evaluation_end": sha256(PROTOCOL),
        "protocol_unchanged": protocol_hash == sha256(PROTOCOL),
        "dataset": {
            "repository": "https://github.com/microsoft/cloud-monitoring-dataset",
            "repository_revision": "6a07a53c2fac495fb6831811df4c980d6c04bd10",
            "repository_license": "MIT",
            "source_readme_sha256": sha256(README),
            "license_sha256": sha256(LICENSE),
            "source_manifest_sha256": sha256(SOURCE_MANIFEST),
            "csv_series_count": len(files),
            "readme_claimed_series_count": 67,
            "source_rows": raw_rows,
            "source_positive_label_points": total_labels,
            "source_missing_values": total_missing_values,
            "posthoc_positive_labels_in_training_prefix": total_train_labels,
            "series_sha256": dataset_hashes,
            "label_semantics": "supplied binary point labels; not altered",
            "quality_handling": "source order retained; duplicate timestamps retained; missing-value rows excluded from fitting/scoring without imputation",
        },
        "split": {
            "type": "per-series chronological prefix/suffix",
            "training_prefix_fraction_raw_rows": 0.20,
            "minimum_prefix_rows": 30,
            "labels_used_for_fit_or_predictions": False,
            "prefix_labels_used_only_for_posthoc_contamination_audit": True,
        },
        "frozen_settings": {
            "static_3sigma": {"threshold": 3.0, "sides": "two-sided", "fit": "prefix mean and sample SD"},
            "prior_rolling_z4": {"window_samples": 30, "minimum_history": 10, "threshold": 4.0, "update": "append each finite observation after scoring"},
            "two_sided_ewma_a0.20_h5": {"alpha": 0.20, "threshold": 5.0, "initial_state": 0.0},
            "two_sided_cusum_k0.5_h20": {"allowance_k": 0.5, "threshold_h": 20.0, "reset": "both states reset after crossing"},
            "isolation_forest_c0.01": {"contamination": 0.01, "n_estimators": 100, "random_state": SEED, "features": 1},
            "rolling_z4_or_iforest": {"definition": "prior_rolling_z4 OR isolation_forest_c0.01", "scope_note": "component-only univariate union; not the full paper hybrid"},
        },
        "summary_macro_per_series": summarize(per_series),
        "summary_pooled_points": pooled(per_series),
        "summary_by_domain": {domain: summarize(rows) for domain, rows in sorted(domain_rows.items())},
        "per_series": per_series,
        "provenance": {
            "generated_at_utc": now_utc(),
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scikit_learn": sklearn.__version__,
            "analysis_sha256": sha256(Path(__file__)),
            "protocol_sha256": protocol_hash,
            "download_helper_sha256": sha256(HERE / "download_microsoft_cloud_monitoring.py"),
            "reproduction_command": "python reproduction/microsoft_cloud_monitoring_external_eval.py",
        },
    }
    if not result["protocol_unchanged"]:
        raise AssertionError("Protocol changed during evaluation")
    OUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "series": len(files),
        "source_rows": raw_rows,
        "source_labels": total_labels,
        "missing_values": total_missing_values,
        "macro": result["summary_macro_per_series"],
        "pooled": result["summary_pooled_points"],
    }, indent=2))
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
