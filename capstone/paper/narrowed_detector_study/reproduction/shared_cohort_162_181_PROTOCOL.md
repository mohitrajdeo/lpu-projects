# Exploratory shared-cohort detector comparison protocol

**Status:** locally frozen protocol; exploratory because it was specified after prior synthetic results were inspected. It is not an externally registered preregistration.

## Question

On one fresh held-out cohort from the existing synthetic generator, how do the previously selected static, hybrid, EWMA, CUSUM, and standalone Isolation Forest settings compare under the same cases and labels?

This experiment repairs the prior cross-cohort comparison limitation. It does not test workload generalization, event-level alerting, Kubernetes recovery, or production behavior.

## Cohorts and data

- Validation/settings source: existing validation seeds 42--61 and frozen configuration artifacts listed below. No settings will be selected or changed using the new evaluation cohort.
- Evaluation: seeds 162--181 inclusive, 20 traces, each with 1,500 samples. The first 250 normal samples are warm-up/training; the remaining 1,250 samples are scored.
- Before scoring, repository search found no existing results for these seed IDs.
- All six policies use the exact same generated traces, labels, and scored rows.

## Frozen policies

1. Static threshold baseline, unchanged.
2. Uncalibrated hybrid: z=2.75, IF contamination=0.05, IF score threshold=0.65, OR with critical rules.
3. Calibrated hybrid: exact selected primary calibration configuration in `validation_only_calibration_results.json` (z=4.0, IF contamination=0.01, IF score threshold=0.65, OR with critical rules).
4. EWMA: alpha=0.20, threshold=5.0.
5. One-sided CUSUM: allowance k=0.5, threshold=20.0, per-feature state reset on threshold crossing.
6. Standalone Isolation Forest: contamination=0.01, score threshold=0.55, using the previously specified `predict == -1 OR normalized_score > threshold` rule. For thresholds >0.5, the score branch is mathematically redundant; interpret this as the `predict == -1` policy, not as a separately effective score threshold.

Thresholds and configurations are not retuned on seeds 162--181. The comparison is an exploratory fixed-configuration re-evaluation on a shared new cohort, not a new calibration study.

## Outcomes and analysis

- Per trace: pointwise precision, recall, F1, FPR, false-positive ticks, covered fault regions, and detection delay.
- Primary paired contrasts: each of the five non-reference methods versus the calibrated hybrid on false-positive tick count, paired by seed; two-sided Wilcoxon signed-rank tests, Holm correction over the five contrasts. Report paired effect sizes and corrected p-values.
- Also report all six policies' mean and sample SD across the 20 seeds. Statistical interpretation is limited to noise realizations from this single generator.
- The inherited `false_alert_episodes` calculation masks alerts by negative labels and counts contiguous false-positive-labelled runs. It is recorded only under the explicit name `false_positive_label_runs`; it is not an operational alert/page metric and is not a primary outcome.
- Do not rank these results against earlier evaluation cohorts as if paired. They are a new shared-cohort comparison only.

## Provenance and reproduction

The script records per-seed data hashes, code and source-artifact hashes, protocol hashes before/after evaluation, software versions, environment, and per-seed outcomes. Any failure is retained in the output and the run must stop before reporting a complete result.

Command: `python reproduction/shared_cohort_162_181.py`

