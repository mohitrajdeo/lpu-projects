# AIOps 2020 Event Evaluation Protocol

Status: revised and frozen before the final recorded evaluation

Protocol correction record: the first hash-frozen version (SHA-256 `FFA71A09BE72DA711B5B2F895225E0CFFCA5B5A1280E330600D23864D5460876`) stated an incorrect event-eligibility count. A pre-score availability audit had grouped metric streams by day, while the specified evaluation split concatenates each component-KPI stream over all ten days. The first evaluator run stopped at its denominator assertion (expected 43, observed 33); it wrote no result artifact, and no detector outcome values were inspected. This revision corrects only that eligibility audit and adds explicit exclusion reasons. The ten-day chronological split, detector settings, labels, endpoints, and all other analysis choices are unchanged. The final run must use this revised protocol hash, recorded in the result JSON.

## Question and scope

Can the fixed univariate detector rules already used in this study raise a new alert on an explicitly listed root-cause KPI during a documented injected-fault interval in the AIOps Challenge 2020 Stage One dataset? This is an event-detection component check on one controlled microservice system. It is not a test of natural production incidents, the complete multivariate KubeRevive pipeline, root-cause ranking, or recovery.

## Data and event eligibility

- Use the official Stage One archive from `NetManAIOps/AIOps-Challenge-2020-Data`, downloaded from the repository-linked Google Drive URL.
- The archive MD5 must equal the value published in the repository README (`fac7fe1b4e048c81ef88874334b73534`). Record the actual SHA-256 in the results.
- Pin the dataset documentation to repository revision `5dcea9688794f3787a9b7e4a8931c6e70fa0ec78`.
- Restrict the analysis to event IDs 100--169. The event table `故障整理（预赛）.csv` supplies fault type, component, and affected KPI names; `data_release_v3.5/0故障说明.xlsx` supplies start time and duration. IDs and start times must join one-to-one with exact timestamp equality before evaluation.
- Use the daily telemetry archives 2020-05-22 through 2020-05-31. Each event duration is taken from the workbook, not inferred from telemetry.
- Primary event eligibility requires a nonempty KPI field in the event table, at least one matching component/KPI series with at least 30 finite chronological training samples before the evaluation suffix, and at least one finite telemetry sample for an available target KPI during the documented event interval. If an event lists multiple KPIs but one has no telemetry in that window, score the event using the available listed KPI(s) and record the unavailable KPI(s). Events with no observed target KPI are excluded with a reason, never silently dropped.
- Events with blank KPI fields are excluded from the target-KPI endpoint; report their count and fault types. Do not infer target metrics for them.
- The workbook event timestamps are local China times without an explicit zone; interpret them as `Asia/Shanghai` (UTC+08:00) when aligning to Unix-millisecond telemetry timestamps. Do not use the machine's local timezone.

## Split and label use

- For each `(component ID, KPI name)` univariate series, concatenate available rows from the ten included days in timestamp order, preserving original timestamps and duplicate rows. Fit/warm up on the first 20% of finite chronological observations; score only the remaining 80%.
- No event labels, event times, fault types, or KPI annotations may be used to fit a detector, choose a threshold, select a feature, or alter predictions. Event annotations are used only for the post-hoc prefix-contamination audit and evaluation labels.
- A training-prefix contamination audit will count documented event-window samples that fall in training. It does not change the split or remove samples.
- For an eligible event, the event window is the half-open interval `[start_time, start_time + documented_duration)`. Score it only if its complete interval is in the held-out suffix and it has at least one finite target-KPI observation. The held-out event set is determined mechanically by these rules before metrics are computed.
- Pre-score data-availability audit: the 70 event-table IDs 100--169 join one-to-one to 70 workbook timestamps; 45 have a nonempty KPI field and 25 do not. With Asia/Shanghai alignment, 43 of the 45 KPI-annotated events have at least one target-KPI sample in their five-minute interval. Two events (IDs 127 and 130) have none. Event 152 has only one of its two listed KPIs sampled; retain it using the observed listed KPI. Under the specified ten-day concatenated-series split, ten events (IDs 100, 101, 103, 104, 107, 108, 109, 110, 112, and 113) fall in training; 33 events remain eligible in the held-out suffix. The fixed primary denominator is therefore 33, absent a later implementation/validation failure. This audit used timestamps and sample availability only, not metric values or detector predictions.

## Frozen detectors

Use the same fixed univariate definitions as `microsoft_cloud_monitoring_external_eval.py`; no settings are retuned on AIOps 2020:

1. Static two-sided 3-sigma: training-prefix mean and sample standard deviation.
2. Prior-only rolling absolute z-score: window 30 observations, minimum history 10, threshold 4.0; append each finite value only after scoring it.
3. Two-sided EWMA on training-prefix standardized values: alpha 0.20, threshold 5.0, initial state 0.
4. Two-sided CUSUM on training-prefix standardized values: allowance 0.5, threshold 20; reset both states after a crossing.
5. One-dimensional Isolation Forest: 100 trees, contamination 0.01, random state 42; fit only on the training prefix.
6. Rolling-z/Isolation-Forest union of methods 2 and 5.

Use strict `>` crossing, matching the existing evaluator. For zero or non-finite training standard deviation, use the existing evaluator's fallback of 1.0. Missing metric values are skipped and do not update detector state. Preserve each event's declared component/KPI mapping; an event is detected if any listed target KPI for its declared component produces the specified alert outcome.

## Outcomes

Primary: event hit count and event hit rate. A hit requires a false-to-true alert transition in at least one target KPI series during the event window. An alert already active immediately before injection receives no new-onset credit; count and report such pre-active events separately.

Secondary: median and interquartile range of delay from injection start to the first qualifying false-to-true alert onset in the window, conditional on a new-onset hit; and per-method alert-point fraction and false-to-true transition rate over the scored target-KPI stream. These are descriptive alert-burden measures, **not** false-positive rate or operator notification counts. The dataset does not establish comprehensive negative labels for every KPI outside the documented injections.

Report event counts by fault type and the exact denominator for every metric. Do not rank these event results against the synthetic or Microsoft cohorts. Do not report significance tests treating events as independent; repeated events share components, days, and one testbed. No event result is included if the event annotations, timestamps, or target-series mapping fail validation.

## Provenance and reproducibility

Before scoring, record this protocol's SHA-256, the analysis-script SHA-256, source archive MD5/SHA-256, the published data-repository revision, per-day archive hashes, package versions, and commands. The experiment uses the non-commercial research dataset under the terms stated by its maintainers. The dataset itself remains outside the paper repository; document the official source and the user-supplied data path in the reproduction notes.

## Interpretation limits

The KPI target is supplied by the fault annotations, so this is not end-to-end metric selection. The 25 events without explicit KPI names cannot be scored under the primary endpoint. Faults are injected into a controlled system; results do not establish generalization to natural production outages, other workloads, Kubernetes recovery, or operator workload.
