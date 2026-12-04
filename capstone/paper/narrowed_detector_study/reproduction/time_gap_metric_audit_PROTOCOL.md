# Protocol: sample-index versus elapsed-time event evaluation

**Status:** frozen locally before generating detector predictions or computing test metrics. This is not an externally registered preregistration.  
**Question:** On the official 2018 AIOps KPI held-out split, does treating adjacent rows as equally spaced materially change alert-episode burden, event recall, or detection delay when streams contain long timestamp gaps?

## Data and split

- Source: official `NetManAIOps/KPI-Anomaly-Detection` Finals archives, pinned by archive SHA-256 in the result artifact. Do not redistribute the raw archives.
- Use all 29 KPI IDs. Do not exclude a stream based on its labels, scores, data gaps, or metrics.
- For each KPI, fit unsupervised detector state on the first 20% of rows in `phase2_train.csv` (floor, minimum 30 rows). Use the official `phase2_ground_truth.hdf` only for the single held-out evaluation. Do not use labels to fit detectors, choose configurations, select streams, or adjust definitions.
- Estimate each KPI's native cadence as the mode of positive timestamp differences in its training rows only. Preserve source order. Do not impute or forward-fill missing intervals.
- Mark a timestamp discontinuity when consecutive test rows differ by more than 1.5 times that training cadence. The 1.5 multiplier is fixed in this protocol, not selected from test scores.

## Frozen detectors

All thresholds and hyperparameters are fixed before scoring the held-out labels. Fit means, scales, or models only on the unsupervised fit prefix.

1. Two-sided static 3-sigma using prefix mean and sample standard deviation.
2. Two-sided prior-only rolling z-score with a 30-observation window, minimum history 10, threshold 4; score before updating history.
3. Two-sided EWMA with alpha 0.20, standardized by prefix mean/sample SD, threshold 5, and state reset at the start of test.
4. Two-sided CUSUM on prefix-standardized values, allowance k=0.5, threshold h=20; reset both states after a crossing.
5. One-feature Isolation Forest with 100 trees, contamination 0.01, random state 42, fitted on the prefix.

These are fixed-rule comparators adapted from the existing Microsoft component protocol. This is not a tuned benchmark and not an evaluation of the full KubeRevive detector.

## Paired evaluation definitions

Compute both event interpretations from the **same frozen point predictions**:

- **Index-contiguous:** a run continues across adjacent rows regardless of elapsed time.
- **Gap-aware:** start a new run when the elapsed time between adjacent rows exceeds 1.5 times the training cadence.

Use the same run rule for positive labels and predicted alerts. Represent each sample at timestamp `t` as `[t, t + cadence)`. For index-contiguous matching, use inclusive row-index spans instead. Match temporally overlapping predicted and true events one-to-one in chronological order; unmatched predicted events are false alert episodes and unmatched labelled events are misses. Do not apply point adjustment or label-window padding.

If at least one true event exists but no event is matched, event F1 is zero (including the case of no predicted events). If neither true nor predicted events exist, event precision/recall/F1 are undefined for that stream.

Primary outcome: false alert episodes per 1,000 **observed** hours, where exposure is the number of finite test rows multiplied by the training cadence; long gaps are excluded from observed exposure and counted separately. Compare index-contiguous with gap-aware event construction for each detector and KPI.

Secondary outcomes: event precision/recall/F1; median detection delay in elapsed seconds from event onset to the first matched alert; ordinary pointwise TP/FP/FN/TN and FPR; number and total duration of timestamp gaps. Report per-KPI values and macro medians/IQRs. Do not pool points across different cadences as if they represented equal elapsed time. Report paired descriptive differences over the 29 KPIs, without p-values or a workload-generalization claim.

## Integrity and stop rule

- No test-label threshold selection, parameter changes, stream exclusions, interpolation, or post-hoc change to the gap threshold.
- Do not call sample runs or this alert-episode proxy operator pages or notifications.
- If the time-aware analysis does not change false-alert burden, event coverage, or delay enough to alter a practical conclusion, report that negative result and do not frame timestamp-aware evaluation as the paper's contribution.
- Preserve source hashes, exact settings, per-KPI predictions/metrics (or hashes of prediction arrays), run definitions, and a reproduction command in the result artifact.
