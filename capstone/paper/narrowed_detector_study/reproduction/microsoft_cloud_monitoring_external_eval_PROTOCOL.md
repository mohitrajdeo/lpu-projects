# Microsoft Cloud Monitoring Dataset external evaluation protocol

**Status:** frozen before evaluation. This is a supplementary external-data benchmark, not an externally registered preregistration. No result has yet been computed by this protocol.

## Dataset and question

Use the public Microsoft Cloud Monitoring Dataset snapshot at `microsoft/cloud-monitoring-dataset` (MIT-licensed repository). The repository describes the measurements as production service/client telemetry and the point labels as expert-labeled. The current archived repository tree contains 60 CSV time series, although its README says 67 series; the downloaded snapshot is therefore reported as 60 and this discrepancy is retained explicitly. These data are univariate series. They do not permit evaluation of the paper's full multivariate hybrid, its critical-feature rules, RCA, or remediation.

Question: with detector settings fixed before looking at these series' labels, how do simple causal point detectors and a z-score/Isolation Forest component union behave on expert-labeled production-derived cloud metrics?

## Data and split

- Evaluate every CSV in the downloaded repository snapshot; do not select series based on labels or detector results. The snapshot has 60 CSVs, 225,445 rows and 4,555 positive labels. The repository README claims 67 series, so this discrepancy is reported rather than silently filled in.
- Preserve source row order and each series' native sampling cadence. Timestamps are nondecreasing in the snapshot, but 20 series contain 241 duplicate timestamp rows in total; do not aggregate these rows. Their original CSV order is the tie-break.
- Three series contain 42 missing `Value` rows in total. Retain the original row positions for the split, but exclude missing-value rows from model fitting and pointwise scoring; do not impute. Report missing rows and hashes.
- For each series, use the first 20% of raw rows (floor, at least 30) as the unsupervised fit/warm-up prefix. Score finite-valued rows in the remaining suffix chronologically. Do not read labels when fitting or generating predictions. Record prefix anomaly labels only as a post-hoc contamination audit.
- Point labels are the dataset's supplied labels. No label-window expansion, smoothing, onset shifts, or relabeling is allowed.
- Keep each series as its own unit. Report pooled point counts, macro series summaries, and domain summaries; do not treat the 60 related series as independent randomized experimental subjects and do not run significance tests.

## Frozen detectors

1. **Static 3-sigma:** fit mean and sample standard deviation on the prefix; flag a test point when its absolute standardized residual exceeds 3.
2. **Prior-only rolling z-score:** strictly prior 30 observations, minimum history 10, threshold 4; absolute deviation. Update history causally after scoring each point.
3. **Two-sided EWMA:** standardize with prefix mean/sample SD; alpha 0.20; flag when the absolute EWMA state exceeds 5. Reset EWMA state to zero at the start of the scored suffix.
4. **Two-sided CUSUM:** same prefix-standardized values; allowance k=0.5 and threshold h=20. Maintain positive and negative states; when either crosses h, emit an alert and reset both states.
5. **Isolation Forest:** one raw-value feature; 100 trees, contamination 0.01, random_state 42; fit on the prefix and use `predict == -1` on the scored suffix.
6. **Univariate component union:** rolling z-score OR Isolation Forest. This is an explicitly reduced component-only analogue. It is not the paper's full multivariate hybrid: the five-feature correlation model and critical-feature rules are absent.

Settings are frozen from the existing study where applicable, with conventional fixed static control limits. No hyperparameter is selected or adjusted using Microsoft labels. Two-sided EWMA/CUSUM are explicit external-data adaptations so both increases and decreases can trigger.

## Outcomes

For each series and detector, report TP, FP, FN, TN; pointwise precision, recall, F1, and FPR; false-positive ticks; total contiguous detector-positive alert runs; and contiguous false-positive-labeled runs. The latter two are sample-run counts, not operator pages or notifications. Also report anomaly-region coverage/delay only as secondary descriptive outcomes, computed by contiguous supplied positive-label regions.

Summaries include per-series macro mean, median, IQR, and per-domain rows, plus pooled counts. Recall is `null` for a test suffix with no positive labels; precision is zero when the suffix has positive labels but the detector emits no predictions. For a suffix with no positive labels and no predictions, precision/F1 are `null`. Such series still contribute to false-positive measures. Do not claim significance, superiority, workload generalization, or production readiness from this single dataset.

## Provenance and reproducibility

The evaluator records the pinned repository revision, dataset snapshot file list and SHA-256 per CSV, source-manifest hash, source-script hashes, license/readme hashes, split boundaries, settings, package/runtime versions, raw per-series metrics, and a reproduction command. The dataset download helper must not overwrite an existing nonempty data directory.

Command after the protocol is frozen: `python reproduction/microsoft_cloud_monitoring_external_eval.py`.
