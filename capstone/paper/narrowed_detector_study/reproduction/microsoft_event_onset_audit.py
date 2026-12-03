"""Post-hoc rising-edge event audit on Microsoft's fixed univariate series."""

from __future__ import annotations

import json
import statistics
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

import microsoft_cloud_monitoring_external_eval as evaluator

HERE = Path(__file__).resolve().parent
DATA = evaluator.DATA
ORIGINAL = HERE / "microsoft_cloud_monitoring_external_eval_results.json"
CLEAN = HERE / "microsoft_clean_prefix_sensitivity_results.json"
PROTOCOL = HERE / "microsoft_event_onset_audit_PROTOCOL.md"
OUTPUT = HERE / "microsoft_event_onset_audit_results.json"


def sha256(path: Path) -> str:
    import hashlib

    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def onset_metrics(labels: np.ndarray, alerts: np.ndarray) -> dict:
    y = np.asarray(labels, dtype=bool)
    p = np.asarray(alerts, dtype=bool)
    onset = p & ~np.r_[False, p[:-1]]
    events = evaluator.regions(y)
    event_rows = []
    delays = []
    for start, end in events:
        hits = np.flatnonzero(onset[start:end + 1])
        delay = int(hits[0]) if len(hits) else None
        if delay is not None:
            delays.append(delay)
        event_rows.append({
            "start_scored_index": int(start),
            "end_scored_index": int(end),
            "detected_by_new_onset": delay is not None,
            "delay_samples": delay,
        })
    false_onsets = np.flatnonzero(onset & ~y)
    return {
        "positive_label_events": len(events),
        "onset_detected_events": len(delays),
        "missed_events": len(events) - len(delays),
        "event_onset_recall_pct": 100 * len(delays) / len(events) if events else None,
        "false_label_onsets": int(len(false_onsets)),
        "negative_label_points": int(np.sum(~y)),
        "mean_delay_samples_detected_events": float(np.mean(delays)) if delays else None,
        "events": event_rows,
    }


def summarize(series_rows: list[dict], regime: str) -> dict:
    methods = list(series_rows[0]["metrics"][regime])
    out = {}
    for method in methods:
        vals = [row["metrics"][regime][method] for row in series_rows]
        events = sum(v["positive_label_events"] for v in vals)
        hits = sum(v["onset_detected_events"] for v in vals)
        negative = sum(v["negative_label_points"] for v in vals)
        fpon = [v["false_label_onsets"] for v in vals]
        coverage_by_series = [v["event_onset_recall_pct"] for v in vals
                              if v["event_onset_recall_pct"] is not None]
        delays = [v["mean_delay_samples_detected_events"] for v in vals
                  if v["mean_delay_samples_detected_events"] is not None]
        out[method] = {
            "positive_label_events_total": events,
            "onset_detected_events_total": hits,
            "pooled_event_onset_recall_pct": 100 * hits / events if events else None,
            "series_with_positive_events": len(coverage_by_series),
            "mean_event_onset_recall_pct_per_series": (
                statistics.mean(coverage_by_series) if coverage_by_series else None
            ),
            "false_label_onsets_total": sum(fpon),
            "mean_false_label_onsets_per_series": statistics.mean(fpon),
            "median_false_label_onsets_per_series": statistics.median(fpon),
            "false_label_onsets_per_1000_negative_points": (
                1000 * sum(fpon) / negative if negative else None
            ),
            "mean_conditional_delay_per_series_samples": (
                statistics.mean(delays) if delays else None
            ),
            "series_with_detected_events": len(delays),
        }
    return out


def main() -> None:
    original = json.loads(ORIGINAL.read_text(encoding="utf-8"))
    clean = json.loads(CLEAN.read_text(encoding="utf-8"))
    if original.get("status") != "complete" or clean.get("status") != "complete":
        raise ValueError("Both frozen input analyses must be complete")
    original_by_name = {row["series"]: row for row in original["per_series"]}
    clean_by_name = {row["series"]: row for row in clean["per_series"]}
    if set(original_by_name) != set(clean_by_name) or len(original_by_name) != 60:
        raise ValueError("The original and clean-prefix series sets differ")

    rows = []
    csv_hashes = {}
    for relative in sorted(original_by_name):
        path = DATA / relative
        digest = sha256(path)
        if digest != original["dataset"]["series_sha256"].get(relative):
            raise AssertionError(f"Series SHA-256 mismatch: {relative}")
        csv_hashes[relative] = digest
        frame = pd.read_csv(path)
        values = pd.to_numeric(frame["Value"], errors="coerce").to_numpy(dtype=float)
        labels = frame["Label"].fillna(0).to_numpy(dtype=int)
        split = int(original_by_name[relative]["split_index_raw_rows"])
        if split != max(30, int(np.floor(0.20 * len(frame)))):
            raise AssertionError(f"Split mismatch: {relative}")
        prefix = values[:split]
        prefix_labels = labels[:split]
        finite_prefix = np.isfinite(prefix)
        train_original = prefix[finite_prefix]
        train_clean = prefix[finite_prefix & (prefix_labels == 0)]
        test_mask = np.isfinite(values[split:])
        test_values = values[split:][test_mask]
        test_labels = labels[split:][test_mask]
        if len(test_values) != int(original_by_name[relative]["n_scored_finite_points"]):
            raise AssertionError(f"Scored suffix length mismatch: {relative}")
        first_clean_metrics = next(iter(clean_by_name[relative]["metrics"].values()))
        if len(test_values) != int(first_clean_metrics["n_scored_points"]):
            raise AssertionError(f"Clean-prefix suffix length mismatch: {relative}")

        prediction_regimes = {
            "original_prefix": evaluator.detectors(train_original, test_values),
            "oracle_clean_prefix": evaluator.detectors(train_clean, test_values),
        }
        metrics = {regime: {} for regime in prediction_regimes}
        for regime, predictions in prediction_regimes.items():
            expected_row = (original_by_name[relative] if regime == "original_prefix"
                            else clean_by_name[relative])
            for method, prediction in predictions.items():
                confusion = evaluator.metric_row(test_labels, prediction)
                expected_metrics = expected_row["metrics"][method]
                for field in ("tp", "fp", "fn", "tn"):
                    if confusion[field] != expected_metrics[field]:
                        raise AssertionError(
                            f"Confusion mismatch for {relative} {regime} {method} {field}"
                        )
                metrics[regime][method] = onset_metrics(test_labels, prediction)
        rows.append({"series": relative, "domain": original_by_name[relative]["domain"],
                     "metrics": metrics})

    result = {
        "experiment": "microsoft_posthoc_event_onset_audit",
        "status": "complete",
        "scope": "Descriptive event-onset analysis of fixed rules on one public univariate snapshot.",
        "protocol_status": "post-hoc; prior pointwise outcomes and prefix sensitivity were inspected",
        "interpretation": "Labeled-region onset metrics and negative-label alert starts are not operator notifications.",
        "definition": {
            "event": "contiguous positive-label region in finite scored suffix",
            "detected": "a new false-to-true alert transition inside the positive region",
            "delay": "samples from first positive label to first in-region alert onset",
            "false_onset": "new alert transition on a negative-labeled scored sample",
            "aggregation": "pooled event coverage and descriptive per-series summaries; no inferential tests",
        },
        "dataset": {
            "repository_revision": original["dataset"]["repository_revision"],
            "series_count": len(rows),
            "series_sha256": csv_hashes,
        },
        "input_hashes": {
            "original_results_sha256": sha256(ORIGINAL),
            "clean_prefix_results_sha256": sha256(CLEAN),
            "protocol_sha256": sha256(PROTOCOL),
        },
        "summary": {
            regime: summarize(rows, regime)
            for regime in ("original_prefix", "oracle_clean_prefix")
        },
        "per_series": rows,
        "provenance": {
            "completed_at_utc": datetime.now(timezone.utc).isoformat(),
            "analysis_sha256": sha256(Path(__file__)),
            "evaluator_sha256": sha256(HERE / "microsoft_cloud_monitoring_external_eval.py"),
            "clean_analysis_sha256": sha256(HERE / "microsoft_clean_prefix_sensitivity.py"),
        },
    }
    if OUTPUT.exists():
        previous = json.loads(OUTPUT.read_text(encoding="utf-8"))
        if previous.get("experiment") != result["experiment"]:
            raise FileExistsError(f"Refusing to overwrite unrelated file {OUTPUT}")
    OUTPUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["summary"], indent=2))
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
