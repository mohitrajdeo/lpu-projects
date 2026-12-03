"""Post-hoc label-onset sensitivity on the fresh matched cohort (seeds 182-201).

This does not establish alternative ground truth. It checks whether pointwise
comparisons depend on the generator's 70-sample delayed memory label.
"""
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
    N_SAMPLES, TRAIN_ROWS, build_base, confusion, policy_predict, sha256,
)
from expanded_control_chart_extension import (  # noqa: E402
    cusum_alerts, ewma_alerts, standalone_if_alerts,
)

OUT = HERE / "fresh_cohort_onset_sensitivity_results.json"
PROTOCOL = HERE / "fresh_cohort_onset_sensitivity_PROTOCOL.md"
FROZEN = HERE / "expanded_control_chart_results.json"
SEEDS = list(range(182, 202))
RAMP_START, ORIGINAL_ONSET = 650, 720
BOOTSTRAPS, BOOTSTRAP_SEED = 20_000, 42
FIELDS = ("precision_pct", "recall_pct", "f1_pct", "false_alarm_rate_pct", "false_alert_count")


def load_frame(seed: int):
    with tempfile.TemporaryDirectory(prefix="krv_fresh_onset_") as tmp:
        csv_path = Path(tmp) / f"telemetry_seed_{seed}.csv"
        with contextlib.redirect_stdout(io.StringIO()):
            generate_dataset(N_SAMPLES, seed, str(csv_path))
        digest = sha256(csv_path)
        frame = pd.read_csv(csv_path)
    return frame, digest


def summarize(values: list[float]) -> dict:
    return {"mean": round(mean(values), 4), "sample_sd": round(stdev(values), 4), "n_seeds": len(values)}


def bootstrap_mean_ci(differences: np.ndarray) -> list[float]:
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    ix = rng.integers(0, len(differences), size=(BOOTSTRAPS, len(differences)))
    means = differences[ix].mean(axis=1)
    return [round(float(v), 4) for v in np.quantile(means, [0.025, 0.975])]


def main() -> None:
    if not PROTOCOL.exists():
        raise FileNotFoundError(f"Freeze protocol before analysis: {PROTOCOL}")
    frozen = json.loads(FROZEN.read_text(encoding="utf-8"))
    if frozen.get("status") != "complete":
        raise ValueError("Frozen matched-cohort result is not complete")
    frozen_hashes = frozen["provenance"]["dataset_sha256_by_seed"]
    configs = frozen["policy_configs"]
    thresholds = {k: float(v["threshold"]) for k, v in frozen["selection"].items()}
    contamination_values = {
        float(configs["calibrated_hybrid"]["if_contamination"]),
        float(configs["uncalibrated_hybrid"]["if_contamination"]),
        float(configs["standalone_iforest"]["if_contamination"]),
    }

    per_seed, data_hashes = [], {}
    for seed in SEEDS:
        frame, digest = load_frame(seed)
        if frozen_hashes.get(str(seed)) != digest:
            raise AssertionError(f"Generated input hash differs from frozen cohort for seed {seed}")
        data_hashes[str(seed)] = digest
        base = build_base(frame, contamination_values)
        original = base["labels"].astype(int)
        alternative = original.copy()
        lo, hi = RAMP_START - TRAIN_ROWS, ORIGINAL_ONSET - TRAIN_ROWS
        alternative[lo:hi] = 1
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
        expected = next(r for r in frozen["per_seed"] if r["seed"] == seed)["metrics"]
        row = {"seed": seed, "data_sha256": digest, "policies": {}}
        for name, prediction in predictions.items():
            orig_metrics = confusion(original, prediction)
            alt_metrics = confusion(alternative, prediction)
            # Check that replay exactly reproduces the original-label confusion counts.
            for key in ("tp", "fp", "fn", "tn"):
                if int(orig_metrics[key]) != int(expected[name][key]):
                    raise AssertionError(f"Confusion mismatch: seed {seed}, {name}, {key}")
            row["policies"][name] = {
                "original": orig_metrics,
                "alternate_onset_650": alt_metrics,
                "paired_change_alternate_minus_original": {
                    field: round(float(alt_metrics[field]) - float(orig_metrics[field]), 4)
                    for field in FIELDS
                },
                "alert_ticks_in_relabelled_samples_650_719": int(np.asarray(prediction[lo:hi]).sum()),
            }
        per_seed.append(row)

    summaries = {}
    for policy in per_seed[0]["policies"]:
        summaries[policy] = {}
        for label, key in (("original", "original"), ("alternate_onset_650", "alternate_onset_650")):
            summaries[policy][label] = {
                field: summarize([float(row["policies"][policy][key][field]) for row in per_seed])
                for field in FIELDS
            }
        summaries[policy]["paired_change_alternate_minus_original"] = {}
        for field in FIELDS:
            deltas = np.asarray([row["policies"][policy]["paired_change_alternate_minus_original"][field]
                                 for row in per_seed], dtype=float)
            summaries[policy]["paired_change_alternate_minus_original"][field] = {
                **summarize(deltas.tolist()),
                "descriptive_95pct_seed_bootstrap_ci": bootstrap_mean_ci(deltas),
            }

    result = {
        "experiment": "fresh_matched_cohort_memory_label_onset_sensitivity",
        "status": "complete",
        "interpretation": "Post-hoc annotation sensitivity only; sample 650 is the injected ramp start, not independently validated ground truth.",
        "label_protocol": {
            "primary_memory_positive_samples": [720, 799],
            "alternate_memory_positive_samples": [650, 799],
            "only_changed_labels": [650, 719],
            "scored_rows": [TRAIN_ROWS, N_SAMPLES - 1],
        },
        "seeds": SEEDS,
        "configs_source": "expanded_control_chart_results.json; no refitting or threshold reselection",
        "selected_thresholds": thresholds,
        "summary": summaries,
        "per_seed": per_seed,
        "provenance": {
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "packages": {"numpy": np.__version__, "pandas": pd.__version__,
                         "scikit_learn": sklearn.__version__, "scipy": scipy.__version__},
            "protocol_sha256": sha256(PROTOCOL),
            "protocol_sha256_at_completion": sha256(PROTOCOL),
            "script_sha256": sha256(Path(__file__)),
            "generator_sha256": sha256(HERE / "generate_telemetry_data.py"),
            "frozen_result_sha256": sha256(FROZEN),
            "frozen_dataset_hashes_match": True,
            "original_confusion_counts_reproduced": True,
            "dataset_sha256_by_seed": data_hashes,
            "bootstrap_replicates": BOOTSTRAPS,
            "bootstrap_seed": BOOTSTRAP_SEED,
            "reproduction_command": "python reproduction/fresh_cohort_onset_sensitivity.py",
        },
    }
    OUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"summary": summaries, "output": str(OUT)}, indent=2))


if __name__ == "__main__":
    main()
