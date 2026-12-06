# Cloud Telemetry Lab

**Temporal deep learning for cloud telemetry anomaly detection**, with explainable
reconstruction plots and a reproducible controlled-fault experiment.

A PyTorch convolutional autoencoder learns to reconstruct 12 consecutive readings
of CPU, memory, latency and socket count. The dashboard shows what the model sees,
what it reconstructs, which features contribute to error, and how it compares with
Isolation Forest and a constant-window ablation.

```mermaid
flowchart LR
    A[12 chronological readings / 4 features] --> B[Fixed feature scaling]
    B --> C[Conv1d encoder and temporal pooling]
    C --> D[Transposed-convolution decoder]
    D --> E[Reconstruction error]
    E --> F[Validation-calibrated threshold]
    E --> G[Feature error explanation]
    F --> H[Normal / anomaly verdict]
```

## Start

From this folder on the prepared Mac:

```sh
./run_aiops.sh
```

Open **http://127.0.0.1:5001**. See [HOW_TO_RUN.md](HOW_TO_RUN.md) for setup on another
machine, Windows, training, tests, frontend builds, Docker and optional embeddings.

## Guided website demonstration and extended training

The website now opens in **Guided demonstration**, with five chapters: data and
problem, live CNN reference/fault comparison, extended-training evidence, a public
AWS CPU benchmark, and a concise explanation of the DL/ML roles. Speaker notes, full-screen presentation,
chart inspection and JSON evidence exports are included. The other six views remain
available for deeper questions.

Restart with `Restart_Demo.command` after updating to enable
`POST /api/training/predict`, then refresh the page. The training chapter can display
saved measured evidence even when the new live endpoint is unavailable.

The separate extended study trained **18 candidates across three seeds and two
datasets**, using up to 300 epochs per fit (2,352 total epochs in this run). It adds
an adaptive learning-rate schedule and a two-layer GRU candidate. Selection uses
reference-validation MSE only, including the option to retain an original checkpoint.
It does not replace the original seven-model experiment or the paper's frozen results.

```sh
.venv/bin/python src/training_study.py --epochs 300
./ui/build-local.sh
```

Results, per-window scores and selected checkpoints are in
`research/extended_training/`. Three fresh synthetic streams (7,200 readings total)
are evaluated without training on them. These remain realizations of the same
simulator, rather than independently sourced production data. Gains are small and
mixed; read false alerts and balanced accuracy together. See the updated
[demonstration guide](DEMO_GUIDE.md) and [protocol](RESEARCH_PROTOCOL.md).

## Public AWS CPU benchmark

**Guided demonstration → Public AWS benchmark** adds three real AWS CPU recordings
from the Numenta Anomaly Benchmark (NAB), with 12,096 readings and published anomaly
windows. GRU and causal TCN predictors are trained separately for this one-feature
study; Isolation Forest and persistence provide baselines. The original four-feature
models are not evaluated on fabricated extra channels.

The fixed protocol uses 30/10/10/50 chronological train/validation/calibration/test
periods, normal-reference curation from annotations in fitting prefixes, three fit
seeds, and a separate 95% rank threshold. It reports raw point metrics without point
adjustment, event hits and first-alert delays, false alerts, model histories and
checkpoint hashes. This subset does **not** implement the official NAB score.

Public-data results are substantially weaker than the synthetic examples: mean
point F1 is 0.130 for GRU, 0.123 for TCN, 0.116 for Isolation Forest and 0.086 for
persistence. Every method hits every evaluated event window, which is weak evidence
with broad windows and frequent false alerts. Inspect both types of metrics.

```sh
.venv/bin/python src/public_benchmark.py --epochs 200
./ui/build-local.sh
```

Restart the backend after retraining to load the current checkpoints. Live verification
at `POST /api/public-benchmark/predict` reproduces a selected point from the saved
neural model. The imported CSVs, annotations, manifest and MIT notice are in
`data/public_nab/`; measured outputs are in `research/public_benchmark/`. See the
[protocol](RESEARCH_PROTOCOL.md) for the limited scope and reference-label assistance.

## Animated presentation

Double-click `Open_Presentation.command` or open
[presentation/Cloud_Telemetry_Lab_Animated.html](presentation/Cloud_Telemetry_Lab_Animated.html)
in your browser. The self-contained 28-slide deck includes an illustrative generated
cover, authored diagrams, animated measured charts, interactive examples and speaker
notes. It works offline. See [presentation/README.md](presentation/README.md) for
keyboard controls, reading mode and PDF printing.

## IEEE-style research paper

A [five-page paper draft](research_paper/IEEE_Research_Paper.pdf), including references,
is included within the requested six-page maximum. It reports the seven-method study
with original figures, numerical tables and verified references. [Editable Word](research_paper/IEEE_Research_Paper.docx)
and [IEEEtran source](research_paper/paper.tex) are provided. See
[research_paper/README.md](research_paper/README.md) for provenance, compilation notes
and the distinction between an IEEE-style draft and IEEE publication/certification.

## Demonstrate and submit

- [Teacher walkthrough and viva notes](DEMO_GUIDE.md)
- [Measured report](final_report/FINAL_PROJECT_REPORT.html)
- [PDF report](final_report/FINAL_PROJECT_REPORT.pdf)
- [Editable Word report](final_report/FINAL_PROJECT_REPORT.docx)
- [28-slide animated presentation](presentation/Cloud_Telemetry_Lab_Animated.html)
- [Machine-readable results](models/model_metrics.json)
- [Per-window benchmark scores](models/benchmark_predictions.json)

Regenerate reports and slides from results with `python src/generate_report.py`.
Create a portable submission ZIP with `python src/package_submission.py`.

## Live comparison and presenter tour

**Model comparison & tour** runs seven approaches on the same input: GRU, causal
dilated TCN, static autoencoder, Isolation Forest, One-Class SVM, persistence and
fixed validation-scaled fusion. It shows neural forecasts, cross-seed fit variation,
model agreement, saved ROC/PR curves and downloadable comparison evidence.

A guided presenter tour and persistent controls support a clear classroom explanation.
See [MODEL_COMPARISON_GUIDE.md](MODEL_COMPARISON_GUIDE.md). Restart once after updating
to register the new API routes. All features use the same local port.

## Advanced demo lab

The **Advanced demo lab** adds accelerated held-out replay with fresh GRU inference,
controlled injections, an alert timeline with consecutive-window rules, what-if
comparisons, autograd input sensitivity, a distribution-drift monitor and an
investigation JSON export. See [ADVANCED_DEMO_GUIDE.md](ADVANCED_DEMO_GUIDE.md).
These features are teaching tools; they do not execute cloud actions or establish
production reliability. Restart once with `Restart_Demo.command` to enable the new routes.

## Research extension

The **Research study** tab adds a causal GRU next-step predictor, an independently
trained static autoencoder, Isolation Forest and a previous-reading baseline.
It uses separate training, model-validation, threshold-calibration and test periods,
three training seeds, source-family bootstrap intervals, and a controlled test that
changes temporal order while preserving all multivariate points.

Two datasets are reported separately: the original unlabelled educational CSV and
an explicitly generated coupled-autoregressive dataset with known temporal dependence.
Order changes in the original CSV are sensitivity probes, not labelled incidents.

```sh
.venv/bin/python src/research_suite.py --seeds 7 42 2026 --epochs 100
.venv/bin/python src/generate_report.py
```

The original CNN demonstration remains available. The new live GRU endpoint is
`POST /api/research/predict`. Restart the backend once after updating to enable it;
`Restart_Demo.command` performs the guarded restart on macOS.

- [Full research results](research/results.json)
- [Research methodology](RESEARCH_PROTOCOL.md)
- [Generated contextual dataset](research/controlled_dynamics.csv)

## Evidence and boundaries

The neural model and training are real. The CSV is unlabelled and its collection
provenance is not provided. Evaluation uses explicitly injected faults in held-out
reference windows; it does not establish production incident accuracy. Related
variants are correlated, and the test reference sample is small.

The ablation may outperform temporal inference. The results and report disclose
this; the benchmark does not prove an advantage from temporal context.

Runbook retrieval is a supporting feature. Kernel events are simulated, diagnostic
text is rule-based, and remediation is dry-run only. No recovery time is measured.
Archived pre-review artifacts are retained in `legacy` folders and excluded from
the portable submission.
