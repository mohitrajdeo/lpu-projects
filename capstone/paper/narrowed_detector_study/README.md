# Calibration and public-telemetry component evaluation

**Status:** working IEEE conference-style draft for supervisor review. Venue fit, author approval, disclosure, and submission requirements have not been finalized.

The current review PDF is a six-page IEEEtran conference-format draft: `Calibration_and_Public_Telemetry_Component_Evaluation.pdf`.

## Scope

The paper reports multiple separate evaluations and an exploratory Kubernetes study:

- Validation-only calibration of an existing detector on one synthetic microservice telemetry generator (calibration seeds 42--61; primary held-out seeds 102--121).
- An earlier exploratory matched comparison of six fixed policies on seeds 182--201, reported separately because its results informed later study design, plus an extended 100-seed matched cohort on seeds 202--301. The cohorts are reported separately and are not pooled.
- A separate researcher-designed autoregressive generator with burst, ramp and demand-drop fault families, tested on 20 seeds per family with the same fixed policies. It is a post-hoc synthetic stress test, not independent production validation.
- A fixed, univariate component comparison on a pinned snapshot of Microsoft's public Cloud Monitoring Dataset. It does **not** evaluate the complete five-feature application detector.
- An event-level component evaluation on AIOps Challenge 2020 Stage One telemetry: 33 of 70 documented injected-fault events are eligible under the frozen target-KPI and chronological-split rules. This is not a natural-incident or full-pipeline test.
- Fixed multivariate baselines on the public Server Machine Dataset (SMD): 28 server entities, 38 metrics, and official train/test/test-label files. SMD is server telemetry, not microservice telemetry.
- An exploratory fixed-rule comparison on 17 NAB AWS series and 27 eligible anomaly windows, with the same univariate components and a chronological 20% fitting prefix. It is not an official NAB score.

The study proposes no new detector and makes no full-application recovery, production-readiness, operator-alert-reduction, or cross-workload generalization claim. Exploratory Kubernetes studies measure fixed restarts after detector alerts under constructed HTTP faults; the later hybrid study disables its optional temporal component. The Microsoft dataset has also appeared in a broader benchmark; this paper's small fixed-rule analysis is a descriptive component check, not a new benchmark contribution. The AIOps event study uses injected failures and only events with explicit KPI annotations; it does not claim performance on natural production outages.

## Main results

On synthetic seeds 102--121, calibration reduced mean label-relative false-positive ticks from 526.55 to 356.80 per 1,250-point trace (32.24%), while recall fell from 95.06% to 93.21%. The calibrated policy's FPR remained 36.04%; static thresholding had higher F1 and no false-positive ticks on this cohort.

On the fresh matched cohort (seeds 182--201), validation-selected CUSUM achieved mean recall 91.23%, FPR 5.34%, and F1 86.25%; EWMA achieved 91.38% recall, 6.92% FPR, and 83.95% F1. The calibrated hybrid had 91.79% recall, 33.71% FPR, and 57.50% F1. Static thresholding produced no false-positive ticks but had 57.37% recall. Expanded EWMA/CUSUM grids selected thresholds 10 and 25 on validation seeds 42--61; both were fixed for the fresh evaluation. Because earlier results had been inspected, this comparison is exploratory and describes noise variation in one generator only. False-positive ticks are sample counts, not operator notifications.

On the separate extended cohort (seeds 202--301), CUSUM achieved mean recall 91.57%, FPR 5.29%, and F1 86.51%; EWMA achieved 91.85%, 6.94%, and 84.15%. The calibrated hybrid achieved 91.90%, 33.61%, and 57.76%, while static thresholding achieved 57.33% recall, 0% FPR, and 72.87% F1. These outcomes remain specific to the same synthetic generator and are not pooled with seeds 182--201.

On the Microsoft snapshot, six fixed univariate rules were evaluated on 60 series. The rolling-z/Isolation-Forest component union reached 69.29% pooled recall at 14.48% FPR; static 3-sigma reached 59.43% recall at 7.47% FPR. These are pointwise descriptive metrics, not an evaluation of the full hybrid or operator notifications. A separate post-hoc oracle-clean prefix sensitivity raised union recall to 77.36% while FPR rose to 15.80%; it uses supplied labels to filter fitting data and is not a deployable label-free procedure.

On AIOps Challenge 2020, the frozen event endpoint found new alert onsets in 26/33 eligible events for prior rolling z (78.79%), 25/33 for the rolling-z/Isolation-Forest union (75.76%), and 14/33 for static 3-sigma (42.42%). The rolling-z hit count varied by fault type, from 9/10 network-delay to 2/5 network-loss events; these small subgroup counts are descriptive. The pointwise OR union is a superset of rolling-z alerts, but it had one fewer event onset because pre-existing alerts do not count as new fault-window detections. A post-hoc any-alert-presence endpoint counted 28/33 for both rolling z and the union, but can include carry-over alerts. The union's alert-point share was 3.90%, versus 1.56% for rolling z; these are descriptive activity shares, not FPR. Event detection is conditional on annotation-specified target KPIs, and events without explicit KPI annotations are excluded.

On SMD, the fixed multivariate Isolation Forest obtained the highest pooled F1 (21.70%) and lowest FPR (8.71%) among four baselines. Across machines, it had the highest F1 on 17/28 and lowest FPR on 16/28; PCA led these measures on 7 and 8 machines, while static thresholding led F1 on 4. Isolation Forest macro F1 was 22.29% ± 16.81%, so pooled rankings did not hold uniformly. Test labels were used only for metrics, with no point adjustment or test-set threshold selection.

A post-hoc SMD component union combines the same prior rolling-z and multivariate Isolation Forest predictions on the same 28 machines. It achieved pooled precision 8.80%, recall 48.23%, FPR 21.68%, and F1 14.89%; both original component confusion matrices matched on every machine. This union omits the synthetic hybrid critical rules and is not the complete detector. Its protocol was written after original SMD outcomes were examined. See `reproduction/smd_union_posthoc_PROTOCOL.md` and `reproduction/smd_union_posthoc_results.json`.

A separate oracle-clean fitting-prefix sensitivity removed the 48 documented target-fault samples from fit prefixes while keeping the 33-event evaluation suffix and frozen detector settings fixed. No primary event hit was lost; EWMA, CUSUM, Isolation Forest, and the union each gained one, while static and rolling z were unchanged. Alert-point share rose from 2.55% to 8.53% for Isolation Forest and from 3.90% to 9.70% for the union. This label-informed sensitivity is not the primary result or a deployable cleaning method; it shows that stable event hits can mask changes in alert activity.

The sensitivity result JSON records the retained, lost, and gained event IDs for each policy, plus hashes for the primary result, protocol, detector/evaluator sources, archive, and all ten daily archives. The script verifies those hashes and checks that the eligible series, test suffixes, and event cohort match the primary analysis before writing results.

A separate **post-hoc onset audit** reanalyzes the same fresh cohort without changing policies or thresholds. It counts a labeled fault region as detected only when a new alert transition begins inside it; an alert already active before the event is not credited again. CUSUM, the calibrated hybrid, and EWMA detected 42/60, 43/60, and 40/60 labeled regions, respectively. EWMA averaged 1.00 negative-label alert onset per trace, compared with 47.70 for CUSUM and 89.10 for the calibrated hybrid. This is an exploratory, label-relative alerting measure, not an operator-page count or independent workload validation.

On NAB AWS, rolling z produced new alert onsets in 25/27 complete scored windows and the rolling-z/forest union in 24/27. Outside-window alert-point shares were 1.23% and 12.67% over 48,147 points. These are window-relative activity measures, not measured false-positive rates or operator alerts. Three windows overlap fitting and 22 duplicate-timestamp rows are retained. The protocol was amended after an initial partial run exposed duplicates; this analysis is post-hoc. See `reproduction/nab_aws_fixed_policy_PROTOCOL.md` and `reproduction/nab_aws_fixed_policy_results.json`.

## Alternate-generator synthetic stress test

`reproduction/alternate_generator_stress.py` evaluates the same six frozen policies on a separately written autoregressive generator with burst, ramp and demand-drop fault families, 20 fresh seeds per family. It was designed after inspecting the prior generator, so it is an exploratory stress test and does not establish generalization. On bursts, EWMA mean recall/FPR/F1 was 98.83%/1.69%/95.98%, versus 76.02%/27.98%/53.03% for the calibrated hybrid. On demand drops, EWMA recall was 0%; hybrid recall/FPR was 84.50%/29.08%. The upper-only control charts are structurally poorly suited to decreases. The first partial run was discarded after a feature-order mistake was found and corrected before results were written. The saved output records realized events and hashes; the optimized z-score calculation was checked against the original detector on three scenarios after the run. The runner refuses to overwrite the existing result; use a fresh checkout to repeat. See `reproduction/alternate_generator_stress_PROTOCOL.md` and `reproduction/alternate_generator_stress_results.json`.

## NAB threshold sensitivity (post-hoc)

`reproduction/nab_validation_tail.py` applies the same 80/20 fit/calibration split within each 20% prefix to the 17 NAB AWS series. The fixed union produced new onsets in 24/27 eligible windows and the tail-calibrated union in 22/27; pooled outside-window alert activity rose from 13.97% to 14.65%, although it fell in 10 of 17 series. Outside-window activity is not a false-positive rate or official NAB score. Three labeled windows overlap the calibration tails. The analysis is post-hoc and separate from the Microsoft point-label evaluation and the earlier NAB full-prefix comparison. See `reproduction/nab_validation_tail_PROTOCOL.md` and `reproduction/nab_validation_tail_results.json`.

```powershell
python reproduction/nab_validation_tail.py --data-root <nab_cloud_snapshot>
```

## Microsoft threshold sensitivity (post-hoc)

`reproduction/microsoft_validation_tail.py` compares fixed component thresholds with per-series 99th-percentile thresholds from a separate finite-prefix tail. Both configurations use the same shorter fitting prefix and the same test suffix; 59 series qualify under the predeclared length rule, and one short series is excluded. No test labels set thresholds. For the union, pooled recall/FPR changes from 70.21%/16.76% to 58.85%/15.22%, while mean per-series FPR rises from 7.47% to 15.22%. False-positive ticks increase for 39 series, decrease for 18 and tie for two. The prefixes contain 543 positive-labeled fit points and 207 calibration points; labels were used only in this post-hoc contamination count. Results are exploratory, threshold quantiles are based on dependent time points, and this is not the full hybrid. The per-series aggregation was selected after examining the result; see `reproduction/microsoft_validation_tail_PROTOCOL.md`, `reproduction/microsoft_validation_tail_results.json`, and `reproduction/microsoft_validation_tail_audit_results.json`.

```powershell
python reproduction/microsoft_validation_tail.py
python reproduction/microsoft_validation_tail_audit.py
```

## Exploratory Kubernetes pilot

The dedicated `krevive-research-pilot` namespace was evaluated on local k3d with a one-replica HTTP workload. A deliberately injected 503 fault left `/healthz` healthy. Two successive runs each used two static, two native and two application rolling-z component trials, for four trials per arm. All eight detector-driven trials invoked the remediation engine through a Kubernetes UID/resourceVersion-preconditioned delete adapter and reached a distinct Ready replacement with a ready EndpointSlice. The independent client's first failure to first of three consecutive successes was 8.189, 5.245, 5.237 and 8.166 seconds for static, and 5.040, 6.247, 6.854 and 5.651 seconds for rolling. All four native trials stayed in observed 503 failure throughout their 12-second observation; they were manually reset afterward. The second run followed inspection of the first. These are exploratory observations for one designed fault; they do not establish superiority or validate the full hybrid, diagnosis, or production recovery.

A later, separate 12-trial study (`benchmark/hybrid_recovery_evaluation_results.json`) evaluated the application hybrid with its optional temporal model disabled against a static threshold and a no-action control, with two trials per arm for each of HTTP 503 and 1.3-second latency. In all eight intervention trials, a UID-checked restart led to a Ready replacement and three consecutive independent-client successes; four native trials did not recover during their observation windows. The health probe was intentionally blind to the faults, the restart action was fixed, and actions were armed only after injection. The hybrid also flagged 35 of 144 healthy baseline samples versus zero for the static policy; baseline actions were suppressed. These small, exploratory tests do not assess the full pipeline or establish production suitability. Protocol and runner: `cluster/hybrid_recovery_evaluation_PROTOCOL.md` and `cluster/hybrid_recovery_evaluation.py`; manifest: `cluster/k8s/hybrid_recovery_evaluation.yaml`; audit: `cluster/hybrid_recovery_evaluation_AUDIT.md`. All hybrid fault alerts involved the corresponding critical rule, so these trials do not isolate a benefit from the forest or rolling components. The runner refuses to overwrite an existing result; preserve the artifact and use a fresh checkout to repeat it.

The project-root artifacts are `cluster/detector_recovery_pilot_PROTOCOL.md`, `cluster/detector_recovery_pilot.py`, `cluster/k8s/detector_recovery_pilot.yaml`, and `benchmark/detector_recovery_pilot_results.json`, plus `cluster/detector_recovery_pilot_repeat.py` and `benchmark/detector_recovery_pilot_repeat_results.json` for the repeat. The result files contain per-trial client logs, controller observations, UIDs, action outcomes, and source hashes. From WSL, after creating a Python environment containing numpy, pandas, scikit-learn and kubernetes, use the dedicated k3d context and run:

```bash
kubectl apply -f cluster/k8s/detector_recovery_pilot.yaml
python cluster/detector_recovery_pilot.py
```

The script deliberately injects faults and deletes pods **only** in the dedicated pilot namespace. Its results are locally recorded, not externally preregistered.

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

The bundle includes `main.tex`, `references.bib`, the figures and their generator scripts, synthetic source/results/protocols, the expanded-grid fresh-cohort script/protocol/result JSON, the Microsoft evaluator and its frozen protocol/result JSON, AIOps primary and oracle-clean sensitivity scripts/results, and the SMD multivariate evaluator/protocol/result JSON. The AIOps and SMD datasets themselves are not redistributed. The fresh-cohort JSON includes per-seed metrics, dataset hashes, source hashes, frozen configurations, and the locally hash-recorded exploratory protocol. The Microsoft protocol is preserved as frozen before evaluation; its original header records its pre-run state, while the completed results are in `reproduction/microsoft_cloud_monitoring_external_eval_results.json`.

To download the Microsoft snapshot into an empty destination and run its evaluation:

```powershell
python reproduction/download_microsoft_cloud_monitoring.py
python reproduction/microsoft_cloud_monitoring_external_eval.py
```

To download and evaluate the pinned NAB AWS snapshot (the first command requires internet access):

```powershell
python reproduction/nab_download_snapshot.py --output <nab_cloud_snapshot>
python reproduction/nab_aws_fixed_policy.py --data-root <nab_cloud_snapshot>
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
python reproduction/smd_multivariate_external_eval.py --data-root <OmniAnomaly-repo>/ServerMachineDataset
python reproduction/smd_union_posthoc.py --data-root <OmniAnomaly-repo>/ServerMachineDataset
```

The AIOps Challenge Stage One archive is not redistributed here. Download it from the official repository linked above, verify its MD5 (`fac7fe1b4e048c81ef88874334b73534`), and extract it outside this repository. The evaluation script expects the extracted daily archives and event annotations in the documented layout. The primary protocol and results are in `reproduction/aiops2020_event_eval_PROTOCOL.md` and `reproduction/aiops2020_event_eval_results.json`; the label-informed sensitivity output is `reproduction/aiops2020_oracle_clean_sensitivity_results.json`. Do not compare its event-hit rate directly with pointwise metrics from other cohorts.

The SMD data are maintained in the official OmniAnomaly repository. Obtain commit `7fb0e0acf89ea49908896bcc9f9e80fcfff6baf4`, then pass its `ServerMachineDataset` directory to the evaluator. The script verifies the revision, all data-file hashes, protocol hash, and official aggregate row counts. See `reproduction/smd_multivariate_external_eval_PROTOCOL.md` for its frozen split and threshold rules; raw data remain outside this repository.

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
