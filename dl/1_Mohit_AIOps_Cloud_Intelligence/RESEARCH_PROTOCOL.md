# Research extension protocol

This extension asks whether temporal context helps detect controlled telemetry
faults. It strengthens the original classroom demonstration without replacing its
CNN checkpoint or presenting synthetic data as production measurements.

## Models

- **GRU forecaster:** four inputs, 16 recurrent units, four next-step outputs. It
  predicts samples 2–12 using samples before each target. Its error averages all
  11 predictions and four normalized features. It has 1,124 parameters.
- **Independent static autoencoder:** 4→16→2→16→4 MLP, 230 parameters, trained from
  its own initialization. It reconstructs each point and averages its errors over
  the window. It never receives temporal context.
- **Isolation Forest:** 150 trees, trained on reference points. Its window score
  averages point outlier scores. This differs from the max aggregation used in
  the original v3 benchmark; do not compare their scores directly.
- **Persistence:** predict the next reading equals the previous reading. It has
  no learned weights. A neural forecaster should be compared with a simple rule.

The methods are not parameter-matched. Static AE and GRU use different objectives;
loss magnitude alone is not a comparison of detection quality.

## Data and partitions

Each dataset is split by row into 60% training, 15% model validation, 10% calibration,
and 15% test. No window crosses a boundary. Every accepted window has 12 consecutive
readings at five-minute intervals. Training windows use stride four; other windows
use stride twelve. Adjacent windows can still be statistically dependent.

All methods share training-only mean/std normalization. Only validation selects
neural checkpoints and early stopping. Thresholds are set on the separate calibration
partition. Labels and scores from test faults select neither weights nor thresholds.

The original CSV is unlabelled. Training median ± six scaled MAD defines assumed
reference bounds; entire unsuitable windows are rejected without stitching rows.
The original study's three-way split and thresholds are retained separately.

The second dataset is **explicitly synthetic**: 6,000 readings from a stable coupled
linear autoregressive process with Gaussian innovations (std 0.23) and generator
seed 31415, after discarding 200 warmup readings. Its source is the generator in
`src/research_suite.py`, not a cloud monitoring provider. The full generated CSV
and its hash are included.

## Controlled faults and the temporal test

CPU spikes and memory drift are injected at half and full strengths, relative to
training feature standard deviations. They start at sample seven. The original
reference window is also evaluated, so class counts are reported explicitly.

For the temporal test, the final six **whole multivariate points** are reordered
into alternating low/high CPU order. All values and within-point relationships are
preserved. Static point models with mean aggregation are mathematically invariant
apart from floating-point rounding; the tests verify this property.

On the CSV, this transformation is only an **unlabelled order-sensitivity probe**.
It is excluded from labelled fault accuracy because unknown normal dynamics cannot
justify labelling every permutation an incident.

On the generated coupled dynamics, it is an explicitly controlled contextual
perturbation. This tests sensitivity to violations of a known synthetic process.
It does not prove the same behavior occurs in production, and a simple persistence
predictor can also be sensitive to order.

## Calibration and uncertainty

Threshold rank is `ceil((n + 1) * 0.9)` among sorted calibration reference scores.
There must be enough reference windows to realize that finite-sample rank. Alerts
use strict `score > threshold`. The nominal alert budget is 10%, not a claim that
future telemetry will have exactly 10% false alarms.

An exchangeability argument would be required for a distribution-free calibration
guarantee. Chronological, dependent telemetry and possible distribution shift do
not establish that condition, so no such guarantee is claimed here.

Seeds 7, 42 and 2026 vary initialization, minibatch order and forest randomness on
fixed datasets and partitions. Mean and sample standard deviation across seeds
measure training stability; the seed runs are not independent test datasets.

Within each fitted run, 400 bootstrap resamples draw entire source reference
families, keeping their injected variants together. Reported intervals are the
2.5th and 97.5th percentiles of F1 and balanced accuracy. They are descriptive,
conditional on the fitted run. Adjacent families can remain dependent. Do not
interpret overlapping or separated intervals as a formal hypothesis test.

## Reproduce and inspect

```sh
.venv/bin/python src/research_suite.py --seeds 7 42 2026 --epochs 100
.venv/bin/python src/generate_report.py
.venv/bin/python -m pytest -q
```

The original CNN experiment is unchanged. The extension saves six neural checkpoint
bundles (GRU, causal TCN and independently trained static AE), six complete prediction exports,
a generated CSV and `research/results.json`. Dataset hashes and runtime versions
are recorded. Saved examples use the first fixed scenario window rather than a
window selected for an impressive test outcome.

The dashboard's Research study tab shows saved measured outputs. Its separate live
inference button runs the selected GRU on the backend using cached saved weights;
it is explicitly labelled as live inference. Restart the backend after retraining.

## Remaining research gaps

Use independently sourced labelled telemetry, more datasets and temporal regimes,
larger calibration/reference samples, repeated time-based splits, stronger neural
baselines and capacity-matched ablations. These are still needed before claiming
production reliability, general temporal superiority, or a novel research method.


## Expanded seven-method study

The same four-way partitions and test fault definitions now include an independent
causal dilated TCN, RBF One-Class SVM and fixed validation-scaled fusion. This extends
the model set without redefining labels or choosing weights from test results.
TCN training follows the same validation/early-stopping procedure. Model parameter
counts differ, so no capacity-matched superiority claim is made.

SVM uses a deterministic maximum 2,000 training-point budget, kernel RBF, gamma=scale
and nu=0.05. Fusion uses GRU, TCN, IF and SVM; validation median and 90th-percentile
width normalize evidence before median aggregation. A separate calibration period
sets the fusion threshold. ROC/PR curves are descriptive test artifacts and never
select deployed thresholds. See MODEL_COMPARISON_GUIDE.md for full score definitions.


## Separately versioned extended-training study

`src/training_study.py` fits GRU, causal TCN, and two-layer GRU candidates with
AdamW (initial lr 0.001, weight decay 0.001), gradient norm clipping at 1,
ReduceLROnPlateau (factor 0.5, patience 10, lr floor 0.00001), and early stopping
(patience 40). The maximum budget is 300 epochs per fit. Three seeds on each of
two datasets produce 18 new fits. This run executed 2,352 epochs in 102.8 seconds
on the prepared CPU environment; runtime is environment dependent.

Training partitions and train-only normalizers match the original study. For each
seed, the minimum reference-validation MSE selects among the two original neural
checkpoints and three new fits. Selection occurs before calibration and test
scoring. The original checkpoint is retained if it has the lowest validation loss.
The selected architecture need not be the same across seeds. Separate reference
calibration uses the original finite-rank nominal alpha 0.1 rule.

Original test comparisons are explicitly retrospective/exploratory because they
have been inspected before. To add independent generated realizations, fixed
seeds 137, 2718 and 9001 each generate 2,400 observations. All three fresh streams
are evaluation-only, with no normalization fitting or threshold recalibration.
Their normal windows and controlled fault variants produce 3,600 evaluation
windows. They use the same generator and templates, so they are not independent
real-world domains. Source variants remain correlated.

The report includes every candidate, history, restored best epoch, parameter
count, threshold, confusion matrix, score-file hash, and per-seed selection.
Standard deviations describe training-seed variability, not confidence intervals.
No significance claim is made for the small observed differences. The live endpoint
`POST /api/training/predict` runs the selected saved model and is tested against
its exported forecasts. The full original research report remains byte-for-byte
unchanged, preserving the paper's frozen snapshot and original live ensemble.

References informing this extension:

- [PyTorch ReduceLROnPlateau](https://docs.pytorch.org/docs/stable/generated/torch.optim.lr_scheduler.ReduceLROnPlateau.html)
- [scikit-learn model evaluation and selection](https://scikit-learn.org/stable/modules/cross_validation.html)
- [TSB-AD benchmark](https://proceedings.neurips.cc/paper_files/paper/2024/file/c3f3c690b7a99fba16d0efd35cb83b2c-Paper-Datasets_and_Benchmarks_Track.pdf)


## Public-data extension: fixed three-series NAB AWS CPU subset

Sources are the official Numenta/NAB repository: the CPU series ending in
`24ae8d`, `53ea38`, and `5f5533`, and their entries in `labels/combined_windows.json`.
The fixed selection is a small CPU subset, not the complete NAB corpus. Each
recording has 4,032 original readings at five-minute intervals. The files and
annotations are vendored with their source URLs, retrieval record, normalized-file
SHA-256 hashes and upstream MIT notice under `data/public_nab/`. Every numbered
source row was collected; missing rows were not interpolated. Local files normalize
line endings; their hashes are not claimed to be original HTTP-response byte hashes.

The benchmark is **univariate**. Separate one-input GRU and causal residual TCN
networks learn next-step CPU prediction. The four-feature classroom and research
models are not reused with invented input channels. Training seeds are 7, 42, 2026;
GRU has 16 hidden units; TCN has 16 channels and causal dilations 1, 2, 4. Fixed
baselines are a 150-tree Isolation Forest on current CPU and previous-value error.

Each recording is divided chronologically into 30% train, 10% model validation,
10% threshold calibration and 50% final evaluation. No window crosses a partition.
The first 12 readings within each period are context warm-up. Windows contain
12 prediction inputs and the next observed target. The final test has 2,004 scored
points per series. Published windows use inclusive timestamp endpoints. Prefix
windows touching any annotation are excluded from train, validation and calibration,
so reference curation is label-assisted. Test labels never filter scored targets or
select parameters. Training uses stride 4; omitted training targets and annotation
exclusions are reported separately.

Train-only reference windows determine mean and standard deviation. AdamW starts
at lr 0.001, weight decay 0.001; gradient norm is clipped at 1. A validation-based
ReduceLROnPlateau schedule uses patience 8, factor 0.5 and lr floor 0.00001; early
stopping uses patience 30 and a 200-epoch maximum. Training loss averages all
next-step sequence positions. The minimum clean-validation final-point prediction
MSE selects the restored epoch. These objectives are related but not identical.

The separate clean calibration partition sets each method's threshold at rank
ceil((n+1)*0.95), with a 1e-12 numerical floor for degenerate zero-error scores.
Neural scores are standardized squared one-step error, IF uses negative score_samples,
and persistence uses standardized squared first differences. Test labels do not tune
thresholds. Dependence and distribution shift mean the nominal 5% alert budget is
not a guarantee; the observed alert burden is explicitly reported.

Evaluation uses **raw point-wise** precision, recall, F1, false-positive rate, ROC
AUC and average precision. No point adjustment expands predictions after one event
hit. Separate event detection reports any raw alert within an evaluated published
window, along with first-alert delay from that window's start. It does not establish
true incident onset. This is not the official NAB scoring function. UI tables show
macro means across three series and three training seeds, not independent-sample
confidence intervals. Broad windows can make any-hit event recall misleading; the
UI includes an illustrative independent-random-alert calculation to explain why.

The study trained 18 neural fits over 1,558 epochs in this recorded run. Its low raw
point F1 and substantial false-alert burden are retained. Checkpoints, histories,
per-point scores, forecast outputs and hashes make each result auditable. Live
verification via `POST /api/public-benchmark/predict` excludes the current target
from its inputs and is checked against the recorded point. The original paper,
seven-method report and four-feature checkpoints remain unchanged.

Sources: [official data description](https://github.com/numenta/NAB/blob/master/data/README.md),
[official windows](https://github.com/numenta/NAB/blob/master/labels/combined_windows.json),
and [benchmark paper](https://arxiv.org/abs/1510.03336).
