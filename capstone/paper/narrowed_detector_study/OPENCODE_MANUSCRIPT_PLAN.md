# OPENCODE_MANUSCRIPT_PLAN.md

Source-verified revision plan for the narrowed detector-comparison paper.
**No files were edited.** This is a read-only plan; the pending shared-cohort
experiment on seeds 162–181 is handled by another agent and its outcomes are
not predicted or referenced here.

Project root: `D:\MOHIT\lpu-projects\capstone\paper\narrowed_detector_study`

---

## Executive verdict

**No-go for submission in current form.** The manuscript is internally coherent
as a narrow, single-generator calibration/baseline comparison, but its title,
abstract, tables, discussion, and conclusion imply cross-cohort comparisons and
operational/generalization claims that the experiments do not support. Several
specific sentences/tables must be narrowed or marked "wait for shared-cohort
results" before any submission. No acceptance prediction is made.

---

## Ranked manuscript issues (P0 = must fix before submission)

### P0-1. Cross-cohort implied ranking (title/abstract/tables/discussion/conclusion)

**Where:** `main.tex` abstract (line 18), Table II caption (line 225), Table III
caption (line 254), Results paragraphs (lines 86–150, 120–121, 149–150),
Discussion (lines 219–227), Conclusion (lines 238–239).

**Problem:** The abstract states "validation-calibrated EWMA achieved 98.83%
recall... CUSUM achieved 93.21% recall... A separate standalone IF comparison
had 89.27% recall..." These are read as a ranking, but they come from three
disjoint evaluation cohorts:
- Primary hybrid: seeds 102–121 (`validation_only_calibration.py:65-66`)
- EWMA/CUSUM: seeds 122–141 (`ewma_cusum_extension.py:40-41`)
- Standalone IF: seeds 142–161 (`iforest_baseline_extension.py:36-37`)

Only validation seeds 42–61 are shared (used for selection). The manuscript
itself disclaims cross-cohort ranking at line 211 ("should not be treated as a
direct ranking") and line 281 ("Cohorts are not compared with each other"),
but the abstract and tables present them side by side as if comparable.

**Fix now:** Rewrite abstract and table captions to state explicitly that each
extension is evaluated on its own held-out cohort and that no cross-cohort
ranking is claimed. Mark every sentence that compares EWMA/CUSUM to IF or to the
primary calibrated hybrid across cohorts as "wait for shared-cohort results
(seeds 162–181)."

### P0-2. False_alert_episodes is not operational burden and not novel

**Where:** `reproduction/validation_only_calibration.py:347-348` (definition),
`:369` (usage), `:490` (preregistration text); `main.tex` does NOT report
`false_alert_episodes` in any table or figure (the ONLINE_REVIEW_PACKET.txt
shows per-cohort episode means, but main.tex tables only report FP ticks).

**Problem:** `episode_count(seq)` counts contiguous runs of ticks where `p == 1
AND y == 0` — i.e., false-positive-labelled ticks masked by negative labels. It
is **not** a count of raw alerts grouped independently of labels, not an
operator notification, not an incident, not a page. One continuous detector
alert spanning a labelled fault window is split into multiple FP episodes (the
labelled portion is masked out). The script computes and stores it but never
uses it for selection or highlights it in results.

**Fix now:** In any revision that mentions `false_alert_episodes`, state
exactly what it counts (contiguous runs of false-positive-labelled ticks), state
that it is stored but not used for selection or headline claims, and do not
call it an operational notification or a novel contribution. Do not add it to
tables unless its definition and limitations are spelled out.

### P0-3. Memory-ramp label onset mismatch (650 injected vs 720 labelled)

**Where:** `reproduction/generate_telemetry_data.py:35-37`; `main.tex` lines 46,
81, 171–172, 229; `main.tex` Table IV (onset sensitivity, lines 276–292).

**Problem:** The generator injects the memory ramp at sample 650 but sets
positive labels only from sample 720. Samples 650–719 (70 ticks/trace) are
negative-labelled despite containing the injected change. Alarms there are
counted as false positives and earn no TP credit. The manuscript acknowledges
this and reports a post-hoc sensitivity analysis, but the alternate onset
(650) is defined by injection code, not independent ground truth. Sensitivity
results show large swings: calibrated hybrid FP ticks 356.80 → 287.05,
recall 93.21% → 94.58% under the alternate onset (`main.tex:289`).

**Fix now:** State the consequence accurately in the text: reported FP metrics
are label-relative and may count early detections of the injected ramp as false
positives; the alternate onset is a sensitivity bound, not verified ground
truth. Do not treat the alternate labels as confirmed. Keep this caveat
prominent (abstract, Threats to Validity, Discussion).

### P0-4. IF score-threshold branch redundancy: code inspection vs executed verification

**Where:** `validation_only_calibration.py:298` (`f = f_pred | (f_score > ...)`);
`reproduction/run_benchmark.py:127-129` (hard 0.65);
`kuberevive/anomaly_detection/metrics_detector.py:111` (`pred == -1 or
norm_score > 0.65`); `reproduction/IFOREST_AUDIT_NOTE.md`;
`reproduction/verify_iforest_predict_equivalence.py:41-54`.

**Problem:** For every tested score threshold (> 0.5), `score > threshold =>
decision_function < 0 => predict == -1`, so the score branch is a subset of the
predict branch and the OR adds no alerts. This follows by inspection of the
code. `verify_iforest_predict_equivalence.py` contains executable checks (data
hash match, all-threshold prediction equality, per-seed metric match) but I did
**not execute it** (read-only audit). The manuscript correctly labels this
post-hoc but should distinguish "shown equivalent by code inspection" from
"executed and verified."

**Fix now:** Phrase as "the score-threshold condition is provably a subset of
the predict condition for thresholds > 0.5 under scikit-learn IsolationForest
semantics; the bundled verifier `reproduction/verify_iforest_predict_equivalence.py`
is available to confirm this against the frozen artifact." Do not claim the
verifier was run unless it is actually run.

### P0-5. Novelty framing: "ticks versus episodes" is not a new contribution

**Where:** `main.tex` Related Work (lines 32–37), Discussion (lines 219–227),
Conclusion (lines 238–239); README (lines 19, 47).

**Problem:** The paper positions alert grouping / event-level evaluation as a
differentiating angle, but this is well-covered prior work:
- arXiv:2602.13288 (Islam & Miranskyy, 2026): NAB-style window-based scoring
  across NAB, **Microsoft Cloud Monitoring**, Exathlon, IBM Console; uses
  contiguous-time-interval scoring with point-level labels. URL:
  https://arxiv.org/abs/2602.13288
- arXiv:2602.15457: event-level protocol, fixed thresholds selected on
  validation, "operators act on events rather than isolated points."
- arXiv:2603.18985: segment-level metrics — detected episodes vs anomaly
  episodes vs detected segments; false detections outside ground-truth segments
  quantified; point-adjustment shown to inflate recall.
- arXiv:2402.10802 (TimeSeriesBench): operator-centric criteria (detect within
  segment, false-alert frustration, severity by duration, early detection).
- arXiv:2511.18739: batch/window-based FP counting — concentrated vs dispersed
  false alarms penalized differently.
- Operations alert grouping: ScienceDirect S0957417422015743 (2022);
  MDPI Electronics 13(22):4425 (2024); IEEE IRI 2026 (SLA-aware incident
  grouping and routing).

**Fix now:** Do not propose "ticks versus episodes" as novel. Either remove the
novelty claim or reframe as "adopting event-aligned evaluation alongside
pointwise metrics" with citations to the above. The bundle's Related Work
cites NAB (Ahmad et al. 2017) and TSB-AD (Liu & Paparrizos 2024) but none of
the event/segment-level literature listed above.

### P0-6. Microsoft Cloud Monitoring and RCAEval RE1 are not part of this study

**Where:** grep over entire bundle found zero matches for "Microsoft Cloud
Monitoring", "RCAEval", "RE1", "Azure", or "Microsoft"; `references.bib` cites
only AWS CloudWatch (`cloudwatch_anomaly`).

**Problem:** arXiv:2602.13288 uses the Microsoft Cloud Monitoring dataset, and
RCAEval RE1 exists (Zenodo 14590730; WWW'25 DOI
10.1145/3701716.3715290; 375 metric-only failure cases from Online Boutique /
Sock Shop / Train Ticket with `inject_time.txt` splits), but neither is
referenced, accessed, hashed, or evaluated anywhere in the bundle. RCAEval RE1
is a root-cause-analysis benchmark (root-cause service ranking), not a per-tick
detection benchmark with 260-positive/990-negative labels. No dataset access,
licence, terms, or time-boundary checks exist in the project.

**Fix now:** Remove any implication that these datasets support this study. Do
not cite them as evidence. If proposing future public-dataset work, verify
access, labels, modality, and license from official sources first (per the
review packet requirements).

---

## P1 issues (important but can be addressed in revision)

### P1-7. EWMA/CUSUM thresholds at grid boundary

**Where:** `main.tex` lines 120–121, 211; `ewma_cusum_extension.py:44-46`.

**Problem:** Both selected thresholds (EWMA 5.0, CUSUM 20.0) are the highest
values in their tested grids. The manuscript acknowledges this but presents the
results as if they represent calibrated optima. Wider searches could yield
different operating points.

**Fix now:** Keep the acknowledgment; strengthen language to "selected at the
upper boundary of the tested grid; not a global optimum; wider search required
before claiming an operating point."

### P1-8. Standalone IF below the 90% recall target

**Where:** `main.tex` lines 149–150, 182–183; `iforest_baseline_extension.py:36-37`.

**Problem:** Evaluation recall 89.27% is below the 90% selection target. The
manuscript acknowledges this but still presents IF as a comparator in the
abstract and Table III.

**Fix now:** State explicitly that standalone IF did not meet the predeclared
90% recall floor on its evaluation cohort (142–161), so its comparison to the
calibrated hybrid is conditioned on a sub-target recall setting.

### P1-9. Protocol is locally hash-recorded, not externally timestamped

**Where:** `main.tex` lines 44–45, 148–150; README lines 43, 65.

**Problem:** The paper describes the protocol as "predeclared and hash-recorded"
but correctly does not claim third-party timestamp verification. This is honest
but should remain phrased as local provenance only.

**Fix now:** Keep current phrasing; do not upgrade to "preregistered" or
"externally timestamped."

### P1-10. Application-level scorer not evaluated

**Where:** `main.tex` lines 54, 159; README line 18.

**Problem:** `kuberevive/anomaly_detection/metrics_detector.py` (`HybridAnomalyScorer`)
differs from the benchmark detector: its z-score component requires two high-z
metrics on the same tick and combines forest/temporal/critical components. The
paper correctly excludes it. Results describe only `run_benchmark.py`'s
benchmark implementation.

**Fix now:** Keep the exclusion explicit; do not imply results generalize to
`HybridAnomalyScorer` or the full application pipeline.

---

## P2 issues (polishing)

### P1-11. `false_alert_episodes` computed but never reported in main.tex

**Where:** `reproduction/validation_only_calibration.py:376,490`;
`ewma_cusum_extension.py:103`; `iforest_baseline_extension.py:77`;
main.tex tables report only `false_alert_count` (FP ticks).

**Problem:** The artifact records `false_alert_episodes` per seed (the
ONLINE_REVIEW_PACKET.txt shows episode means: primary cohort calibrated hybrid
87.00; EWMA/CUSUM cohort EWMA 4.05, CUSUM 48.65, calibrated hybrid 91.80) but
main.tex never displays it. Inconsistency between artifact and manuscript.

**Fix now:** Either (a) add an episode column to tables with the exact
definition and caveat, or (b) remove `false_alert_episodes` from AGG_FIELDS and
the preregistration metric list. Do not report episodes without defining them
as contiguous false-positive-labelled tick runs.

### P1-12. Author name inconsistency

**Where:** `main.tex` line 12 ("Shyam Baranwal") vs ONLINE_REVIEW_PACKET.txt line
77 ("Shyam Sundar"); email `suda.banrawal@lpu.in` vs `shyam.sundar@lpu.in`.

**Fix now:** Verify the correct author name/email and make `main.tex` and
packet consistent. (Low priority; noted for completeness.)

---

## Verified citation links (primary sources)

| Topic | Source | URL | Verified from |
|---|---|---|---|
| Event/window-based anomaly evaluation across cloud telemetry | Islam & Miranskyy, "Benchmarking Anomaly Detection Across Heterogeneous Cloud Telemetry Datasets" (2026) | https://arxiv.org/abs/2602.13288 | Web search result (abstract + HTML page inspected) |
| Microsoft Cloud Monitoring dataset (used in 2602.13288) | Same paper, Section IV-D | https://arxiv.org/html/2602.13288v1 | Web search result |
| Event-level AD protocol, validation-fixed thresholds | arXiv:2602.15457 ("Benchmarking IoT Time-Series AD with Event-Level Augmentations") | https://arxiv.org/html/2602.15457v1 | Web search result |
| Segment-level episode metrics (detected vs anomaly episodes) | arXiv:2603.18985 ("Revisiting OmniAnomaly...") | https://arxiv.org/html/2603.18985 | Web search result |
| Operator-centric TSAD criteria | TimeSeriesBench, arXiv:2402.10802 | https://arxiv.org/html/2402.10802v3 | Web search result |
| Batch/window FP counting | arXiv:2511.18739 ("A Problem-Oriented Taxonomy...") | https://arxiv.org/html/2511.18739v1 | Web search result |
| Alert grouping / incident correlation | ScienceDirect S0957417422015743 (2022) | https://www.sciencedirect.com/science/article/abs/pii/S0957417422015743 | Web search result |
| LLM alert aggregation, temporal grouping | MDPI Electronics 13(22):4425 (2024) | https://www.mdpi.com/2079-9292/13/22/4425 | Web search result |
| RCAEval RE1 (metric-only RCA benchmark) | Zenodo 14590730; WWW'25 | https://zenodo.org/records/14590730; https://dl.acm.org/doi/10.1145/3701716.3715290 | Web search result |
| TSB-AD / TimeEval methodology | Liu & Paparrizos, NeurIPS 2024 (already cited in references.bib) | https://proceedings.neurips.cc/paper_files/paper/2024/file/c3f3c690b7a99fba16d0efd35cb83b2c-Paper-Datasets_and_Benchmarks_Track.pdf | Referenced in ONLINE_REVIEW_PACKET.txt |
| NAB | Ahmad et al. 2017 (already cited) | DOI 10.1016/j.neucom.2017.04.070 | Already in references.bib |
| Isolation Forest | Liu, Ting, Zhou, ICDM 2008 (already cited) | DOI via IEEE | Already in references.bib |
| EWMA | Roberts 1959 (already cited) | DOI 10.1080/00401706.1959.10489860 | Already in references.bib |
| CUSUM | Page 1954 (already cited) | DOI 10.1093/biomet/41.1-2.100 | Already in references.bib |
| Point adjustment critique | Kim et al. AAAI 2022 (already cited) | DOI 10.1609/AAAI.V36I7.20680 | Already in references.bib |
| AWS CloudWatch | Already cited (accessed November 2026) | AWS docs URL in references.bib | Already in references.bib |

**Missing essential literature to add:** arXiv:2602.13288 (2026 heterogeneous
cloud telemetry benchmark — directly relevant because it uses Microsoft Cloud
Monitoring and window-based scoring), arXiv:2602.15457 or arXiv:2603.18985
(event/segment-level evaluation — directly relevant to the paper's
tick-vs-episode interest), and ideally one operations alert-grouping source
(e.g., ScienceDirect S0957417422015743 or MDPI Electronics 13(22):4425).

**Note:** All URLs above were found via web search; I did not fetch full text
for every paper. Citation metadata (title, authors, year, venue) for arXiv
papers was confirmed via search result abstracts. Do not cite page numbers or
specific claims beyond what the search snippets establish without fetching the
primary source.

---

## Proposed title

Current: "Calibration and Baseline Comparisons for Simulated Microservice Telemetry"

**Direction (keep, do not overclaim):** The current title is acceptable — it is
modest ("simulated," "baseline comparisons," no novelty claim). If a revision
wants to signal the evaluation framing, consider:

> "Validation-Only Calibration and Event-Aligned False-Alert Evaluation for
>  Simulated Microservice Telemetry Detectors"

Only if the manuscript actually reports episode-based metrics consistently.
Otherwise keep the current title and narrow the abstract instead.

---

## Proposed abstract framing

**Current abstract (main.tex lines 17–19):** Reports cross-cohort numbers
side by side as if comparable; implies EWMA/CUSUM/IF ranking; says results "do
not establish workload generalization" (good).

**Direction:** Keep the primary result (calibration reduced FP ticks 32.24%,
recall −1.85pp on seeds 102–121). For the extensions, state explicitly that
each was evaluated on its own held-out cohort and that no cross-cohort ranking
is claimed. Mention that FP ticks are sample-level, not operator notifications.
Mention the label-onset caveat briefly. Example structure:

1. Primary: validation-only calibration on seeds 42–61, frozen evaluation on
   seeds 102–121; result: −32.24% FP ticks, −1.85pp recall.
2. Extensions: EWMA/CUSUM on seeds 122–141 and standalone IF on seeds 142–161;
   each cohort reported separately; no cross-cohort ranking claimed.
3. Scope: one synthetic generator, fixed faults, pointwise labels; results do
   not establish workload generalization or operational alert reduction.

**Mark every comparative sentence across cohorts as "wait for shared-cohort
results (seeds 162–181)."**

---

## Section-level revision plan

| Section | File:Lines | Action | Safe now? | Wait for cohort 162–181? |
|---|---|---|---|---|
| Title | main.tex:9 | Keep or modestly adjust | Yes | — |
| Abstract | main.tex:17–19 | Remove implied cross-cohort ranking; add cohort scoping | Yes | Comparative sentences |
| Keywords | main.tex:21–23 | No change | Yes | — |
| Introduction | main.tex:25–30 | Keep; avoid "best detector" language | Yes | — |
| Related Work | main.tex:32–37 | Add event/segment-level + 2602.13288 citations; remove novelty claim on grouping | Yes | — |
| Study design | main.tex:39–56 | Keep; clarify selection used validation only | Yes | — |
| Policies | main.tex:57–61 | Keep; IF redundancy phrasing (code inspection, not executed) | Yes | — |
| Metrics | main.tex:86–88 | Define `false_alert_episodes` exactly; state not operational burden | Yes | — |
| Results: primary | main.tex:86, 191–208 | Keep; numbers are from frozen seeds 102–121 | Yes | — |
| Results: EWMA/CUSUM | main.tex:120–121, 225–247 | Add "on seeds 122–141 only; not ranked against IF" | Yes | Cross-cohort comparisons |
| Results: standalone IF | main.tex:149–150, 254–274 | Add "below 90% target; on seeds 142–161 only" | Yes | Cross-cohort comparisons |
| Results: onset sensitivity | main.tex:276–292 | Keep; emphasize alternate onset not ground truth | Yes | — |
| Results: fault region | main.tex:299–317 | Keep; descriptive only | Yes | — |
| Discussion | main.tex:219–227 | Remove any implication of cross-cohort superiority | Yes | Comparative conclusions |
| Threats to validity | main.tex:228–234 | Keep; strengthen onset and ticks≠notifications caveats | Yes | — |
| Reproducibility | main.tex:235–237 | Keep; local provenance only | Yes | — |
| Conclusion | main.tex:238–239 | Narrow to single-generator findings | Yes | Comparative claims |
| Implications for follow-up | main.tex:242–243 | Keep; add shared-cohort experiment as next step | Yes | — |
| References | references.bib | Add arXiv:2602.13288, event-level sources | Yes | — |

---

## Edit checklist: "safe now" (no dependence on pending seeds 162–181)

1. **main.tex abstract:** Rewrite to report each extension on its own cohort;
   state "no cross-cohort ranking is claimed"; add label-onset caveat; remove
   any implication that EWMA/CUSUM/IF are directly comparable.
2. **main.tex Related Work (lines 32–37):** Add citations to arXiv:2602.13288,
   arXiv:2602.15457 / arXiv:2603.18985, and one operations alert-grouping
   source; remove framing that positions tick-vs-episode as novel.
3. **main.tex Tables II and III captions:** Add "evaluated on seeds 122–141
   only" / "evaluated on seeds 142–161 only"; state cohorts are not paired.
4. **main.tex Metrics section (lines 86–88):** Define
   `false_alert_episodes` as contiguous runs of false-positive-labelled ticks;
   state it is stored but not used for selection; state it is not an operator
   notification.
5. **main.tex Discussion (lines 219–227):** Remove any sentence that reads as
   cross-cohort detector ranking.
6. **main.tex Conclusion (lines 238–239):** Narrow to single-generator,
   label-relative findings; remove generalization implications.
7. **main.tex IF redundancy phrasing (lines 149–150, table footnote line 178):**
   Phrase as "provably a subset under scikit-learn semantics for thresholds >
   0.5; bundled verifier available but not executed in this audit."
8. **references.bib:** Add arXiv:2602.13288 and event/segment-level sources.
9. **main.tex Threats to Validity (lines 228–234):** Strengthen onset-mismatch
   and ticks≠notifications caveats.
10. **Author name/email consistency (main.tex line 12 vs packet line 77):**
    Verify correct name and unify.

## Edit checklist: "wait for shared-cohort results (seeds 162–181)"

Do not write, predict, or invent numbers for seeds 162–181. The following
must be updated only after the other agent's shared-cohort experiment is
complete:

1. Any table or sentence that compares all methods (calibrated hybrid, EWMA,
   CUSUM, standalone IF) on one shared held-out cohort.
2. Any paired statistical test spanning EWMA/CUSUM (122–141) and IF (142–161)
   on shared seeds.
3. Any claim that one detector is "best" across the full method set.
4. Any revision to Table II or III that adds a shared-cohort column.
5. Any abstract or conclusion sentence that ranks methods across cohorts.

---

## What I did NOT verify

1. **Did not execute any script.** `verify_iforest_predict_equivalence.py`,
   `validation_only_calibration.py`, `ewma_cusum_extension.py`,
   `iforest_baseline_extension.py`, `label_onset_sensitivity.py`, and
   `generate_telemetry_data.py` were read but not run. The IF redundancy claim
   rests on code inspection only.
2. **Did not independently recompute means/SDs.** All numeric claims (93.21%,
   356.80 FP ticks, 32.24% reduction, p-values, etc.) are as printed in
   `main.tex` and ONLINE_REVIEW_PACKET.txt; not recomputed from the result
   JSONs.
3. **Did not verify SHA-256 provenance entries, dataset hashes, or that frozen
   JSON matches script output.** These are asserted in the code/README but not
   checked.
4. **Did not access Microsoft Cloud Monitoring or RCAEval RE1.** Their existence
   and basic description come from web search snippets only; no access, licence,
   terms, or time-boundary checks were performed.
5. **Did not inspect the compiled PDF** `main.pdf` directly; only the text
   extract embedded in `FINAL_INDEPENDENT_REVIEW.txt` and `ONLINE_REVIEW_PACKET.txt`.
6. **`report-kube.txt` does not exist** in the project directory; no such file
   was found to read. The objective referenced it, but it is absent.
7. **Preregistration is local and hash-recorded, not externally timestamped** —
   confirmed by the manuscript itself, not by an external registry check.
8. **FP episode numbers** (e.g., calibrated hybrid 87.00 episodes on primary
   cohort; EWMA 4.05, CUSUM 48.65 on EWMA/CUSUM cohort) appear only in
   ONLINE_REVIEW_PACKET.txt, not in main.tex tables; not independently
   recomputed.

---

## One-sentence honest summary

The bundle supports a modest, single-generator finding: validation-only
threshold calibration reduced label-relative false-positive ticks on frozen
seeds 102–121, but the manuscript's abstract, tables, and conclusion imply
cross-cohort comparisons and operational/novelty claims that the experiments do
not support and that verified prior work (arXiv:2602.13288, event-level
evaluation literature) already covers.
