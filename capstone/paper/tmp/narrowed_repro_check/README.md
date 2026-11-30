# Narrowed calibration-study draft

**Status:** working paper draft for internal review; not submission-ready. It is a separate artifact and does not replace the KubeRevive manuscript.

## Paper question

Under a predeclared recall floor, can validation-only calibration reduce the false-positive burden of the existing hybrid detector on fresh traces from the same synthetic generator?

## Why this version is narrower

- Removes Kubernetes, self-healing, autonomous diagnosis, and service-recovery framing.
- Removes E2's first-alert timing comparison, which is confounded by the hybrid's high healthy-alert rate and synchronous mock actions.
- Evaluates only the metric detector and the calibration procedure. Log parsing, retrieval, and action selection are outside scope.
- Uses the frozen-seed calibration artifact as the primary evidence. The paper states the high residual false-positive rate and does not claim overall superiority to static thresholds.
- Calls the protocol predeclared and hash-recorded locally; it does not claim third-party timestamp verification.

## Main frozen-seed result

Selected configuration: z threshold 4.0, Isolation Forest contamination 0.01, with the other hybrid rules unchanged. On seeds 102--121: recall 93.21 +/- 1.06%, precision 40.87 +/- 4.37%, FPR 36.04 +/- 6.08%, and 356.80 +/- 60.22 false-positive ticks per 1,250-row holdout. Relative to the uncalibrated hybrid, mean false-positive ticks fell 32.24% while recall fell 1.85 percentage points. All seeds share one generator and fixed fault shapes.

## Included artifacts

- `main.tex`, `references.bib`: standalone IEEE conference-format draft.
- `figures/recall_fpr_tradeoff.png`: generated from the frozen result JSON.
- `reproduction/`: copies of the frozen result, local protocol, and source scripts used by the calibration experiment.
- `kuberevive/` and `data/`: the detector modules and input telemetry needed by the included analysis script.
- `generate_figure.py`: regenerates the chart from the included JSON.

The result artifact's `run_benchmark.py` hash did not match the later current file. I recovered the exact earlier file from Git commit `0ae2704f3f57f8f2b8edaf71562c8057b986e2d0`; its SHA-256 matches the result artifact. The archived analysis script's executable constants and the result JSON record frozen seeds 102--121. Its module-level introductory docstring contains an older 82--101 value; that stale text is preserved in the copy so the recorded script hash remains intact. The paper follows the executable constants and result artifact. This docstring discrepancy should be corrected only in a future versioned experiment.

## Rebuild

From this directory, rebuild the figure and PDF:

```powershell
python generate_figure.py
pdflatex -interaction=nonstopmode -halt-on-error main.tex
bibtex main
pdflatex -interaction=nonstopmode -halt-on-error main.tex
pdflatex -interaction=nonstopmode -halt-on-error main.tex
```

For an analysis rerun, make a fresh copy of the whole `narrowed_detector_study` directory, then run `python reproduction/validation_only_calibration.py` from its root. The script writes the result JSON in `reproduction/`. Python requires NumPy, pandas, scikit-learn, and SciPy; matplotlib is needed only to regenerate the figure. The IEEEtran class is bundled with this draft. The local `latexmk` wrapper currently requires Perl, so the direct commands above avoid that environment dependency.

## Remaining scientific gap

This draft does not add a stronger independent detector baseline or a second workload. It is a modest calibration study, not evidence for production deployment or a high-tier systems contribution. Before external submission, the authors should confirm venue fit, author approval, disclosure requirements, and whether the venue accepts this scope.
