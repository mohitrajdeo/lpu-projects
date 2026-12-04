"""Post-hoc onset-based event audit for the frozen seeds 182--201."""

from __future__ import annotations

import json
import statistics
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

import expanded_control_chart_extension as cohort
from validation_only_calibration import build_base, confusion, policy_predict

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
INPUT = HERE / "expanded_control_chart_results.json"
PROTOCOL = HERE / "event_onset_audit_PROTOCOL.md"
OUTPUT = HERE / "event_onset_audit_results.json"


def digest(path: Path) -> str:
    import hashlib

    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def event_metrics(labels: np.ndarray, alerts: np.ndarray) -> dict:
    y = np.asarray(labels, dtype=int)
    p = np.asarray(alerts, dtype=bool)
    if y.shape != p.shape:
        raise ValueError("labels and alerts must have identical shapes")
    onset = p & ~np.r_[False, p[:-1]]

    events: list[dict] = []
    in_event = False
    start = 0
    for i, positive in enumerate(y == 1):
        if positive and not in_event:
            start, in_event = i, True
        if in_event and (not positive or i == len(y) - 1):
            end = i - 1 if not positive else i
            hits = np.flatnonzero(onset[start : end + 1])
            delay = int(hits[0]) if len(hits) else None
            events.append({
                "start_scored_index": start,
                "end_scored_index": end,
                "detected_by_new_alert_onset": delay is not None,
                "delay_ticks": delay,
            })
            in_event = False

    false_onsets = np.flatnonzero(onset & (y == 0))
    delays = [e["delay_ticks"] for e in events if e["delay_ticks"] is not None]
    return {
        "event_count": len(events),
        "detected_event_count": len(delays),
        "event_detection_pct": 100.0 * len(delays) / len(events) if events else None,
        "false_alert_onset_count": int(len(false_onsets)),
        "false_alert_onset_indices": [int(i) for i in false_onsets],
        "mean_detected_event_delay_ticks": float(np.mean(delays)) if delays else None,
        "events": events,
    }


def summarize(per_seed: list[dict], policy: str) -> dict:
    rows = [row["policies"][policy] for row in per_seed]
    rates = [row["event_detection_pct"] for row in rows]
    false = [row["false_alert_onset_count"] for row in rows]
    delays = [row["mean_detected_event_delay_ticks"] for row in rows
              if row["mean_detected_event_delay_ticks"] is not None]
    detected = sum(row["detected_event_count"] for row in rows)
    events = sum(row["event_count"] for row in rows)
    return {
        "event_detection_pct_per_seed_mean": round(statistics.mean(rates), 4),
        "event_detection_pct_per_seed_sample_sd": round(statistics.stdev(rates), 4),
        "detected_events_total": detected,
        "eligible_events_total": events,
        "false_alert_onsets_per_seed_mean": round(statistics.mean(false), 4),
        "false_alert_onsets_per_seed_sample_sd": round(statistics.stdev(false), 4),
        "mean_detected_event_delay_ticks_per_seed_mean": (
            round(statistics.mean(delays), 4) if delays else None
        ),
        "mean_detected_event_delay_ticks_per_seed_sample_sd": (
            round(statistics.stdev(delays), 4) if len(delays) > 1
            else (0.0 if delays else None)
        ),
        "seeds_with_at_least_one_detected_event": len(delays),
    }


def main() -> None:
    source = json.loads(INPUT.read_text(encoding="utf-8"))
    expected = [int(x) for x in source["split"]["evaluation_seeds"]]
    if expected != list(range(182, 202)):
        raise ValueError(f"Unexpected evaluation cohort: {expected}")

    configs = source["policy_configs"]
    per_seed: list[dict] = []
    for seed in expected:
        frame, data_hash = cohort.dataset(seed)
        recorded_hash = source["provenance"]["dataset_sha256_by_seed"][str(seed)]
        if data_hash != recorded_hash:
            raise AssertionError(f"Generated trace hash mismatch for seed {seed}")
        forest_contaminations = {
            float(configs[name]["if_contamination"])
            for name in ("uncalibrated_hybrid", "calibrated_hybrid")
        }
        forest_contaminations.add(float(configs["standalone_iforest"]["if_contamination"]))
        base = build_base(frame, cont_values=forest_contaminations)
        labels = base["labels"]
        predictions = {
            "static": policy_predict(base, configs["static"]),
            "uncalibrated_hybrid": policy_predict(base, configs["uncalibrated_hybrid"]),
            "calibrated_hybrid": policy_predict(base, configs["calibrated_hybrid"]),
            "ewma": cohort.ewma_alerts(frame, float(source["selection"]["ewma"]["threshold"])),
            "cusum": cohort.cusum_alerts(frame, float(source["selection"]["cusum"]["threshold"])),
            "standalone_iforest": cohort.standalone_if_alerts(
                frame,
                float(configs["standalone_iforest"]["if_contamination"]),
                float(configs["standalone_iforest"]["if_score_threshold"]),
            ),
        }
        metrics = {name: event_metrics(labels, alert) for name, alert in predictions.items()}
        expected_record = source["per_seed"][len(per_seed)]
        if int(expected_record["seed"]) != seed:
            raise AssertionError(f"Per-seed artifact order mismatch at seed {seed}")
        expected_metrics = expected_record["metrics"]
        for name, alert in predictions.items():
            reconstructed = confusion(labels, alert)
            for key in ("tp", "fp", "fn", "tn"):
                if int(reconstructed[key]) != int(expected_metrics[name][key]):
                    raise AssertionError(
                        f"Prediction reconstruction mismatch: seed={seed}, policy={name}, field={key}"
                    )
        per_seed.append({"seed": seed, "dataset_sha256": data_hash, "policies": metrics})

    policies = list(per_seed[0]["policies"])
    result = {
        "experiment": "posthoc_onset_based_event_audit",
        "status": "complete",
        "scope": "Descriptive onset-based reanalysis of an already-inspected cohort; one synthetic generator only.",
        "protocol_status": "post-hoc exploratory; outcomes were inspected before this protocol was written",
        "input_result_sha256": digest(INPUT),
        "protocol_sha256": digest(PROTOCOL),
        "definition": {
            "fault_event": "contiguous positive-label region",
            "detection": "a false-to-true alert transition within the labeled event; an alert active before event onset is not credited",
            "delay": "ticks from first labeled sample to first in-event alert onset",
            "false_alert_onset": "false-to-true alert transition on a negative-labeled sample; not an operator notification",
            "aggregation": "per-seed rates/counts summarized by mean and sample SD; delay averaged over detected events within seed, then across seeds with detections",
        },
        "split": source["split"],
        "summary": {name: summarize(per_seed, name) for name in policies},
        "per_seed": per_seed,
        "provenance": {
            "completed_at_utc": datetime.now(timezone.utc).isoformat(),
            "analysis_sha256": digest(Path(__file__)),
            "cohort_analysis_sha256": digest(HERE / "expanded_control_chart_extension.py"),
            "calibration_analysis_sha256": digest(HERE / "validation_only_calibration.py"),
            "generator_sha256": digest(HERE / "generate_telemetry_data.py"),
            "dataset_sha256_by_seed": {str(row["seed"]): row["dataset_sha256"] for row in per_seed},
        },
    }
    if OUTPUT.exists():
        prior = json.loads(OUTPUT.read_text(encoding="utf-8"))
        if prior.get("experiment") != result["experiment"]:
            raise FileExistsError(f"Refusing to overwrite unrelated artifact: {OUTPUT}")
    OUTPUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["summary"], indent=2))
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
