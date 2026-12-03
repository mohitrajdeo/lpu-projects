# Protocol: run-held-out API-error signal in LO2v2 metrics

**Status:** local pre-score protocol, refined on 2026-12-03 after inspecting metadata coverage and CSV headers, but before inspecting metric values or detector scores. This is not an external preregistration. The original execution-time copy is preserved as `LO2V2_METRIC_EVALUATION_PROTOCOL_EXECUTION.md`; its SHA-256 is recorded in the result JSON. A post-run erratum corrects a single method-list typo below: the implementation and split use 68 observed training `correct` windows, not 69. The schema refinement distinguishes `node-metrics.csv` from per-container cAdvisor CSVs and prevents cumulative counters or wall-clock fields from acting as run/time proxies. A metadata-only scan found three incomplete runs in chronological positions 9, 35, and 67; all 13 metric files within each such run expose the same subset of tests. Position 9 lacks the `correct` window. These incomplete runs fall in the training block only, where the protocol uses only observed `correct` windows; that yields 68 training windows from 69 candidate runs. No incomplete run is allowed in calibration or final evaluation.
**Research question:** Do host and per-container resource metrics contain a repeatable signal that distinguishes a deliberately error-inducing API test from the correct-only test in a future chronological block of LO2v2 runs, when detectors are fit using only correct-test windows? Does container-level telemetry add signal beyond host metrics?

## Scope and label meaning

Use the official LO2v2 release (Zenodo record 18937117; dataset DOI 10.5281/zenodo.16982695), the official `LO2v2_index.json`, and the processed `LO2v2-metrics.zip`. The data release is CC BY 4.0. Do not redistribute the raw data. Use all 115 runs and all 54 tests in each run. The dataset's `correct` test is the negative class; each of its 53 named `error` tests is the positive class. These are **client-side invalid API requests with expected error responses**, not server-side faults, outages, or naturally occurring production incidents. Any finding is limited to this test scenario.

The index and the metric CSV's run/test/time fields define each window. Exclude the run/test identifiers and timestamps from model features. Do not use log or trace data in this experiment. Do not infer anomaly labels from any observed metric or log pattern.

## Chronological split

Sort runs by their indexed start time, breaking ties by run identifier. Preserve each complete run as one group.

- Runs 1–69: model fitting; use each observed `correct` window. The metadata-only scan found one missing `correct` window in this block, so model fitting uses 68 windows. The three incomplete runs are retained as candidates only for their observed correct windows; their missing error tests are irrelevant to fitting.
- Runs 70–92: score calibration; only each run's `correct` window is used.
- Runs 93–115: final evaluation; use the `correct` window and all 53 error-test windows.

No window from a run may cross splits. Do not shuffle or reassign runs after inspecting metric values. The final 23 runs form one temporal holdout; report its limited size and that all runs come from one system and collection campaign.

## Feature construction

For each run/test window, and each numeric metric, compute four predeclared features: median, interquartile range, 95th percentile, and maximum. Use the numeric metric columns from `node-metrics.csv` as the host family and the numeric columns from the per-container cAdvisor CSVs as the container family; evaluate them separately and concatenated. The archive headers show the family counts directly and take precedence over abstract-level counts: record exact counts from every file. In this archive, host headers vary across four files, so freeze the feature vocabulary using only headers from the 68 observed training `correct` windows (candidate runs 1–69). Project calibration and test rows onto that vocabulary; ignore columns absent from training and do not create new features from holdout schemas. Record the vocabulary hash and per-file schema counts. Exclude all metadata (`timestamp`, `run`, `test`, `container`) from features. Exclude time/identity proxies by exact semantic column patterns before fitting: `*_info`, `node_boot_time_seconds`, `node_time_*`, `node_timex_*`, `process_start_time_seconds`, `container_start_time_seconds`, and `container_last_seen`. For Prometheus counters whose names end in `_total`, `_count`, or `_sum`, convert to per-second first differences within each run/test/container window using actual elapsed timestamp seconds; discard negative differences spanning a counter reset. Apply the four summary statistics (median, IQR, 95th percentile, maximum) to these rates. For non-counter resource gauges, apply them to all observed values. Fit missing-value imputation using only the 68 training `correct` windows; use training medians. Drop only columns that have no finite training observations. Retain zero-variance training features: a feature constant on normal windows can still reveal a novel test deviation. For the robust-z baseline, retain zero-MAD features and use scale `1.0` when training MAD is zero, so a departure from a constant normal feature remains detectable. Fit robust scaling for IF/PCA/SVM on training windows only. Never select features using calibration or test labels.

If the archive lacks sufficient run/test/timestamp keys to map a row unambiguously to one index interval, stop and document the mismatch rather than guessing or assigning by folder order.

## Frozen normal-only detector baselines

Higher scores mean more anomalous. Fit each method separately on the 68 observed training `correct` windows, for each metric family:

1. Maximum absolute robust z-score across features, using training medians and 1.4826 × MAD; retain zero-MAD features with scale `1.0`.
2. Isolation Forest with 200 trees, `max_samples=min(256, n_train)`, `random_state=42`, `n_jobs=1`; rank by negative `score_samples`.
3. PCA reconstruction error, retaining the smallest number of components explaining at least 95% of training variance, capped at `n_train-1`.
4. RBF One-Class SVM with `nu=0.10`, `gamma='scale'`; rank by negative decision function.

No model or hyperparameter selection is performed on the calibration or evaluation split. Constant/invalid feature handling is train-only and recorded.

## Outcomes

Primary outcome: for each of the 53 error-test names, compute AUROC using its 23 final-run windows against the 23 final-run `correct` windows; report the macro mean and median over the 53 error tests. This pairwise scenario-balanced measure avoids treating the dataset's 53:1 test-count ratio as a realistic operating prevalence. Also report every per-test-type AUROC and the fraction of types above 0.5.

Secondary outcomes: using the 23 calibration `correct` windows, set each detector's fixed threshold at the 90th percentile of their anomaly scores. Report test false-positive rate on the 23 held-out `correct` windows, overall true-positive rate across all error windows, and per-error-type true-positive rate. Report AUROC and calibrated-threshold outcomes separately; do not imply that 23 calibration examples establish a stable operational false-alarm rate.

Compare host-only, container-only, and combined metrics using paired bootstrap resampling of the 23 held-out **run IDs** (10,000 replicates, seed 42). Report 95% percentile intervals for paired differences in per-type macro AUROC. Runs, not individual metric rows or test windows, are the resampling unit. No p-values or claim of independent workload generalization.

## Integrity and stop rules

- Verify official archive MD5 against Zenodo metadata and record local SHA-256 for the data, index, script, and protocol.
- Verify all 115 indexed runs and all 13 metric files per run, no duplicate run/test key, timestamp alignment, and exact feature counts before fitting models. Require all 54 indexed tests in every calibration and final-test run. Within training runs, allow incomplete error-test coverage only when the host and all 12 container files expose exactly the same observed test subset; use only `correct` windows for fitting.
- Predictions/scores are generated without test labels; the test labels are loaded only for the final fixed scoring step. Save per-run/per-test scores, counts, and output provenance.
- If run/test alignment or label semantics cannot be verified, stop; do not make up a reconstruction rule.
- If resource metrics provide weak or inconsistent signal, report that negative finding. Do not switch to logs, add labels, tune on the final 23 runs, or broaden the claim after seeing scores.
- Do not call these windows operational alerts, server faults, service outages, or production anomalies.
