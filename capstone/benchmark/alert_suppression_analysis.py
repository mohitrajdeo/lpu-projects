"""
Evaluate burst-confirmation / debounce as a false-alert suppressor.

This is deliberately separate from detector threshold calibration: the rolling
z-score, Isolation Forest and critical rules keep their published settings.
We only post-process their alert stream the way the triage stage would, and
measure the effect on (a) healthy mock-service ticks and (b) the chronological
holdout of the labelled telemetry set.

Assumptions and limitations:
  * Suppression parameters are swept, not tuned on an independent training
    split, so numbers are a sensitivity analysis, not a calibrated result.
  * Healthy ticks come from the seeded mock service; holdout ticks from one
    synthetic CSV. No production workload is represented.
  * A confirmation rule delays every alert by k-1 ticks; that delay is
    reported alongside the false-alert reduction.
"""

import hashlib
import json
import random
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from run_benchmark import (DATA_PATH, FEATURES, IF_CONTAMINATION, SEED,
                           WARMUP_TICKS, Z_THRESHOLD, Z_WINDOW,
                           MetricAnomalyDetector, MockMicroservice,
                           RollingZScoreDetector, critical_alert,
                           hybrid_alert, provenance)

OUT = Path(__file__).with_name("alert_suppression_results.json")
SPLIT = 250


def raw_alert_stream(sample, z, forest):
    return bool(hybrid_alert(z, forest, sample))


def burst_k(seq, k):
    """Emit one alert per burst after k consecutive raw alerts."""
    out, run, active = [False] * len(seq), 0, False
    for i, v in enumerate(seq):
        if not v:
            run, active = 0, False
            continue
        run += 1
        if run >= k and not active:
            out[i], active = True, True
    return out


def window_kofr(seq, q, w):
    """Emit when q of the last w ticks are alerts; reset after a quiet tick."""
    out, active = [False] * len(seq), False
    for i in range(len(seq)):
        lo = max(0, i - w + 1)
        if not active and sum(seq[lo:i + 1]) >= q:
            out[i], active = True, True
        if not seq[i]:
            active = False
    return out


def confusion(y_true, y_pred):
    y_true, y_pred = np.asarray(y_true, int), np.asarray(y_pred, int)
    tp = int(np.sum((y_true == 1) & (y_pred == 1)))
    fp = int(np.sum((y_true == 0) & (y_pred == 1)))
    fn = int(np.sum((y_true == 1) & (y_pred == 0)))
    tn = int(np.sum((y_true == 0) & (y_pred == 0)))
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision_pct": round(p * 100, 2),
            "recall_pct": round(r * 100, 2),
            "f1_pct": round(2 * p * r / (p + r) * 100, 2) if p + r else 0.0,
            "false_alarm_rate_pct": round(fp / (fp + tn) * 100, 2) if fp + tn else 0.0}


def regions(labels):
    out, start = [], None
    for i, v in enumerate(labels):
        if v and start is None:
            start = i
        if start is not None and (not v or i == len(labels) - 1):
            out.append((start, i - 1 if not v else i))
            start = None
    return out


def region_delay(labels, predicted):
    reg = regions(labels)
    delays = []
    for s, e in reg:
        hit = next((i for i in range(s, min(e + 4, len(predicted))) if predicted[i]), None)
        delays.append((hit - s) if hit is not None else None)
    covered = sum(v is not None for v in delays)
    vals = [v for v in delays if v is not None]
    return {"regions": len(reg), "covered": covered,
            "coverage_pct": round(100 * covered / len(reg), 2) if reg else None,
            "mean_delay_ticks": round(float(np.mean(vals)), 2) if vals else None,
            "uncovered_regions": sum(v is None for v in delays)}


def episode_count(seq):
    """Count contiguous alert runs, using the same unit before and after suppression."""
    return sum(bool(value) and (i == 0 or not seq[i - 1])
               for i, value in enumerate(seq))


def healthy_streams():
    streams = []
    for seed in range(SEED, SEED + 40):
        random.seed(seed)
        np.random.seed(seed)
        service = MockMicroservice()
        baseline = [{f: float(s[f]) for f in FEATURES}
                    for s in (service.step_tick() for _ in range(WARMUP_TICKS))]
        forest = MetricAnomalyDetector(contamination=IF_CONTAMINATION).fit(pd.DataFrame(baseline))
        z = RollingZScoreDetector(window_size=Z_WINDOW, z_threshold=Z_THRESHOLD)
        for row in baseline:
            for f in FEATURES:
                z.update_and_check(f, row[f])
        seq = []
        for _ in range(60):
            s = service.step_tick()
            seq.append(raw_alert_stream({f: float(s[f]) for f in FEATURES}, z, forest))
        streams.append(seq)
    return streams


def holdout_stream():
    df = pd.read_csv(DATA_PATH)
    train = df.iloc[:SPLIT]
    z = RollingZScoreDetector(window_size=Z_WINDOW, z_threshold=Z_THRESHOLD)
    forest = MetricAnomalyDetector(contamination=IF_CONTAMINATION).fit(train)
    for _, row in train.iterrows():
        for f in FEATURES:
            z.update_and_check(f, float(row[f]))
    seq, labels = [], []
    for _, row in df.iloc[SPLIT:].iterrows():
        sample = {f: float(row[f]) for f in FEATURES}
        seq.append(raw_alert_stream(sample, z, forest))
        labels.append(int(row["is_anomaly"]))
    return seq, labels


def summarise(name, fn, healthy, holdout_seq, holdout_labels):
    h_before = sum(sum(s) for s in healthy)
    emitted_healthy = [fn(s) for s in healthy]
    h_after = sum(sum(s) for s in emitted_healthy)
    pred = fn(holdout_seq)
    return {
        "rule": name,
        "healthy_raw_alert_ticks": h_before,
        "healthy_raw_alert_episodes": sum(episode_count(s) for s in healthy),
        "healthy_emitted_notifications": h_after,
        "healthy_notification_episodes": sum(episode_count(s) for s in emitted_healthy),
        "healthy_trials_with_notification": sum(any(s) for s in emitted_healthy),
        "holdout": confusion(holdout_labels, pred),
        "holdout_regions": region_delay(holdout_labels, pred),
    }


def main():
    prov = provenance()
    prov["commands"] = ["python benchmark/alert_suppression_analysis.py"]
    prov["generator_sha256"] = hashlib.sha256(
        Path(__file__).with_name("generate_telemetry_data.py").read_bytes()).hexdigest()
    prov["analysis_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    prov["note"] = "Sensitivity sweep of post-detection burst suppression; not a tuned or calibrated result."
    healthy = healthy_streams()
    seq, labels = holdout_stream()

    rules = {
        "raw": lambda s: list(s),
        "burst_k2": lambda s: burst_k(s, 2),
        "burst_k3": lambda s: burst_k(s, 3),
        "burst_k5": lambda s: burst_k(s, 5),
        "window_2of5": lambda s: window_kofr(s, 2, 5),
        "window_3of10": lambda s: window_kofr(s, 3, 10),
    }
    results = [summarise(name, fn, healthy, seq, labels) for name, fn in rules.items()]
    out = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "provenance": prov,
        "description": "Burst-confirmation suppression applied to raw hybrid alerts; threshold settings unchanged.",
        "healthy_trials": len(healthy),
        "healthy_ticks_per_trial": len(healthy[0]),
        "holdout_rows": len(seq),
        "holdout_anomalies": int(np.sum(labels)),
        "results": results,
        "limitation": "Parameters swept on the same data used for reporting; independent calibration required before any claim of improvement.",
    }
    OUT.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    for r in results:
        print(f"{r['rule']:>13}: raw-ticks={r['healthy_raw_alert_ticks']:>5} "
              f"raw-episodes={r['healthy_raw_alert_episodes']:>4} "
              f"notifications={r['healthy_emitted_notifications']:>4}, "
              f"notification-episodes={r['healthy_notification_episodes']:>4}, "
              f"holdout P={r['holdout']['precision_pct']}% "
              f"R={r['holdout']['recall_pct']}% regions={r['holdout_regions']['covered']}/"
              f"{r['holdout_regions']['regions']}")
    print(f"[+] Wrote {OUT}")


if __name__ == "__main__":
    main()
