# Post-hoc event-onset audit protocol

## Purpose and status

This is a post-hoc reanalysis of the frozen six-policy predictions on synthetic
seeds 182--201. The pointwise outcomes and policy ordering were already
inspected before this protocol was written. It is therefore exploratory, not
confirmatory or preregistered. No thresholds, policies, labels, seeds, or
training choices are changed.

The audit tests whether pointwise recall and false-positive counts conceal an
operationally important distinction: an alert already active before a labeled
fault region should not count as a new alert onset detecting that region.

## Frozen data and policies

- Use the same generator, seeds 182--201, first-250-row warm-up, and scored
  rows 251--1500 as `expanded_control_chart_PROTOCOL.md`.
- Reconstruct the same six frozen policies and thresholds from the existing
  result artifact and source scripts.
- Do not select or tune any setting using event-onset outcomes.

## Event definitions

- A fault event is one contiguous positive-label region in the scored trace.
  The generator is expected to provide three such regions per seed.
- An alert onset is a false-to-true transition in the binary alert stream.
- A fault event is detected only when an alert onset occurs within its labeled
  region. An alert that began before the region is not credited as a new
  detection for that event.
- Event delay is the number of one-second samples from the first labeled
  sample to the first alert onset within that event. It is undefined for an
  event without an in-region alert onset.
- A false-alert onset is an alert onset on a negative-labeled sample. This is a
  label-relative onset count, not an operator notification or page count.
- Report per-seed event detection fraction, false-alert onsets, and mean delay
  among detected events; summarize across the 20 seeds with mean and sample
  standard deviation. Also report total detected and total eligible events.

These definitions are applied after pointwise scoring and do not introduce a
gap-merging window. Because the analysis is post-hoc and the labels are
synthetic, event metrics are descriptive and remain specific to this
generator.

## Reproduction

From the study directory:

```powershell
python reproduction/event_onset_audit.py
```

The result artifact records source hashes, the input result hash, per-seed
counts, per-event outcomes, and summary statistics.
