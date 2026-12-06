# Seven-model comparison and presenter tour

Restart once with `Restart_Demo.command`, refresh http://127.0.0.1:5001 and open
**Model comparison & tour**. All new inference uses the existing port 5001.

## Classroom sequence

1. Start with **Generated dynamics (synthetic)** and **Reference window**. All seven
   methods receive exactly the same twelve readings, normalized from training data.
   Explain that reference windows can still produce false alerts.
2. Choose **Keep tour controls visible while presenting**. Use Next to introduce
   memory drift and then a whole-reading reorder. These steps run real backend
   inference; they do not change the source files or create a real cloud failure.
3. For reordering, compare changes from the reference. Point-based models should
   retain their scores because the set of multivariate readings is unchanged. GRU,
   TCN and persistence can respond to temporal changes. The original CSV order
   example is unlabelled and must not be presented as a verified incident.
   A reordered example can have a lower score or no alert. Sensitivity is not proof
   of correct detection; use the complete benchmark rather than selecting an
   impressive example.
4. Explain disagreements. Higher scores mean more unusual behavior, but the signs
   and units differ. Compare each score only with its own calibration threshold.
   Counted votes are correlated decisions, not an anomaly probability.
5. Show GRU and TCN forecasts. GRU carries a recurrent hidden state; TCN uses causal
   dilated convolutions. Both predict from earlier inputs only. The seed range
   shows variation among fits trained on the same data, not a prediction interval.
6. Inspect saved ROC and precision-recall curves and the Research study tables.
   AUC, precision, recall, false alerts and per-scenario results answer different
   questions. Curves describe held-out scores and do not change the live threshold.
7. Download comparison evidence. It records inputs, decisions, thresholds, forecasts,
   seed range and reference comparison, with source and interpretation labels.

## What each method contributes

| Method | Role |
|---|---|
| GRU predictor | Learned recurrent temporal context |
| Causal dilated TCN | Independently trained convolutional temporal context |
| Static autoencoder | Learned reconstruction of individual points |
| Isolation Forest | Tree-based isolation of unusual points |
| One-Class SVM | RBF support boundary learned from training references |
| Persistence | A no-learning next-reading prediction control |
| Fixed score fusion | Median of validation-scaled evidence from GRU, TCN, IF and SVM |

The TCN has 2,500 parameters and the GRU 1,124; the static AE has 230. These are
independent task baselines, not capacity-matched architecture ablations. The SVM
uses up to 2,000 deterministic training points, RBF kernel, gamma=scale and nu=0.05.
Its nu setting is not a promise about future false alerts.

## Fusion and calibration

Fusion uses four component scores. For each component, validation references define
a median and a 90th-percentile-minus-median width (floored at 1e-8). The normalized
excess is clipped below zero; the median component excess is the fused score. Its
threshold is then set on the separate calibration partition, using the same rank
rule as the other methods. No test labels select weights or thresholds.

This fixed heuristic can perform worse than a component. Mean improvements across
three training seeds on these small benchmarks do not establish statistical
significance or production superiority. Raw SVM scores can be negative; this is
valid because its threshold uses the same score convention.

## Reproduce and deploy

```sh
.venv/bin/python src/research_suite.py --seeds 7 42 2026 --epochs 100
.venv/bin/python src/generate_report.py
.venv/bin/python -m pytest -q
```

The suite preserves the original CNN demo. It writes expanded neural checkpoint
bundles, fitted classical-model bundles, per-window scores, curves and results under
`research/`, and publishes the dashboard JSON. Restart after retraining because
inference models are cached. Load only trusted project artifacts: classical models
use joblib serialization.

API:

- `GET /api/arena/window?dataset=controlled_dynamics&scenario=reference&seed=7`
- `POST /api/arena/compare` with `window`, `dataset`, and `seed`.

Current source choices are `controlled_dynamics` and `csv_reference`. Scenarios are
`reference`, `memory_drift`, `cpu_spike`, and `temporal_reorder`. The compare endpoint
validates twelve finite, bounded telemetry samples. Clients are responsible for
source cadence and chronological order.
