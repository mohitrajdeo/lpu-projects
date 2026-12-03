# LO2v2 source-data audit and evaluation status

**Date:** 2026-12-03  
**Purpose:** Audit the official processed LO2v2 metrics/index and record the completed run-held-out normal-only metric evaluation.

## Source and integrity

- Dataset record: [Zenodo LO2v2, record 18937117](https://zenodo.org/records/18937117), data DOI 10.5281/zenodo.16982695, CC BY 4.0.
- Related peer-reviewed dataset descriptor: Bakhtin et al., IEEE Data Descriptions (2026), DOI [10.1109/IEEEDATA.2026.3701668](https://doi.org/10.1109/IEEEDATA.2026.3701668).
- Metrics archive downloaded outside the repository to `D:\MOHIT\research-data\lo2v2_audit\LO2v2-metrics.zip`; size 1,317,357,774 bytes. Its MD5 matches Zenodo's `056aeac14eedc2cb67f1b527e1a08512`; SHA-256 is `9633dd143fcfc74ba07498f8c5de0aadaf2a2403e16448b24bcf1a3d1aea5dc7`.
- Official index saved outside the repository as `LO2v2_index.json`; size 31,028,530 bytes. Its MD5 matches Zenodo's `2efcff67820ba1df40fae362919271eb`; SHA-256 is `022d5f7de3c23161b666e68be355268885de16ee4daae45768ea8fd2b4bc6daf`.

## Structure confirmed from index and CSV headers

- The index has **115 runs**, each with **54 unique tests**: one `correct` and 53 named API-error tests; 6,210 run/test windows total.
- Test order and duration vary. Index durations range 20–182 s; the paper describes randomized durations of 20–180 s. CSV samples use one-second Unix timestamps and match index intervals inclusively (a 58-second interval has 59 sampled rows in the inspected example).
- The metrics ZIP contains **1,495 CSVs**: 115 `node-metrics.csv` files plus 1,380 per-container files (12 containers per run). All 115 indexed run IDs are represented, with 13 CSVs per run.
- Each of the 1,380 per-container CSVs has 53 columns: four metadata columns (`timestamp`, `run`, `container`, `test`) plus **49 numeric metric columns**.
- `node-metrics.csv` has three metadata columns (`timestamp`, `run`, `test`). Of 115 files, 111 have 1,136 metric columns, one has 1,365, and three have 1,143.
- This header evidence appears to reverse the counts in the descriptor abstract, which states 1,136 container-level and 49 host-level metrics. The official paper body identifies `node-metrics.csv` as NodeExporter/host-level and the per-container files as cAdvisor/container-level. We will report counts from the actual pinned archive and flag the abstract discrepancy accurately; we will not silently repeat either count as a fixed schema.
- Each sample container CSV includes a `test` column with the named test and the index supplies matching start/end times. The audit example confirmed timestamp rows fall within the indexed interval. A full-file alignment scan is still required before evaluation.

## Label meaning and viability

The positive label is an **intentional client-side invalid API request** mixed with the correct tasks run concurrently in that test. It is not a server-side injected fault, service outage, or naturally occurring production incident. The current study question is therefore restricted to whether host/per-container resource metrics distinguish these API-error test windows from the correct-only test on a later run block.

A run-held-out split is feasible: the same 54 test names recur across 115 independent runs, and run/test/time metadata is available. The negative class is one `correct` test per run, so conventional pooled metrics would be dominated by the dataset's designed 53:1 error-to-correct test count. The frozen protocol instead compares each error scenario against the correct window within held-out runs and reports the per-scenario macro outcome, with false-positive/true-positive rates calibrated on separate correct windows.

## Current decision

**Proceed with a predeclared metric-only pilot, but keep it separate from the KubeRevive manuscript.** The value is conditional: this could support a focused study of whether resource metrics expose client-side API errors beyond the log analysis already reported by the dataset authors. It cannot validate Kubernetes self-healing or production incident detection. If data alignment fails or metrics provide weak signal, report the negative result and stop this direction.

The local evaluation protocol is [LO2V2_METRIC_EVALUATION_PROTOCOL.md](LO2V2_METRIC_EVALUATION_PROTOCOL.md). The full archive and index remain outside the Git repository; no source data are being added to Git.

## Full row-alignment and evaluation update

A full metadata scan found that 112 runs contain all 54 indexed tests, while three training-block runs are truncated: chronological positions 9, 35, and 67 contain 17, 40, and 49 tests respectively. All 13 files within each affected run expose the same observed test subset. The `correct` window is absent only in position 9, leaving 68 observable correct-only training windows across positions 1–69. Calibration positions 70–92 and final-test positions 93–115 are complete.

The full evaluation checked every row's run/test key and timestamp against the official index across all 1,495 CSVs; it found no alignment errors and passed the split-specific completeness checks before fitting. The result JSON records schema counts, coverage, hashes, per-held-out-run/test scores, metrics, and paired bootstrap intervals. The independent output audit recomputed all reported AUROC/FPR/TPR summaries from the saved holdout scores and verified the stored archive/index and script-snapshot hashes.

Results and interpretation are in [LO2V2_METRIC_EVALUATION_REPORT.md](LO2V2_METRIC_EVALUATION_REPORT.md). The result is weak and scenario-specific: the best macro AUROC is 0.602 for per-container Isolation Forest, with 8.7% held-out FPR and 11.2% error-window TPR. This does not establish server-fault or production anomaly detection, and it is not added to the KubeRevive manuscript.

## Limits of this audit

The archive/index hashes and row alignment are verified. Only this single system/collection campaign and the stated API-error-test labels were evaluated. The 23-run calibration and holdout blocks limit threshold precision; calibration score vectors were not serialized, although thresholds and reproduction code are. Publication novelty is not exhaustively established.
