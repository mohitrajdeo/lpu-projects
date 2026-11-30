# Local analysis protocol: standalone Isolation Forest comparator

**Frozen locally (UTC):** 2026-11-30 07:38:47Z  
**Scope:** exploratory learned-baseline extension; not an external preregistration.

This extension adds standalone Isolation Forest as a learned baseline. It is defined after the hybrid calibration and EWMA/CUSUM extension results were available. A repository audit found no scored artifact using evaluation seeds 142--161. The method, candidate grid, selection rule, metrics, and paired comparison below are fixed before generating and scoring those seeds. All traces still come from one synthetic generator with fixed fault shapes, locations, and labels.

## Question

Does the hybrid fusion improve on an Isolation Forest detector alone, when its threshold is chosen on validation seeds to meet the same recall floor?

## Data split

- Validation seeds: 42--61 inclusive. They may be reused only for model/threshold selection.
- Evaluation seeds: 142--161 inclusive. They are not used to choose the model or threshold.
- Each trace has 1,500 rows. Fit the forest on the first 250 normal rows; score the remaining 1,250 rows.
- Use the existing generator, static policy, calibrated and uncalibrated hybrid, and validation-selected EWMA/CUSUM settings without modification.

## Standalone Isolation Forest

- Fit the existing `MetricAnomalyDetector` on the first 250 rows, using its fixed 100 trees and random state 42.
- Candidate contamination values: 0.01, 0.05, 0.10.
- Candidate normalized score thresholds: 0.55, 0.65, 0.75, 0.85.
- Alert when `model.predict == -1` OR `clip(0.5 - decision_function, 0, 1) > threshold`.
- On validation seeds, discard configurations with mean recall below 90%; among the rest minimize mean false-positive ticks, tie-breaking by higher recall, higher F1, lower contamination, then lower score threshold.
- If no configuration meets the recall floor, report that negative result; do not adjust the grid.

## Evaluation and statistical comparison

- Compare the selected standalone Isolation Forest on seeds 142--161 with the unchanged static policy, uncalibrated hybrid, selected hybrid (z=4.0, IF contamination=0.01), and the previously selected EWMA/CUSUM settings.
- Report per-seed precision, recall, F1, false-positive rate, false-positive ticks, and false-positive episodes; summarize as mean and sample SD.
- Primary paired contrast: false-positive tick counts for standalone Isolation Forest versus the calibrated hybrid, paired by evaluation seed. Use a two-sided Wilcoxon signed-rank test. Interpret inference only over noise seeds from this generator; no workload-generalization claim.
- No candidate, seed, metric, or comparison rule may be changed after evaluation begins.

## Frozen implementation hashes

- `iforest_baseline_extension.py`: `6b81d4824ce0f3e3ff7fd5de8407c1362405d944c0a283d16e8d30040f354a44`
- `generate_telemetry_data.py`: `bc3d44729f7349c01712fcce1ee434341d7c0b12acba8468121ca79ddc610802`
- `run_benchmark.py`: `838fe24471e6ccc12c45d239798900302262fa41435fee2d0ac5cac80fab6c8a`
- Primary calibration result: `d5847ed9c32639c4162be0dbe3a75d193b21f4b28a11510212a1039bc3aa4a0a`
- EWMA/CUSUM result: `259792763419a849cc037e67c5af7215db401dfd0967c880976191081fdd2462`

## Reproduction

From the bundle root, run `python reproduction/iforest_baseline_extension.py`. The result records the protocol and source hashes, per-seed metrics, environment versions, selected configuration, and paired test output.
