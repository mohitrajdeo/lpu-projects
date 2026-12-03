# Audit Report: Detector Implementations vs Frozen Protocol
## Shared Cohort 162-181 Experiment

### 1. Policy Invocation Tracing (shared_cohort_162_181.py)

**File**: `D:\MOHIT\lpu-projects\capstone\paper\narrowed_detector_study\reproduction\shared_cohort_162_181.py`

In the `main()` function (lines 120-217), all 6 policies are invoked per seed (seeds 162-181). The exact function calls and parameters are:

| Policy Name | Function Call | Parameters |
|---|---|---|
| `static` | `policy_predict(base, {"id": "static_baseline"})` | base precomputed features; static thresholds only |
| `uncalibrated_hybrid` | `policy_predict(base, uncalibrated_config)` | base, z=2.75, IF contamination=0.05, IF score=0.65, combine="z_or_f_or_c", persistence=None |
| `calibrated_hybrid` | `policy_predict(base, calibrated_config)` | base, calibrated config (selected from validation seeds 42-61) |
| `ewma` | `ewma_alerts(frame, ewma_threshold)` | raw frame, EWMA threshold (float from calibration control) |
| `cusum` | `cusum_alerts(frame, cusum_threshold)` | raw frame, CUSUM threshold (float from calibration control) |
| `standalone_iforest` | `standalone_if_alerts(frame, if_contamination, if_score_threshold)` | raw frame, IF contamination, IF score threshold |

**Common data foundation for all policies per seed:**
- `frame` generated via `generate_dataset(N_SAMPLES, seed)` — same seeded telemetry
- `base = build_base(frame, cont_values={0.01, 0.05})` — shared featurization
- `labels = np.asarray(base["labels"], dtype=int)` — shared ground-truth labels
- `base["labels"]` = `labels[sl]` where `sl = slice(TRAIN_ROWS, N_SAMPLES)` = `slice(250, 1500)` → rows **251–1500** (holdout set, 1250 rows)

All 6 policies operate on the **same** `frame`, same `base`, and same `labels` (rows 251–1500).

---

### 2. validation_only_calibration.py Checks

**FEATURES list definition**:  
From `run_benchmark.py` line 61-67, imported into `validation_only_calibration.py`:
```python
FEATURES = [
    "cpu_usage_pct",
    "memory_usage_pct",
    "latency_ms",
    "error_rate_pct",
    "request_rate_rps",
]
```

**N_SAMPLES, TRAIN_ROWS constants** (line 67-68):
- `N_SAMPLES = 1500`
- `TRAIN_ROWS = 250`

**build_base() function** (lines 216-254):
- Takes `df: pd.DataFrame, cont_values`
- Extracts `labels = df["is_anomaly"].to_numpy(dtype=int)`
- Computes rolling z-scores via `RollingZScoreDetector(window_size=Z_WINDOW, z_threshold=Z_THRESHOLD)`
- Computes `critical` and `static` threshold flags
- Creates train/test split: `sl = slice(TRAIN_ROWS, N_SAMPLES)` → rows 251–1500
- Fits `MetricAnomalyDetector(contamination=cont).fit(train)` for each `cont` in `cont_values`
- Returns dict: `{"labels": ..., "max_abs_z": ..., "critical": ..., "static": ..., "forest": {cont: (f_pred, f_score)}}`

**confusion() function signature and return** (lines 351-371):
```python
def confusion(labels, predicted):
```
Returns dict with:
- `tp`, `fp`, `fn`, `tn` — counts
- `precision_pct`, `recall_pct`, `f1_pct`, `false_alarm_rate_pct` — percentages
- `false_alert_count` — FP tick count
- `false_alert_episodes` — contiguous FP runs
- `detection_delay` — per-region delay metadata

**policy_predict() function and policy mapping** (lines 290-315):
```python
def policy_predict(base, cfg):
```
- If `cfg["id"] == "static_baseline"`: returns `base["static"]` directly
- Else: computes `z = base["max_abs_z"] > cfg["z_threshold"]`, `f_pred, f_score = base["forest"][cont]`, `f = f_pred | (f_score > cfg["if_score_threshold"])`, combines with `base["critical"]` using `cfg["combine"]` rule, applies `cfg["persistence"]`
- Mapped policies (via `policy_predict(base, ...)` in shared_cohort_162_181.py):
  - `static_baseline` → `base["static"]`
  - `uncalibrated_hybrid` → `z | f | crit` (combine="z_or_f_or_c")
  - `calibrated_hybrid` → same logic with calibrated config

---

### 3. iforest_baseline_extension.py — standalone_if_alerts function

**File**: `D:\MOHIT\lpu-projects\capstone\paper\narrowed_detector_study\reproduction\iforest_baseline_extension.py` lines 60-71:

```python
def standalone_if_alerts(frame: pd.DataFrame, contamination: float,
                         score_threshold: float) -> np.ndarray:
    model = MetricAnomalyDetector(contamination=contamination).fit(
        frame.iloc[:TRAIN_ROWS]  # train on first 250 rows
    )
    matrix = frame[FEATURES].to_numpy(dtype=float)
    prediction = model.model.predict(matrix) == -1
    normalized_score = np.clip(
        0.5 - model.model.decision_function(matrix), 0.0, 1.0
    )
    alerts = prediction | (normalized_score > score_threshold)
    return np.asarray(alerts[TRAIN_ROWS:], dtype=bool)  # return rows 251-1500
```

**Key point**: Fits IF on `frame.iloc[:TRAIN_ROWS]` (rows 1–250), then alerts on rows 251–1500. This is consistent with the warm-up/train split.

---

### 4. ewma_cusum_extension.py — cusum_alerts and ewma_alerts functions

**File**: `D:\MOHIT\lpu-projects\capstone\paper\narrowed_detector_study\reproduction\ewma_cusum_extension.py` lines 74-97:

**ewma_alerts** (lines 74-83):
```python
def ewma_alerts(frame: pd.DataFrame, threshold: float) -> np.ndarray:
    z = standardized_matrix(frame)  # standardize using training stats
    state = np.zeros(z.shape[1], dtype=float)
    alerts = np.zeros(len(frame) - TRAIN_ROWS, dtype=bool)
    for t in range(len(frame)):
        state = EWMA_ALPHA * z[t] + (1.0 - EWMA_ALPHA) * state
        if t >= TRAIN_ROWS:
            alerts[t - TRAIN_ROWS] = bool(np.any(state > threshold))
    return alerts
```

**cusum_alerts** (lines 86-97):
```python
def cusum_alerts(frame: pd.DataFrame, threshold: float) -> np.ndarray:
    z = standardized_matrix(frame)
    state = np.zeros(z.shape[1], dtype=float)
    alerts = np.zeros(len(frame) - TRAIN_ROWS, dtype=bool)
    for t in range(len(frame)):
        state = np.maximum(0.0, state + z[t] - CUSUM_ALLOWANCE_K)
        hit = state > threshold
        if t >= TRAIN_ROWS:
            alerts[t - TRAIN_ROWS] = bool(np.any(hit))
        state[hit] = 0.0  # reset after alarm
    return alerts
```

Both functions:
- Standardize the matrix using training-data mean/sd (`standardized_matrix`)
- Return alerts for rows `TRAIN_ROWS:` i.e., **rows 251–1500** (holdout set)

---

### 5. Verification: All 6 Policies Use the EXACT Same Traces, Labels, and Scored Rows

**Yes — confirmed.** In `shared_cohort_162_181.py` `main()` per seed:

```python
frame, data_hash = dataset(seed)                    # same seeded generator
base = build_base(frame, cont_values={0.01, 0.05})   # same featurization
labels = np.asarray(base["labels"], dtype=int)      # same labels [251-1500]

policies = {
    "static": policy_predict(base, {"id": "static_baseline"}),
    "uncalibrated_hybrid": policy_predict(base, uncalibrated_config),
    "calibrated_hybrid": policy_predict(base, calibrated_config),
    "ewma": ewma_alerts(frame, ewma_threshold),
    "cusum": cusum_alerts(frame, cusum_threshold),
    "standalone_iforest": standalone_if_alerts(
        frame, if_contamination, if_score_threshold
    ),
}
```

**Shared data across all 6 policies per seed:**
| Element | Source | Range |
|---|---|---|
| Telemetry `frame` | `generate_dataset(N_SAMPLES, seed)` | rows 1–1500 |
| `base` (featurized) | `build_base(frame, cont_values={0.01, 0.05})` | derived from frame |
| `labels` (ground truth) | `base["labels"]` | rows 251–1500 (holdout) |
| Train/warm-up split | first 250 rows | rows 1–250 |
| Holdout/scored rows | rows 251–1500 | 1250 rows |

Each policy's output is a boolean array of length 1250 (rows 251–1500), aligned on the same labels.

**Mismatch/concern**: None. All 6 policies operate on identical seeded data, same train/test split at sample 250, and same scored rows 251–1500.

---

### 6: No Policy is Re-trained or Re-selected on the Evaluation Cohort (seeds 162–181)

**Yes — confirmed.** In `shared_cohort_162_181.py`:

- **Calibration configs are frozen** from earlier phases (validation seeds 42–61):
  - `ewma_threshold`, `cusum_threshold` from EWMA/CUSUM calibration
  - `if_contamination`, `if_score_threshold` from IF calibration
  - `calibrated_config` = selected candidate + `"id": "calibrated_hybrid"`
  - `uncalibrated_config` = fixed dict `{"id": "uncalibrated_hybrid", "z_threshold": 2.75, "if_contamination": 0.05, "if_score_threshold": 0.65, "combine": "z_or_f_or_c", "persistence": None}`

- **Per-seed evaluation does NOT re-train or re-select**:
  - `build_base(frame, cont_values={0.01, 0.05})` fits IF on the first 250 rows, but this is part of featurization (fixed contamination values), not policy selection
  - All policy configs are used as-is — no grid search, no threshold search, no re-fitting on the evaluation seed
  - The `selected_id` and `calibrated_config` are derived from the **validation** phase only and are constant throughout the frozen evaluation

- **Contrast with other extensions**:
  - `iforest_baseline_extension.py`: calibrates on seeds 42–61, evaluates on 142–161 (separate cohort)
  - `ewma_cusum_extension.py`: calibrates on seeds 42–61, evaluates on 122–141 (separate cohort)
  - `shared_cohort_162_181.py`: all 6 policies evaluated on **same** seeds 162–181 with **fixed** configs — no re-training/re-selection on evaluation seeds

**Conclusion**: The evaluation cohort (seeds 162–181) is scored exactly once per policy with fixed configs. No policy is re-trained or re-selected on these seeds.