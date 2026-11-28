"""Measure alerts during simulated healthy operation; no actions are taken."""
import json
import random
from pathlib import Path
import numpy as np
import pandas as pd
from run_benchmark import (FEATURES, IF_CONTAMINATION, SEED, WARMUP_TICKS,
                           Z_THRESHOLD, Z_WINDOW, MetricAnomalyDetector,
                           MockMicroservice, RollingZScoreDetector,
                           zscore_alert, iforest_alert, critical_alert,
                           static_threshold_alert, provenance)

trials = []
for seed in range(SEED, SEED + 40):
    random.seed(seed)
    np.random.seed(seed)
    service = MockMicroservice()
    baseline = [{f: float(s[f]) for f in FEATURES}
                for s in (service.step_tick() for _ in range(WARMUP_TICKS))]
    forest = MetricAnomalyDetector(contamination=IF_CONTAMINATION).fit(pd.DataFrame(baseline))
    z = RollingZScoreDetector(window_size=Z_WINDOW, z_threshold=Z_THRESHOLD)
    for sample in baseline:
        for f in FEATURES:
            z.update_and_check(f, sample[f])
    static_count = hybrid_count = z_count = forest_count = critical_count = 0
    for _ in range(60):
        state = service.step_tick()
        sample = {f: float(state[f]) for f in FEATURES}
        static_count += int(static_threshold_alert(sample))
        z_hit = zscore_alert(z, sample)
        forest_hit = iforest_alert(forest, sample)
        critical_hit = critical_alert(sample)
        z_count += int(z_hit)
        forest_count += int(forest_hit)
        critical_count += int(critical_hit)
        hybrid_count += int(z_hit or forest_hit or critical_hit)
    trials.append({"seed": seed, "static_alerts": static_count, "hybrid_alerts": hybrid_count,
                   "z_alerts": z_count, "forest_alerts": forest_count, "critical_alerts": critical_count})

run_provenance = provenance()
run_provenance["commands"] = ["python benchmark/healthy_alert_analysis.py"]
run_provenance["note"] = "Healthy mock-service trials only; no injected faults or remediation actions."
result = {"description": "40 healthy mock-service trials, 60 scored ticks each; no remediation actions.",
          "provenance": run_provenance, "trials": trials,
          "summary": {"total_ticks": 2400,
                      "static_alerts": sum(t["static_alerts"] for t in trials),
                      "hybrid_alerts": sum(t["hybrid_alerts"] for t in trials),
                      "z_alerts": sum(t["z_alerts"] for t in trials),
                      "forest_alerts": sum(t["forest_alerts"] for t in trials),
                      "critical_alerts": sum(t["critical_alerts"] for t in trials),
                      "static_trials_with_alert": sum(t["static_alerts"] > 0 for t in trials),
                      "hybrid_trials_with_alert": sum(t["hybrid_alerts"] > 0 for t in trials)}}
Path(__file__).with_name("healthy_alert_results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print(json.dumps(result["summary"], indent=2))
