# Draft protocol for an alert-episode calibration study

**Status:** design memo only. No new experiment has been run and no manuscript claim should cite this as evidence.

## Why this study needs a new protocol

The current `false_alert_episodes` field is calculated as contiguous alert ticks after masking out anomalous labels. It therefore counts false-positive runs, not operational notifications. A label boundary can split a continuing detector alert. Current counts cannot support an operational alert-burden claim.

## Research question

On independent telemetry, does selecting detector thresholds to minimize false-positive samples versus false-alert episodes change detector choice, while maintaining a predeclared fault-event recall floor?

This is a calibration/evaluation question, not a new-detector claim.

## Candidate datasets and limits

1. **RCAEval RE1:** 375 metric-only fault-injection cases across Online Boutique, Sock Shop, and Train Ticket. It includes injection timestamps and is the closest microservice dataset. It is an RCA benchmark; the recorded post-injection interval is not automatically the fault's true active duration. A detection horizon must be fixed before evaluation. Pin the exact release and derived-metric files; upstream release notes document changed inputs and affected scores.
2. **Microsoft Cloud Monitoring:** 67 production-derived univariate series with expert-reviewed point labels, including some with no anomaly labels. Sampling is minute or hourly. This supports false-alert measurement on normal periods but is not multivariate microservice telemetry. Use each series as its own unit and preserve its actual time cadence.

Keep dataset results separate. Do not pool scores across them as one trace cohort.

## Protocol to freeze before test scoring

- Define train, validation, and test cases by service/series, not by random rows. Keep validation/test traces and labels untouched during threshold selection.
- Give every method the same input traces and time windows within each dataset.
- Include static thresholds, rolling z-score, EWMA, CUSUM, and Isolation Forest; add SPOT/DSPOT only after its streaming assumptions and implementation are independently checked. Do not add a neural model solely because GPU time is available.
- Fit any normalizer/model using training data only. Select detector thresholds on validation only.
- Predeclare a target fault-event recall (for example, 90%) and select among settings meeting it by the fewest false-alert episodes per normal operating hour. If no setting meets the target, report failure; do not lower the target after test results.
- First form alert episodes from the full raw prediction stream, without labels. Merge alerts using a fixed real-time cooldown/window chosen from the operational sampling cadence. Then match each episode to a fault interval under a predeclared horizon. Do not label-mask predictions before grouping.
- For RCAEval, use injection time as an onset marker, not as proof of fault end. Predeclare a fixed detection horizon from injection and count unmatched alerts outside that horizon as false alerts. Report sensitivity to reasonable horizon choices without tuning on test outcomes.
- For Microsoft series, use contiguous labeled intervals as the reference events, document any boundary tolerance, and count false alert episodes over unlabeled-normal time. Also report results on completely anomaly-free series.
- Primary metrics: event recall; median detection delay; false-alert episodes per normal operating hour/day. Secondary metrics: unadjusted pointwise precision/recall/F1/FPR and false-positive ticks. Report episode definitions and cooldown in seconds, not only sample counts.
- Use the independent service, incident, or series as the inferential unit. Give paired effect sizes and uncertainty intervals; avoid treating time ticks as independent samples. Correct for the predeclared family of method comparisons.
- Hash the protocol and implementation before test scoring; publish the protocol timestamp and file hashes. Archive exact data release/version, license, preprocessing, and exclusions.

## Go/no-go checks

Proceed only if the selected dataset releases have usable labels, timestamps, clear academic-use terms, and sufficient pre-fault/normal data to estimate alert burden. Before any full test run, make a small schema-only audit and confirm the alert episode matcher on synthetic hand-constructed examples. If the fault duration/horizon cannot be defended or normal periods cannot be identified, do not use that dataset for the primary claim.

## Immediate code audits

- Replace the current label-masked `episode_count` interpretation for any new operational analysis; retain it only as a clearly named descriptive metric if needed.
- Audit the primary IF score-threshold grid. Under `predict == -1 OR score > threshold`, score thresholds at or above 0.5 may be redundant for `score = clip(0.5 - decision_function, 0, 1)`; verify against the exact estimator and use a nonredundant policy in future sweeps.
- Keep CUSUM state reset separate from notification grouping. Resetting detector state is not a cooldown or alert-deduplication rule.

## Provenance sources to verify again before execution

- RCAEval dataset: https://zenodo.org/records/14590730
- RCAEval paper: https://doi.org/10.1145/3701716.3715290
- RCAEval release history: https://github.com/phamquiluan/RCAEval/releases
- Microsoft Cloud Monitoring dataset: https://github.com/microsoft/cloud-monitoring-dataset

