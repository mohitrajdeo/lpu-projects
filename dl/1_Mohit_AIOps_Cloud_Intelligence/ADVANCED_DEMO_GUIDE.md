# Advanced demo lab: classroom walkthrough

Restart with `Restart_Demo.command` after updating, refresh http://127.0.0.1:5001,
and select **Advanced demo lab**. No additional service or port is needed.

## Replay and incident timeline

Use the default generated dynamics source. Click **Play replay** and watch the moving
GRU score. Each frame consumes one held-out source reading, keeps the latest 12
readings for prediction, and computes real backend inference. The replay is accelerated:
one source reading represents five minutes, not 700 milliseconds of real telemetry.
Network/inference time is added to the playback interval.

While playing, choose **Memory +25 percentage points** or another injection. This
edits subsequent input readings; it never creates load, modifies a process, or changes
your computer. The original source file is never edited. The incident timeline records
policy transitions after model scores cross the displayed consecutive-window rules.

Choose **No added fault** to stop injecting. Already edited values remain in the
sliding window until they age out. An alert clears only if three consecutive window
ratios fall below 0.8; clearance is not guaranteed. **Pause**, **Step one reading**,
and **Reset replay** let you explain each step.

The illustrative alert policy opens after two consecutive scores above threshold
(ratio >1) and clears after three below 0.8. It is not a calibrated incident detector.
Normal/no-injection readings can still produce false alerts. Alert clearance is
not a measured service recovery, and no MTTR is claimed.

## What-if analysis and gradient sensitivity

Pause the replay, choose memory, enter a positive adjustment such as 20, and click
**Compare original and edited inputs**. Two new backend inferences score the unchanged
window and a copy with the final six readings adjusted. Valid physical/API bounds
clip the edits; the requested delta can exceed the applied change. Compare scores,
verdicts and actual-versus-predicted plots. The replay buffer remains unchanged.

The feature sensitivity table uses autograd: it differentiates the normalized window
prediction-MSE score with respect to standardized telemetry, including target readings.
Absolute gradients are averaged per feature and normalized into shares. Earlier
readings can affect subsequent forecasts because the GRU carries a causal hidden state.

These are local score derivatives, not a calibrated explanation of fault probability,
proof of root cause, or an intervention on a real service. Reducing a score by editing
data does not establish that the original problem is repaired. A gradient can also
change when you move to another window.

## Data distribution drift

After 30 readings, the drift monitor compares the replay buffer with training-period
reference rows. It uses Population Stability Index over training-quantile histogram
bins, with half-count smoothing. A PSI of 0.2 is an illustrative warning threshold,
not a calibrated significance test or guaranteed operating point. It also shows
standardized mean shifts for interpretability.

Drift and anomalies answer different questions: distribution drift describes a batch
of incoming observations, while the neural score describes a 12-reading window's
prediction error. Neither proves that labelled accuracy has declined. Small samples
and serial dependence make drift estimates noisy. What-if edits do not alter the
replay-history drift batch. No automatic retraining or threshold adaptation occurs.

## Investigation evidence

Click **Download investigation evidence** after stepping or playing. The JSON includes
source description and timestamps, model seed, alert policy, per-frame scores and
injections, alert transitions, recent inputs, drift diagnostics and any what-if analysis.
You can inspect it with your teacher or attach it to a demonstration record.

The export explicitly records that no remediation command was executed. It describes
a local replay experiment, not a production incident or recovery audit.

## A short presentation sequence

1. Play baseline and explain the data source, 12-step context and five-minute cadence.
2. Inject memory pressure and watch forecasts, ratios and consecutive-window alerts.
3. Stop injection and explain why earlier injected readings remain in the window.
4. Pause and compare a smaller what-if edit; show gradient sensitivity.
5. Show drift once 30 readings are available, explaining its heuristic threshold.
6. Export investigation evidence and state the limits of the simulation.
