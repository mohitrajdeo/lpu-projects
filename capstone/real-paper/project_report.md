# Capstone Project Report

## Pooled Versus Per-Stream False-Positive Changes Under Threshold Calibration on Public Telemetry

**Team members (6):**
1. Mohit Raj Deo
2. Akash Choudhary
3. Saif Siddique
4. Ujjwal Kumar
5. Shyam Baranwal
6. Priyanshu Srivastava

**Affiliation:** School of Computer Science and Engineering, Lovely Professional University, Punjab, India

**Artifacts:** https://github.com/mohitrajdeo/lpu-projects/tree/d57356b12bb8c989f14bb8a80d0aa0edb5a151bb/capstone

---

## 1. Introduction

A monitoring team considering a threshold change can ask two distinct questions:

- **Fleet question:** Will fewer normal samples trigger an alert across the whole fleet?
- **Stream question:** Will a *typical* monitored stream see fewer false positives?

Long streams carry more weight in the fleet question. A rollout decision based only on the fleet answer can overlook deterioration on many shorter streams. Scoring conventions are already known to change detector rankings; in this work the observations and labels are held fixed and only the **unit of averaging** is changed.

## 2. Problem Statement

Determining when the pooled (fleet-wide) and per-stream decisions disagree on the same scored observations, and identifying the streams and threshold changes responsible.

## 3. Objectives

1. Build a paired-count diagnostic that decomposes the pooled change into signed stream contributions.
2. Establish the exact identity linking pooled change, equal-stream mean, and exposure–change covariance.
3. Run a case study on Microsoft cloud telemetry where pooled FPR falls while most streams worsen.
4. Quantify recall loss, exposure concentration, and stream-level bootstrap intervals.
5. Validate the diagnostic on two further datasets (NAB AWS, SMD) and release reproducible artifacts.

## 4. Methodology

### 4.1 Paired-count diagnostic

For stream *i* of *S*, with *nᵢ* eligible samples, baseline alerts *aᵢ*, candidate alerts *bᵢ*, *N = Σnᵢ* and *n̄ = N/S*:

- Paired change: **dᵢ = 100 (bᵢ − aᵢ) / nᵢ** (percentage points)
- Pooled change: **Δ_pool = Σ cᵢ = Σ nᵢ dᵢ / N**, with contribution **cᵢ = 100 (bᵢ − aᵢ) / N**
- Equal-stream mean: **Δ_mean = (1/S) Σ dᵢ**
- Exact identity: **Δ_pool − Δ_mean = Cov(n, d) / n̄**

The two summaries disagree exactly when exposure and change covary. The median of the *dᵢ* is a third summary with no additive decomposition.

### 4.2 Propositions

- **Proposition 1:** Let *D = Σ(bᵢ − aᵢ) < 0*. Omitting stream *j* makes the pooled change positive if and only if *bⱼ − aⱼ < D* — i.e. one stream alone removes more alerts than the net reduction.
- **Top-k share:** gross removals *R = Σ_{i: bᵢ<aᵢ} (aᵢ − bᵢ)*; top-k share = removals from the k largest reductions divided by *R*, compared with the same streams' share of eligible exposure.
- **Weighted verdict:** Δ_λ = (1−λ)Δ_pool + λΔ_mean changes sign at λ* = −Δ_pool / (Δ_mean − Δ_pool).

### 4.3 Detectors and thresholds

- **Fixed union:** alert when |z-score vs preceding 30 samples| > 4, or Isolation Forest decision score is negative.
- **Calibrated union:** each component cutoff replaced by its own empirical 99th percentile in that stream's calibration tail.
- Both use strict exceedance on the same scores on the same suffix. Isolation Forest: 100 trees, contamination 0.01, random state 42.

## 5. Data and Experimental Setup

| Dataset | Series | Split | Purpose |
|---|---|---|---|
| Microsoft Cloud Monitoring (pinned snapshot) | 59 (of 60; one had <50 finite prefix points) | first 20% prefix; 80% fit / 20% calibration; suffix scored | Primary FPR case study: 176,400 negative, 3,796 positive observations |
| NAB AWS | 17 | same chronological split | Alert activity (labels unknown outside windows) |
| Server Machine Dataset (SMD) | 28 machines | last 20% of training for threshold | Full-vector Isolation Forest vs PCA reconstruction (95% variance) |

## 6. Results

### 6.1 Pooled versus per-stream change

| Comparison | Pooled (pp) | Mean (pp) | Median (pp) | Rise / Fall / Tie |
|---|---|---|---|---|
| Microsoft, fixed → tail-99 | **−1.54** | **+7.74** | +1.12 | 39 / 18 / 2 |
| NAB AWS, fixed → tail-99 | +0.68 | +0.86 | −0.09 | 6 / 10 / 1 |
| SMD, IF → PCA | +17.58 | +16.93 | +12.73 | 20 / 8 / 0 |

- Pooled FPR falls from 16.76% to 15.22% (29,570 → 26,855 false positives).
- True positives fall from 2,665 to 2,234 (pooled recall 70.21% → 58.85%) — **431 true positives lost**.
- Equal-stream mean rises from 7.47% to 15.22%. The two 15.22% values are a coincidence (15.2239% pooled vs 15.2171% mean).
- Excluding ties, exact two-sided sign test: **p = 0.0075** (sensitivity calculation, not a population claim, because streams are correlated).

### 6.2 Bootstrap intervals (10,000 stream resamples, 95%)

| Summary | Interval |
|---|---|
| Pooled change | [−10.8, +9.3] — **includes zero** |
| Mean change | [+1.9, +13.9] — excludes zero |
| Median change | [+0.2, +3.6] — excludes zero |

Equal weighting of the two summaries already gives a positive verdict (λ* = 16.6%).

### 6.3 Concentration and exposure

- Ingress-03, -04, -05 remove 4,730, 3,826 and 2,956 false positives: **11,512 of 13,788 gross removals (83.49%)**.
- These three hold 37,362 of 176,400 scored negatives (**21.18% of exposure**) — removals share is ~4× exposure share.
- By Proposition 1, omitting ingress-03 alone flips the net count change from −2,715 to +2,015.
- Ingress-02 adds 5,727 false positives (largest increase).
- Removing all five ingress streams → pooled +1.98 pp; removing the 23 middle-tier latency streams (17 worsen, median +18.40 pp) → −3.03 pp.
- Weak correlations of paired change with scored length, prevalence, tail length, tail anomaly fraction: −0.144, −0.292, −0.200, −0.061.

### 6.4 Cutoff direction and detector component

| Cutoff movement | Streams | R/F/T | Median Δ | Net FP |
|---|---|---|---|---|
| Both no higher | 30 | 29 / 0 / 1 | +18.23 | +10,900 |
| Both no lower | 14 | 0 / 13 / 1 | −3.45 | −5,872 |
| Opposite | 15 | 10 / 5 / 0 | +0.30 | −7,743 |

With strict exceedance on identical scores, "both no higher" can only gain alerts (an identity, not an explanation). It accounts for 29 of 39 increases. Rolling z alone raises pooled FPR +4.05 pp; the forest alone lowers it −5.36 pp but raises the mean +5.16 pp — the reversal is already present in a single component.

## 7. Key Contributions

1. A paired-count diagnostic with an exact identity linking pooled and per-stream summaries, a sign-reversal condition, and a concentration measure for gross reductions.
2. A case study showing pooled FPR falling while 39 of 59 streams worsen, with recall cost, exposure concentration, and bootstrap intervals.
3. Two additional comparisons (NAB AWS, SMD) showing the diagnostic can return majority/mean disagreement or full agreement — reversal is an outcome to check, not a given.
4. Released paired-count code, three input artifacts, per-stream/domain outputs, and an offline reproduction command.

## 8. Six Areas of Expertise Developed

| # | Expertise area | Applied in this project |
|---|---|---|
| 1 | Time-series anomaly detection | Rolling z-score and Isolation Forest on streaming telemetry |
| 2 | Threshold calibration & extreme-value methods | Empirical 99th-percentile tails, prefix/suffix design |
| 3 | Unsupervised ML (Isolation Forest, PCA) | 100-tree forest; PCA reconstruction detector on SMD |
| 4 | Evaluation metrics & aggregation theory | FPR, recall, micro vs macro averaging, Simpson's-paradox reversal |
| 5 | Statistical inference & significance testing | Stream-level bootstrap, exact sign test, Spearman correlations |
| 6 | Data engineering & reproducible research | 59+17+28 series preprocessing, archived counts, GitHub artifact release |

## 9. Work Distribution (2 months, 8 weeks)

See `team_work_division.md` for the complete week-by-week matrix. Summary:

| Member | Hours | Share | Main responsibility |
|---|---|---|---|
| Mohit Raj Deo | 74 | 20.6% | Study design, paired-count diagnostic, statistics, repository/artifacts |
| Akash Choudhary | 54 | 15.0% | Data acquisition, preprocessing, prefix/suffix splits |
| Saif Siddique | 66 | 18.3% | Results analysis, figures, tables, bootstrap |
| Ujjwal Kumar | 62 | 17.2% | Paper writing, editing, formatting, submission |
| Shyam Baranwal | 44 | 12.2% | Literature review, related work, references |
| Priyanshu Srivastava | 60 | 16.7% | Detector implementation, calibration experiments |
| **Total** | **360** | **100%** | |

## 10. Implications and Limitations

**Implications:** For every proposed threshold change, report pooled, mean and median paired changes with stream-level intervals; name the largest contributors in each direction; give the top-three gross-removal share beside exposure share; and publish rise/fall/tie counts and recall cost.

**Limitations:** A reversal appeared only on Microsoft; NAB shows majority/mean disagreement and SMD agreement, so no reversal frequency can be estimated. The 99th percentile of a ~150-row tail is set by one or two values, and FPRs of 15–17% far exceed the nominal 1% — consistent with a prefix-to-suffix shift, but not tested. Series are correlated, labels incomplete, and secondary datasets differ in endpoints/policy contrasts. Tick counts are not operator notifications; a count audit cannot measure alert duration or delay.

## 11. Conclusion

A fleet-wide reduction of 2,715 false-positive samples coincided with higher FPR on 39 of 59 Microsoft streams, a pooled interval spanning zero, and 431 lost true positives. Cutoff direction accounts for most individual increases by construction, while three streams holding a fifth of the exposure supply most gross reductions. Reporting pooled, mean and median changes together with their contributors exposes such outcomes before a rollout decision.

## 12. Artifacts and References

- Code and data: https://github.com/mohitrajdeo/lpu-projects/tree/d57356b12bb8c989f14bb8a80d0aa0edb5a151bb/capstone
- IEEE_Pooled_vs_PerStream_FPR_Telemetry.pdf — full paper
- paper_submission_template.md — submission fields for IJSET / conference portals
- free_publication_options.md — open-access venues
- iccsa_workshop_choices.md — suitable ICCSA 2027 workshops

Key references: Kim et al. (AAAI 2022); Tatbul et al. (NeurIPS 2018); Liu & Paparrizos (NeurIPS 2024); Wu & Keogh (TKDE 2023); Manning et al. (2008); Sokolova & Lapalme (2009); Simpson (1951); Bickel et al. (1975); Siffer et al. (KDD 2017); Laxhammar & Falkman (2015); Liu et al. (ICDM 2008); Islam & Miranskyy (2026); Microsoft Cloud Monitoring Dataset; Ahmad et al. (2017); Su et al. (KDD 2019).
