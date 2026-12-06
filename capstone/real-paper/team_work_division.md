# Team Work Division — 2 Months (8 Weeks)

Project: Pooled Versus Per-Stream False-Positive Changes Under Threshold Calibration on Public Telemetry

**Team (6 members):**
1. Akash Choudhary — Data pipeline & preprocessing
2. Mohit Raj Deo — Study design, diagnostics, statistics, repository
3. Priyanshu Srivastava — Detector implementation & calibration
4. Saif Siddique — Results, figures & tables, bootstrap
5. Shyam Baranwal — Literature review & references
6. Ujjwal Kumar — Writing, formatting & submission

---

## Week-wise hours and focus

| Week | Focus | Akash | Mohit | Priyanshu | Saif | Shyam | Ujjwal | Week total |
|---|---|---|---|---|---|---|---|---|
| 1 | Literature survey, topic finalization | 8 | 10 | 6 | 6 | 12 | 8 | 50 |
| 2 | Data acquisition & preprocessing | 12 | 8 | 8 | 6 | 4 | 6 | 44 |
| 3 | Detector implementation (z-score, IF) | 8 | 8 | 14 | 8 | 2 | 4 | 44 |
| 4 | Threshold calibration experiments | 6 | 12 | 12 | 8 | 2 | 4 | 44 |
| 5 | Paired-count diagnostic & statistics | 4 | 14 | 6 | 12 | 2 | 6 | 44 |
| 6 | NAB AWS & SMD validation runs | 10 | 8 | 8 | 10 | 4 | 6 | 46 |
| 7 | Figures, tables, first paper draft | 4 | 8 | 4 | 10 | 8 | 14 | 48 |
| 8 | Revision, IEEE formatting, submission | 2 | 6 | 2 | 6 | 10 | 14 | 40 |
| **Total** | | **54** | **74** | **60** | **66** | **44** | **62** | **360** |

## Individual share of total work

| Member | Hours | Share | Principal contributions |
|---|---|---|---|
| Akash Choudhary | 54 | 15.0% | Microsoft/NAB/SMD downloads, prefix–suffix splits, nonfinite filtering, eligibility counts |
| Mohit Raj Deo | 74 | 20.6% | Problem formulation, paired-count identity & propositions, experiment design, bootstrap/sign tests, GitHub artifacts |
| Priyanshu Srivastava | 60 | 16.7% | Rolling z-score, 100-tree Isolation Forest, 99th-percentile calibration, cutoff-direction grouping |
| Saif Siddique | 66 | 18.3% | Result tables, pgfplots figures, bootstrap intervals, correlation analysis, verification of all numbers |
| Shyam Baranwal | 44 | 12.2% | Related work (scoring critique, micro/macro, Simpson's paradox, EVT/conformal, cloud benchmarks), bibliography |
| Ujjwal Kumar | 62 | 17.2% | Abstract, manuscript drafting across all sections, IEEEtran formatting, proofreading, submission packages |
| **Total** | **360** | **100%** | |

## Week-wise deliverables

| Week | Deliverable |
|---|---|
| 1 | Finalized problem statement, 15-paper reference list |
| 2 | Cleaned per-stream count artifacts for all three datasets |
| 3 | Working fixed-union detector implementation |
| 4 | Calibrated-union results for 59 Microsoft series |
| 5 | Diagnostic formulas, propositions, sign test, bootstrap intervals |
| 6 | NAB AWS (17 streams) and SMD (28 machines) results tables |
| 7 | Full first draft + all figures/tables |
| 8 | Camera-ready PDF, submission forms, artifact repository link |

---

# Six Topics / Fields of Expertise We Worked On

| # | Field of expertise | What we did |
|---|---|---|
| 1 | **Time-series anomaly detection** | Built rolling z-score and Isolation Forest detectors; handled streaming scores, duplicate timestamps and 30-sample windows. |
| 2 | **Threshold calibration & extreme-value methods** | Designed prefix-based empirical 99th-percentile calibration; compared fixed vs calibrated thresholds under strict exceedance. |
| 3 | **Unsupervised machine learning** | Trained 100-tree Isolation Forest (contamination 0.01) and PCA reconstruction detector (95% variance) across three datasets. |
| 4 | **Evaluation metrics & aggregation theory** | Studied FPR/recall, micro vs macro averaging and Simpson's-paradox-style reversals; derived the covariance identity. |
| 5 | **Statistical inference & significance testing** | Ran 10,000-resample stream-level bootstrap, exact two-sided sign test, Spearman correlations and sensitivity calculations. |
| 6 | **Data engineering & reproducible research** | Preprocessed 59+17+28 series, archived paired-count artifacts, documented an offline reproduction command on GitHub. |
