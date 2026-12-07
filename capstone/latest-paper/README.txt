Workshop manuscript and reproducible analysis

Read manuscript.pdf (single-column reading edition). main.tex contains the
IEEE source and both figure panels with inline data. Upload the project and
select main.tex to compile using a LaTeX installation with IEEEtran and
PGFPlots. The local reading edition was generated separately.

Offline reproduction of all new empirical comparisons
  python3 reproduce.py
Run in this folder using Python 3.8 or newer. This prints unrounded macro and
pooled rates and writes summary.json, series.csv, domains.csv and
threshold_groups.csv. It verifies the plotted values against the regenerated
series. The three original count artifacts include data revisions and provenance.
To check the inputs on macOS run: shasum -a 256 -c evidence.sha256

Reusable diagnostic
  from aggregation import compare
  stats = compare([("stream A", 100, 7, 10), ("stream B", 500, 80, 60)])
The four fields are ID, common eligible exposure, baseline count, candidate
count. Check matched observations before using aggregate data. The library
rejects duplicate IDs and zero or impossible exposures. For an unlabelled
window complement, interpret results as alert activity.

Optional raw-data arms (no empirical outputs included)
  python3 raw_ablations.py /path/to/cloud-monitoring-dataset/data
Requires NumPy, pandas and scikit-learn, plus the original CSVs with hashes
matching the snapshot. The command writes raw_results.csv, raw_summary.json,
and a PGFPlots window_curve.tex. Read PROTOCOL.txt before interpreting the
comparisons. The runner was exercised on generated fixture data only.

Input provenance
The three count artifacts come from mohitrajdeo/lpu-projects, revision
d57356b12bb8c989f14bb8a80d0aa0edb5a151bb, directory
capstone/paper/narrowed_detector_study/reproduction.
Microsoft source: https://github.com/microsoft/cloud-monitoring-dataset
NAB source: https://github.com/numenta/NAB
SMD source: https://github.com/NetManAIOps/OmniAnomaly

Supplement
supplement/earlier_broad_study.pdf preserves the detailed AIOps, RCAEval,
Kubernetes and synthetic analyses as background. episode_budget.py and its
saved validation and test outputs belong to the earlier synthetic experiment.
They are separate from the workshop manuscript's empirical results.

Registration, archival publication and an independent cold read are pending.
