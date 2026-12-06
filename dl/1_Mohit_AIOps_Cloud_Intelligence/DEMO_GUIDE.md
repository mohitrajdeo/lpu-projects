# Teacher demonstration and viva notes

## Recommended five-chapter demonstration

Open http://127.0.0.1:5001 after restarting with `Restart_Demo.command`, then press
Command+Shift+R. Start in **Guided demonstration**. Use **Show speaker notes** if
needed and **Present full screen** for a classroom display.

1. **The problem — about 45 seconds.** Explain the four telemetry features and
   why sequences matter. Distinguish the 1,500-row unlabelled CSV from the
   6,000-row synthetic dynamics dataset. The new 7,200 generated observations
   are evaluation-only replication streams.
2. **Live experiment — about 90 seconds.** Run the memory-leak comparison. The
   gray line is the unchanged reference, blue is the injected fault, and the
   dashed amber line is the CNN reconstruction. Compare the two error/threshold
   ratios. Change the scenario, select a relevant feature, and rerun. Explain
   that error attribution is not proof of root cause. Export the actual evidence.
3. **Training evidence — about two minutes.** Show both evaluation options,
   three-seed means and variation, and false alerts. Inspect a selected checkpoint
   and its loss curve. On the CSV, the two-layer GRU wins validation selection
   for all three seeds. On synthetic dynamics, original GRUs are retained for
   seeds 7 and 42; the extended GRU is selected for seed 2026. This is deliberate:
   extra training does not automatically justify replacing an existing model.
   Choose a saved example and run the selected checkpoint live. Add memory
   pressure to the final six readings, rerun, and compare the forecast and ratio.
4. **Public AWS benchmark — about two minutes.** Explain that these are three
   public CPU-only recordings with NAB annotation windows. Compare raw F1 and
   false-alert rates across all methods before opening a specific series. Select
   a timestamp, jump to an annotated window, inspect the CPU/forecast and score
   plots, then verify a neural prediction with fresh checkpoint inference. A high
   event hit rate does not mean every labelled point was correctly detected.
5. **Explain the result — about 45 seconds.** Describe learnable neural weights,
   ML baselines, and the surrounding application separately. Open the seven-model
   comparison or streaming/drift lab only when the teacher asks for depth.

### How to explain the public-data result

The new public benchmark trained 18 neural fits (GRU and TCN × three series ×
three seeds), for 1,558 epochs in total. Its original AWS observations and published
NAB windows are separate from the controlled-fault experiment. Prefix annotations
remove abnormal reference windows before training/validation/calibration; no final
test labels choose weights or thresholds. This reference selection uses labels and
must be disclosed.

Mean raw point F1 across the three series and three seeds is 0.130 for GRU, 0.123
for TCN, 0.116 for Isolation Forest, and 0.086 for persistence. Mean false-alert
rates outside published windows are about 18.57%, 20.10%, 17.93% and 4.51%,
respectively. All four methods alert somewhere inside each evaluated window.

Do not present the 100% event hit rate as high accuracy. Broad windows make a
single hit easy: independent 5% random alarms would hit a 201-point window with
probability about 99.997%. This calculation is illustrative, not a measured score.
The point-level errors and alert burden show that the detectors need further work.

A defensible explanation is: “My synthetic benchmark demonstrates the mechanics,
but the public-data benchmark exposes generalization and alert-calibration limits.
I report the negative results instead of choosing a threshold on the final test
labels. This is why real-data evaluation improves the research quality without
immediately improving the model’s accuracy.”

### What the additional training established

18 new fits ran for 2,352 epochs in total, with a 300-epoch budget, early stopping
and adaptive learning rates. On fresh generated evaluation streams, selected
checkpoints averaged 80.44% balanced accuracy versus 80.28% for the original GRU;
reference false alerts averaged 7.44% versus 7.61%. These small differences are
not a demonstrated statistically significant gain.

The reused CSV benchmark shows a tradeoff: selected checkpoints improve mean F1
from 0.919 to 0.925, while balanced accuracy falls from 84.80% to 84.56% and reference
false alerts rise from 19.61% to 21.57%. Do not call this an across-the-board upgrade.
Lower validation prediction loss is not the same objective as better detection.

**If asked what is still missing:** broader independently sourced multivariate
incidents, more diverse environments, and prospective evaluation. The new public
benchmark covers only three one-feature recordings with published annotations. This is a reproducible,
advanced educational prototype; a production-readiness claim is not supported.

The PDF paper and original slide deck describe the earlier frozen seven-method
study. Present the new training chapter as a separate extension rather than
silently attributing its results to that paper.


## A five-minute demonstration

1. Start `python src/service.py` using the project's virtual environment. Open
   http://127.0.0.1:5001. Explain the problem: unusual sequences of CPU, memory,
   latency and socket activity can indicate incidents in a cloud application.
2. Show **Reference baseline**. Explain that the blue line is actual input and the
   dashed line is the neural network's reconstruction. A normal verdict means
   error is below the validation threshold, not a guarantee of system health.
3. Choose **Gradual memory leak**. Select memory in the plot. Point to sample 7,
   where the controlled fault begins, then show the error-to-threshold ratio.
4. Reduce fault strength and rerun. Explain that weaker faults are harder and
   inspect CPU, memory, latency and sockets individually. Feature error tells us
   what failed to reconstruct, not the underlying cause.
5. Open **Experiment results**. Show chronological splits, the learning curve,
   the confusion matrix numbers in the downloaded JSON, baseline comparisons,
   and limitations. Acknowledge if an ablation matches the temporal model.
6. If time permits, use **Operations assistant** to retrieve a runbook. State that
   retrieval is a supporting feature and recommended commands are dry-run only.

## What makes this deep learning?

The PyTorch encoder has learned convolution weights. Its representation is reduced
from 4×12 inputs to 8×6 latent activations and then decoded to 4×12 values. The
latent representation is not smaller by element count; feature transformation and
temporal pooling create the representation. Training minimizes mean squared
reconstruction error using backpropagation and AdamW. The model has 1,148 trainable
parameters. A small neural model is appropriate for this small dataset.

## Questions to be ready for

**Why an autoencoder?** Training uses assumed-normal reference behavior without
requiring incident labels. The model learns reconstruction rather than incident
classes. Evaluation labels are known only because faults were deliberately injected.

**Why a temporal CNN?** Convolution operates across adjacent samples and can use
local temporal context. This architecture permits temporal learning. It does not
prove an advantage over static models; that requires harder temporal benchmarks.

**How is leakage prevented?** Split rows chronologically first. Build windows within
each partition, learn reference bounds on training only, choose the checkpoint and
threshold on validation, and evaluate faults only on held-out test references.

**What does the threshold mean?** It is the 99th percentile of validation reference
window errors. It is a decision rule, not a 99% probability of health or an assurance
of 1% false alarms on future data. There are few validation/test reference windows.

**Is the dataset real?** Its collection provenance is not supplied. Treat it as an
unlabelled educational telemetry CSV; do not claim it comes from production.

**What is the strongest result?** Read the actual comparison table. Report precision,
recall, reference false alerts and fault strength alongside F1. The benchmark has
many more injected faults than reference windows, which affects precision and F1.

**What if the static ablation matches the CNN?** Say so. Large amplitude faults may
be detectable without temporal context. The result motivates temporal-only anomaly
benchmarks and a separately trained static neural baseline as future work.

**Does it fix a cloud service?** No. It recommends a runbook. Nothing is executed,
no recovery is verified and no recovery time is measured.

**Are eBPF and an LLM running?** No. Kernel examples are simulated and diagnostic
text is generated by explicit rules. The neural autoencoder is real PyTorch inference.

## Next research steps

Evaluate an independently sourced, labelled telemetry dataset; use several independent
runs and larger test reference sets; add a separately trained static autoencoder;
include faults that change temporal order without changing marginal values; and
study calibration drift. These would support stronger generalization claims.

## Demonstrating the research extension

1. Open **Research study**. Explain that it is a separate experiment with a fourth
   partition reserved for threshold calibration.
2. Show the three training seeds and compare the GRU, independently trained static
   AE, Isolation Forest and the no-learning persistence predictor.
3. Select **Generated temporal dynamics (synthetic)**. Explain its known temporal
   dependence and show the order test: unchanged point values, changed sequence.
4. Show that static methods have essentially zero score change under whole-point
   reordering. Compare their contextual recall with both temporal methods.
5. Inspect actual versus next-step GRU forecasts. Each target prediction has access
   only to preceding readings. Then click **Run live GRU inference** to run the
   saved checkpoint on the backend rather than only showing an exported plot.
6. Return to the original CSV and explain why its order probe is not included in
   labelled accuracy. Show seed variability and cluster intervals before drawing
   conclusions.

A concise explanation: “I added a causal forecasting model and independent static
controls, separated validation from calibration, and tested order sensitivity while
preserving point values. I report three-seed stability and source-family bootstrap
intervals. The contextual dataset is synthetic, so the results establish a controlled
experiment rather than production generalization.”

**Why a GRU?** Its reset and update gates learn how to retain or revise a hidden
state while reading the sequence. Here it learns next-step prediction, so a large
forecast error can indicate that the next reading broke the learned pattern. The
16-unit network is small enough for this dataset and CPU demonstration.

**Is this a novel neural architecture?** No. The contribution is the implemented
telemetry experiment, independent controls, explainable demonstration and careful
evaluation—not inventing GRUs or autoencoders.

**Does the GRU beat every baseline?** No claim of that kind is justified. Read the
per-scenario results: the simple persistence predictor also detects reordering and
can have higher contextual recall. The GRU's overall balanced accuracy is a different
aggregate. Report both, including false alerts and uncertainty.


## Additional advanced features

Use [ADVANCED_DEMO_GUIDE.md](ADVANCED_DEMO_GUIDE.md) for a demonstration of the new
replay, controlled injections, alert timeline, what-if analysis, autograd sensitivity,
distribution drift and investigation export. These are operational teaching tools
around the trained model; they do not add new accuracy or production-readiness claims.


## Explaining the expanded model comparison

Use [MODEL_COMPARISON_GUIDE.md](MODEL_COMPARISON_GUIDE.md) and the guided tour in the
dashboard to compare seven methods. The independent TCN adds a second causal neural
architecture; One-Class SVM adds a traditional kernel model. Explain why a fixed
fusion can fail, why correlated votes are not probability, and why a seed range is
not a calibrated confidence band. Show saved ROC/PR curves as descriptive evaluation
rather than selecting a threshold on the test set.
