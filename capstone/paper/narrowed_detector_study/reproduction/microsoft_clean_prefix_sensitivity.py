"""Post-hoc oracle-clean-prefix sensitivity for the Microsoft evaluation."""

from __future__ import annotations

import json
import statistics
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

import microsoft_cloud_monitoring_external_eval as original

HERE = Path(__file__).resolve().parent
DATA = original.DATA
INPUT_RESULTS = HERE / "microsoft_cloud_monitoring_external_eval_results.json"
PROTOCOL = HERE / "microsoft_clean_prefix_sensitivity_PROTOCOL.md"
OUTPUT = HERE / "microsoft_clean_prefix_sensitivity_results.json"


def summary(rows: list[dict]) -> dict:
    return original.summarize(rows)


def paired_changes(baseline: list[dict], clean: list[dict]) -> dict:
    fields = (
        "precision_pct", "recall_pct", "f1_pct", "false_positive_rate_pct",
        "false_positive_ticks", "contiguous_alert_runs", "false_positive_label_runs",
    )
    methods = list(baseline[0]["metrics"])
    out = {}
    for method in methods:
        out[method] = {}
        for field in fields:
            diffs = []
            for b, c in zip(baseline, clean):
                bv, cv = b["metrics"][method][field], c["metrics"][method][field]
                if bv is not None and cv is not None:
                    diffs.append(float(cv) - float(bv))
            out[method][field] = {
                "n_series": len(diffs),
                "mean_clean_minus_original": round(statistics.mean(diffs), 4) if diffs else None,
                "median_clean_minus_original": round(statistics.median(diffs), 4) if diffs else None,
                "lower_on_clean_prefix": sum(x < 0 for x in diffs),
                "higher_on_clean_prefix": sum(x > 0 for x in diffs),
                "unchanged": sum(x == 0 for x in diffs),
            }
    return out


def main() -> None:
    if OUTPUT.exists():
        prior = json.loads(OUTPUT.read_text(encoding="utf-8"))
        if prior.get("experiment") != "microsoft_oracle_clean_prefix_sensitivity":
            raise FileExistsError(f"Refusing to overwrite unrelated artifact: {OUTPUT}")
    frozen = json.loads(INPUT_RESULTS.read_text(encoding="utf-8"))
    if frozen.get("status") != "complete" or frozen["dataset"]["csv_series_count"] != 60:
        raise ValueError("Unexpected original Microsoft result artifact")
    if frozen["protocol_sha256"] != frozen["protocol_sha256_at_evaluation_end"]:
        raise ValueError("Original protocol hash mismatch")
    expected_hashes = frozen["dataset"]["series_sha256"]
    baseline_by_series = {row["series"]: row for row in frozen["per_series"]}
    files = sorted(DATA.rglob("*.csv"), key=lambda p: p.relative_to(DATA).as_posix())
    if len(files) != 60:
        raise ValueError(f"Expected 60 CSV files, found {len(files)}")

    baseline_rows: list[dict] = []
    clean_rows: list[dict] = []
    counts = {"prefix_positive_labels": 0, "finite_positive_prefix_points": 0,
              "positive_prefix_points_already_nonfinite": 0, "finite_normal_prefix_points": 0}
    series_hashes = {}

    for path in files:
        relative = path.relative_to(DATA).as_posix()
        digest = original.sha256(path)
        if digest != expected_hashes.get(relative):
            raise AssertionError(f"CSV hash does not match frozen artifact: {relative}")
        series_hashes[relative] = digest
        prior = baseline_by_series.get(relative)
        if prior is None:
            raise AssertionError(f"Series missing from frozen artifact: {relative}")

        frame = pd.read_csv(path)
        values = pd.to_numeric(frame["Value"], errors="coerce").to_numpy(dtype=float)
        labels = frame["Label"].fillna(0).to_numpy(dtype=int)
        split = int(prior["split_index_raw_rows"])
        if split != max(30, int(np.floor(0.20 * len(frame)))):
            raise AssertionError(f"Split mismatch for {relative}")

        prefix_values = values[:split]
        prefix_labels = labels[:split]
        finite = np.isfinite(prefix_values)
        finite_normal = finite & (prefix_labels == 0)
        finite_positive = finite & (prefix_labels == 1)
        nonfinite_positive = (~finite) & (prefix_labels == 1)
        train_original = prefix_values[finite]
        train_clean = prefix_values[finite_normal]
        if len(train_clean) < 30:
            raise ValueError(f"Fewer than 30 clean finite training points: {relative}")

        # The test suffix and its labels are exactly the original suffix.
        test_mask = np.isfinite(values[split:])
        test_values = values[split:][test_mask]
        test_labels = labels[split:][test_mask]
        if len(test_values) != int(prior["n_scored_finite_points"]):
            raise AssertionError(f"Scored suffix size mismatch for {relative}")

        base_predictions = original.detectors(train_original, test_values)
        clean_predictions = original.detectors(train_clean, test_values)
        base_metrics = {name: original.metric_row(test_labels, pred)
                        for name, pred in base_predictions.items()}
        clean_metrics = {name: original.metric_row(test_labels, pred)
                         for name, pred in clean_predictions.items()}

        # Check regenerated baseline confusion counts against the frozen result.
        for method, metrics in base_metrics.items():
            expected_metrics = prior["metrics"][method]
            for field in ("tp", "fp", "fn", "tn"):
                if metrics[field] != expected_metrics[field]:
                    raise AssertionError(
                        f"Original prediction reconstruction differs: {relative} {method} {field}"
                    )

        baseline_rows.append({"series": relative, "domain": prior["domain"], "metrics": base_metrics})
        clean_rows.append({
            "series": relative,
            "domain": prior["domain"],
            "n_prefix_positive_labels": int(np.sum(prefix_labels == 1)),
            "n_prefix_positive_finite_points_removed": int(np.sum(finite_positive)),
            "n_prefix_positive_nonfinite_points_already_excluded": int(np.sum(nonfinite_positive)),
            "n_clean_finite_prefix_points": int(len(train_clean)),
            "metrics": clean_metrics,
        })
        counts["prefix_positive_labels"] += int(np.sum(prefix_labels == 1))
        counts["finite_positive_prefix_points"] += int(np.sum(finite_positive))
        counts["positive_prefix_points_already_nonfinite"] += int(np.sum(nonfinite_positive))
        counts["finite_normal_prefix_points"] += int(len(train_clean))

    if set(expected_hashes) != set(series_hashes):
        raise AssertionError("Source series list differs from frozen snapshot")

    result = {
        "experiment": "microsoft_oracle_clean_prefix_sensitivity",
        "status": "complete",
        "scope": "Post-hoc label-filtered fitting-prefix sensitivity; same Microsoft suffix, fixed rules, one dataset.",
        "interpretation": "Oracle-clean sensitivity only. Prefix labels are used to exclude anomalies from fitting; this is not a deployable label-free cleaning method.",
        "input_results_sha256": original.sha256(INPUT_RESULTS),
        "original_protocol_sha256": frozen["protocol_sha256"],
        "sensitivity_protocol_sha256": original.sha256(PROTOCOL),
        "dataset": {
            "repository_revision": frozen["dataset"]["repository_revision"],
            "csv_series_count": len(files),
            "series_sha256": series_hashes,
            **counts,
            "test_suffix_unchanged": True,
            "thresholds_unchanged": True,
        },
        "split": frozen["split"],
        "frozen_settings": frozen["frozen_settings"],
        "summary_macro_original": summary(baseline_rows),
        "summary_macro_oracle_clean_prefix": summary(clean_rows),
        "summary_pooled_original": original.pooled(baseline_rows),
        "summary_pooled_oracle_clean_prefix": original.pooled(clean_rows),
        "paired_series_changes": paired_changes(baseline_rows, clean_rows),
        "per_series": clean_rows,
        "provenance": {
            "completed_at_utc": datetime.now(timezone.utc).isoformat(),
            "analysis_sha256": original.sha256(Path(__file__)),
            "original_analysis_sha256": original.sha256(HERE / "microsoft_cloud_monitoring_external_eval.py"),
            "input_result_sha256": original.sha256(INPUT_RESULTS),
            "sensitivity_protocol_sha256": original.sha256(PROTOCOL),
        },
    }
    OUTPUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "prefix_counts": counts,
        "original_pooled": result["summary_pooled_original"],
        "oracle_clean_pooled": result["summary_pooled_oracle_clean_prefix"],
    }, indent=2))
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
