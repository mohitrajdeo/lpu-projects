# SMD multivariate external evaluation protocol

## Scope and status

This is a local, frozen protocol for a separate exploratory evaluation on the Server Machine Dataset (SMD), before scoring its test labels. It is not an external preregistration. The purpose is to test fixed pointwise detectors on multivariate server telemetry, not to claim microservice or workload generalization.

## Source and data rules

- Source: `NetManAIOps/OmniAnomaly/ServerMachineDataset`, repository commit `7fb0e0acf89ea49908896bcc9f9e80fcfff6baf4`.
- Use all 28 machine entities and the repository's paired `train`, `test`, and `test_label` files. The source describes 38 metrics per machine, approximately 708,405 training rows and 708,420 test rows in total.
- For each machine, reserve the final 20% of its supplied training split as an unlabeled calibration/warm-up tail; fit means/scales and model parameters on the first 80%. Use the training tail only to set the PCA reconstruction cutoff and to warm the rolling detector. Use test labels only for final metrics; do not select features, methods, or configurations from test outcomes.
- Do not use `interpretation_label` for scoring or feature selection. It concerns contributing dimensions, not the pointwise anomaly label.
- Preserve row order. Require finite numeric values, 38 columns, equal test/label row counts, unique machine IDs, and the official aggregate row counts. Stop on a violation; do not impute or silently filter.
- Do not redistribute the dataset. Keep it outside the paper repository; record the source revision, per-file SHA-256 hashes, and the source license.

## Fixed detectors

All transformations and thresholds use the official training split only. The 38-dimensional test point is flagged if any per-channel rule crosses its threshold.

1. **Static 3-sigma OR:** per-channel training mean and sample standard deviation; alert if the maximum absolute standardized deviation exceeds 3.
2. **Prior rolling-z OR:** per-channel, strictly prior-only 30-row window; sample standard deviation; minimum history 10; threshold 4; append each test point only after scoring it.
3. **Multivariate Isolation Forest:** standardize each channel with training mean/sample standard deviation; fit 100 trees, contamination 0.01, random state 42, and scikit-learn's default `max_samples`; use the fitted model's fixed `predict` threshold.
4. **PCA reconstruction:** standardize using fit-prefix statistics, retain the smallest number of principal components explaining at least 95% of fit-prefix variance, score each calibration-tail row by mean squared reconstruction error, and threshold at the calibration-tail 99th percentile. Apply this fixed threshold to test scores.

The parameters are fixed without reference to SMD test labels. No method is tuned to SMD outcomes. The primary metrics are unadjusted pointwise precision, recall, F1, and false-positive rate; also report average precision and the alert-point fraction. Report pooled point counts and macro mean plus sample standard deviation across the 28 machines. Do not apply point adjustment, test-label threshold selection, significance tests over machines, or cross-dataset ranking.

## Interpretation limits

SMD is server telemetry from one internet company, not a microservice trace benchmark. A 28-machine split does not represent 28 independent organizations. These fixed baselines do not evaluate the full KubeRevive application or its actions. The original OmniAnomaly repository README describes test-set best-F1 selection for its own model reproduction; this evaluation will not use that procedure.
