# Narrowed detector-comparison draft

**Status:** working paper draft for internal review; not submission-ready. It is a separate artifact and does not replace the KubeRevive manuscript.

## Paper question

How do validation-selected settings for an existing hybrid, EWMA/CUSUM control charts, and standalone Isolation Forest trade recall against false-positive burden on fresh traces from one synthetic generator?

## Why this version is narrower

- Removes Kubernetes, self-healing, autonomous diagnosis, and service-recovery framing.
- Removes E2's first-alert timing comparison, which is confounded by the hybrid's high healthy-alert rate and synchronous mock actions.
- Evaluates only the metric detector and the calibration procedure. Log parsing, retrieval, and action selection are outside scope.
- Uses the frozen-seed calibration artifact as the primary experiment and adds a separately specified exploratory EWMA/CUSUM extension on new seeds. The paper reports that the hybrid calibration helps relative to the uncalibrated hybrid but loses to the control-chart settings in the added comparison.
- Calls the protocol predeclared and hash-recorded locally; it does not claim third-party timestamp verification.
- Seeds 62--81 were used in preliminary calibration runs, and seeds 82--101 in an exploratory run; both are excluded from the current selection and primary evaluation. The historical fixed-configuration 42--81 artifact is bundled for provenance only. Per-seed results from the 62--101 calibration/exploratory runs are unavailable and are not reported.
- The generator injects a memory ramp at sample 650 but labels the anomaly from 720. The 70 ramp samples from 650--719 are scored as negative labels, so reported false-positive metrics are label-relative and may count early detections of the injected ramp as false positives. A post-hoc onset sensitivity is reported, but no independent onset annotation is available.
- The benchmark's single-feature z-score trigger differs from the separate application-level `HybridAnomalyScorer`, whose z-score branch requires two high-z metrics on the same tick and combines additional components. The application-level pipeline was not evaluated.
- Adds related work for NAB, evaluation methodology, TSB-AD, EWMA/CUSUM, trace-aware microservice detectors, and recent LLM-based failure analysis. It positions the study as a limited comparison on one generator, not a broad detector benchmark or a new detector.

## Main frozen-seed result

The primary selected configuration uses z threshold 4.0 and Isolation Forest contamination 0.01. On seeds 102--121, it achieved recall 93.21 +/- 1.06%, precision 40.87 +/- 4.37%, FPR 36.04 +/- 6.08%, and 356.80 +/- 60.22 false-positive ticks per 1,250-row holdout. Relative to the uncalibrated hybrid, mean false-positive ticks fell 32.24% while recall fell 1.85 percentage points.

The exploratory baseline extension selected EWMA alpha 0.20 / threshold 5.0 and CUSUM allowance 0.5 / threshold 20.0 on validation seeds 42--61, then evaluated them on new seeds 122--141. CUSUM achieved recall 93.21 +/- 1.02%, FPR 6.68 +/- 0.42%, FP ticks 66.15 +/- 4.17, and F1 85.26 +/- 0.97%. EWMA achieved recall 98.83 +/- 0.20%, FPR 9.26 +/- 0.16%, FP ticks 91.70 +/- 1.63, and F1 84.43 +/- 0.27%. Both outperformed the calibrated hybrid on those seeds; paired Wilcoxon tests for FP ticks yielded Holm-adjusted p=3.81e-6. Both chosen thresholds are the highest values in their tested grids, so they are not claimed to be globally optimal.

A second extension calibrates a standalone Isolation Forest on validation seeds 42--61 and evaluates it on separate new seeds 142--161. The frozen rule’s score-threshold branch is a subset of the `predict == -1` branch for thresholds above 0.5, so the OR is equivalent to standard `IsolationForest.predict` with validation-selected contamination 0.01. Validation recall was 91.06%; evaluation recall was 89.27%, below the 90% target. Evaluation FPR was 32.40 +/- 3.89%, FP ticks 320.75 +/- 38.48, and F1 57.14 +/- 2.44%. The calibrated hybrid on this cohort had recall 91.18 +/- 3.92%, FPR 33.60 +/- 3.79%, FP ticks 332.65 +/- 37.49, and F1 57.20 +/- 2.15%. The mean FP reduction was small (11.90 ticks, 3.58%) and came with lower recall. The paired test returned p=8.67e-5; statistical separation across these generator seeds should not be confused with a large practical gain. All experiments use the same synthetic generator and fixed fault shapes. The post-hoc equivalence explanation is in `reproduction/IFOREST_AUDIT_NOTE.md`; `reproduction/verify_iforest_predict_equivalence.py` checks all frozen seeds.

## Included artifacts

- `main.tex`, `references.bib`: standalone IEEEtran conference-format paper in two-column US Letter layout; current review PDF is six pages.
- `Calibration_and_Baseline_Comparisons_Simulated_Microservice_Telemetry.pdf`: compiled six-page review PDF.
- `figures/recall_fpr_tradeoff.png`: generated from the frozen result JSON.
- `figures/ewma_cusum_tradeoff.png`: generated from the comparator-extension result JSON.
- `reproduction/`: copies of the frozen result, local protocol, and source scripts used by the calibration experiment.
- `reproduction/multi_seed_holdout_results.json`: a historical 42--81 result artifact included for provenance/context; it is not a result for the excluded 82--101 run and is not used for the primary claims.
- `reproduction/ewma_cusum_extension.py`, its local protocol, and its result JSON: validation-calibrated EWMA/CUSUM comparison on seeds 122--141, including per-seed results and paired-test outputs.
- `reproduction/iforest_baseline_extension.py`, its local protocol, and its result JSON: standalone Isolation Forest comparison on seeds 142--161, including per-seed results and paired-test output.
- `reproduction/label_onset_sensitivity.py` and `reproduction/label_onset_sensitivity_results.json`: post-hoc relabeling sensitivity for the memory-ramp onset plus descriptive recall by injected fault region, on all three existing evaluation cohorts. It regenerates results from frozen settings and does not modify the original artifacts.
- `reproduction/IFOREST_AUDIT_NOTE.md` and `reproduction/verify_iforest_predict_equivalence.py`: post-hoc explanation and executable verification that the frozen score-threshold branch did not alter predictions or metrics.
- `reproduction/run_benchmark.py`, `reproduction/multi_seed_holdout.py`, and `data/sample_telemetry.csv`: primary-analysis imports/data and hash-referenced provenance inputs.
- `kuberevive/` and `data/`: the detector modules and input telemetry needed by the included analysis script.
- `generate_figure.py`: regenerates the chart from the included JSON.

The primary result artifact records the exact analysis script hash and hashes for `run_benchmark.py` and `multi_seed_holdout.py`. `validation_only_calibration_archived.py` is byte-identical to the script associated with that frozen result hash; it preserves the historical 82--101 docstring error while its executable constants and JSON use 102--121. The maintained `validation_only_calibration.py` corrects that docstring and the bundled command paths while preserving the executable analysis logic. The historical result's embedded paths refer to its original `benchmark/` layout; this narrowed bundle stores those files under `reproduction/`. These packaging/documentation corrections do not alter frozen metrics or protocol records.

The current PDF is six pages in IEEEtran two-column US Letter layout. The build log has no overfull boxes or unresolved citations/references. Venue-specific page size and limits still need checking.

## Rebuild

From this directory, rebuild the figure and PDF:

```powershell
python generate_figure.py
python generate_comparator_figure.py
pdflatex -interaction=nonstopmode -halt-on-error main.tex
bibtex main
pdflatex -interaction=nonstopmode -halt-on-error main.tex
pdflatex -interaction=nonstopmode -halt-on-error main.tex
Move-Item -LiteralPath main.pdf -Destination Calibration_and_Baseline_Comparisons_Simulated_Microservice_Telemetry.pdf -Force
```

For an analysis rerun, make a fresh copy of the whole `narrowed_detector_study` directory, then run `python reproduction/validation_only_calibration.py` from its root. The script writes the result JSON in `reproduction/`. Python requires NumPy, pandas, scikit-learn, and SciPy; matplotlib is needed only to regenerate the figure. The IEEEtran class is bundled with this draft. The local `latexmk` wrapper currently requires Perl, so the direct commands above avoid that environment dependency.

To reproduce the EWMA/CUSUM and standalone Isolation Forest extensions, run `python reproduction/ewma_cusum_extension.py` and `python reproduction/iforest_baseline_extension.py` from the bundle root. Each uses its local protocol and records per-seed outcomes, environment versions, data hashes, and paired tests. These extensions are exploratory and were specified after the initial calibration result was known, but their evaluation seeds and analysis rules were fixed before those seeds were scored. Run `python reproduction/verify_iforest_predict_equivalence.py` to regenerate the already-scored IF evaluation traces, check data hashes, verify the redundant-threshold equivalence, and compare per-seed metrics with the stored artifact. Run `python reproduction/label_onset_sensitivity.py` for a separate post-hoc label sensitivity and fault-region breakdown; it writes a new result JSON without changing the frozen artifacts. These are audit/sensitivity analyses, not new independent evaluations.

## Remaining scientific gap

This remains a single-generator simulation. It now includes a standalone Isolation Forest baseline but no external workload, full public-dataset evaluation, or detector-driven Kubernetes recovery. The EWMA/CUSUM thresholds are at the upper edge of their tested grids, and the extensions are not externally preregistered. These results improve baseline coverage but do not establish production performance or workload generalization. Before submission, authors should confirm venue fit, approval, disclosure, data/code availability, and venue formatting.
