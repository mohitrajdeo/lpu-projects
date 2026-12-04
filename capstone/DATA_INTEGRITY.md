# Data integrity and corrected figures

This file records the corrections made after auditing the paper, its artifacts and the project's presentation/report generators. **Use the figures in this file only.** Documents marked *historical* below were written before the artifacts were reproducible and still contain unsupported numbers.

## Authoritative artifacts

| Artifact | Contents |
|---|---|
| `benchmark/benchmark_results.json` | E1 labelled detection + E2 closed-loop trial summary, with seed/versions/hashes |
| `benchmark/empirical_wallclock_trials.json` | 40 per-trial records (ticks to detect / stabilise) |
| `benchmark/official_public_benchmark_results.json` | Project NAB scores checked against upstream sweeper on three series + BGL alert-tag results (143 alert-labelled lines across 12 categories) |
| `benchmark/heldout_analysis_results.json` | Chronological holdout: train on first 250, test on remaining 1,250 |
| `benchmark/multi_seed_holdout_results.json` | Earlier fixed-configuration chronological holdouts over seeds 42–81 from one synthetic generator; noise varies, fault shapes/locations/labels do not. Seeds 62–81 were previously scored and are excluded from fresh calibration evaluation. |
| `benchmark/validation_only_calibration.py`, `benchmark/validation_only_calibration_PREREGISTRATION.md`, `benchmark/validation_only_calibration_results.json` | Preregistered calibration: select on seeds 42–61, evaluate once on fresh seeds 102–121. Selection z=4.0, IF contamination=0.01; frozen recall 93.21±1.06%, precision 40.87±4.37%, F1 56.68±3.98%, FPR 36.04±6.08%, FP ticks 356.80±60.22/seed vs 526.55±26.06 for the uncalibrated hybrid (−32.24%). Descriptive, one generator, no significance claims. |
| `benchmark/alert_suppression_results.json` | Exploratory burst-confirmation sensitivity: 146 raw healthy alert episodes become 100 confirmed notification episodes, while every one of 40 healthy trials still alerts; single-seed holdout recall collapses to 1.54%. Not independently calibrated. |
| `benchmark/post_action_analysis_results.json` | Stabilisation measured only from post-action observations |
| `benchmark/nab_parity_results.json` | Side-by-side parity check against the official numenta/NAB scorer (`parity_established: true`) |
| `benchmark/cluster_recovery_results.json` | Unverified pilot: ready-replica status can be stale after deletion; distinct replacement UIDs and service health were not checked. Do not use its timings as recovery measurements. |
| `benchmark/cluster_podkill_corrected_results.json` | Corrected pod-kill measurement-control arm: UID/resourceVersion delete preconditions, watch-based victim/replacement identity, monotonic clocks, EndpointSlice readiness, timeouts and independent client metrics. Measurement control only — no detector or actuator evaluated. |
| `paper/IEEE_Research_Paper_KubeRevive.tex` | Current paper, generated from the above |
| `paper/figures/*.png` | Generated only from the JSON artifacts |
| `data/real_world/LICENSE_loghub.txt` | Required Loghub research-use notice for the checked-in BGL and Apache samples |
| `data/real_world/NOTICE_NAB.txt` | NAB repository MIT notice plus a caveat that the upstream README gives no separate license grant for AWS-derived data |

Reproduce with:
```
python benchmark/generate_telemetry_data.py
python benchmark/run_benchmark.py
python benchmark/generate_charts.py
python benchmark/run_official_public_benchmark.py
python benchmark/heldout_analysis.py
python benchmark/multi_seed_holdout.py
python benchmark/validation_only_calibration.py
python benchmark/alert_suppression_analysis.py
python benchmark/post_action_analysis.py
python benchmark/nab_parity_check.py
# Historical pilot only: do not use cluster/chaos_benchmark.sh timings.
```

Third-party data notices: `data/real_world/LICENSE_loghub.txt` and
`data/real_world/NOTICE_NAB.txt`.

Requires a running k3d cluster (see `cluster/README.md`):
```
wsl -e bash -lc "kubectl apply -f /mnt/d/MOHIT/lpu-projects/capstone/cluster/k8s/app_with_probes.yaml"
wsl -e bash -lc "PYTHONPATH=/root/krv-pylibs python3 /mnt/d/MOHIT/lpu-projects/capstone/cluster/corrected_pod_kill_benchmark.py"
```

## Calibration split integrity

The earlier calibration attempt used seeds 62–81, which had already been scored in `multi_seed_holdout_results.json`. Follow-up runs on 82–101 were repeated while correcting the runner log/split label. Those runs are exploratory only and are excluded from the final paper. The final preregistration explicitly excludes all these seeds and evaluates the locked candidate once on fresh seeds 102–121. The final result JSON records the preregistration hash at evaluation and matching script/generator/data hashes.

## Corrections

| Old claim | Status | Correct figure / action |
|---|---|---|
| Traditional SRE baseline 69.01 s / 313.69 s | Fabricated with `np.random.normal` | Removed. Baseline is a measured static-threshold detector: 6.075 s detect, 9.075 s stabilise |
| 95.98% MTTD / 97.91% MTTR reduction | Computed against invented baseline | 83.54% alert-latency / 55.92% stabilisation-latency reduction |
| 94.2% precision, 93.0% F1 | Contradicted by stored artifact | Hybrid over 40 seeds: 32.09% precision, 95.16% recall, 47.99% F1; seed-42 result (33.84% / 94.62% / 49.85%) retained in `heldout_analysis_results.json` |
| 40/40 success with 0.039 ms "MTTR" | Micsecond software call mislabelled as recovery | 40/40 detected and stabilised in simulation; in-process actuator timing varies and is not physical recovery |
| "100% window detection on NAB" | Non-standard project metric | Official NAB standard scores: EC2 2.6793 (norm 0.9466), RDS 0.8431 (0.7108), ASG -0.5448 (0.2276) |
| "Apache log file missing; 595 errors unlabelled" | File is present; no labels exist | File is checked in; 595 lines flagged is a smoke test only. Labelled BGL: 62.94% recall, 15.20% precision, F1 24.49% |
| Rolling z-score "prior-only window" | Code appended point before computing stats | Fixed in `kuberevive/anomaly_detection/metrics_detector.py` |
| Optional PyTorch branch broke import | Hard import failed without torch | Made genuinely optional with fallback |
| Circuit breaker did not clear injected fault | Actuator name mismatch + mock bug | Fixed in benchmark mapping and `mock_microservice.py` |
| Hardcoded figure values | `generate_charts.py` had literal result numbers | All figures now read from JSON |
| 70%+ false alarms / $9,000 per minute | Uncited specific claims | Removed or softened |
| 22,082 real data points | Omitted RDS series | 18,050 + 4,032 + 4,032 = 26,114 points across three series |
| E1 evaluated on full 1,500 rows (including 250 training rows) | Optimistic train/test overlap | Chronological holdout on 1,250 rows, repeated over seeds 42--81: hybrid precision 32.09±0.97%, recall 95.16±0.96%, F1 47.99±1.11%; the seed-42 result is retained in `heldout_analysis_results.json` |
| Stabilisation counted a pre-action sample | Off-by-one in recovery measurement | Three post-action observations: KubeRevive 4.000 s, reduction 55.92% |
| Actuator-call timing reported as recovery | In-process Python dispatch is not service recovery | benchmark_results: 0.008 ± 0.005 ms; separate post-action rerun: 0.009 ± 0.003 ms; neither is container convergence |

## Historical documents (do not quote numbers from these)

The following contain pre-correction claims and are retained only as records of earlier drafts:

- `paper/IEEE_Research_Paper_KubeRevive.md` (superseded draft)
- `paper/submission/KubeRevive_Submission.tex` (conservative early draft)
- `team_division/VIVA_DEFENSE_GUIDE.md`
- `team_division/MEMBER_3_AIML_METRICS.md`
- `team_division/MEMBER_6_DEVOPS_CHAOS_BENCHMARKS.md`
- `team_division/RESEARCH_LINEAGE_AND_STORY.md`
- `team_division/DEEP_RESEARCH_COMPARISON.md`
- `team_division/WORK_BREAKDOWN_STRUCTURE.md`

The following were corrected and are current: `README.md`, `final_report/generate_capstone_report.py`, `presentation/generate_presentation.py`, `presentation/Slide_Deck_Script_and_Notes.md`, and the IEEE paper `.tex`.

## Detector-driven Kubernetes pilot (exploratory)

`benchmark/detector_recovery_pilot_results.json` and `benchmark/detector_recovery_pilot_repeat_results.json` each record two trials per policy on one deliberately injected HTTP 503 fault in a separate k3d namespace. The repeat followed inspection of the first run. Eight detector-triggered fixed restart actions led to distinct Ready replacements and observed client recovery; four native trials were censored after the observation window and reset afterward. This is a rolling-z component plus remediation-engine adapter pilot, not evaluation of the full hybrid, RCA, automatic action selection, production reliability, or generalized Kubernetes recovery. Protocol, code, manifest, and component hashes are recorded in the artifact.

## Hybrid-without-temporal Kubernetes study

`benchmark/hybrid_recovery_evaluation_results.json` contains 12 trials, two per arm for each constructed HTTP error and latency fault. Both hybrid and static intervention arms recorded four client recoveries; the four native cases were censored. The hybrid flagged 35 of 144 healthy samples across all trial baselines; static flagged zero. Baseline actions were suppressed, the action was armed after injection, the probe was deliberately blind, the action was fixed, and the optional temporal engine was disabled. Do not describe this as an autonomous full-pipeline or production comparison. The source, manifest, protocol and per-sample data are hash-recorded.
