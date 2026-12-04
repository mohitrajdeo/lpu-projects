# Microsoft clean-prefix sensitivity protocol (post-hoc)

## Purpose and status

This post-hoc sensitivity analysis estimates how the existing Microsoft
component results change when labeled-anomalous points in each fitting prefix
are excluded from training and warm-up. The original detector outcomes and
prefix labels were already inspected. This is not confirmatory, not an
independent dataset, and not part of the original frozen evaluation protocol.

Because filtering uses the dataset's labels, this is an **oracle-clean
sensitivity bound**, not a deployable training procedure. It asks whether
prefix contamination could materially affect the current descriptive results;
it does not estimate the performance of a label-free cleaning method.

## Data and unchanged evaluation

- Use the same pinned 60-series snapshot, source order, missing-value handling,
  raw-row split index, and scored suffix as the original Microsoft protocol.
- Keep each series' test suffix, labels, timestamps, detector thresholds,
  control limits, and prediction rules unchanged.
- In each fitting prefix, retain only finite observations whose supplied point
  label is 0. The original evaluator already excludes nonfinite metric values.
- Fit prefix-based rules on this filtered prefix. For the rolling z-score,
  initialize its prior history with the last 30 remaining finite,
  label-normal prefix observations, then score and update through the original
  test suffix exactly as before.
- Do not use suffix labels to train, tune, alter thresholds, select series, or
  modify predictions. Labels are read only for the explicit prefix filter and
  for scoring the unchanged suffix.
- Verify that each reconstructed original-policy confusion matrix matches the
  frozen original result before computing clean-prefix predictions.
- Verify each source CSV hash against the frozen dataset manifest and retain
  per-series baseline/clean-prefix metrics and differences.

## Outcomes and interpretation

Report per-series and pooled pointwise metrics for all six fixed detectors,
plus paired per-series descriptive changes (clean-prefix minus original) and
counts of series improved/worsened/tied. Do not run significance tests or
describe the 60 series as independent randomized subjects. Point metrics remain
pointwise outcomes; alert runs remain sample-run counts, not operator pages.
This single-dataset, label-filtered sensitivity cannot establish production
performance, generalization, or an operationally available cleaning method.

## Reproduction

```powershell
python reproduction/microsoft_clean_prefix_sensitivity.py
```

The output JSON records the source-data and original-result hashes, the clean
prefix counts, unchanged test split, per-series outcomes, and analysis hash.
