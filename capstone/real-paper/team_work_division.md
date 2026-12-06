# Team Work Division — 2 Months (8 Weeks)

Project: Pooled Versus Per-Stream False-Positive Changes Under Threshold Calibration on Public Telemetry

**Team (6 members):**
1. Mohit Raj Deo — Study design, diagnostics, statistics, repository
2. Akash Choudhary — Data pipeline & preprocessing
3. Saif Siddique — Results, figures & tables, bootstrap
4. Ujjwal Kumar — Detector implementation & calibration (ML)
5. Shyam Baranwal — Literature review & references
6. Priyanshu Srivastava — Writing, formatting & submission

---

## Week-wise focus and active contributors

| Week | Focus | Lead & Supporting Contributors |
|---|---|---|
| 1 | Literature survey, topic finalization | Shyam Baranwal, Mohit Raj Deo, Ujjwal Kumar, Akash Choudhary, Saif Siddique, Priyanshu Srivastava |
| 2 | Data acquisition & preprocessing | Akash Choudhary, Mohit Raj Deo, Priyanshu Srivastava, Saif Siddique, Ujjwal Kumar, Shyam Baranwal |
| 3 | Detector implementation (z-score, IF) | Ujjwal Kumar, Akash Choudhary, Mohit Raj Deo, Saif Siddique, Priyanshu Srivastava, Shyam Baranwal |
| 4 | Threshold calibration experiments | Ujjwal Kumar, Mohit Raj Deo, Saif Siddique, Akash Choudhary, Priyanshu Srivastava, Shyam Baranwal |
| 5 | Paired-count diagnostic & statistics | Mohit Raj Deo, Saif Siddique, Ujjwal Kumar, Priyanshu Srivastava, Akash Choudhary, Shyam Baranwal |
| 6 | NAB AWS & SMD validation runs | Akash Choudhary, Saif Siddique, Mohit Raj Deo, Ujjwal Kumar, Priyanshu Srivastava, Shyam Baranwal |
| 7 | Figures, tables, first paper draft | Priyanshu Srivastava, Saif Siddique, Mohit Raj Deo, Shyam Baranwal, Akash Choudhary, Ujjwal Kumar |
| 8 | Revision, IEEE formatting, submission | Priyanshu Srivastava, Shyam Baranwal, Mohit Raj Deo, Saif Siddique, Akash Choudhary, Ujjwal Kumar |

## Individual topics and responsibilities

| Member | Primary Role | Principal Contributions |
|---|---|---|
| Mohit Raj Deo | Study design, diagnostics, statistics, repository | Problem formulation, paired-count identity & propositions, experiment design, bootstrap/sign tests, GitHub artifacts |
| Akash Choudhary | Data pipeline & preprocessing | Microsoft/NAB/SMD downloads, prefix–suffix splits, nonfinite filtering, eligibility counts |
| Saif Siddique | Results, figures & tables, bootstrap | Result tables, pgfplots figures, bootstrap intervals, correlation analysis, verification of all numbers |
| Ujjwal Kumar | Detector implementation & calibration (ML) | Rolling z-score, 100-tree Isolation Forest, PCA (95% variance), 99th-percentile calibration, cutoff-direction grouping |
| Shyam Baranwal | Literature review & references | Related work (scoring critique, micro/macro, Simpson's paradox, EVT/conformal, cloud benchmarks), bibliography |
| Priyanshu Srivastava | Writing, formatting & submission | Abstract, manuscript drafting across all sections, IEEEtran formatting, proofreading, submission packages |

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
