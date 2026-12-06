# Temporal Deep Learning for Cloud Telemetry — v3

This university prototype learns usual telemetry patterns with a PyTorch temporal
CNN autoencoder. It compares reconstruction error with a validation-calibrated
threshold and explains the feature errors. Isolation Forest and runbook retrieval
are supporting features. No commands are executed, kernel events are simulated,
and diagnostic reports use rules rather than an LLM.

## Run the prepared demonstration

From this project folder on macOS/Linux:

```sh
source .venv/bin/activate
python src/service.py
```

Open **http://127.0.0.1:5001**. The compiled dashboard and trained models are included.
The API reference is at `/docs`. Use `127.0.0.1`; the default server binds locally.

On Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
python src/service.py
```

`run_aiops.ps1` also launches the service relative to its own location.

## If the page shows “Not Found” or “API unavailable”

On macOS, double-click **Restart_Demo.command** in this project folder. It verifies
the existing server belongs to this folder, restarts it, checks real inference,
and opens the browser after the new API is ready. Keep its Terminal window open.

An already-running Python process keeps the old API in memory even when files on
disk change. It can serve the updated compiled frontend while missing its new routes.

1. In the Terminal that started the previous server, press **Ctrl+C**.
2. From this project folder, run `./run_aiops.sh` on macOS/Linux, or
   `./run_aiops.ps1` in Windows PowerShell.
3. Open **http://127.0.0.1:5001** and refresh the page.

The launcher now reloads Python source changes automatically. `/health` should
include `"version": "3.0.0"`; `/api/experiment` and `/api/demo` must return JSON.
Use the backend address above rather than opening `ui/dist/index.html` directly.

## Install on another machine

Python 3.9–3.12 is supported by the pinned core packages. Python 3.11 is the Docker
runtime. The tested environment snapshot is in `environment-tested.txt`.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python src/service.py
```

On Windows, create the environment with `py -m venv .venv` and use the PowerShell
activation command above. First-time installation requires internet access.
Saved scikit-learn models should be loaded with the pinned scikit-learn version.
Only load model files from trusted sources.

## Reproduce the experiment

```sh
python src/train_models.py --epochs 200 --seed 42
python src/generate_report.py
python -m pytest -q
```

Training intentionally replaces the current model and metrics files. Original
pre-review models are preserved in `models/legacy/`. To keep a candidate separate:

```sh
python src/train_models.py --output-dir /tmp/aiops-candidate
```

The pipeline uses the first 60% of CSV rows for training, the next 20% for validation,
and the last 20% for testing. Window creation happens within each partition. It
rejects complete windows containing time gaps or points outside reference bounds
learned from the training period. No outlier rows are deleted and stitched together.
The validation set selects the best checkpoint and calibrates each method's threshold
at its 99th score percentile. The test set selects neither weights nor thresholds.

The CSV has **1,500 unlabelled rows**. The benchmark injects four known fault types
at five strengths into held-out reference windows. Its labels describe those
injections, not independently verified real incidents. Reference health is assumed
by a training-derived filter. Related variants share source windows and are not
independent observations. Read limitations in `models/model_metrics.json`.

Generated outputs:

- `models/temporal_autoencoder_v2.pt`: weights, normalization, threshold, provenance.
- `models/telemetry_anomaly_detector.pkl`: supporting Isolation Forest model.
- `models/model_metrics.json`: splits, learning curves, metrics, limitations, versions.
- `models/benchmark_predictions.json`: per-window labels, scenarios and scores.
- `final_report/FINAL_PROJECT_REPORT.{html,docx,pdf}`: regenerated factual reports.
- `presentation/index.html`: 28-slide animated results presentation (with research extension).

## Rebuild the dashboard

```sh
cd ui
npm ci
npm run build
```

For development, `npm run dev` starts Vite on port 3001 and proxies API requests to
port 5001. Start the backend separately. If your system Node points to an embedded
Electron runtime, use a normal Node.js installation; native Rollup modules may fail
code-signature validation in embedded runtimes.

The current compiled bundle was produced with the installed esbuild binary because
this review environment's embedded Node rejected Rollup. `ui/build-local.sh` repeats
that build on this Mac. Normal Vite builds remain the cross-platform default.

## Docker

```sh
docker build -t cloud-telemetry-lab .
docker run --rm -p 127.0.0.1:5001:5001 cloud-telemetry-lab
```

Build the frontend first if you change UI source. The image uses all core requirements
and a non-root application user. Docker execution was not validated in the review
sandbox.

## Optional dense runbook retrieval

The offline default is TF-IDF over six runbooks. To enable dense embeddings:

```sh
python -m pip install -r requirements-dense.txt
AIOPS_RAG_BACKEND=dense python src/service.py
```

The first run may download `all-MiniLM-L6-v2`. If loading fails, the system falls back
to TF-IDF and reports the backend. Similarity scores are not calibrated confidence.

## API

| Endpoint | Purpose |
|---|---|
| `GET /health` | Actual loaded model state and simulation modes |
| `GET /api/experiment` | Measured results and methodology |
| `GET /api/demo?scenario=memory_leak&strength=1` | Held-out reference plus controlled fault |
| `POST /api/v2/telemetry/temporal-anomaly` | Exactly 12 chronological samples |
| `POST /api/aiops/telemetry` | Single-sample ML and runbook analysis |
| `GET /api/aiops/live-host` | CPU/RAM sampling, estimated latency, socket source |
| `GET /api/v2/telemetry/ebpf-stream` | Explicitly simulated kernel events |
| `GET /metrics` | Model availability metrics |

Each sample contains `cpu`, `memory`, `latency`, and `sockets`. CPU and RAM must be
between 0 and 100. All values must be finite and nonnegative. Temporal clients must
provide 12 samples in chronological order with the same cadence used in training;
the endpoint has no timestamps and therefore cannot verify a client's cadence.

## Known limits

This is a local teaching prototype. It does not establish production reliability,
real-world detection accuracy, causality, automatic recovery, measured MTTR or
millisecond streaming detection. Source readings are five minutes apart. The API
has no authentication and should stay bound locally for the classroom demonstration.
Original reports with unsupported claims are archived under `final_report/legacy`;
use only the regenerated v3 report and slides for submission.


## Research study extension

```sh
python src/research_suite.py --seeds 7 42 2026 --epochs 100
python src/generate_report.py
```

This creates six dataset/seed runs (two datasets × three seeds), each independently
training GRU, causal TCN and static AE, plus Isolation Forest, One-Class SVM,
persistence and fixed score-fusion controls. Original CNN weights are not replaced.
Research checkpoints, per-window predictions, source data and the aggregate report
are saved under `research/`. `ui/public/assets/research-results.json` is copied into
production assets by Vite; the local build fallback also preserves it.

Use **Research study** to inspect separate calibration data, seed stability,
source-family intervals, temporal order probes and saved forecasts. Its **Run live
GRU inference** button calls `POST /api/research/predict`. Restart the backend once
after this update to register that route. Saved research results require only a
browser refresh because the existing static asset mount can serve them.

Live request body: `window` (12 telemetry samples), `dataset` (`csv_reference` or
`controlled_dynamics`), and `seed` (a trained nonnegative seed). The endpoint returns
actual readings, next-step predictions, MSE, a saved calibration threshold and feature
errors. Models are cached for inference; restart after retraining the same checkpoints.

For a candidate experiment without replacing published results:

```sh
python src/research_suite.py --output-dir /tmp/aiops-research-candidate
```

Read RESEARCH_PROTOCOL.md before interpreting the statistics. Generated contextual
faults do not establish generalization to real production incidents.


## Advanced demo lab

Restart the backend after this update, refresh the dashboard and choose **Advanced
demo lab**. All tools use port 5001. See ADVANCED_DEMO_GUIDE.md for the teacher walkthrough.

- `GET /api/lab/bootstrap?dataset=controlled_dynamics&seed=7` returns 96 held-out
  source readings, cadence, model normalization, threshold and the illustrative alert policy.
- `POST /api/lab/analyze` accepts the research prediction fields (`window`, `dataset`,
  `seed`), plus an optional `recent` batch of at most 120 readings and `explain` boolean.
  It computes live GRU inference, drift diagnostics and optional autograd sensitivity.

Replay, alert state and edits belong to each browser session; the backend does not
share a global incident buffer among clients. Replay requests are serial, and pausing
aborts a pending replay request before another window is committed. Reset starts a
new local replay. Models are not retrained, source files are not edited and no process
or cloud service is modified.

Drift requires at least 30 recent readings and uses an illustrative PSI cutoff.
The what-if gradient includes both predictor inputs and targets. These diagnostics
are not calibrated confidence, causal proof, or evidence of successful remediation.


## Expanded DL, ML and presenter comparison

The research suite now trains a causal dilated TCN independently of the GRU/static
AE and fits a One-Class SVM in addition to Isolation Forest. Fixed validation-scaled
score fusion and persistence bring the comparison to seven methods. Saved ROC and
precision-recall curves describe test scores; thresholds remain calibration-derived.
See MODEL_COMPARISON_GUIDE.md for the complete methodology and presenter sequence.

`GET /api/arena/window` returns a controlled reference/fault example. `POST
/api/arena/compare` runs all seven saved methods plus recorded GRU seed forecasts.
The new **Model comparison & tour** tab requires a backend restart after updating.
Research artifact JSON and fitted classical bundles are included in the submission
and Docker image. The original CNN demo, replay lab and runbook assistant remain
separate, usable views.


## Animated classroom presentation

Open `presentation/Cloud_Telemetry_Lab_Animated.html` or double-click
`Open_Presentation.command` on the prepared Mac. The 28-slide self-contained HTML
presentation works without internet or a backend. Arrow keys navigate, N shows notes,
F enters fullscreen, A toggles auto-play and R enters reading mode. Device reduced
motion is respected. Print / PDF exports static pages through the browser.

Run `python src/build_presentation.py` to refresh saved examples from the current
checkpoints. `python src/generate_report.py` now calls this builder, so regenerating
reports preserves the animated deck. See presentation/README.md and
presentation/speaker_notes.html for the full controls and speaking guidance.
