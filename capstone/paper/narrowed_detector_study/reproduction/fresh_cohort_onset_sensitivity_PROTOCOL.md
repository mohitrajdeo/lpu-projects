# Fresh-cohort memory-onset sensitivity protocol

## Status and question

This is a post-hoc sensitivity analysis, not a preregistered confirmatory experiment. It asks whether conclusions from the already observed matched cohort (synthetic seeds 182–201) change when the supplied memory-ramp label is moved from sample 720 back to the fault-injection start at sample 650. The alternate onset is not independently validated ground truth; it tests sensitivity to the dataset's annotation convention only.

## Frozen data, policies, and labels

- Re-generate seeds 182–201 with the existing telemetry generator; score rows 250–1499, preserving the established split.
- Use the six policies and exact settings stored in `expanded_control_chart_results.json`: static threshold, uncalibrated hybrid, calibrated hybrid, EWMA, one-sided CUSUM, and standalone Isolation Forest. Do not tune or select settings in this analysis.
- Original labels remain the primary reference. The sensitivity labels add samples 650–719 to the positive memory region; the other labeled regions and all predictions remain unchanged.
- Report paired per-seed precision, recall, F1, false-positive rate, and false-positive ticks under both label conventions. The seed is the unit of replication; do not treat telemetry rows as independent.
- For each metric, report the mean paired change (alternate minus original) and a descriptive 95% percentile bootstrap interval over the 20 seeds (20,000 resamples, RNG seed 42). Do not compute hypothesis tests or call the interval evidence of generalization.
- Verify generated-data hashes against the existing cohort artifact before interpreting results. Keep this result separate from the original cohort result and do not replace original-label numbers.

## Claims and stop rules

Do not describe the alternate labels as ground truth, deployment performance, or independent validation. If any frozen policy configuration or source artifact cannot be verified, stop rather than silently substituting a value. No manuscript edits occur until results are generated and independently checked against per-seed predictions and the source hashes.

## Reproduction

`python reproduction/fresh_cohort_onset_sensitivity.py`
