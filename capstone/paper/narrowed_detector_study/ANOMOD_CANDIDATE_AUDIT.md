# AnoMod candidate research audit

**Status:** official archive downloaded and checksum-verified; structural/data-quality audit in progress. No AnoMod detection experiment has been run and no AnoMod result is claimed.

## Why this dataset is being checked

AnoMod is an openly available microservice fault-injection dataset, not synthetic telemetry. Its published description reports two systems (SocialNetwork and TrainTicket), four anomaly levels, and five synchronized modalities: logs, Prometheus metrics, traces, API responses, and code coverage. The official Zenodo record exposes one 189.2 MB `AnoMod.zip` file under CC BY 4.0. The official repository says the data itself was moved to Zenodo.

Primary sources:

- Dataset paper, accepted at MSR 2026: https://doi.org/10.1145/3793302.3793324
- Official dataset record: https://doi.org/10.5281/zenodo.18342898
- Official collection repository: https://github.com/EvoTestOps/AnoMod

## What the published paper establishes

The paper describes 24 anomaly cases across performance, service, database, and code levels. Faults are enabled immediately before workload execution and disabled after it; each case starts from a freshly deployed system. It reports 34 targeted services / 172 API paths for TrainTicket and 5 services / 6 API paths for SocialNetwork. The paper positions multimodal fusion, API responses, and code coverage as intended uses of the dataset. Therefore, merely applying a detector or reporting a modality-ablation table would be a weak novelty claim.

## Literature overlap found in this pass

- Multimodal anomaly detection and cross-modal fusion are already established topics; e.g. AMulSys (Information Fusion, 2025): https://doi.org/10.1016/j.inffus.2025.103017
- MUAD studies uncertainty-aware multimodal detection and active learning (IEEE TSC, 2026): https://doi.org/10.1109/TSC.2026.3672587
- ALARM directly addresses cross-system multimodal transfer (IEEE TSC, 2026): https://doi.org/10.1109/TSC.2026.3752163
- Missing-aware multimodal incident fusion is also addressed by ARMOR (arXiv:2603.25538): https://arxiv.org/abs/2603.25538
- A public UAM-AD implementation reports an AnoMod-SN evaluation. This is a code/research artifact rather than evidence of a peer-reviewed AnoMod benchmark study; it still signals that a plain SN detector comparison may already be underway: https://hirdo.github.io/UAM-AD/

These sources make broad claims such as “the first multimodal microservice detector,” “fusion improves detection,” and “cross-system generalization” unsafe without a precise, current closest-work comparison.

## Candidate question, pending artifact inspection

The only plausible angle identified so far is a strict, case-held-out evaluation of whether each modality supplies incremental evidence for *user-visible API degradation*, reported separately by fault class and with leakage controls. This is only a hypothesis. It must be rejected if the archive lacks suitable clean cases, independent repetitions, reliable timestamps, or consistent linkage between API outcomes and telemetry. The available paper description suggests faults are active for the entire workload, which may leave no within-run pre-fault baseline.

## Hard gates before any model run

1. Inventory every archive file, case, repetition, modality, timestamp field, and case identifier.
2. Establish whether clean/no-fault runs exist, whether each fault has independent repetitions, and how the published labels map to each record.
3. Verify cross-modal timestamp alignment, missingness, and whether API responses encode the injected fault directly (which could make them a target-leakage channel for some research questions).
4. Freeze one case-level train/calibration/test split before looking at test labels or selecting thresholds.
5. If cases are not independently replicated, report a descriptive benchmark study only; do not treat windows/requests from one run as independent experimental units.
6. Run no detector and make no manuscript edits until these gates are satisfied.

## New finding from the official SocialNetwork collection script

The public [SocialNetwork collection script](https://github.com/EvoTestOps/AnoMod/blob/main/SN_collection-scripts/automated_multimodal_collection.sh) has an explicit `Normal_Baseline` option and a mode to run that baseline plus all 12 SocialNetwork anomaly configurations (lines 872–881 and 902–916/979–997). Its default EvoMaster execution count is 200 per experiment (lines 90–92 and 508–533). This makes a normal/anomaly comparison plausible for SocialNetwork, but does **not** prove that the released archive contains the normal run or 200 independent experimental replicates. The 200 suite executions occur within one collection experiment under a single system/fault setup; they must not automatically be treated as 200 independent fault-injection runs. The checked-in script also contains unresolved path placeholders (for example `{PROJECT_ROOT}` and `{DATA_OUTPUT_PATH}` at lines 82–83), so its existence is not proof that this exact script produced the archive. I will verify archive contents and request-level alignment before relying on them.

The script also confirms the injection starts before request execution, so a test of within-run “time to detect after onset” is still not justified by design alone. The strongest immediately testable version may instead be case-held-out classification with a system-level unit of analysis, provided a clean baseline and correct per-request join keys are present.

## Verified archive inventory and initial data checks

The official archive is now downloaded to `D:/MOHIT/research-data/anomod_audit/AnoMod.zip`. Size is 201,917,396 bytes; its MD5 `30c5835190c3550c5efc34d6be4f9238` matches the official Zenodo file checksum. SHA-256 is `5086808ff4f2039b88c106cd996f4b9a7148675e20f66ee1718c511b95eb120a`. The ZIP contains 44,291 entries and expands to about 3.08 GB. It contains `SN_data` and `TT_data`; each has exactly 13 scenario folders (one normal baseline and 12 fault cases) for metrics, logs, and traces; API-response folders also contain 13 scenarios. There is no visible independent repetition dimension in the case hierarchy. This is one control run and one run per fault case per system, not replicated fault injections.

Streaming inspection of the actual response records found:

- **SocialNetwork:** every one of the 13 runs has exactly 150 API probe records: 120 HTTP 400 and 30 HTTP 404, including `Normal_Baseline`. Status codes therefore do not distinguish injected-fault from control runs in this modality. The response files contain a latency field, but the observed latencies are only a few milliseconds for these failed probes; they are not evidence of user-facing service degradation. The metric window in the baseline example ends at 22:23:16, while API probes begin at 22:23:23, so at least that case has no metric/API time overlap.
- **TrainTicket:** each of the 13 runs has roughly 7.3k–7.6k API records. Every run has exactly 1,570 HTTP 403 and 10 HTTP 201 responses; other responses are 200. The API JSONL schema has no explicit latency field. API response intervals overlap the corresponding metric intervals by about 190–701 seconds, but the high invariant 403 count makes status-only evaluation misleading.

These are archive-level descriptive checks, not detector-performance results. Before any model fit, the remaining checks are to enumerate the exact traces/logs/coverage formats, confirm all run-to-modality timestamp intervals, inspect response bodies and request endpoints, and establish whether point/window labels can be assigned without treating correlated records as independent experimental units.

## Current confidence

High confidence that the dataset is real, public, and technically relevant. Low confidence that it yields a distinct paper contribution: the dataset itself is newly published, but multimodal detection, fusion, cross-system transfer, and missing-modality handling have substantial prior work. The archive/checksum and run counts are now verified. A defensible independent test split remains doubtful because there is only one normal run and one fault run per scenario, and modality-specific label validity/alignment is still under audit.
