# Calibration and public-telemetry component evaluation

**Status:** working IEEE conference-style draft for supervisor review. Venue fit, author approval, disclosure, and submission requirements have not been finalized.

The current review PDF is a seven-page IEEEtran conference-format draft: `Calibration_and_Public_Telemetry_Component_Evaluation.pdf`.

## Scope

The paper reports four explicitly separated evaluations:

- Validation-only calibration of an existing detector on one synthetic microservice telemetry generator (calibration seeds 42--61; primary held-out seeds 102--121).
- An exploratory matched comparison of six fixed policies on the same fresh synthetic traces (seeds 182--201), with expanded EWMA/CUSUM validation grids. This cohort is not pooled or ranked against other cohorts.
- A fixed, univariate component comparison on a pinned snapshot of Microsoft's public Cloud Monitoring Dataset. It does **not** evaluate the complete five-feature application detector.
- An event-level component evaluation on AIOps Challenge 2020 Stage One telemetry: 33 of 70 documented injected-fault events are eligible under the frozen target-KPI and chronological-split rules. This is not a natural-incident or full-pipeline test.

The study proposes no new detector and makes no Kubernetes recovery, production-readiness, operator-alert-reduction, or cross-workload generalization claim. The Microsoft dataset has also appeared in a broader benchmark; this paper's small fixed-rule analysis is a descriptive component check, not a new benchmark contribution. The AIOps event study uses injected failures and only events with explicit KPI annotations; it does not claim performance on natural production outages.

## Main results

On synthetic seeds 102--121, calibration reduced mean label-relative false-positive ticks from 526.55 to 356.80 per 1,250-point trace (32.24%), while recall fell from 95.06% to 93.21%. The calibrated policy's FPR remained 36.04%; static thresholding had higher F1 and no false-positive ticks on this cohort.

On the fresh matched cohort (seeds 182--201), validation-selected CUSUM achieved mean recall 91.23%, FPR 5.34%, and F1 86.25%; EWMA achieved 91.38% recall, 6.92% FPR, and 83.95% F1. The calibrated hybrid had 91.79% recall, 33.71% FPR, and 57.50% F1. Static thresholding produced no false-positive ticks but had 57.37% recall. Expanded EWMA/CUSUM grids selected thresholds 10 and 25 on validation seeds 42--61; both were fixed for the fresh evaluation. Because earlier results had been inspected, this comparison is exploratory and describes noise variation in one generator only. False-positive ticks are sample counts, not operator notifications.

On the Microsoft snapshot, six fixed univariate rules were evaluated on 60 series. The rolling-z/Isolation-Forest component union reached 69.29% pooled recall at 14.48% FPR; static 3-sigma reached 59.43% recall at 7.47% FPR. These are pointwise descriptive metrics, not an evaluation of the full hybrid or operator notifications. A separate post-hoc oracle-clean prefix sensitivity raised union recall to 77.36% while FPR rose to 15.80%; it uses supplied labels to filter fitting data and is not a deployable label-free procedure.

On AIOps Challenge 2020, the frozen event endpoint found new alert onsets in 26/33 eligible events for prior rolling z (78.79%), 25/33 for the rolling-z/Isolation-Forest union (75.76%), and 14/33 for static 3-sigma (42.42%). The rolling-z hit count varied by fault type, from 9/10 network-delay to 2/5 network-loss events; these small subgroup counts are descriptive. The pointwise OR union is a superset of rolling-z alerts, but it had one fewer event onset because pre-existing alerts do not count as new fault-window detections. A post-hoc any-alert-presence endpoint counted 28/33 for both rolling z and the union, but can include carry-over alerts. The union's alert-point share was 3.90%, versus 1.56% for rolling z; these are descriptive activity shares, not FPR. Event detection is conditional on annotation-specified target KPIs, and events without explicit KPI annotations are excluded.

A separate oracle-clean fitting-prefix sensitivity removed the 48 documented target-fault samples from fit prefixes while keeping the 33-event evaluation suffix and frozen detector settings fixed. New-onset counts changed by at most one event per policy (rolling z remained 26/33; the union changed from 25/33 to 26/33). Alert-point share rose from 2.55% to 8.53% for Isolation Forest and from 3.90% to 9.70% for the union. This label-informed sensitivity is not the primary result or a deployable cleaning method; it shows that event counts and alert activity respond differently to fitting-prefix composition.

A separate **post-hoc onset audit** reanalyzes the same fresh cohort without changing policies or thresholds. It counts a labeled fault region as detected only when a new alert transition begins inside it; an alert already active before the event is not credited again. CUSUM, the calibrated hybrid, and EWMA detected 42/60, 43/60, and 40/60 labeled regions, respectively. EWMA averaged 1.00 negative-label alert onset per trace, compared with 47.70 for CUSUM and 89.10 for the calibrated hybrid. This is an exploratory, label-relative alerting measure, not an operator-page count or independent workload validation.

## Data and interpretation limits

- The synthetic generator injects a memory ramp at sample 650 but labels it anomalous from sample 720. False-positive metrics are relative to those supplied labels; the paper reports a post-hoc onset sensitivity check.
- False-positive ticks and contiguous false-positive-label runs are not operator pages or notification counts.
- The Microsoft repository README describes 67 series in eight domains; the pinned snapshot contains 60 CSV series in nine directories. The paper reports the snapshot as downloaded and does not reconstruct missing series.
- The snapshot has 42 missing metric values across 3 series and 241 duplicate-timestamp rows across 20 series. Duplicate rows retain source order; missing-value rows are excluded without imputation.
- A post-hoc audit found 752 label-positive points in the 20% training prefixes across 37 of 60 series. The evaluation does not use labels to fit or tune detectors and does not remove series based on labels, but prefix-fitted methods may therefore see contaminated values.
- The Microsoft analysis is univariate. Its rolling-z/Isolation-Forest union is explicitly a component-only rule, not the paper's multivariate hybrid.
- The AIOps Challenge event analysis uses annotation-specified target KPIs and covers 33 eligible events. The other 25 documented events lack explicit KPI annotations; ten annotated events fall in the fit prefix and two have no target samples in the fault window. The primary fit retains 48 documented target-fault samples. A separately versioned oracle-clean sensitivity removes these label-known samples from fitting prefixes but is not a deployable method. Alert-point share is not an FPR because negative labels are incomplete.
- The AIOps Challenge maintainers restrict the dataset to non-commercial research or classroom teaching unless otherwise agreed. The data are not included in this repository; see the official source and terms at https://github.com/NetManAIOps/AIOps-Challenge-2020-Data.
- RCAEval RE1 is excluded: its fault-injection timestamps support a different RCA task, not the per-point anomaly labels needed for this evaluation.

## Reproduction bundle

The bundle includes `main.tex`, `references.bib`, the figures and their generator scripts, synthetic source/results/protocols, the expanded-grid fresh-cohort script/protocol/result JSON, the Microsoft evaluator and its frozen protocol/result JSON, and the AIOps primary and oracle-clean sensitivity scripts/results. The AIOps dataset itself is not redistributed. The fresh-cohort JSON includes per-seed metrics, dataset hashes, source hashes, frozen configurations, and the locally hash-recorded exploratory protocol. The Microsoft protocol is preserved as frozen before evaluation; its original header records its pre-run state, while the completed results are in `reproduction/microsoft_cloud_monitoring_external_eval_results.json`.

To download the Microsoft snapshot into an empty destination and run its evaluation:

```powershell
python reproduction/download_microsoft_cloud_monitoring.py
python reproduction/microsoft_cloud_monitoring_external_eval.py
```

To reproduce the synthetic analyses from this directory:

```powershell
python reproduction/validation_only_calibration.py
python reproduction/ewma_cusum_extension.py
python reproduction/iforest_baseline_extension.py
python reproduction/label_onset_sensitivity.py
python reproduction/expanded_control_chart_extension.py
python reproduction/extended_seed_replication_202_301.py
python reproduction/fresh_cohort_onset_sensitivity.py
python reproduction/event_onset_audit.py
python reproduction/paired_seed_ci_audit.py
python reproduction/microsoft_clean_prefix_sensitivity.py
python reproduction/microsoft_event_onset_audit.py
python reproduction/aiops2020_event_eval.py --data-root <path-to-stage1_extracted> --output reproduction/aiops2020_event_eval_results.json
python reproduction/aiops2020_oracle_clean_sensitivity.py --data-root <path-to-stage1_extracted>
```

The AIOps Challenge Stage One archive is not redistributed here. Download it from the official repository linked above, verify its MD5 (`fac7fe1b4e048c81ef88874334b73534`), and extract it outside this repository. The evaluation script expects the extracted daily archives and event annotations in the documented layout. The primary protocol and results are in `reproduction/aiops2020_event_eval_PROTOCOL.md` and `reproduction/aiops2020_event_eval_results.json`; the label-informed sensitivity output is `reproduction/aiops2020_oracle_clean_sensitivity_results.json`. Do not compare its event-hit rate directly with pointwise metrics from other cohorts.

The standalone Isolation Forest synthetic extension is retained as a separate artifact on seeds 142--161 and is not ranked against the matched comparison. The initial 20-seed EWMA/CUSUM and matched-cohort results (182--201) are retained as exploratory artifacts. The larger 100-seed cohort (202--301) uses the same frozen policies and settings; its protocol was locally hash-recorded before generating those seeds, but earlier cohorts informed the study design, so it is described as an exploratory replication rather than an external preregistration.

`reproduction/extended_seed_replication_202_301.py` evaluates the six frozen policies on 100 additional noise seeds. It stores per-seed confusion counts, label-relative event-onset counts, paired Wilcoxon tests with Holm adjustment, bootstrap intervals, and source/data SHA-256 hashes in `reproduction/extended_seed_replication_202_301_results.json`.

The Microsoft result JSON also includes descriptive per-domain summaries. In the frozen snapshot, rolling-z/IF union domain-macro recall ranges from 35.99% to 77.47% among domains with positive scored labels; domain-macro FPR ranges from 0.02% to 25.89%. These are heterogeneous descriptive strata, not independent workload replications.

The event-onset analysis is post-hoc because the cohort's pointwise results were already inspected. Its protocol defines event detection as an alert rising edge within a contiguous positive-label region; the script verifies regenerated traces and all confusion counts against the frozen cohort result before writing `reproduction/event_onset_audit_results.json`.

`reproduction/fresh_cohort_onset_sensitivity.py` repeats the sample-650 memory-label sensitivity analysis on seeds 182--201. It freezes policies from `expanded_control_chart_results.json`, verifies all regenerated trace hashes and original confusion counts, and records paired per-seed changes with descriptive bootstrap intervals. The sample-650 onset is an alternate annotation, not independently validated ground truth; the original labels remain the primary result.

`reproduction/paired_seed_ci_audit.py` computes 20,000 paired-seed bootstrap intervals for selected mean differences in the primary and fresh synthetic cohorts. The intervals are conditional on the seed variation in each cohort and are not workload-generalization intervals.

`reproduction/microsoft_clean_prefix_sensitivity.py` reruns the six fixed univariate rules after excluding anomalous finite points from each fitting prefix. It verifies all original confusion counts and series hashes, leaves the scored suffix/settings unchanged, and writes `reproduction/microsoft_clean_prefix_sensitivity_results.json`. This post-hoc oracle-clean sensitivity uses labels for prefix filtering and must not be reported as deployable performance.

`reproduction/microsoft_event_onset_audit.py` uses the same frozen suffixes and both prefix regimes. It requires a new alert start inside a labeled region, verifies confusion counts against both saved evaluations, and writes `reproduction/microsoft_event_onset_audit_results.json`. These label-region outcomes are post-hoc and are not operator-page counts.

To rebuild the figures and PDF, use the direct IEEEtran commands:

```powershell
python generate_figure.py
python generate_shared_cohort_figure.py
pdflatex -interaction=nonstopmode -halt-on-error main.tex
bibtex main
pdflatex -interaction=nonstopmode -halt-on-error main.tex
pdflatex -interaction=nonstopmode -halt-on-error main.tex
Copy-Item -LiteralPath main.pdf -Destination Calibration_and_Public_Telemetry_Component_Evaluation.pdf -Force
```

The PDF is an internal-review draft. Check the chosen venue's page size, page limit, anonymity, AI-disclosure, and file-submission rules before submission.
