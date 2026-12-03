# Real-data research direction: decision audit

**Audit date:** 2026-12-03  
**Scope:** review of the current manuscript/artifacts, local Microsoft and RCAEval data, AIOps KPI dataset feasibility, focused literature overlap, and a separate LO2v2 real-metric pilot. The existing manuscript and source datasets were not changed. AIOps archives were downloaded to a task-specific TEMP directory only; no AIOps or RCAEval detector was run. The LO2v2 analysis is recorded separately below.

## Decision

**No-go on the broad proposed reset as a higher-tier research-paper contribution.** The ingredients “public telemetry + leakage-safe calibration + training contamination + event/alert burden” are substantially covered by recent work. Adding AIOps data would improve the empirical scope but would not, by itself, make this contribution novel. A narrower gap around naturally label-positive calibration prefixes remains unproven and observationally confounded. Do not launch the full multi-method experiment until a paper-by-paper comparison identifies a precise unanswered question.

The existing manuscript remains usable as a **scoped capstone/student empirical study** if its claims stay limited to the single synthetic generator and the separate, univariate Microsoft component comparison. It does not support a claim of full-system validation, operational alert reduction, production readiness, or broad workload generalization.

## Current local evidence

### Microsoft Cloud Monitoring

The current paper is `main.tex`; the relevant Microsoft results are in `reproduction/microsoft_cloud_monitoring_external_eval_results.json` and its frozen protocol. The local snapshot contains 60 CSV series in 9 directory categories, whereas the upstream README describes 67 series in 8 domains. The downloaded evaluator records commit `6a07a53c2fac495fb6831811df4c980d6c04bd10`.

Independent local inspection confirmed:

- 60 CSVs, 225,445 rows, and 4,555 positive point labels.
- 42 missing metric values and 241 extra duplicate-timestamp rows; 6 series have no positive labels.
- 37/60 fit prefixes contain 752 positive-labeled points.
- All 60 local CSV SHA-256 values match the result artifact.
- The paper’s pooled values match the artifact: rolling-z/IF union recall 69.2874%, precision 9.344%, FPR 14.4816%; static 3-sigma recall 59.4268%, FPR 7.4728%; rolling-z FPR 0.8435%.

This verifies an existing **univariate component** comparison only. It does not verify the full multivariate application. A stale local audit note describes six domains/categories, while the artifact has nine `summary_by_domain` entries; correct that note if it is reused. The upstream repository is archived and documents expert point labels, mixed minute/hour sampling, and zero-label streams ([official dataset repository](https://github.com/microsoft/cloud-monitoring-dataset)).

### AIOps 2018 KPI

The official NetManAIOps Finals archives were inspected from TEMP, not added to the repository. Their SHA-256 values were:

- `phase2_train.csv.zip`: `5611dec5c912353427ac28f6c6481126a485b1229d0ca9692dc3462aa9116081`
- `phase2_ground_truth.hdf.zip`: `308b0e58555ccdc71d852aa53d15be8f24d415fef599136763e3df3849e29bd2`
- Extracted HDF: `13a16d8bccf6ae47ee8787c2164eccba3986fcefe72abfe3733996018ba7a284`

Metadata inspection found 3,004,066 training rows with 79,554 positive labels and 2,918,847 held-out rows with 54,560 positive labels, across the same 29 KPI IDs. All 29 test streams contain positive labels; therefore this corpus cannot supply a zero-anomaly control group. Modal cadence is 60 seconds for 22 KPIs and 300 seconds for 7, with irregular gaps in some streams. The official repository lists a root MIT license, but an open issue asks for a dataset license; treat data redistribution rights as unresolved and cite/link the source rather than bundling the data ([official repository](https://github.com/NetManAIOps/KPI-Anomaly-Detection), [license issue](https://github.com/NetManAIOps/KPI-Anomaly-Detection/issues/1)).

The data are usable for a separate frozen train/test evaluation: develop and freeze all rules using only `phase2_train.csv`, then evaluate once on the final HDF. The follow-up fixed-rule audit is now complete; it evaluates five one-feature comparators on all 29 streams and compares row-contiguous with timestamp-gap-aware event grouping. Final labels were used only for scoring, never to select predictions or configurations. See `reproduction/time_gap_metric_audit_REPORT.md` and the hash-traced result JSON. The experiment found no consistent, practically meaningful change from timestamp-gap-aware grouping, so it does not establish a new contribution.

### RCAEval alternative

The current workspace now contains 375 RE1 `data.csv`/`inject_time.txt` pairs across RE1-OB, RE1-SS, and RE1-TT; the local source manifest records CC BY 4.0 and archive checksums. This supersedes older notes that said RE1-SS/TT were missing. It remains an RCA ranking task, not pointwise anomaly detection. A simple comparative paper is also a weak shortcut: RCAEval already has reference baselines and recent work directly audits its priors, graph effects, and pooled-versus-subsystem reporting ([RCAEval record](https://zenodo.org/records/14590730), [graph-effect audit](https://arxiv.org/abs/2609.27069), [RCA reporting audit](https://arxiv.org/abs/2606.29159)). No RCA method was run.

### LO2v2 metrics (completed separate experiment)

The processed LO2v2 archive and official index were evaluated with a chronological run-held-out split and normal-only fitting. All 1,495 CSVs passed row-level run/test/timestamp validation. Three incomplete runs occur in the training block; the fit used 68 observed `correct` windows, with 23 correct calibration windows and 23 complete held-out runs. Positive labels are intentional client-side invalid API requests with expected error responses, not server faults or outages.

Across host, per-container, and combined metrics, the best macro-AUROC was 0.602 (per-container Isolation Forest), with 8.7% test FPR and 11.2% error-window TPR. Its paired run-bootstrap difference versus host-only Isolation Forest was +0.085 AUROC with 95% interval [−0.024, +0.192], which includes zero. Host and combined robust-max-z both flagged all 23 held-out correct windows. Independent calculations from saved scores confirmed every reported AUROC/FPR/TPR summary and independently reproduced the key bootstrap interval. See `LO2V2_METRIC_EVALUATION_REPORT.md` and `LO2V2_METRIC_EVALUATION_RESULTS.json`.

The LO2v2 authors already evaluate log-based detection and analyze host metrics with PCA in the dataset descriptor; therefore this run is at most a narrow run-held-out metric replication/extension, not a novel general anomaly-detection method. Current evidence is too weak for a strong standalone paper or a higher-tier claim. Do not merge this result into the KubeRevive manuscript because the dataset label/task semantics differ.

## Closest-work overlap

| Work | Direct overlap with the proposed reset |
|---|---|
| Islam & Miranskyy, 2026 | Uses Microsoft Cloud Monitoring among four corpora; chronological train/validation/test; validation-only threshold/calibration; includes Isolation Forest. This directly overlaps the proposed leakage-safe calibration on Microsoft. [Paper](https://arxiv.org/abs/2602.13288) |
| Teng, 2026 | Compares pointwise/point-adjusted/Train-Q99 alarm results, event recall and normal-point FPR, and sweeps synthetic training contamination. This overlaps calibration/contamination/alarm-measure analysis. [Full article](https://journals.zeuspress.org/index.php/CAI/article/download/1597/1533/4281) |
| Dhyani & Mukherjea, 2026 | Benchmarks models on IBM cloud telemetry with timing-aware NAB scoring, MAD scoring, persistence/cooldown, and false-alarm/detection trade-offs. [Paper](https://arxiv.org/abs/2610.15818) |
| Aleinzi, 2026 | Uses AIOps18, episode-level warning, lead time, false-alarm load, matched alarm budgets, reactive/chance baselines, and an adaptive CUSUM comparison. This is a particularly close overlap for an AIOps episode/alert-burden paper. [Article PDF](https://jidmis.org/index.php/jidmis/article/download/6055/2587/12822) |
| An invariant-guided regime study, 2026 | Uses AIOps18’s 29 labeled KPI series, calibrated regimes, and pointwise false-positive metrics. [Article](https://pmc.ncbi.nlm.nih.gov/articles/PMC13759071/) |
| Huet et al., KDD 2022 | Affiliation metrics explicitly handle unevenly spaced series using actual timestamps and elapsed-time intervals. Therefore time-aware evaluation is established; it is not a new metric by itself. [Paper](https://nonsns.github.io/paper/rossi22kdd.pdf) |

These papers do **not** prove that no narrower contribution exists. They do show that a general “calibration and alert burden on real telemetry” novelty claim is not defensible. The candidate gap—natural label-positive fit prefixes versus clean prefixes and zero-label controls—needs exact protocol comparison; the Microsoft comparison would be observational and the control sample is only six streams.

## Recommended next move

1. **Keep the present capstone manuscript as a separate deliverable.** Don’t replace its synthetic core with AIOps or add a broader novelty claim just because another dataset is available.
2. If pursuing a new paper, first make a one-page closest-work matrix (datasets, splits, label access, contamination, thresholds, event definitions, metrics). AIOps18 is already too close for the proposed episode-warning question.
3. The AIOps18 follow-up did not support timestamp-gap-aware episode grouping as a central contribution. The LO2v2 metric pilot produced only modest, threshold-fragile results and is heavily overlapped by the dataset authors' existing anomaly-detection analysis. Do not expand either into a broader leaderboard or rewrite the manuscript around them. Continue only if a closest-work matrix identifies a distinct question with a measurable outcome and a defensible data protocol; otherwise stop this reset and choose a genuinely different research question before spending more compute.

## Verification limits

I inspected the current local manuscript/artifact and cross-checked the listed Microsoft metrics. A subagent independently parsed Microsoft data and hashes. AIOps train/test metadata and hashes were inspected in TEMP; the standalone five-comparator timestamp-gap experiment was run on all 29 streams, with prediction, source, script, and protocol hashes recorded. The LO2v2 full validation/evaluation is hash-traced in its result JSON; all primary score summaries and one key bootstrap comparison were independently recomputed from saved scores. No AIOps raw data was added to the workspace. No RCA method was run. The literature search was focused, not exhaustive; novelty is a reviewer judgment. Git was already dirty before this audit, and I did not commit or push.
