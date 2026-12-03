# LO2v2 metric evaluation: results and decision

**Status:** Completed exploratory evaluation. This is a local analysis, not an external preregistration. The existing manuscript was not edited.

## Research question and label boundary

Using only `correct` windows for fitting and threshold calibration, can host or per-container resource metrics distinguish each named, deliberately error-inducing API test from the correct-only test in later LO2v2 runs? The positive labels are client-side invalid API requests that receive expected error responses. They are not server faults, outages, or production incidents. The LO2v2 authors describe the dataset as containing client-side API errors and identify server-side failures such as network delay, memory limits, or container kills as future extensions. The dataset paper also already evaluates log-based error detection and performs exploratory PCA on a host-metric run, so this result is a narrow metric-evaluation extension, not a claim that anomaly detection on LO2 is new. [LO2v2 descriptor](https://doi.org/10.1109/IEEEDATA.2026.3701668), [LO2/PROMISE 2025 paper](https://oulurepo.oulu.fi/bitstream/handle/10024/58098/nbnfioulu-202508255619.pdf?sequence=1)

## Data and frozen split

- Official processed metrics archive and index: Zenodo record 18937117; CC BY 4.0. Archive MD5 and SHA-256, index MD5 and SHA-256 are in the result JSON.
- 115 chronological runs, 54 indexed tests per run: one `correct` and 53 error-test names.
- The archive has 1,495 CSVs: 115 host files and 1,380 per-container files (12 per run). All 13 metric files in each run had matching observed test coverage.
- Three early training runs were incomplete (chronological positions 9, 35, 67); calibration runs 70–92 and evaluation runs 93–115 were complete. The correct window was missing only in training run 9, so 68 correct windows were used for fit. Fit uses no positive windows. Calibration uses 23 correct windows; test uses 23 correct plus 1,219 error windows (23 observations for each of 53 types).
- Every row's `run` and `test` identifiers and timestamp interval were checked against the official index; duplicate timestamps were rejected. The full validation passed before any model fit.
- Four feature summaries (median, IQR, p95, max) were computed per numeric metric. Cumulative `_total`, `_count`, `_sum` values were transformed into per-second differences; negative reset intervals were discarded. Metadata/time identity columns were excluded. Train-only vocabularies, medians, and robust scaling were used.
- The protocol describes 69 candidate training runs and 68 observed correct windows. One later method-list line says 69 fit windows; that is an internal typo. The code uses 68, as specified in the split and imputation sections. The execution-time protocol copy and corrected note are retained separately for provenance.

## Frozen held-out results

Each AUROC is macro-averaged over 53 error types, comparing that type's 23 held-out runs against the same 23 runs' correct windows. FPR is on the 23 held-out correct windows; TPR is on all 1,219 held-out error windows at the detector threshold set to the 90th percentile of the 23 calibration-correct scores.

| Metric family | Detector | Macro AUROC | Test FPR | Error-window TPR |
|---|---|---:|---:|---:|
| Host | Robust max-z | 0.502 | 100.0% | 100.0% |
| Host | Isolation Forest | 0.517 | 26.1% | 26.0% |
| Host | PCA reconstruction | 0.553 | 26.1% | 28.6% |
| Host | One-Class SVM | 0.518 | 26.1% | 30.7% |
| Per-container | Robust max-z | 0.508 | 13.0% | 13.6% |
| Per-container | Isolation Forest | **0.602** | **8.7%** | 11.2% |
| Per-container | PCA reconstruction | 0.487 | 30.4% | 20.3% |
| Per-container | One-Class SVM | 0.498 | 21.7% | 23.4% |
| Host + per-container | Robust max-z | 0.502 | 100.0% | 100.0% |
| Host + per-container | Isolation Forest | 0.542 | 17.4% | 14.4% |
| Host + per-container | PCA reconstruction | 0.454 | 34.8% | 29.0% |
| Host + per-container | One-Class SVM | 0.415 | 17.4% | 13.8% |

The strongest point estimate is per-container Isolation Forest: macro AUROC 0.602, but only 11.2% error-window TPR at its calibrated threshold. Its paired run bootstrap difference versus host-only Isolation Forest is +0.085 AUROC with 95% percentile interval [−0.024, +0.192], which includes zero. Combined host+container features do not reliably improve on either family. For every method, the paired family-difference bootstrap intervals include zero. Exact 10,000-replicate intervals are in `LO2V2_METRIC_EVALUATION_RESULTS.json`.

Robust max-z is a clear threshold failure: its AUROC is near chance, yet it flags all 23 held-out correct windows at the calibration threshold for host and combined features. The 23-run calibration set is too small to establish stable operating thresholds; test FPR resolution is 1/23 (4.35 percentage points).

## Interpretation and publication decision

This is credible evidence that these four unsupervised summary-feature detectors have **weak, inconsistent signal** for this specific API-error task under a chronological run holdout. It does not show detection of server faults. One per-container result reaches modest AUROC, but its thresholded sensitivity is low and the family difference is uncertain. The very high-dimensional host representation has 67,080 train-observed summary features for only 68 normal fit windows, which makes host comparisons especially fragile. The result does not justify a strong standalone paper or a claim of superiority.

The data descriptor already addresses LO2v2 anomaly detection in logs and exploratory host-metric PCA. A more careful run-held-out metric-only analysis could be a reproducibility/benchmark note or a capstone extension, but publication novelty is limited without a sharper research question, an independent workload, an operationally meaningful label, and stronger threshold validation. Do not insert these results into the existing KubeRevive manuscript: the task and label semantics differ from its detector/fault-response claims.

## Verification and limits

- Reproduction script: `LO2V2_METRIC_EVALUATION.py`; execution source snapshot: `LO2V2_METRIC_EVALUATION_EXECUTION.py`.
- Frozen run output: `LO2V2_METRIC_EVALUATION_RESULTS.json` (per held-out run/test scores, summaries, schemas, bootstrap intervals, source hashes, and command).
- An independent check recomputed all 12 macro-AUROC, FPR, and TPR summaries from saved held-out scores. It also independently reproduced the container-vs-host Isolation Forest bootstrap interval.
- Current script and the captured execution-source snapshot differ only in a post-run audit-count expression. The JSON identifies both hashes; the count field has been corrected to 2,552 fit/calibration/test windows (68 + 23×54 + 23×54). No detector code changed after scoring.
- Calibration raw scores are not stored in the JSON; thresholds are stored and can be regenerated using the script and pinned data. No log or trace models were run. No multi-workload generalization, production behavior, server-fault detection, or publication acceptance was tested.

Reproduction command (substitute the local data paths):

```powershell
python LO2V2_METRIC_EVALUATION.py --archive "D:\MOHIT\research-data\lo2v2_audit\LO2v2-metrics.zip" --index "D:\MOHIT\research-data\lo2v2_audit\LO2v2_index.json" --output "LO2V2_METRIC_EVALUATION_RESULTS.json"
```
