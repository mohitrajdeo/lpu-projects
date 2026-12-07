# Pooled vs. Per-Stream False-Positive Changes Under Threshold Calibration on Public Telemetry

This folder contains all final artifacts, datasets, reproduction scripts, presentation decks, reports, and Kaggle notebook files for the 4-page IEEE paper (`capstone(102).pdf` / `IEEE_Pooled_vs_PerStream_FPR_Telemetry.pdf`).

## Directory Structure
- `paper/` — 4-page IEEE PDF (`IEEE_Pooled_vs_PerStream_FPR_Telemetry.pdf`, `capstone(102).pdf`), LaTeX source (`IEEE_Pooled_vs_PerStream_FPR_Telemetry.tex`), `IEEEtran.cls`, `figures/`, and publication notes.
- `evidence/` — Archived per-stream evaluation JSONs:
  - `microsoft_validation_tail_results.json` (59 Microsoft Cloud Monitoring streams)
  - `nab_validation_tail_results.json` (17 NAB AWS streams)
  - `smd_multivariate_external_eval_results.json` (28 SMD machines)
- `reproduce.py`, `aggregation.py`, `raw_ablations.py` — Offline reproduction scripts generating `series.csv`, `domains.csv`, `threshold_groups.csv`, and `summary.json`.
- `presentation/` — `capstone_presentation.pptx`, `capstone_presentation.html`, and `make_ppt.py`.
- `reports/` — `LPU_Capstone_Project_Report.*`, `Capstone_Work_and_Explanation.*`, `Capstone_12_Week_Progress_Tracker.xlsx`, `project_report.md`, and `team_work_division.md`.
- `kaggle/` — Kaggle dataset metadata (`dataset/dataset-metadata.json`) and notebook (`notebook/pooled-vs-per-stream-fpr-telemetry.ipynb`, `notebook/kernel-metadata.json`).

## Kaggle Links
- **Dataset:** https://www.kaggle.com/datasets/akashchaudhary13321/pooled-vs-per-stream-fpr-telemetry-data
- **Notebook:** https://www.kaggle.com/code/akashchaudhary13321/pooled-vs-per-stream-fpr-telemetry-calibration

## Local Reproduction
```bash
python3 reproduce.py
```
