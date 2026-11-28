"""Exploratory temporal breakdown of healthy Isolation Forest alerts."""
import json
import random
from pathlib import Path
import numpy as np
import pandas as pd
from run_benchmark import (FEATURES, IF_CONTAMINATION, SEED, WARMUP_TICKS,
                           MetricAnomalyDetector, MockMicroservice, iforest_alert)

trials = []
for seed in range(SEED, SEED + 40):
    random.seed(seed)
    np.random.seed(seed)
    service = MockMicroservice()
    baseline = [{f: float(s[f]) for f in FEATURES}
                for s in (service.step_tick() for _ in range(WARMUP_TICKS))]
    detector = MetricAnomalyDetector(contamination=IF_CONTAMINATION).fit(pd.DataFrame(baseline))
    counts = [0, 0, 0]
    for tick in range(60):
        state = service.step_tick()
        sample = {f: float(state[f]) for f in FEATURES}
        counts[tick // 20] += int(iforest_alert(detector, sample))
    trials.append({"seed": seed, "alerts_by_20_ticks": counts})
totals = [sum(t["alerts_by_20_ticks"][i] for t in trials) for i in range(3)]
result = {"description": "Forest alerts in three consecutive 20-tick healthy periods; 40 matched seeds.",
          "command": "python benchmark/healthy_drift_analysis.py", "trials": trials,
          "alerts_by_period": totals, "ticks_per_period": 800,
          "limitation": "Observational within the random-walk simulator; no intervention establishes causality."}
Path(__file__).with_name("healthy_drift_results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print(json.dumps({"alerts_by_period": totals, "ticks_per_period": 800}, indent=2))
