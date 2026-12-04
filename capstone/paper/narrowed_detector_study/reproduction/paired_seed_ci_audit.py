"""Post-hoc paired seed-bootstrap intervals for frozen synthetic contrasts."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PRIMARY = HERE / "validation_only_calibration_results.json"
FRESH = HERE / "expanded_control_chart_results.json"
PROTOCOL = HERE / "paired_seed_ci_audit_PROTOCOL.md"
OUTPUT = HERE / "paired_seed_ci_audit_results.json"
BOOTSTRAPS = 20_000
RNG_SEED = 20261203


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def percentile_interval(values: list[float], rng: np.random.Generator) -> dict:
    vector = np.asarray(values, dtype=float)
    if vector.size != 20:
        raise ValueError(f"Expected 20 seed-level differences, found {vector.size}")
    draws = rng.integers(0, vector.size, size=(BOOTSTRAPS, vector.size))
    means = vector[draws].mean(axis=1)
    return {
        "n_paired_seeds": int(vector.size),
        "mean_difference": float(vector.mean()),
        "sample_sd_of_seed_differences": float(vector.std(ddof=1)),
        "bootstrap_95pct_percentile_interval": [
            float(np.quantile(means, 0.025)),
            float(np.quantile(means, 0.975)),
        ],
        "seed_level_differences": [float(v) for v in vector],
    }


def primary_rows(d: dict) -> dict[str, list[dict]]:
    expected = list(range(102, 122))
    frozen = d["frozen"]
    out = frozen["per_seed"]
    names = ("static_baseline", "uncalibrated_hybrid", d["selected"]["id"])
    for name in names:
        observed = [int(row["seed"]) for row in out[name]]
        if observed != expected:
            raise ValueError(f"Unexpected primary seed list for {name}: {observed}")
    return out


def fresh_rows(d: dict) -> list[dict]:
    rows = d["per_seed"]
    observed = [int(row["seed"]) for row in rows]
    if observed != list(range(182, 202)):
        raise ValueError(f"Unexpected fresh cohort seed list: {observed}")
    return rows


def main() -> None:
    primary = json.loads(PRIMARY.read_text(encoding="utf-8"))
    fresh = json.loads(FRESH.read_text(encoding="utf-8"))
    p = primary_rows(primary)
    f = fresh_rows(fresh)
    selected = primary["selected"]["id"]
    rng = np.random.default_rng(RNG_SEED)

    primary_contrasts = {}
    for key, metric in (("false_positive_ticks", "false_alert_count"),
                        ("recall_percentage_points", "recall_pct"),
                        ("fpr_percentage_points", "false_alarm_rate_pct")):
        diffs = [float(a[metric]) - float(b[metric])
                 for a, b in zip(p[selected], p["uncalibrated_hybrid"])]
        primary_contrasts[f"calibrated_minus_uncalibrated_{key}"] = percentile_interval(diffs, rng)

    fresh_contrasts = {}
    for comparator in ("ewma", "cusum"):
        diffs = [float(row["metrics"]["calibrated_hybrid"]["false_alert_count"])
                 - float(row["metrics"][comparator]["false_alert_count"])
                 for row in f]
        fresh_contrasts[f"calibrated_minus_{comparator}_false_positive_ticks"] = percentile_interval(diffs, rng)

    result = {
        "experiment": "posthoc_paired_seed_bootstrap_interval_audit",
        "status": "complete",
        "scope": "Descriptive uncertainty within each existing synthetic seed cohort; no workload-generalization inference.",
        "protocol_status": "post-hoc; the source outcomes had been inspected before this interval analysis",
        "method": {
            "unit": "paired synthetic generator seed",
            "resampling": "20,000 paired-seed bootstrap resamples with replacement; percentile 95% interval for the mean difference",
            "rng_seed": RNG_SEED,
            "bootstrap_replicates": BOOTSTRAPS,
            "tick_level_resampling": False,
        },
        "cohorts": {
            "primary": {"seeds": list(range(102, 122)), "contrasts": primary_contrasts},
            "fresh_exploratory": {"seeds": list(range(182, 202)), "contrasts": fresh_contrasts},
        },
        "provenance": {
            "completed_at_utc": datetime.now(timezone.utc).isoformat(),
            "analysis_sha256": sha256(Path(__file__)),
            "protocol_sha256": sha256(PROTOCOL),
            "primary_input_sha256": sha256(PRIMARY),
            "fresh_input_sha256": sha256(FRESH),
        },
    }
    if OUTPUT.exists():
        prior = json.loads(OUTPUT.read_text(encoding="utf-8"))
        if prior.get("experiment") != result["experiment"]:
            raise FileExistsError(f"Refusing to overwrite unrelated artifact: {OUTPUT}")
    OUTPUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for cohort_name, cohort_data in result["cohorts"].items():
        for name, values in cohort_data["contrasts"].items():
            print(cohort_name, name, values["mean_difference"],
                  values["bootstrap_95pct_percentile_interval"])
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
