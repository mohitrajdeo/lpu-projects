# RCAEval RE1 unseen-fault event-detection study

Status: frozen local protocol; not externally preregistered. The protocol is written before running this experiment. It is a separate exploratory study and does not modify the existing manuscript or its result files.

## Question

When anomaly detectors are trained and calibrated only on normal telemetry from other injected-fault families, do they alert shortly after a held-out fault family is injected, while keeping pre-injection alerts low? Evaluate separately on the three RCAEval RE1 systems (Online Boutique, Sock Shop, Train Ticket). The held-out unit is the complete fault family within one system, not a row or a run.

## Data and split

- Source: RCAEval RE1 metric-only archives from Zenodo record 14590730, CC BY 4.0. Expected set: 3 systems × 5 fault families × 5 services × 5 repetitions = 375 runs.
- For each system, run five folds, holding out one complete fault family (`cpu`, `mem`, `disk`, `delay`, or `loss`) for test.
- Fit data: pre-injection rows only from the other four fault families, repetitions 1–3.
- Threshold calibration: pre-injection rows only from the other four families, repetition 4.
- Repetition 5 of known families is unused. Test data: all five repetitions of the held-out family across its five injected services.
- The held-out family is never used for fitting, threshold selection, feature filtering, or missing-value imputation.
- Within each system, use only metric columns present in every run. Drop every column named `time` from features (Online Boutique has a duplicate `time` header); use its first `time` column as the clock. Ignore rows without a finite timestamp. Preserve file order and require monotonic timestamps. Compute first differences per elapsed second; a differenced row is usable only when both adjacent rows and the elapsed interval are valid. Keep the benchmark's run/fault metadata out of detector inputs.
- Injection timestamps define an event boundary, not independent pointwise ground truth. All post-injection samples are not assumed to be anomalous. Results are described as event response after fault injection, with pre-injection false alarms as the negative control.

## Frozen methods

All methods use the same normal-only fit data, held-out-family cases, common features, calibration rows, and three-consecutive-sample alert rule.

1. Robust max-z: per-feature median and 1.4826×MAD estimated from fit data; zero/non-finite scales become 1. Score is the maximum absolute standardized first difference across common features.
2. EWMA: apply a one-sided-in-time EWMA (lambda 0.2, reset at each run) to the robust max-z score; threshold is calibrated independently on the known-family normal calibration rows.
3. Isolation Forest: fit on robust-scaled normal fit rows only; 100 trees, max_samples=256, max_features=0.1, contamination=`auto`, fixed seed 42. Use `score_samples`; no labels are used. Fit/calibration/test transformations are learned from the fit block only.

For every method, choose its threshold as the empirical calibration quantile corresponding to a 0.5% point-alert rate (upper tail for robust max-z/EWMA, lower tail for Isolation Forest). Thresholds are frozen per system/fault fold. A notification begins after three consecutive threshold crossings. No tuning is performed on test cases.

## Outcomes

Per case and fold, report pre-injection threshold-crossing ticks and notifications emitted before injection, counted as contiguous false-alarm episodes per pre-injection hour. A notification is emitted at the third consecutive threshold crossing. Sequences that start before injection and confirm at/after injection are counted separately as straddling sequences; they are neither pre-injection notifications nor detections. Post-injection detection requires a three-sample sequence that starts at or after injection. Report whether the first such notification is emitted within 60 seconds after injection, whether any such notification occurs in the remaining trace, and its delay in seconds from injection. Summarize at the held-out fault-family level and system level; the independent unit for uncertainty summaries is the fault-family fold, not individual rows. Do not report pointwise precision/recall/F1 or call every post-injection sample anomalous.

## Limits and integrity checks

This is a controlled fault-injection benchmark, not production data. Injection time is not a measured degradation onset and all post-injection intervals are not labeled anomalies. A fault-family holdout within a system is not transfer to an unseen system. The three systems have different telemetry schemas, handled with separate models and thresholds. Five fault-family folds per system are few; per-run summaries are descriptive. Any discovered parse/schema problems are reported, not silently repaired. The recent supervised RE1-OB preprint already covers known-fault classification and identifies fault-family/system holdout as future work; this experiment is therefore an extension candidate, not an asserted novel method.

## Reproduction

From `paper/narrowed_detector_study/` run:

```powershell
python reproduction/rcaeval_unseen_fault/run_experiment.py
```

The result JSON records the source-manifest hash, every input CSV and injection-time SHA-256, protocol and analysis-script SHA-256, exact split, package versions, thresholds, and per-case outputs.
