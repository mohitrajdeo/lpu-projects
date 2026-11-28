"""Exploratory chronological holdout using the existing detector settings.

The first 250 observations train the forest and warm the rolling detector;
metrics cover only the remaining observations. This is still one synthetic
series, and is not a substitute for independent datasets or calibration.
"""
import json
from pathlib import Path

import pandas as pd
from run_benchmark import (DATA_PATH, FEATURES, IF_CONTAMINATION, Z_THRESHOLD,
                           Z_WINDOW, MetricAnomalyDetector, RollingZScoreDetector,
                           confusion, hybrid_alert, iforest_alert,
                           static_threshold_alert, zscore_alert)

df = pd.read_csv(DATA_PATH)
split = 250
train = df.iloc[:split]
assert train.is_anomaly.sum() == 0
rows = [{f: float(row[f]) for f in FEATURES} for _, row in df.iterrows()]
forest = MetricAnomalyDetector(contamination=IF_CONTAMINATION)
forest.fit(train)
hybrid_forest = MetricAnomalyDetector(contamination=IF_CONTAMINATION)
hybrid_forest.fit(train)
z = RollingZScoreDetector(window_size=Z_WINDOW, z_threshold=Z_THRESHOLD)
hybrid_z = RollingZScoreDetector(window_size=Z_WINDOW, z_threshold=Z_THRESHOLD)
predictions = {name: [] for name in ("static", "zscore", "forest", "hybrid")}
for row in rows:
    predictions["static"].append(static_threshold_alert(row))
    predictions["zscore"].append(zscore_alert(z, row))
    predictions["forest"].append(iforest_alert(forest, row))
    predictions["hybrid"].append(hybrid_alert(hybrid_z, hybrid_forest, row))
result = {"training_rows": split, "test_rows": len(df)-split,
          "test_anomalies": int(df.is_anomaly.iloc[split:].sum()),
          "caveat": "One synthetic time series; thresholds not independently calibrated.",
          "detectors": {k: confusion(df.is_anomaly.iloc[split:], v[split:])
                        for k, v in predictions.items()}}
path = Path(__file__).with_name("heldout_analysis_results.json")
path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print(json.dumps(result, indent=2))
