# Microsoft alert-onset audit protocol (post-hoc)

## Purpose and status

This exploratory reanalysis measures whether a detector starts a new alert
inside a supplied positive-label region on the 60-series Microsoft snapshot.
The original pointwise outcomes and clean-prefix sensitivity were already
inspected. This analysis is post-hoc, not confirmatory or preregistered.

## Frozen data and policies

- Use the original 60-series snapshot, source order, missing-value rules,
  per-series prefix/suffix boundaries, and six fixed detector configurations.
- Reconstruct both the original unfiltered-prefix predictions and the
  previously reported oracle-clean-prefix predictions. Do not change settings.
- Verify original and clean-prefix confusion counts against their frozen JSON
  artifacts and each CSV SHA-256 against the pinned dataset result.

## Alert and event definitions

- A labeled event is one contiguous positive-label region in the finite scored
  suffix, following the original evaluator's row filtering.
- A new alert onset is a false-to-true transition in a detector's binary
  prediction stream.
- An event is onset-detected only if a new alert onset occurs inside that
  positive-label region. An alert already active before the region is not
  credited as a new event detection.
- Event delay is the number of scored samples from the region's first positive
  label to the first in-region alert onset; it is undefined for missed events.
- A false-label onset is a new alert onset on a negative-labeled scored sample.
  This is a label-relative count, not an operator notification or page.

Report pooled event coverage and per-series descriptive averages, false-label
onsets per series, and conditional delays. Do not run inferential tests or
treat the 60 series as independent randomized subjects. Label regions may not
equal operational incidents; this audit does not establish production alert
burden.

## Reproduction

```powershell
python reproduction/microsoft_event_onset_audit.py
```
