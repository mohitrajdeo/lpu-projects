"""Verify the frozen IF results under the effective sklearn predict rule.

This is a post-hoc audit, not a new experiment or independent holdout. It
regenerates the already-scored evaluation traces, verifies their data hashes,
checks that all four frozen score thresholds produce the same alerts, and
compares the resulting metrics with the frozen artifact.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

import iforest_baseline_extension as experiment


HERE = Path(__file__).resolve().parent
RESULTS = HERE / "iforest_baseline_extension_results.json"
METRIC_KEYS = (
    "tp", "fp", "fn", "tn", "precision_pct", "recall_pct", "f1_pct",
    "false_alarm_rate_pct", "false_alert_count", "false_alert_episodes",
)


def main() -> None:
    artifact = json.loads(RESULTS.read_text(encoding="utf-8"))
    config = artifact["standalone_iforest"]["selected"]
    contamination = float(config["contamination"])
    threshold_grid = artifact["standalone_iforest"]["score_threshold_grid"]
    rows_by_seed = {int(row["seed"]): row for row in artifact["per_seed"]}
    hash_by_seed = artifact["provenance"]["dataset_sha256_by_seed"]

    for seed in artifact["split"]["evaluation_seeds"]:
        frame, dataset_hash = experiment.dataset(int(seed))
        if dataset_hash != hash_by_seed[str(seed)]:
            raise AssertionError(f"seed {seed}: regenerated data hash differs")

        labels = frame.iloc[experiment.TRAIN_ROWS:]["is_anomaly"].to_numpy(dtype=int)
        predictions = [
            experiment.standalone_if_alerts(frame, contamination, float(threshold))
            for threshold in threshold_grid
        ]
        if any(not np.array_equal(predictions[0], pred) for pred in predictions[1:]):
            raise AssertionError(f"seed {seed}: score threshold changed predictions")

        observed = experiment.confusion(labels, predictions[0])
        expected = rows_by_seed[int(seed)]["metrics"]["standalone_iforest"]
        for key in METRIC_KEYS:
            if observed[key] != expected[key]:
                raise AssertionError(
                    f"seed {seed}: {key} differs: {observed[key]} != {expected[key]}"
                )

    print(
        f"PASS: all {len(rows_by_seed)} stored evaluation traces regenerated; "
        f"all score thresholds {threshold_grid} were prediction-equivalent; "
        "per-seed metrics and dataset hashes match the frozen artifact."
    )
    print(
        "Interpretation: the frozen result is IsolationForest.predict with "
        f"contamination={contamination}; the score-threshold grid is redundant."
    )


if __name__ == "__main__":
    main()
