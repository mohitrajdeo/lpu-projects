# RCAEval recorded-telemetry application-adapter replay

This exploratory post-hoc replay is part of the narrowed detector study. It used the 125 RE1 Online Boutique injected-fault cases and the same frontend CPU and memory observations for all four methods. The local protocol and script record the split and adaptations. It is not a full-system or Kubernetes recovery experiment.

The forest feature list was changed to frontend CPU and memory; application critical thresholds and the optional temporal branch were unavailable for this adapter. This retains the application's two-feature rolling-z and forest OR logic but cannot be called the unmodified five-input application. Memory values are recorded bytes and were not invented as percentages. The frontend inputs need not expose a fault injected into a different service.

| Method | New onset within 60 seconds | Pre-injection alert episodes | Pooled episodes per pre-injection hour |
|---|---:|---:|---:|
| Static 3-sigma | 66/125 | 388 | 21.16 |
| EWMA | 15/125 | 12 | 0.65 |
| CUSUM | 28/125 | 70 | 3.82 |
| Adapted application hybrid | 88/125 | 721 | 39.33 |

The denominator is 18.333 hours pooled across 125 half-prefix pre-injection test intervals. There were 25 cases for each of five fault types, zero failed cases, and 58 sampled rows dropped for missing/nonfinite values. The baseline thresholds were not calibrated to a common alert budget; the reported counts are descriptive, not a claim of superiority. Injection is not independently measured impact onset, and an alert at injection does not get credit without a new onset. Pre-injection episodes are not verified operator pages, and no post-injection pointwise FPR or recall is claimed. An earlier RCAEval study used overlapping cases and informed this post-hoc analysis. Cases share one benchmark and cannot establish generalization across organizations.

The saved JSON records per-case outcomes and SHA-256 hashes of the source files, protocol, evaluator, and application implementation. Aggregate totals were independently recomputed from case records. The vectorized hybrid decisions were checked against calls to the application scorer for the first 50 sampled rows of each case. The full experiment was not independently re-run.

The application hash records the Windows working-copy bytes used in the run. Git's stored application blob has different line endings, so byte-level hashes need a Windows-style checkout to match; this is a provenance limitation, not evidence of a different algorithm.

Reproduce from `paper/narrowed_detector_study` after downloading RCAEval RE1-OB: `python reproduction/rcaeval_frontend_adapter.py`. The script refuses to overwrite its result; move the previous output to a safe location before a repeat run.
