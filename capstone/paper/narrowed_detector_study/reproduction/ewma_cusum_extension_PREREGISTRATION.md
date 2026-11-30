# Local analysis protocol: EWMA/CUSUM comparator extension

**Frozen locally (UTC):** 2026-11-30 07:21:30Z  
**Scope:** exploratory extension to the existing calibration paper; not an external preregistration.

This extension adds two established statistical process-control comparators to the existing calibration study. It does not change the original experiment or its results. A repository search before execution found no scored artifact using evaluation seeds 122--141. This extension is declared after the original calibration results were known; its new evaluation seeds and comparison rules are fixed here before they are generated and scored. All traces still use one synthetic generator with fixed fault shapes, locations, and labels.

## Question

On new noise seeds from the same synthetic generator, how does the previously selected hybrid calibration compare with validation-calibrated EWMA and one-sided CUSUM baselines at a 90% mean-recall floor?

## Data split

- Validation seeds: 42--61 inclusive, reused only to choose EWMA/CUSUM scalar thresholds.
- New evaluation seeds: 122--141 inclusive. These seeds are not used to select detector thresholds or configurations.
- Each trace has 1,500 rows. The first 250 normal rows estimate each feature's mean and sample standard deviation; the remaining 1,250 rows are scored.
- The data generator, fault definitions, labels, calibration selection artifact, and its selected hybrid setting are unchanged.

## Fixed detector definitions

- **EWMA:** standardize each metric using only the first 250 rows. For every metric independently, initialize state to zero and update `s_t = 0.20*z_t + 0.80*s_(t-1)`. Emit an alert if any metric's state exceeds the scalar threshold. Threshold candidates: 1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0, 4.0, 5.0.
- **CUSUM:** standardize each metric using only the first 250 rows. For every metric independently, initialize state to zero and update `g_t = max(0, g_(t-1) + z_t - 0.5)`. Emit an alert if any metric's state exceeds the scalar threshold; reset that metric's state to zero after it signals. Threshold candidates: 2, 3, 4, 5, 6, 8, 10, 12, 16, 20.
- These are one-sided, OR-fused, per-metric control-chart baselines. They are not claimed to be full production implementations of Prometheus, CloudWatch, or any learned detector.
- Comparators on evaluation seeds: static thresholds, the unchanged uncalibrated hybrid (z=2.75, IF contamination=0.05), the previously selected hybrid (z=4.0, IF contamination=0.01), plus the selected EWMA and CUSUM settings.

## Calibration and evaluation rules

- On validation seeds, discard a threshold if mean pointwise recall is below 90%.
- Of the remaining thresholds within each method, choose the one with the fewest mean false-positive ticks. Tie-break by higher mean recall, higher mean F1, then lower threshold.
- On seeds 122--141, report per-seed precision, recall, F1, false-positive rate, false-positive ticks, and false-positive episodes. Summaries are means and sample standard deviations.
- Primary paired contrasts: false-positive tick counts for calibrated hybrid versus EWMA and calibrated hybrid versus CUSUM, paired by evaluation seed. Use two-sided Wilcoxon signed-rank tests and Holm correction across these two contrasts. Report differences and corrected p-values; interpret inference only over noise seeds from this generator, not as workload-level evidence.
- No thresholds, methods, metrics, seed ranges, or decision rules may be changed after evaluation begins. If a selected method cannot meet the recall floor on validation, report that method as not meeting the target; do not substitute a new grid.

## Implementation hashes at freeze

- `ewma_cusum_extension.py` (corrected before completed validation or evaluation): `dd750644468f02050a628b363b2d58857284c5fe4cd36e408a7c7efce68f3f3b`
- `generate_telemetry_data.py`: `bc3d44729f7349c01712fcce1ee434341d7c0b12acba8468121ca79ddc610802`
- `run_benchmark.py`: `838fe24471e6ccc12c45d239798900302262fa41435fee2d0ac5cac80fab6c8a`
- Existing calibration result: `d5847ed9c32639c4162be0dbe3a75d193b21f4b28a11510212a1039bc3aa4a0a`

## Reproduction

From the bundle root, run:

```powershell
python reproduction/ewma_cusum_extension.py
```

The result JSON records protocol and source hashes, environment versions, per-seed metrics, selected thresholds, and the paired tests. This local protocol is not third-party timestamped.

## Implementation correction log

At 2026-11-30 07:23:51Z, an initial validation attempt failed on seed 42 because a detector returned a 1,500-element alert vector while the scoring labels covered 1,250 holdout rows. No validation metric, threshold selection, or evaluation-seed result was written. Seeds 122--141 were not generated or scored by that attempt. The alert vectors were corrected to contain exactly the holdout rows. The initial script hash was `6f9e4470e1413514373aeb9372593c6193ab2e9746b5485b292f0bea585a821b`; the corrected hash above is frozen for the complete run.
