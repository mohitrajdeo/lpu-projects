# OmniAnomaly model extension on SMD

## Status and scope

Frozen exploratory protocol for adding one published learned model to the existing SMD component evaluation. This is a post-hoc extension to the earlier SMD analysis, not an externally registered preregistration. It tests a trained recurrent variational model against the already reported fixed baselines on the same 28 machine test entities. It does not validate microservices or the full application.

## Data and label isolation

- Source data: `NetManAIOps/OmniAnomaly/ServerMachineDataset`, repository commit `7fb0e0acf89ea49908896bcc9f9e80fcfff6baf4`.
- Use all 28 official `train`, `test`, and `test_label` machine files. Preserve source order and verify IDs, dimensions, row counts, and SHA-256 hashes against the prior SMD artifact.
- For each machine, use the first 80% of the official training rows for model fitting and preprocessing. Keep the final 20% as an unlabeled calibration tail. Do not read or load test labels during training, inference, model selection, or threshold setting.
- Fit a per-feature min-max transform on the fit prefix only and apply it unchanged to the calibration tail and test stream. This replaces the upstream helper's separate train/test preprocessing to avoid test-stream distribution information in scaling.
- Score calibration and test as one ordered stream so the model's 100-row windows crossing the calibration/test boundary use only preceding unlabeled observations. Align each output score with the window's last sample. Do not report the first 99 rows without a complete window.
- Read test labels only after all per-machine model scores, thresholds, and binary predictions have been written.

## Model and fixed configuration

- Use the OmniAnomaly model implementation at the pinned repository revision, with a minimal data-loader change to disable its per-split preprocessing. Do not execute or use the upstream test-set best-F1 search or POT results.
- Use the source defaults: GRU, latent dimension 3, 500 recurrent hidden units, dense dimension 500, 100-row windows, 20 normalizing-flow layers, batch size 50, 10 maximum training epochs, early stopping enabled, one latent sample per score, and learning rate 0.001. No hyperparameter search or model selection uses SMD test outcomes.
- Fix NumPy and TensorFlow random seeds to 42 per machine. Run one initialization per machine; report these as fixed-seed results without seed-level uncertainty or significance tests.
- Define anomaly score as the negative of OmniAnomaly's reconstruction-probability score. Set each machine's threshold to the 99th percentile of scores whose window ends in the unlabeled calibration tail. This operating point is fixed before test labels are opened.

## Outcomes and reporting

- Report unadjusted pointwise precision, recall, F1, and FPR on the official test labels, plus pooled counts and macro mean/sample SD across the 28 machines.
- Do not use point adjustment, test-label threshold selection, label-informed model choice, or cross-dataset ranking. Compare with existing SMD baselines descriptively because all operate on the same test entities and points; do not claim statistical superiority.
- Preserve failed or non-convergent machine runs and report the number of completed entities. A partial run cannot support an all-SMD comparison.
- Record the protocol hash, original and patched upstream source hashes, data hashes, runtime/dependency versions, commands, per-machine training status, and all thresholds in the result JSON.

## Interpretation limits

This is one fixed training seed per machine, and the machines come from one organization. The train-only scaler and calibration-tail quantile are evaluation adaptations; this is not a reproduction of the upstream repository's headline test-selected score. Model outcomes remain an exploratory public-server-telemetry component analysis, not a production or microservice result.
