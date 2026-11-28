# KubeRevive — handoff summary (verified against artifacts)

## 1. Authoritative evaluation artifacts (do not use older files)

| Artifact | Key result |
|---|---|
| `benchmark/benchmark_results.json` | E1 full-series: static 100% precision / 56.92% recall; hybrid 32.67% / 94.62%. E2: detect 6.075±4.428 s vs 1.000±0.000 s (83.54%), stabilise 9.075±4.428 s vs 4.000±0.000 s (55.92%), actuator 0.006 ms. Seed 42, full provenance. |
| `benchmark/heldout_analysis_results.json` | Seed-42 chronological holdout (train 250, test 1,250); retained for per-seed parity. Lead with the multi-seed artifact below. |
| `benchmark/multi_seed_holdout_results.json` | 40 seeds from the same synthetic generator, fixed fault shapes/positions: hybrid precision 32.09±0.97%, recall 95.16±0.96%, F1 47.99±1.11%, FPR 52.95±2.36%; noise robustness only, not workload generalization. |
| `benchmark/post_action_analysis_results.json` | Stabilisation measured from post-action observations (4.000 s, not 3.500 s). |
| `benchmark/official_public_benchmark_results.json` | NAB standard scores: EC2 2.6793 (norm 0.9466), RDS 0.8431 (0.7108), ASG −0.5448 (0.2276). BGL: 62.94% recall, 15.20% precision, F1 24.49%. |
| `benchmark/nab_parity_results.json` | **parity_established: true** — project scorer matches official numenta/NAB sweeper exactly on 26,114 points. The "parity unverified" caveat is obsolete. |
| `benchmark/healthy_alert_results.json` | 1,991 hybrid alerts / 2,400 healthy ticks; static 0. Serious false-trigger burden — must stay prominent. |
| `benchmark/rca_action_selection_results.json` | 96-query probe: 56.25% telemetry-only, 81.25% with injector-mechanism context. Retrieval is in the loop but formulation-sensitive; memory_leak 3/12 in both conditions. |
| `benchmark/alert_suppression_results.json` | Burst confirmation: 146 raw healthy alert episodes -> 100 two-consecutive notification episodes; all 40 healthy trials still alert. Single-seed holdout recall 94.62% -> 1.54%, 2/3 regions covered. Units are now matched; sensitivity analysis only, not calibrated. |
| `benchmark/cluster_podkill_corrected_results.json` | Corrected pod-kill measurement control: **10/10 OK, 10 unique victim UIDs, zero duplicates, zero timeouts, zero client-visible failures**. Replacement latency mean 10,217 ms / median 10,356 ms. Baseline client requests present (13 in trial 1). Not detector-driven; no actuator evaluated. |

`benchmark/cluster_recovery_results.json` (3.513±1.918 s) is a **quarantined pilot** — stale ready-replica counts, duplicated victim name, no UIDs, no client probe. Never cite it.

## 2. Three independent reviews already completed

1. **Kubernetes experiment review:** reported pilot numbers not defensible; specified UID/resourceVersion delete preconditions, watch-based victim/replacement identity, monotonic clocks, EndpointSlice checks, independent client metrics, timeouts, four arms (N/K/S/R), healthy-only and wrong-action trials, train/tune/test separation.
2. **NAB parity audit:** ran official numenta/NAB `Sweeper` side by side with our implementation — exact score/threshold/normalized agreement, zero point-level differences. Caveat removed from paper.
3. **RCA action-selection experiment:** implemented and ran `benchmark/rca_action_selection.py`; retrieval mechanically selects actions but is unreliable for memory leaks and sensitive to one token of context. Does **not** close "RCA not evaluated".

All three full reports were relayed in chat. Details are in the new JSONs and scripts.

## 3. Cluster work (WSL2)

- WSL2 Ubuntu 24.04 already present; Docker daemon in WSL works.
- Installed k3d v5.9.0 + kubectl v1.37.3; cluster `kuberevive` (1 server + 1 agent, k3s v1.35.5).
- `cluster/k8s/app_with_probes.yaml`: 3-replica HTTP app with readiness + liveness probes, `/version` returning own Pod UID, and a separate load-generator pod logging status/latency/target.
- `cluster/corrected_pod_kill_benchmark.py`: orchestrator using Kubernetes Python client (installed to `/root/krv-pylibs`, run with `PYTHONPATH=/root/krv-pylibs`). UID selection, UID/RV preconditions (409 races rejected), monotonic timestamps, watch-based `DELETED` for victim + `ADDED` distinct replacement, readiness and EndpointSlice checks, timeouts, client metrics, duplicate-UID detection.
- Commands and rationale in `cluster/README.md`.
- Old `chaos_benchmark.sh` / `chaos_test.sh` are historical pilots only.

## 4. Paper state

- Source: `paper/IEEE_Research_Paper_KubeRevive.tex`. All 15 cited references resolve; bibliography contains no uncited entries; reproduction commands all exist.
- Final language pass completed: abstract leads with chronological multi-seed results; novelty claims emphasize matched-policy evaluation and the measured trade-off; NAB parity is verified against the official numenta/NAB scorer.
- Future work now mentions the k3d testbed and corrected harness as **preparation** for a controlled four-arm comparison, not as evidence.
- PDF rebuilt and visually checked: 5 pages, 533,601 bytes, US Letter. No overfull boxes or undefined citations/references.
- Local toolchain: MiKTeX at `C:\Users\Souvik\AppData\Local\Programs\MiKTeX\miktex\bin\x64\pdflatex.exe`. `IEEEtran.cls` fetched from CTAN into `paper/`; `url.sty` also present. The preamble was simplified to remove unavailable `cite`, `algorithm` and `algorithmic` packages; the algorithm is now a plain enumerated figure. Bibliography style switched to the standard `ieeetr.bst` because `IEEEtran.bst` is unavailable locally. On Overleaf you may switch back to `IEEEtran` style if desired.

## 5. Current manuscript build

- The abstract is 228 words with five IEEE keywords. Current compiled PDF: `paper/IEEE_Research_Paper_KubeRevive.pdf`; extracted text is refreshed in `paper/final_pdf_text.txt`.
- Related work now compares Narya (OSDI 2020; reported 26% fewer VM interruptions than its prior static strategy) and the CNSM 2021 Kubernetes anomaly-detection/self-healing study; RCACopilot and retrieval wording were corrected.
- IEEE AI-use acknowledgment names OpenAI Codex and Google Gemini and identifies the affected sections; verify exact venue policy and coauthor agreement before submission.
- Gemini transformation plan reviewed. It is based on an older manuscript and proposes a separate v2 research programme. Use its integrity checklist, staged calibration/statistics plan, and metric vocabulary as future-work guidance; POT-EVT calibration, policy gates, broader cluster experiments, and proposed results are not current evidence. Its suggested chronological BGL split adds little for the fixed keyword parser unless a trainable threshold/parser is introduced.

## 6. Do NOT claim

- The 3.513 s pilot as recovery/MTTR, or any KubeRevive end-to-end Kubernetes result.
- That RCA/autonomous action selection is evaluated (it is not in E2; actions are scenario-assigned).
- That NAB parity is unverified (it is verified).
- That the healthy-only alerts were suppressed or caused no harm.
- A live AWS deployment (only archived NAB CSVs were used).

## 7. Outstanding

- Select a venue, then create its required anonymous/identified version, page size, page limit, and AI-disclosure format.
- If adding the k3d result, label narrowly: "replica-replacement control experiment", mean 10.2 s, no detector, no service outage observed. Keep detector-driven Kubernetes recovery in future work.
- Consider item 1 from the K8s review: add readme-level note that pod kill is a measurement control, not detector evidence (already in `cluster/README.md`).
