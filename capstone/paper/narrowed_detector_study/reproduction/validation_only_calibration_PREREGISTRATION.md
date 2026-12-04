# Preregistration — validation-only calibration of the KubeRevive hybrid detector

**Declared at (UTC):** 2026-11-28T08:30:39.027448+00:00

This preregistration reserves seeds 102–121 for one frozen evaluation. Earlier seeds 42–81 were included in multi_seed_holdout_results.json; seeds 62–81 and 82–101 were also used in preliminary calibration runs. Those earlier calibration results are retained as exploratory only and excluded from confirmatory reporting. Seeds 102–121 were not included in any prior scored artifact. This document is frozen once written: no target, grid, selection rule or metric may be changed afterwards.

## 1. Split (hard rule)

- Calibration / validation seeds: **42–61 inclusive** (20 seeds). Every configuration choice is made here only.
- Frozen evaluation seeds: **102–121 inclusive** (20 seeds). Labels, scores and metrics from these seeds are not inspected during calibration. Only the single locked selection plus the two unchanged baselines are scored on them, once, after the lock.
- Each seed: 1500 rows from generate_telemetry_data.py; first 250 rows train the forest and warm the rolling detector; the remaining 1250 rows are the chronological holdout.

## 2. Predeclared target

- Mean holdout recall on validation seeds must be **>= 90.0%**. This is fixed now and will not be lowered after results are seen.
- A calibrated setting counts as **successful** only if it (a) meets the recall target on validation, (b) meets the same >= 90.0% mean recall target on the frozen seeds, and (c) has a **strictly lower mean false-alert count (FP ticks) than the unchanged uncalibrated hybrid** on the frozen seeds.
- If no setting satisfies all three conditions, the result is reported as a negative result. No p-values, confidence intervals or significance claims.

## 3. Candidate grid (every configuration tried; exact values)

| id | family | z_threshold | IF contamination | IF score thr | combine | fusion thr | persistence |
|---|---|---:|---:|---:|---|---:|---|
| `z_t2.00` | z_threshold_sweep | 2.0 | 0.05 | 0.65 | `z_or_f_or_c` | None | null |
| `z_t2.25` | z_threshold_sweep | 2.25 | 0.05 | 0.65 | `z_or_f_or_c` | None | null |
| `z_t2.75_reference` | z_threshold_sweep | 2.75 | 0.05 | 0.65 | `z_or_f_or_c` | None | null |
| `z_t3.00` | z_threshold_sweep | 3.0 | 0.05 | 0.65 | `z_or_f_or_c` | None | null |
| `z_t3.50` | z_threshold_sweep | 3.5 | 0.05 | 0.65 | `z_or_f_or_c` | None | null |
| `z_t4.00` | z_threshold_sweep | 4.0 | 0.05 | 0.65 | `z_or_f_or_c` | None | null |
| `z_t5.00` | z_threshold_sweep | 5.0 | 0.05 | 0.65 | `z_or_f_or_c` | None | null |
| `z_t6.00` | z_threshold_sweep | 6.0 | 0.05 | 0.65 | `z_or_f_or_c` | None | null |
| `if_s0.55` | if_score_sweep | 2.75 | 0.05 | 0.55 | `z_or_f_or_c` | None | null |
| `if_s0.70` | if_score_sweep | 2.75 | 0.05 | 0.7 | `z_or_f_or_c` | None | null |
| `if_s0.75` | if_score_sweep | 2.75 | 0.05 | 0.75 | `z_or_f_or_c` | None | null |
| `if_s0.80` | if_score_sweep | 2.75 | 0.05 | 0.8 | `z_or_f_or_c` | None | null |
| `if_s0.90` | if_score_sweep | 2.75 | 0.05 | 0.9 | `z_or_f_or_c` | None | null |
| `if_c0.01` | if_contamination_sweep | 2.75 | 0.01 | 0.65 | `z_or_f_or_c` | None | null |
| `if_c0.02` | if_contamination_sweep | 2.75 | 0.02 | 0.65 | `z_or_f_or_c` | None | null |
| `if_c0.10` | if_contamination_sweep | 2.75 | 0.1 | 0.65 | `z_or_f_or_c` | None | null |
| `if_c0.20` | if_contamination_sweep | 2.75 | 0.2 | 0.65 | `z_or_f_or_c` | None | null |
| `persist_burst2` | persistence | 2.75 | 0.05 | 0.65 | `z_or_f_or_c` | None | {"type": "burst", "k": 2} |
| `persist_burst3` | persistence | 2.75 | 0.05 | 0.65 | `z_or_f_or_c` | None | {"type": "burst", "k": 3} |
| `persist_2of3` | persistence | 2.75 | 0.05 | 0.65 | `z_or_f_or_c` | None | {"type": "kofm", "q": 2, "w": 3} |
| `persist_3of5` | persistence | 2.75 | 0.05 | 0.65 | `z_or_f_or_c` | None | {"type": "kofm", "q": 3, "w": 5} |
| `f_and_zf_or_c` | fusion | 2.75 | 0.05 | 0.65 | `z_and_f_or_c` | None | null |
| `f_z_or_f_no_c` | fusion | 2.75 | 0.05 | 0.65 | `z_or_f_no_c` | None | null |
| `f_majority2of3` | fusion | 2.75 | 0.05 | 0.65 | `majority2of3` | None | null |
| `f_score_0.60` | score_fusion | 2.75 | 0.05 | 0.65 | `score_fusion` | 0.6 | null |
| `f_score_0.70` | score_fusion | 2.75 | 0.05 | 0.65 | `score_fusion` | 0.7 | null |
| `f_score_0.80` | score_fusion | 2.75 | 0.05 | 0.65 | `score_fusion` | 0.8 | null |
| `c_z3.5_s0.80` | combined | 3.5 | 0.05 | 0.8 | `z_or_f_or_c` | None | null |
| `c_z4.0_c0.01` | combined | 4.0 | 0.01 | 0.65 | `z_or_f_or_c` | None | null |
| `c_z3.5_2of3` | combined | 3.5 | 0.05 | 0.65 | `z_or_f_or_c` | None | {"type": "kofm", "q": 2, "w": 3} |
| `c_score0.70_2of3` | combined | 2.75 | 0.05 | 0.65 | `score_fusion` | 0.7 | {"type": "kofm", "q": 2, "w": 3} |

Definitions:
- `z_or_f_or_c`: rolling-z flag OR Isolation-Forest flag OR critical-value flag (this is the unchanged uncalibrated hybrid rule).
- `z_and_f_or_c`: (z AND IF) OR critical. `z_or_f_no_c`: z OR IF. `majority2of3`: at least two of {z, IF, critical}.
- `score_fusion`: `fused = max(min(max_abs_z / 6.0, 1.0), IF_score)`, alert when `fused > fusion_threshold`; no separate z/IF/critical flags are OR-ed.
- `persistence` is applied to the combined raw alert stream; `burst k` emits on the k-th consecutive raw alert, `kofm` emits when q of the last w ticks alert and resets after a quiet tick.
- Baselines, unchanged: `static_baseline` (hand-tuned thresholds from run_benchmark.py) and `uncalibrated_hybrid` (z=2.75, IF contamination=0.05, IF score=0.65, OR critical). The `z_t2.75_reference` candidate must reproduce the hybrid metrics exactly (sanity check only).

## 4. Selection rule (applied to validation seeds only)

1. Discard candidates whose validation mean recall < 90.0%.
2. Among the survivors, minimise validation mean `false_alert_count` (mean FP ticks on the 1,250-row holdout).
3. Tie-break, in order: higher validation mean recall; higher validation mean F1; lexicographically smallest candidate id (fully deterministic).
4. If no candidate qualifies, select nothing and report a negative result.
5. The selected config id is written into the results JSON before frozen seeds are generated; the frozen phase evaluates only that config and the two baselines.

## 5. Metrics recorded (per seed and as mean +/- sample SD over seeds)

- Precision (%), recall (%), F1 (%), false-alarm rate / FPR (%), false-alert count (FP ticks), false-alert episodes (contiguous FP runs).
- Detection delay: for each contiguous labelled anomaly region, ticks from region start to the first alert inside that region; reported as covered/total regions, mean delay over covered regions, and max delay. Uncovered regions are counted, not silently dropped.
- FP/FN/TP/TN counts are also stored per seed.

## 6. Freeze and audit

- The script records this file's SHA-256, its own SHA-256, per-seed dataset SHA-256 values, the generator/benchmark script SHA-256, package versions, and UTC timestamps for preregistration, calibration, selection lock and frozen evaluation. The frozen phase refuses to run without a prior selection lock.

## 7. Limitations (fixed in advance)

All 40 traces are produced by ONE synthetic generator (generate_telemetry_data.py) with identical fault shapes, identical fault locations and identical labels; only random noise differs across seeds. This experiment therefore measures noise robustness within a single synthetic workload and does NOT establish workload generalization, external validity, or production performance. The static and uncalibrated hybrid detectors are kept unchanged. No autonomous diagnosis, live Kubernetes recovery, live AWS deployment, or cluster pod-kill evidence is claimed or evaluated here. All figures are descriptive; no p-values, confidence intervals or significance claims are made.
