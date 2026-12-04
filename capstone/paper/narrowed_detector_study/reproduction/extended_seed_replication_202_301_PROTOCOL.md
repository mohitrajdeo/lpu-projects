# Frozen protocol: extended matched-seed replication (202–301)

## Status and question

This local protocol is frozen before generating or scoring seeds 202–301. It is not an externally registered preregistration. The question is whether the operating-point trade-offs observed in the earlier matched comparison persist over 100 additional noise seeds from the same fixed synthetic generator.

## Cohort and split

- Evaluation seeds are exactly 202 through 301 inclusive (100 seeds). An automated audit of existing result JSONs found no previous use of any target seed.
- Use the existing generator unchanged. Each trace has the existing 250-row warm-up/fitting prefix and 1,250 scored rows.
- No training, threshold selection, feature selection, or label-based adaptation may use seeds 202–301.
- All policies receive the same trace, labels, and scored rows for each seed. Seeds, not telemetry ticks, are the replication unit.

## Frozen policies

Read the four explicit policy configurations plus the EWMA/CUSUM thresholds from `expanded_control_chart_results.json` and record its SHA-256 before evaluation:

1. static threshold baseline;
2. uncalibrated hybrid;
3. calibrated hybrid;
4. EWMA with the previously selected threshold;
5. one-sided CUSUM with the previously selected threshold;
6. standalone Isolation Forest.

No configuration may be changed after this protocol is frozen. If the frozen result does not contain all four explicit configurations and both control-chart thresholds, stop.

## Outcomes and analysis

- Primary outcome: false-positive tick count per trace, as defined relative to supplied synthetic labels.
- Guardrail outcomes: per-seed recall, F1, and false-positive rate. No single scalar rank is declared primary for policy superiority.
- Secondary event outcomes: number of the three supplied fault regions receiving a new false-to-true alert transition inside that labeled region, and number of false-to-true alert transitions on negative-labeled samples. These depend on supplied labels and are not operator notifications.
- Report per-policy means, sample standard deviations, medians, and 95% percentile bootstrap intervals for per-seed means (20,000 paired-seed resamples, RNG seed 42).
- For the primary outcome, perform two-sided paired Wilcoxon signed-rank comparisons of calibrated-hybrid false-positive ticks against each other policy, with Holm correction across the five comparisons. Report raw and adjusted p-values, paired mean differences, and direction. These tests apply only to noise-seed variation in this generator.
- Do not claim workload generalization, real-system performance, acceptance, or external preregistration.

## Integrity and stop rules

- Verify all generated trace SHA-256 hashes are unique by seed and record them.
- Verify identical scored row counts and labels across all six policies for each seed.
- Store per-seed confusion counts and event counts, exact frozen configurations, source/protocol hashes, versions, and the reproduction command.
- Confirm the protocol hash is unchanged at completion. If a source configuration or protocol changes, stop and do not score under a silently modified setup.

## Reproduction

`python reproduction/extended_seed_replication_202_301.py`
