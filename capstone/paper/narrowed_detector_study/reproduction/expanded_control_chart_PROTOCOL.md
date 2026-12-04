# Expanded control-chart comparison protocol (exploratory)

## Purpose
Test whether the EWMA and one-sided CUSUM comparisons remain competitive after expanding their threshold grids, addressing the prior result's threshold-grid endpoint limitation. This extends the existing narrowed detector study; it is not a new manuscript.

## Status and interpretation
This is exploratory, not a prospective preregistration. Earlier cohorts and validation results were already inspected. The protocol is frozen before evaluating the fresh evaluation seeds listed below, but that does not erase prior researcher knowledge. Claims must remain limited to this synthetic generator.

## Data split
- Threshold selection: generator seeds 42–61, using the existing first-250-row warm-up/training convention and scoring rows 251–1500.
- Fresh evaluation: seeds 182–201, same generator and scoring rows 251–1500.
- All six policies are evaluated on the same evaluation traces and labels.
- No model selection or threshold changes after evaluation begins.

## Policies
1. Static threshold policy from the existing benchmark.
2. Existing uncalibrated hybrid (`z=2.75`, IF contamination `0.05`, score threshold `0.65`).
3. Existing validation-calibrated hybrid selected in `validation_only_calibration_results.json`.
4. EWMA: alpha `0.20`; standardize each feature using rows 1–250; one-sided upper EWMA; OR across features. Threshold grid: `1, 1.25, 1.5, 1.75, 2, 2.5, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30, 40, 50, 75, 100, 150, 200`.
5. CUSUM: allowance `k=0.5`; same feature standardization; one-sided upper CUSUM; OR across features; reset a feature state after its alarm. Threshold grid: `2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 25, 30, 40, 50, 60, 80, 100, 125, 150, 200, 300, 500`.
6. Standalone Isolation Forest using the already selected validation configuration in `iforest_baseline_extension_results.json`; do not retune it on these evaluation seeds.

## Selection rule and analysis
For EWMA and CUSUM separately, among validation settings with mean recall at least 90%, select the setting with the fewest mean false-positive ticks. Tie-break by higher recall, higher F1, then lower threshold. Report all grid values and validation summaries. On evaluation seeds, report per-seed confusion counts and mean/sample SD for precision, recall, F1, false-positive rate, and false-positive tick count. Report paired two-sided Wilcoxon signed-rank comparisons of false-positive tick counts between calibrated hybrid and each of the other five policies, with Holm correction across those five comparisons. Do not infer workload-level generalization or compare against other cohorts as if paired.

## Provenance and reproducibility
Record per-seed generated CSV SHA-256, protocol SHA-256 before/after evaluation, analysis/generator/calibration/benchmark/IForest code and result hashes, software versions, exact configs, and command. Preserve all failed or incomplete runs rather than silently replacing them.
