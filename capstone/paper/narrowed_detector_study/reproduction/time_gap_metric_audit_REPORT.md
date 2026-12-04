# AIOps18 timestamp-gap audit: result and decision

**Status:** completed on 2026-12-03. This is a standalone, exploratory measurement audit; it has not been added to `main.tex`.

## Question and protocol

On the official AIOps 2018 KPI train/final split, does splitting alert and label runs at long timestamp gaps change event-level conclusions? The analysis uses all 29 KPI streams, fits each frozen comparator on the first 20% of its training stream, and evaluates once on the official final HDF. Five fixed comparators are included. Predictions are generated before the final labels are used for scoring. No test-label tuning, point adjustment, threshold search, p-values, or cross-cohort ranking was used.

Two event views are compared on the same point predictions: row-index-contiguous runs and timestamp-aware runs split when a gap exceeds 1.5 times the training modal cadence. Episodes are matched one-to-one in chronological order by temporal overlap. Exposure is rows × training modal cadence, excluding long gaps. These are event proxies, not operator notifications.

## Result

The held-out data contain **8,957** gaps above the fixed cutoff across **25/29** streams. Despite this, the **median paired change in false alert episodes per 1,000 observed hours is zero for four of five methods**. The Isolation Forest median change is **+1.07** episodes per 1,000 observed hours. Across methods, the median paired change in event F1 is zero or approximately zero. Timestamp-aware grouping changes some individual stream metrics, but does not produce a consistent practical improvement or reverse the overall detector trade-offs.

| Frozen comparator | Median change in false episodes / 1,000 observed h | Mean change | Median change in event recall | Median change in event F1 | Streams with changed false-episode rate |
|---|---:|---:|---:|---:|---:|
| Static 3σ | 0.00 | 1.76 | 0.000 | 0.000 | 11/29 |
| Prior rolling z=4 | 0.00 | -1.08 | -0.029 | 0.000 | 12/29 |
| EWMA α=.20, h=5 | 0.00 | 0.34 | 0.000 | 0.000 | 4/29 |
| CUSUM k=.5, h=20 | 0.00 | -2.98 | 0.000 | 0.000 | 13/29 |
| Isolation Forest c=.01 | 1.07 | 11.94 | 0.000 | 0.000 | 17/29 |

Separate from the gap comparison, the fixed methods show substantial differences in event recall and false-episode burden. For example, macro-median event recall ranges from 0.000 for EWMA to 0.911 for prior rolling z=4; its corresponding median false-episode rate is 0 versus 94.26 per 1,000 observed hours. These are fixed-rule results on a single benchmark cohort, not evidence that one method is generally superior. Every AIOps18 final stream contains positive labels, so this corpus has no all-normal stream for a clean false-alarm control.

## Decision

**Do not frame timestamp-aware episode splitting as the paper’s main contribution.** The paired median changes are small or zero, and timestamp-aware evaluation itself is established in prior anomaly-detection metrics work. This run can support a short methods/robustness note if the paper otherwise reports event metrics on AIOps18, but it does not supply the missing novelty for a stronger paper. It is also a separate dataset and protocol from the synthetic-seed cohorts and must not be pooled or ranked against them.

The result reinforces the earlier research-direction audit: the current narrowed synthetic paper should remain a separate capstone deliverable; a real-data paper needs a more specific contribution than “more datasets” or a new way to count contiguous episodes.

## Integrity checks and limits

- Result status is complete; all 29 streams and all five methods are present.
- The result’s recorded protocol and script hashes match the final files. Each stream/method prediction has a SHA-256 hash.
- The artifact records that final labels were not used for prediction or selection; they were used for scoring only.
- No non-finite numeric metric values were found. The no-alert/no-true-event undefined cases are represented as null.
- AIOps18’s source archives were downloaded to task-specific TEMP for this audit and are not included in the repository. Dataset redistribution terms remain unresolved; cite and link the official source rather than bundling these data.
- Limitations: one benchmark; simple one-feature fixed comparators; one fixed gap cutoff; event overlap matching is a proxy; all final streams contain anomalies; no inference or generalization claim.

## Reproduction

With `numpy`, `pandas`, `scikit-learn`, and `h5py` installed, run from this directory:

```powershell
python reproduction/time_gap_metric_audit.py --train-zip <phase2_train.csv.zip> --test-hdf <phase2_ground_truth.hdf> --output reproduction/time_gap_metric_audit_results.json
```

The exact archive SHA-256 values and generated script/protocol hashes are in `time_gap_metric_audit_results.json`.
