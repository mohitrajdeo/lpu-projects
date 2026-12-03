# RCAEval RE1 unseen-fault event-response experiment

**Status:** exploratory result completed. This is a separate research artifact; the manuscript and its existing results were not modified.

## Question and scope

Can simple normal-only detectors alert soon after an entirely held-out fault family is injected, while avoiding alerts during that run's pre-injection segment? This does not test production incidents, user-visible failure, Kubernetes recovery, or transfer to a system absent from training. Injection timestamps are event boundaries, not independent per-sample anomaly labels.

## Verified data and protocol

- RCAEval RE1 contains 375 runs: 125 each for Online Boutique, Sock Shop, and Train Ticket; five fault families × five injected services × five repetitions per system.
- The three source archive sizes and MD5 hashes match `SOURCE_MANIFEST.json` (3/3).
- The experiment evaluated all 375 cases, holding out one entire fault family within each system at a time. Each of five folds per system tested 25 cases. Model fitting used only pre-injection rows from known families, reps 1–3; calibration used only pre-injection rows from known families, rep 4; rep 5 of known families was unused. Test consisted of all five reps of the held-out family.
- The loader used common telemetry columns within each system (24, 370, and 1,109 features), dropped `time` from features, retained the first time column in Online Boutique's duplicate-header files, discarded nonfinite timestamps, and converted metric changes to rates per elapsed second.
- Methods were robust max-z, EWMA over max-z, and normal-only Isolation Forest. Per-method thresholds were calibrated to a 0.5% point-alert tail on known-family calibration normals; a notification required three consecutive crossings. No held-out labels or metrics selected a threshold.
- The data has no independent per-tick anomaly or user-impact labels. The result therefore reports notifications after injection and false notifications before injection, not pointwise precision/recall/F1.

## Results

| System | Detector | Notifications within 60 s | Any post-injection notification | Median delay among detected | Pre-injection notifications | Mean pre-injection notifications/hour |
|---|---|---:|---:|---:|---:|---:|
| Online Boutique | Robust max-z | 114/125 | 125/125 | 15 s | 4,875 | 125.3 |
| Online Boutique | EWMA | 3/125 | 30/125 | 826.5 s | 29 | 0.7 |
| Online Boutique | Isolation Forest | 0/125 | 0/125 | — | 0 | 0.0 |
| Sock Shop | Robust max-z | 125/125 | 125/125 | 7 s | 4,085 | 327.7 |
| Sock Shop | EWMA | 5/125 | 23/125 | 106 s | 25 | 2.0 |
| Sock Shop | Isolation Forest | 0/125 | 0/125 | — | 0 | 0.0 |
| Train Ticket | Robust max-z | 124/125 | 125/125 | 7 s | 5,044 | 314.5 |
| Train Ticket | EWMA | 9/125 | 41/125 | 123 s | 80 | 5.9 |
| Train Ticket | Isolation Forest | 1/125 | 7/125 | 173 s | 7 | 0.6 |

The raw max-z rule responds quickly but its pre-injection alert burden is unusably high. EWMA and Isolation Forest sharply reduce alerts but miss most injected events or respond late. Under this frozen operating-point protocol, no detector provides both useful early coverage and a low pre-injection alert rate across all systems. This is a negative trade-off result, not evidence that one detector is superior.

These figures count notification episodes after a three-sample persistence rule. The mean alerts/hour is an unweighted mean of case-level pre-injection rates. Test repetitions within a system share the same five fault families and benchmark; treat these as descriptive, not independent replications. No p-values or broad generalization claim are warranted.

## Integrity checks

- Per-case result rows: 375; exactly 25 test cases in each system × held-out-fault fold.
- Independently recomputed per-system detector totals match the JSON summary.
- All 753 recorded SHA-256 checks passed: protocol, script, source manifest, 375 telemetry CSVs, and 375 injection timestamp files.
- All three source archive byte counts and MD5 checksums match the local source manifest.
- Runtime: Python 3.13, NumPy 2.5.5, pandas 3.1.1, scikit-learn 1.9.1; total elapsed time about 259 s.
- Reproduce from the narrowed study directory: `python reproduction/rcaeval_unseen_fault/run_experiment.py`.

## Literature and publication decision

The contribution is not ready to claim as novel. A 2026 preprint already evaluates supervised failure detection on 75 Online Boutique RE1 cases, and its stated future work includes holding out fault types and testing additional systems. A separate 2026 paper, LTFP, evaluates failure prediction on seven RCAEval subsets across the same three systems with case-level train/test partitioning and anomaly-detection baselines. Our scope differs (normal-only, complete fault-family holdout, explicit pre-injection alert burden), but the difference alone is not a novel method. These papers also mean the study must be positioned as a carefully scoped empirical extension, if at all.

Additional scrutiny is needed because a 2026 RCAEval audit reports nonuniform metric schemas that can silently zero telemetry in some RE1 methods. Our experiment avoids cross-run column misalignment by using the intersection of metric names in every run of a system; it does not thereby validate every paper's preprocessing or eliminate missing values within columns.

**Decision:** do not merge this into the current capstone manuscript or present it as a high-tier paper result yet. The result is useful evidence that a naive detector does not survive an alert-burden check on these injected runs. A serious next version would need a frozen event-alert-budget calibration (rather than the current 0.5% point-score quantile), comparison against the recent supervised and temporal baselines under the same grouped holdout, and a defensible user-impact onset definition. Any follow-up using the same test cases must be labeled exploratory because these results have already been inspected.

## Artifacts

- `PROTOCOL.md` — frozen protocol.
- `run_experiment.py` — reproducible evaluator.
- `results.json` — per-case predictions, summaries, input hashes, versions, and split details.

Primary sources: [RCAEval dataset](https://zenodo.org/records/14590730); [2026 supervised RE1-OB preprint](https://doi.org/10.5281/zenodo.24619720); [LTFP, *Algorithms*](https://www.mdpi.com/1999-4893/19/9/720); [RCAEval schema and graph audit](https://arxiv.org/abs/2609.27069).
