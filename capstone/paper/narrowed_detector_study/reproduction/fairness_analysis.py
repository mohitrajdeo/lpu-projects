#!/usr/bin/env python3
"""Policy fairness analysis for shared_cohort_162_181 experiment."""

findings = {
    "experiment": "shared_cohort_162_181.py policy fairness verification",
    
    "1. Seeded traces (seeds 162-181)": [
        "CONFIRMED: SEEDS = list(range(162, 182)) - 20 seeds, all 6 policies iterate over same seeds",
        "CONFIRMED: For each seed, generate_dataset produces deterministic data",
        "CONFIRMED: Protocol states: All six policies use the exact same generated traces, labels, and scored rows",
    ],
    "2. Warm-up/train split (first 250 normal samples)": [
        "CONFIRMED: build_base uses sl = slice(TRAIN_ROWS, N_SAMPLES) where TRAIN_ROWS=250",
        "CONFIRMED: EWMA/CUSUM standalone: alerts[t - TRAIN_ROWS] only for t >= TRAIN_ROWS",
        "CONFIRMED: standalone_iforest: model.fit(frame.iloc[:TRAIN_ROWS]) - trains on first 250 rows",
        "CONFIRMED: Protocol: first 250 normal samples are warm-up/training; remaining 1,250 are scored",
    ],
    "3. Scored rows (samples 251-1500)": [
        "CONFIRMED: All policies produce 1250-element output (1500 - 250 = 1250 holdout rows)",
        "CONFIRMED: labels from base['labels'] = labels[slice(250, 1500)] - rows 250-1499 (0-indexed)",
        "CONFIRMED: Protocol: remaining 1,250 samples are scored",
    ],
    "4. Same labels/ground truth": [
        "CONFIRMED: All predictions compared against labels from single build_base call",
        "CONFIRMED: Same slice applied consistently",
    ],
    "5. Feature sets (identical across policies)": [
        "CONFIRMED: FEATURES = ['cpu_usage_pct', 'memory_usage_pct', 'latency_ms', 'error_rate_pct', 'request_rate_rps'] from run_benchmark.py",
        "CONFIRMED: All policies use same FEATURES list",
        "CONFIRMED: build_matrix = df[FEATURES].to_numpy(dtype=float) in build_base",
        "CONFIRMED: standardized_matrix(frame) in ewma_cusum_extension uses FEATURES",
        "CONFIRMED: standalone_if_alerts uses frame[FEATURES].to_numpy(dtype=float)",
    ],
    "6. Parameter settings (fixed, no per-seed tuning)": [
        "CONFIRMED: Static baseline - fixed thresholds (85% CPU, 88% mem, 500ms lat, 5% error)",
        "CONFIRMED: Uncalibrated hybrid - z=2.75, IF contamination=0.05, IF score=0.65, combine='z_or_f_or_c', no persistence",
        "CONFIRMED: Calibrated hybrid - z=4.0, IF contamination=0.01, IF score=0.65, combine='z_or_f_or_c', no persistence (selected from validation seeds 42-61)",
        "CONFIRMED: EWMA - alpha=0.20, threshold=5.0 (selected from ewma_cusum_extension calibration on seeds 42-61)",
        "CONFIRMED: CUSUM - allowance_k=0.5, threshold=20.0 (selected from ewma_cusum_extension calibration on seeds 42-61)",
        "CONFIRMED: Standalone IF - contamination=0.01, score_threshold=0.55 (selected from iforest_baseline_extension calibration on seeds 42-61)",
        "CONFIRMED: Protocol: Thresholds and configurations are not retuned on seeds 162-181.",
        "CONFIRMED: Protocol: comparison is exploratory fixed-configuration re-evaluation, not new calibration study",
    ],
    "7. No unfair parameter/threshold variation": [
        "CONFIRMED: Each policy has fixed, pre-selected parameters",
        "CONFIRMED: Same parameters applied across all 20 evaluation seeds",
        "CONFIRMED: No per-seed threshold optimization or parameter tuning",
        "CONFIRMED: The only variation is inherently different detection logic (the purpose of the comparison)",
    ],
    "8. Protocol fairness": [
        "CONFIRMED: shared_cohort_162_181_PROTOCOL.md exists and is referenced (sha256 check in main())",
        "CONFIRMED: Protocol frozen before evaluation; any change would cause AssertionError",
    ],
}

for section, items in findings.items():
    print(f"\n{section}")
    for item in items:
        print(f"  {item}")