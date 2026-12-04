# Shared-Cohort 162--181 Audit

**Current audit; supersedes the earlier report.** The earlier report was wrong about the paired-test fields and performance direction. It claimed calibrated hybrid had fewer false-positive ticks than every other policy; the current JSON shows the opposite for four of five comparisons.

## Scope and verification performed

Checked `shared_cohort_162_181.py`, `shared_cohort_162_181_PROTOCOL.md`, `shared_cohort_162_181_results.json`, and the source/result files named in the JSON provenance. This audit independently recalculated summary statistics and test results from the stored per-seed metrics. It did **not** rerun detector predictions or independently regenerate the seed datasets.

### Artifact integrity and protocol

- The artifact contains exactly 20 unique evaluation seeds, 162--181, with six policies per seed and 1,250 scored rows per trace.
- The script creates one trace and shared labels for each seed, then applies all six policies to the same trace and scored rows 251--1500. See `shared_cohort_162_181.py` around the seed loop and `validation_only_calibration.py` in `build_base()`.
- The selected configurations are read from earlier calibration artifacts and held fixed during evaluation. No thresholds are selected on seeds 162--181.
- The locally frozen protocol hash matches both result fields and `protocol_unchanged` is `true`. All eight source/result hashes listed in `provenance` match the current files.
- One dataset SHA-256 is recorded per seed. This audit confirmed all 20 entries are present; it did not regenerate the datasets to independently recalculate those hashes.
- The comparison is exploratory: prior results had been inspected before this cohort was specified. It is not externally preregistered, covers one synthetic generator and fixed fault geometry, and does not establish workload generalization.

## Recalculated outcomes

All JSON summary means and sample standard deviations match the per-seed records. Confusion counts and derived precision, recall, F1, and FPR also match for all 120 policy-seed rows.

| Policy | Mean precision (%) | Mean recall (%) | Mean FPR (%) | Mean FP ticks/trace | Mean F1 (%) |
|---|---:|---:|---:|---:|---:|
| Static | 100.00 | 57.27 | 0.00 | 0.00 | 72.83 |
| Uncalibrated hybrid | 32.25 | 95.63 | 52.98 | 524.45 | 48.21 |
| Calibrated hybrid | 42.11 | 90.75 | 33.45 | 331.10 | 57.33 |
| EWMA | 73.75 | 98.91 | 9.25 | 91.55 | 84.49 |
| CUSUM | 78.32 | 93.50 | 6.80 | 67.35 | 85.24 |
| Standalone Isolation Forest | 42.58 | 88.62 | 32.11 | 317.85 | 57.28 |

## Paired tests: false-positive ticks only

The JSON stores five paired, two-sided Wilcoxon signed-rank tests comparing each non-reference policy with the calibrated hybrid, with Holm correction across those five tests. These are **not** all 15 pairwise policy comparisons. The difference is defined as calibrated-hybrid FP ticks minus comparator FP ticks; a positive value means the comparator had fewer false-positive ticks.

| Comparator | Comparator mean FP ticks | Mean difference (calibrated minus comparator) | Holm-adjusted p |
|---|---:|---:|---:|
| Static | 0.00 | +331.10 | 9.54e-6 |
| Uncalibrated hybrid | 524.45 | -193.35 | 2.60e-4 |
| EWMA | 91.55 | +239.55 | 9.54e-6 |
| CUSUM | 67.35 | +263.75 | 2.60e-4 |
| Standalone Isolation Forest | 317.85 | +13.25 | 2.60e-4 |

Independent recalculation reproduces every stored Wilcoxon statistic, raw p-value, and Holm-adjusted p-value. The direction is clear: calibrated hybrid has fewer FP ticks than the uncalibrated hybrid only; it has **more** than static, EWMA, CUSUM, and standalone Isolation Forest. Thus it does not have the fewest FP ticks. The IF difference is small in magnitude despite its adjusted p-value.

## Metric interpretation and limitations

- `false_positive_ticks` counts negative-label sample ticks with an alert. It is not a count of notifications, pages, or operator incidents.
- `false_positive_label_runs` counts contiguous runs where an alert overlaps a negative label. It is not an operational episode metric.
- Statistical tests cover only false-positive ticks; recall, precision, F1, and FPR comparisons are descriptive.
- The static policy's 100% precision follows from zero false positives in this generated cohort and comes with substantially lower recall. No policy is universally superior based on this one generator.
- The EWMA threshold 5.0 and CUSUM threshold 20.0 were selected at the upper endpoints of their tested grids, so the reported operating points depend on those grid limits.
- The standalone Isolation Forest rule is `predict == -1 OR normalized_score > 0.55`; the score branch is redundant for this threshold. The result should be interpreted as the predict-based IF policy.
- The synthetic memory ramp begins at sample 650 but is labeled anomalous only from 720. False-positive counts depend on that label convention.

## Corrections to the prior audit

The earlier version of this file incorrectly stated that the JSON lacked paired tests, that per-seed confusion counts were unavailable, and that calibrated hybrid had significantly fewer FP ticks than all five alternatives. The current artifact contains `paired_tests`, per-seed `tp`, `fp`, `fn`, and `tn`, and the values shown above. Do not reuse those earlier conclusions.
