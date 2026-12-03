# Post-hoc event-budget sensitivity analysis

**Status:** exploratory follow-up, written after inspecting the initial RE1 result. It reuses the same RCAEval cases, splits, methods, and calibration runs; it is not an independent confirmatory evaluation and must not be represented as preregistered.

## Purpose

The initial frozen protocol calibrated a 0.5% point-score tail, but operational alerting is event-based. This follow-up changes only threshold selection: on known-fault-family calibration repetitions (rep 4), evaluate 1,001 equally spaced empirical score quantiles and select each method's most sensitive grid threshold whose pooled three-consecutive-crossing notification rate is at most 1, 5, or 10 notifications per pre-injection hour. The selected calibration rate is recorded and checked in the output. Freeze each threshold, then score the same held-out fault-family cases. Report actual test pre-injection notification rate as well as event response. This is a calibration-only sensitivity analysis; no test result selects thresholds.

All other design choices remain those in `PROTOCOL.md`: per-system complete fault-family folds; fit on normal pre-injection repetitions 1–3; calibrate on normal pre-injection rep 4; test all five repetitions of the held-out family; three consecutive crossings; first differences per second; fixed detector configurations; per-tick anomaly labels are not inferred.

## Interpretation limit

Because the original test cases have already been examined, this follow-up is exploratory even though threshold selection itself uses calibration normals only. It cannot replace a new independent benchmark/test set. Threshold budgets are analyst-selected operating points, not externally validated SRE service-level objectives. No p-values, leaderboard claims, or production-safety conclusions.

## Reproduction

From the narrowed study directory:

```powershell
python reproduction/rcaeval_unseen_fault/run_event_budget_sensitivity.py
```
