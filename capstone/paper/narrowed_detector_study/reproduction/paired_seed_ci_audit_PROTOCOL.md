# Post-hoc paired seed-bootstrap interval audit

## Scope and status

This post-hoc descriptive audit adds uncertainty intervals for selected
paired mean differences in already-inspected result cohorts. It does not
change detector settings, select methods, or create new evaluation data. The
synthetic seed is the resampling unit; telemetry ticks are never resampled as
independent observations. All conclusions remain conditional on one generator
within each cohort.

## Comparisons

1. Primary holdout seeds 102--121: calibrated hybrid minus uncalibrated hybrid
   in false-positive ticks, recall percentage points, and FPR percentage
   points.
2. Exploratory fresh cohort seeds 182--201: calibrated hybrid minus EWMA and
   CUSUM in false-positive ticks.

No values are combined across the two cohorts. For each contrast, resample the
20 paired seed-level differences with replacement 20,000 times and report the
2.5th and 97.5th percentiles of the bootstrap mean. Use NumPy generator seed
20261203. Intervals are descriptive percentile-bootstrap intervals, not
confidence claims about other workloads.

## Reproduction

```powershell
python reproduction/paired_seed_ci_audit.py
```

The script checks the expected seed identities, stores all paired differences,
and records hashes of both input artifacts, the script, and this protocol.
