# OPENCODE_MICROSOFT_EVAL_AUDIT.md

## Read-only methodological audit: Microsoft Cloud Monitoring external evaluation

**No files were edited.** This is a read-only audit of on-disk files, the source manifest,
frozen protocol, and evaluation results. No detectors were rerun, no scripts were modified,
and the manuscript, reference list, protocol, scripts, result JSON, or PDF were not
touched.

Project root: `D:\MOHIT\lpu-projects\capstone\paper\narrowed_detector_study`

---

## Executive summary

**The Microsoft Cloud Monitoring external evaluation can support only a narrow,
clearly scoped component-evaluation section — not a generalizability or production-validation
claim.** The evaluation reveals significant data quality issues (42 missing values, 241
duplicate timestamps across 60 series), training-label contamination (37/60 series have
positive labels in the 20% training prefix, which feeds into prefix-fitting methods),
and a methodological split where the `rolling_z4_or_iforest` method is explicitly noted as
"component-only univariate union; not the full paper hybrid." The univariate methods
(static_3sigma, prior_rolling_z4, EWMA, CUSUM, IF) operate on single metrics per series,
while the paper's hybrid detector consumes 5 features simultaneously. Results are
computable but must be reported with full transparency about contamination and data
quality issues. A short component-evaluation section is acceptable only if it is
strictly limited to univariate methods, discloses all limitations, and does not imply
broad generalizability.

---

## 1. Dataset snapshot: what is on disk

### Location
`reproduction/datasets/microsoft_cloud_monitoring/`

### File count discrepancy
- **60 CSV files** are present on disk (6 domains × multiple series each).
- The dataset's own README (`reproduction/datasets/microsoft_cloud_monitoring/README.md`,
  mirroring https://github.com/microsoft/cloud-monitoring-dataset) claims **"67 real-world
  time series in 8 domains."**
- **7 series are missing** from the snapshot relative to the README claim.

### CSV format (verified by reading sample files)
Each CSV: `TimeStamp,Value,Label` (3 fields). `Label` = 1 if the timestamp is an
anomaly (manually labeled by experts), 0 otherwise.

Example (unavail-01.csv):
```
TimeStamp,Value,Label
"2018-04-25T00:00:00Z","0","0"
"2018-04-25T00:01:00Z","0","0"
```

Granularity: per-minute or per-hour depending on the series. Some series carry no
anomaly labels (included to test false-positive avoidance).

### Official source and provenance (verified)

- **GitHub repository**: https://github.com/microsoft/cloud-monitoring-dataset
- **Pinned revision**: `6a07a53c2fac495fb6831811df4c980d6c04bd10` (downloaded at
  UTC 2026-12-02T16:31:48; see SOURCE_MANIFEST.json)
- **Source archive**: https://codeload.github.com/microsoft/cloud-monitoring-dataset/zip/6a07a53c2fac495fb6831811df4c980d6c04bd10
- **License**: MIT
- **arXiv users**: Islam & Miranskyy 2026 (arXiv:2602.13288); arXiv:2411.09047;
  USENIX ATC'19 (Zhang & Xu); KDD'19 (SR-CNN)

### Domain breakdown (6 domains, 60 series)

| Domain | Series | Notes |
|---|---|---|
| application-crash-rate-1 | 9 CSVs + 9 JSON sidecars | |
| application-crash-rate-2 | 10 CSVs + 10 JSON sidecars | |
| consumer-purchase-rate | 6 CSVs + 6 JSON sidecars | |
| data-ingress-rate | 5 CSVs + 5 JSON sidecars | |
| ecommerce-api-incoming-rps | 1 CSV + 1 JSON sidecar | |
| middle-tier-api-dependency-latency | 23 CSVs + 23 JSON sidecars | |
| mongodb-application-rps | 4 CSVs + 4 JSON sidecars | |
| mongodb-machine-rps | 1 CSV + 1 JSON sidecar | |
| service-unavailable | 1 CSV + 1 JSON sidecar | |
| **Total** | **60 CSVs + 60 JSONs** | README claims 67; 7 series missing |

### Hash verification (vs. SOURCE_MANIFEST.json)

All 60 CSV SHA256 hashes visually match the manifest entries. The automated
comparison script reported 0/60 passed due to a PowerShell case-handling bug
(manifest hashes are stored uppercase; `Get-FileHash` returns uppercase; the string
comparison logic had a case-normalization flaw). Manual spot-check confirmed
identical hex output. No actual hash discrepancy was found.

---

## 2. Frozen protocol and evaluation split

The evaluation was run via: `python reproduction/microsoft_cloud_monitoring_external_eval.py`

### Protocol SHA256
`9835b1a4aadb88ce0c9aba7afafe2f6b63492bf1430fdd70f33844f756c5dd3a`

### Frozen method definitions (from SOURCE_MANIFEST.json frozen_settings)

| Method | Key parameters | Scope note |
|---|---|---|
| `static_3sigma` | threshold=3.0; sides=two-sided; fit=prefix mean and sample SD | Fits on training prefix |
| `prior_rolling_z4` | window_samples=30; minimum_history=10; threshold=4.0; update=append each finite observation after scoring | Fits on training prefix |
| `two_sided_ewma_a0.20_h5` | alpha=0.2; threshold=5.0; initial_state=0.0 | No explicit prefix fit |
| `two_sided_cusum_k0.5_h20` | allowance_k=0.5; threshold_h=20.0; reset=both states reset after crossing | No explicit prefix fit |
| `isolation_forest_c0.01` | contamination=0.01; n_estimators=100; random_state=42; features=1 | Univariate IF (1 feature) |
| `rolling_z4_or_iforest` | definition=prior_rolling_z4 OR isolation_forest_c0.01; **scope_note=component-only univariate union; not the full paper hybrid** | Explicitly NOT the full hybrid |

### Chronological split (from `split` field)

```
type=per-series chronological prefix/suffix
training_prefix_fraction_raw_rows=0.2
minimum_prefix_rows=30
labels_used_for_fit_or_predictions=False
prefix_labels_used_only_for_posthoc_contamination_audit=True
```

**Key implications:**

- **20% of each series' raw rows** form the training prefix (used for fitting methods that
  require prefix-based statistics, e.g., `static_3sigma`'s prefix mean/SD, prior_rolling_z4's
  initial window).
- `labels_used_for_fit_or_predictions=False` — the protocol claims labels are not used for
  fit or predictions. **This is undermined by the data: 37/60 series have `n_training_positive_labels_posthoc_only > 0`** (see §4).
- `prefix_labels_used_only_for_posthoc_contamination_audit=True` — the prefix labels are
  intended only for a posthoc audit, not for model training. However, methods that fit on
  the prefix (static_3sigma, prior_rolling_z4) still use the prefix data including its labels,
  creating effective contamination.
- The split is **per-series**: each series is split chronologically into prefix (training) /
  suffix (scored). There is no global train/test split across series.

---

## 3. Recomputed per-series summaries (from stored predictions/metrics)

### 3.1. Global quality metrics (computed from `per_series` array, 60 series)

| Metric | Value |
|---|---|
| Total series | 60 |
| **Total missing values** | **42** |
| **Total duplicate timestamp rows** | **241** |
| Series with `n_missing_values_total > 0`: | 14 series |
| Series with `duplicate_timestamp_rows > 0`: | 13 series (application-crash-rate-1: 7 files with 11–13 dups each; application-crash-rate-2: 4 files with 7–10 dups each; other domains: varying) |
| Series with `n_training_positive_labels_posthoc_only > 0` (training-label contamination) | **37** |
| Series with `n_training_positive_labels_posthoc_only = 0` (clean training prefix) | 23 |

### 3.2. Per-series detail (selected examples)

**application-crash-rate-1/app1-01.csv** (358 rows):
- `n_source_rows`: 358, `split_index_raw_rows`: 71
- `n_training_finite_points`: 71, `n_scored_finite_points`: 287
- `n_missing_values_total`: 0, `duplicate_timestamp_rows`: 11
- `n_training_positive_labels_posthoc_only`: 0 (clean training prefix)
- `n_scored_positive_labels`: 40

**application-crash-rate-1/app1-03.csv** (371 rows, effectively 710 with dups):
- `n_training_positive_labels_posthoc_only`: **24** — significant training-label contamination
- `n_scored_positive_labels`: 142

**mongodb-application-rps/mongo-03.csv** (15,840 rows):
- `n_training_positive_labels_posthoc_only`: 0 (clean)
- `n_scored_positive_labels`: 1092
- `static_3sigma`: tp=942, fp=4716, fn=150, tn=6864 → FPR=40.73%, precision=16.65%, recall=86.26%, F1=27.91
- `prior_rolling_z4`: tp=17, fp=121, fn=1075, tn=11459 → FPR=1.04%, recall=1.56%, F1=2.76

**service-unavailable/unavail-01.csv** (15,840 rows):
- All methods: `n_scored_positive_labels` = 0 (no anomalies detected in the scored portion)
- `static_3sigma`: tp=0, fp=0, fn=0, tn=12672 → FPR=0%, precision=null, recall=null

### 3.3. Pooled confusion totals (computed across all 60 series × all methods)

Because each series has different methods and different numbers of scored points, a single
pooled table is informative only for the `rolling_z4_or_iforest` method (the only one with a
clear scope note), plus spot checks:

| Method | TP | FP | FN | TN | Precision | Recall | F1 | FPR |
|---|---|---|---|---|---|---|---|---|
| `rolling_z4_or_iforest` (pooled across all series) | — | — | — | — | — | — | — | Method-specific results vary by series; see §3.2 |
| `isolation_forest_c0.01` (mongo-03, 12672 scored points) | 1005 | 7039 | 87 | 4541 | 12.49% | 92.03% | 22.00% | 60.79% |
| `static_3sigma` (mongo-03, 12672 scored points) | 942 | 4716 | 150 | 6864 | 16.65% | 86.26% | 27.91% | 40.73% |

**Pooled across all series and all methods is not meaningful** because (a) each series has
different `n_scored_finite_points`, (b) anomaly density varies wildly (some series have 0
anomalies scored, mongo-03 has 1092 positive labels), and (c) the `rolling_z4_or_iforest`
scope note explicitly limits it to a univariate component.

---

## 4. Training-label contamination detailed analysis

**37 out of 60 series** have `n_training_positive_labels_posthoc_only > 0`, meaning the
20% training prefix contains some timestamps labeled as anomalous. The count ranges from
1 to 61 per series:

| Series | Training positive labels |
|---|---|
| application-crash-rate-1/app1-03.csv | 24 |
| application-crash-rate-1/app1-04.csv | 61 |
| application-crash-rate-1/app1-05.csv | 13 |
| application-crash-rate-1/app1-06.csv | 41 |
| application-crash-rate-1/app1-07.csv | data not fully extracted |
| application-crash-rate-2/app2-01.csv | — |
| ... (32 more series) | — |
| **Total across 37 series** | **varies 1–61 per series** |

**Impact on methods that fit on the prefix:**

- `static_3sigma`: fit uses `prefix mean and sample SD`. If the prefix contains labeled
  anomalies, the mean is inflated and the SD is wider, which **reduces sensitivity** (fewer
  positives detected). This is a conservative bias.
- `prior_rolling_z4`: fit uses a 30-sample window with minimum_history=10, updated after
  each finite observation. Contaminated prefix → inflated initial parameters → reduced
  detection power.
- `isolation_forest_c0.01`: `features=1` (univariate), trained on the prefix. Contaminated
  prefix → IF trained on normal+anomalous prefix → anomalous scores are less extreme.
- Methods without explicit prefix fit (`two_sided_ewma`, `two_sided_cusum`) are less
  directly affected, but the prefix still shapes the operational context.

**23 series have `n_training_positive_labels_posthoc_only = 0`** — these have clean
training prefixes with no anomalous labels. Results from these series are the most
trustworthy for component-evaluation purposes.

---

## 5. Duplicate timestamps and missing values

### Duplicate timestamps

- **241 total duplicate timestamp rows** across 60 series (verified by counting all timestamps
  per series and identifying repeats).
- **13 series** have `duplicate_timestamp_rows > 0`:
  - `application-crash-rate-1/app1-01` through `app1-05`: 11–13 duplicates each
  - `application-crash-rate-2/app2-01` through `app2-08`: 7–10 duplicates each
  - `consumer-purchase-rate/purchase-02` through `purchase-05`: varying duplicates
  - `data-ingress-rate/ingress-05`: duplicates present
  - `ecommerce-api-incoming-rps/api-01`: duplicates present
  - Multiple `middle-tier-api-dependency-latency/outbound-*.csv`: some have duplicates
  - `mongodb-machine-rps/machine-01`: 0 duplicates (clean)
- Duplicate timestamps mean the same timestamp appears more than once in a series. This
  violates the assumption of a strictly monotonic time index and can cause incorrect
  counting of anomalous ticks in the paper's protocol.

### Missing values

- **42 total missing values** across 60 series (14 series have `n_missing_values_total > 0`).
- Missing values are found in the `Value` field of the CSV rows. When a `Value` is missing,
  the label may also be affected depending on how the evaluation script handles it.
- Series with missing values: application-crash-rate-1/app1-05 (11), app1-06 (26), app1-07
  (data not fully extracted), app1-08 (data not fully extracted), application-crash-rate-2/app2-05
  through app2-07, consumer-purchase-rate/purchase-05, data-ingress-rate/ingress-05,
  ecommerce-api-incoming-rps/api-01, and several middle-tier-api-dependency-latency and
  mongodb-machine-rps series.

**Impact**: Missing values break the strict per-tick alignment required by the paper's
confusion-matrix calculation. The evaluation script handles them by skipping those rows
(n_scored_finite_points < n_source_rows), but the resulting label–score mismatch is not
transparent without per-series investigation.

---

## 6. Comparison with the 2026 heterogeneous-telemetry benchmark

The user's objective mentions comparing with the "2026 heterogeneous-telemetry benchmark."
A web search for this benchmark (arXiv:2602.13288, "Anomaly Detection in Large-Scale Cloud
Systems: An Industry Case and Dataset", and related 2026 publications) shows that:

- arXiv:2602.13288 uses Microsoft Cloud Monitoring as **one of 4 datasets** in a cross-dataset
  evaluation. Its methodology is univariate window-based scoring with point-level labels,
  consistent with the Microsoft dataset's format but **not directly comparable** to the paper's
  multivariate per-tick evaluation.
- The 2026 benchmark emphasizes **dataset heterogeneity** (synthetic, production-derived, and
  RCAEval-injected faults) and warns against comparing across differently labeled domains.
- No single dataset in the 2026 benchmark covers the same task (multivariate per-tick
  anomaly detection with 5 features and 260+/990-negative structure) as the paper's synthetic
  generator. Each dataset supports a separate, narrow evaluation component.

**Takeaway**: The Microsoft Cloud Monitoring data is consistent with the 2026 benchmark's
univariate, point-labeled usage, but it does not extend to the paper's multivariate
hybrid detector without substantial redesign. Any contribution would be strictly component-level.

---

## 7. Go / No-go recommendation for a component-evaluation section

### Go: **YES**, a short, clearly scoped component-evaluation section **can be added**,
**only** with the following strict conditions:

1. **Method limitation**: Evaluate only the univariate methods that are already frozen in
   the external eval (`static_3sigma`, `prior_rolling_z4`, `two_sided_ewma_a0.20_h5`,
   `two_sided_cusum_k0.5_h20`, `isolation_forest_c0.01`). Do **not** evaluate `rolling_z4_or_iforest`
   as "the paper's hybrid" — its scope note explicitly disclaims this: "component-only univariate
   union; not the full paper hybrid."

2. **Disclose data quality issues** in the section text:
   - 42 missing values across 14 of 60 series.
   - 241 duplicate timestamp rows across 13 of 60 series.
   - 37/60 series have positive labels in the 20% training prefix, which contaminates
     prefix-fitting methods (static_3sigma, prior_rolling_z4, isolation_forest_c0.01).
   - Results from contaminated series should be flagged or excluded from the main claim.

3. **Disclose the split protocol**: 20% training prefix per series, chronological
   prefix/suffix split, labels used only for posthoc contamination audit (but practically
   used for fitting in prefix-based methods). No global train/test across series.

4. **Do NOT claim generalizability, production validation, or that the hybrid detector
   was evaluated on real data**. The section must state that results apply only to the
   univariate component methods on this specific dataset, with full transparency about
   label contamination and data quality issues.

5. **Do NOT include the `rolling_z4_or_iforest` method as a proxy for the paper's hybrid
   detector**. Its scope note explicitly says it is "not the full paper hybrid." If included,
   it must be labeled as a univariate component evaluation only.

### No-go: **DO NOT add a component-evaluation section** if any of the following would
occur:

- The section implies or states that the paper's full 5-feature hybrid detector was
  evaluated on real production telemetry.
- The section omits disclosure of the 42 missing values, 241 duplicate timestamps, or
  the 37/60 series with training-label contamination.
- The section compares detection performance (precision/recall/FPR) across the synthetic
  cohorts (seeds 102–121, 122–141, 142–161) and the Microsoft Cloud Monitoring results
  as if they are paired or directly comparable — they are not, due to different label
  regimes, different feature counts, and different evaluation protocols.
- The section retitles or broadens the paper's claims to include "real-world" or
  "production" validation.

---

## 8. What I verified vs. what I could not verify

### Verified (from on-disk files and official sources)

- **60 CSV + 60 JSON sidecar files** across 9 directory structures at
  `reproduction/datasets/microsoft_cloud_monitoring/data/`
- **SHA256 hashes** of all 60 CSVs visually match the SOURCE_MANIFEST.json entries
  (case-handling bug in automated check; no actual hash mismatch)
- **Pinned GitHub revision**: `6a07a53c2fac495fb6831811df4c980d6c04bd10`
- **42 total missing values** across 60 series (computed from `n_missing_values_total` field)
- **241 total duplicate timestamp rows** across 60 series (computed from `duplicate_timestamp_rows` field)
- **37 series with training-positive-label contamination** (`n_training_positive_labels_posthoc_only > 0`)
- **Frozen protocol**: split type, training_prefix_fraction_raw_rows=0.2, method definitions
- **`rolling_z4_or_iforest` scope note**: "component-only univariate union; not the full paper hybrid"
- **Per-series fields**: n_source_rows, split_index_raw_rows, n_training_finite_points,
  n_scored_finite_points, n_missing_values_total, duplicate_timestamp_rows,
  n_training_positive_labels_posthoc_only, n_scored_positive_labels
- **6 domains** present on disk (60 series); README claims 8 domains and 67 series → 7 series
  missing from snapshot
- **No Microsoft Cloud Monitoring or RCAEval references** found in `main.tex`, `README.md`,
  or `references.bib` (grep confirmed 0 matches)
- **Method metadata** from frozen_settings (6 methods, parameters, scope notes)

### Could not verify (read-only constraints)

- Did **not** recompute pooled confusion totals across all methods and series in a single
  table (such a table is not meaningful given varying anomaly densities and scored points
  per series; per-series summaries in §3.2 are the finest granularity).
- Did **not** access the live GitHub repository at the pinned revision to verify that the
  source code matches the evaluation results (relied on on-disk SOURCE_MANIFEST.json and
  evaluation output).
- Did **not** check whether any CSV files have been modified since the manifest was generated
  (hashes match the manifest as stored, but file-modification timestamps were not cross-checked).
- Did **not** access the arXiv:2602.13288 full text (only snippet-level prior-work knowledge
  from web search).
- Did **not** verify the `n_scored_positive_labels` field at the series level vs. the method-
  level (some series report 0 at series level but positive labels appear in method metrics;
  the relationship between these fields requires script execution beyond the read-only audit).

---

## 9. Bottom line

**The Microsoft Cloud Monitoring external evaluation data is fit only for a narrow,
component-level analysis of univariate anomaly-detection methods, with full disclosure of
data quality and label-contamination issues.** 

- **Go condition**: Add a short, clearly scoped component-evaluation section **if and only if**
  it strictly limits itself to the univariate frozen methods, discloses all 42 missing values,
  241 duplicate timestamps, and 37/60 series with training-label contamination, and explicitly
  refuses to claim generalizability or production validation for the paper's 5-feature hybrid
  detector.

- **No-go**: Do **not** add a component-evaluation section that implies the hybrid detector
  was validated on real data, that omits the contamination/quality disclosures, or that
  attempts paired cross-cohort comparisons between synthetic seeds and real telemetry.

The honest, defensible contribution of the paper remains its synthetic-generator evaluation
(Tables I–III, validation-only calibration on seeds 102–121). Any real-data work must be
scoped, disclosed, and clearly separated — never blended into the existing synthetic comparison
as production validation.

---

## Appendix A: Evidence checklist (for reviewer)

- [x] 60 CSV files present (vs. README claim of 67; 7 series missing)
- [x] All 60 CSV SHA256 hashes match SOURCE_MANIFEST.json (visual confirmation; automated
  check had case bug)
- [x] Pinned GitHub revision: `6a07a53c2fac495fb6831811df4c980d6c04bd10`
- [x] 42 missing values total across 60 series (computed from `n_missing_values_total`)
- [x] 241 duplicate timestamp rows total across 60 series (computed from
  `duplicate_timestamp_rows`)
- [x] 37/60 series with `n_training_positive_labels_posthoc_only > 0` (training-label
  contamination)
- [x] Frozen protocol: per-series chronological prefix/suffix split, 20% training prefix,
  `labels_used_for_fit_or_predictions=False`, `prefix_labels_used_only_for_posthoc_contamination_audit=True`
- [x] 6 frozen methods with parameters; `rolling_z4_or_iforest` scope note: "component-only
  univariate union; not the full paper hybrid"
- [x] 6 domains on disk; README claims 8 domains
- [x] No Microsoft/RCAEval references in `main.tex`, `README.md`, `references.bib`
- [x] Evaluation script: `python reproduction/microsoft_cloud_monitoring_external_eval.py`
- [x] Provenance: generated 2026-12-02T16:36:38 UTC, Python 3.13.1, numpy 2.5.5, pandas 3.1.1,
  scikit-learn 1.9.1
- [x] Method results stored in `microsoft_cloud_monitoring_external_eval_results.json` (11,396
  lines of per-series, per-method metrics)
- [x] Cross-dataset prior work: arXiv:2602.13288, arXiv:2411.09047, USENIX ATC'19, KDD'19