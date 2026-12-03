# OPENCODE_REAL_DATA_REVIEW.md

Evidence-based review: can the narrowed detector-comparison paper be strengthened
with public real telemetry (Microsoft Cloud Monitoring, RCAEval RE1)?

**No files were edited.** This is a read-only review. The pending shared-cohort
experiment on seeds 162–181 is handled by another agent and is not predicted or
referenced here.

Project root: `D:\MOHIT\lpu-projects\capstone\paper\narrowed_detector_study`

---

## Executive verdict

**No defensible contribution from adding Microsoft Cloud Monitoring or RCAEval
RE1 to the current paper as-is.** Both datasets are present on disk, but neither
matches the paper's evaluation protocol:

| Dataset | What is on disk | Fundamental mismatch with the paper |
|---|---|---|
| Microsoft Cloud Monitoring | 60 CSV + 60 JSON sidecars (README claims 67 series; 7 missing) | **Univariate** (1 metric/file). The paper's detector is **multivariate** (5 features: CPU, memory, latency, error rate, request rate). Pointwise precision/recall/FPR with 260-positive/990-negative labels cannot be computed without constructing labels from a single stream. Duplicate timestamps confirmed in application-crash-rate files. |
| RCAEval RE1 | RE1-OB only: 125 CSV + inject_time.txt. RE1-SS.zip.part is 0 bytes (incomplete). No RE1-TT. | **Root-cause-analysis benchmark**, not anomaly detection. data.csv has **no anomaly-label column** (labels are implicit via inject_time.txt splitting normal vs faulty). Evaluation task is root-cause *service ranking* (Avg@5), not per-tick detection. Cannot produce the paper's confusion-matrix metrics. |

Because these are different tasks, different label structures, and different
dimensionalities, they **cannot be compared as paired experiments** with the
synthetic cohorts, and RCAEval faults must **not** be called "naturally
occurring production incidents" (they are injected faults in a staged
microservice demo). The narrowest honest position is: **keep the paper
synthetic-only**; real-data evaluation, if pursued, is a separate, clearly
scoped extension with its own protocol and its own held-out traces — never
mixed into Tables I–III.

---

## 1. Microsoft Cloud Monitoring — verified from on-disk snapshot and official source

### What is on disk

Location:
`reproduction/datasets/microsoft_cloud_monitoring/data/`

- **60 CSV files**, **60 JSON sidecar files** (1:1 mapping, CSV-on-the-Web
  standard as the dataset README describes)
- 9 domain directories:
  - application-crash-rate-1: 9 CSVs
  - application-crash-rate-2: 10 CSVs
  - consumer-purchase-rate: 6 CSVs
  - data-ingress-rate: 5 CSVs
  - ecommerce-api-incoming-rps: 1 CSV
  - middle-tier-api-dependency-latency: 23 CSVs
  - mongodb-application-rps: 4 CSVs
  - mongodb-machine-rps: 1 CSV
  - service-unavailable: 1 CSV

- Total: **60 CSVs**. The dataset's own README
  (`reproduction/datasets/microsoft_cloud_monitoring/README.md`, mirroring
  https://github.com/microsoft/cloud-monitoring-dataset) states "**67 real-world
  time series in 8 domains**". **7 series are missing from the snapshot** (60
  vs 67).

### Format and labels (verified by reading sample files)

Each CSV: `TimeStamp,Value,Label` (3 fields). `Label` = 1 anomaly / 0 normal,
manually labeled by domain experts (expert point labels). Example:

```
TimeStamp,Value,Label
"2018-04-25T00:00:00Z","0","0"
"2018-04-25T00:01:00Z","0","0"
```

Granularity: per-minute or per-hour depending on series. Some series carry no
anomaly labels (included to test false-positive avoidance).

### Data quality issues verified

- **Duplicate timestamps confirmed**: `application-crash-rate-1/app1-01.csv`
  has 11 duplicate timestamps out of 358 rows; `app1-02` through `app1-05` each
  have 13 duplicates out of 710 rows. Other sampled files
  (`consumer-purchase-rate/purchase-01`, `data-ingress-rate/ingress-01`,
  `service-unavailable/unavail-01`) had 0 duplicates.
- **Missing values**: none found in the 5 sampled files (all `Value` and
  `Label` fields populated), but the dataset README and arXiv:2602.13288 both
  warn of "intermittent missing values" across the full set — not exhaustively
  checked here.
- **Univariate**: exactly one metric value per row. The paper's hybrid detector
  consumes 5 features simultaneously (`FEATURES` in
  `reproduction/run_benchmark.py:61-67`). A univariate stream cannot be scored
  by the paper's multivariate Isolation Forest or multi-feature rolling-z rule
  without substantial redesign.

### Official source and prior literature using it

- Official GitHub: https://github.com/microsoft/cloud-monitoring-dataset
- arXiv:2602.13288 (Islam & Miranskyy, 2026) — uses Microsoft Cloud Monitoring
  as one of 4 datasets; univariate, window-based scoring, point-level labels:
  https://arxiv.org/abs/2602.13288
- arXiv:2411.09047 ("Anomaly Detection in Large-Scale Cloud Systems: An Industry
  Case and Dataset") — describes the dataset (67 univariate series, 176–20,160
  rows):
  https://arxiv.org/html/2411.09047v1
- USENIX ATC'19 (ATAD, cross-dataset detection on Microsoft IOPS data):
  https://www.usenix.org/system/files/atc19-zhang-xu.pdf
- KDD'19 (SR-CNN, Microsoft time-series anomaly detection service):
  https://dl.acm.org/doi/10.1145/3292500.3330680

### What this means for the paper

Microsoft Cloud Monitoring can support **univariate point-anomaly evaluation**,
not the paper's **multivariate per-tick detection** on 5 features. Adapting the
paper's detector to it would require:
1. Selecting a single metric per stream (which one? justified how?).
2. Constructing synthetic labels from the expert point labels (the paper's
   detector expects 260-positive/990-negative structure; Microsoft labels are
   sparse expert point labels).
3. Handling duplicate timestamps and missing values.
4. Evaluating on a completely different label regime.

This is a **separate experiment**, not an extension of the existing comparison.
Results would not be comparable to Tables I–III.

---

## 2. RCAEval RE1 — verified from on-disk snapshot and official sources

### What is on disk

Location:
`reproduction/datasets/rcaeval_re1/extracted/RE1-OB/RE1-OB/`

- **Only RE1-OB (Online Boutique) is extracted**: 125 CSV files
  (5 services × 5 fault types × 5 repetitions = 125 cases)
- `reproduction/datasets/rcaeval_re1/archives/` contains:
  - `RE1-OB.zip` (30,966,778 bytes) — complete
  - `RE1-SS.zip.part` (0 bytes) — **incomplete/failed download**
  - **No RE1-TT archive at all**

So only 1 of 3 RE1 systems is available; RE1-SS download failed; RE1-TT was
never downloaded.

### Format (verified by reading `adservice_loss\1\data.csv`)

`data.csv`: **721 rows × 60 columns** (1 `time` column + 59 metric columns).
No anomaly-label column. Columns are per-service metrics:
`{service}_{cpu,mem,workload,error,latency-50,latency-90}` etc.
`time` is a unix timestamp (e.g., 1693321693).

Each case directory also contains `inject_time.txt` (verified:
`adservice_loss/1/inject_time.txt` contains `1693322053` — the fault-injection
unix timestamp). The fault type and repetition are encoded in the directory
path (`adservice_loss\1\` = adservice, loss fault, repetition 1).

### What RCAEval RE1 actually is

Per the official paper and Zenodo record:

- RCAEval is a **root-cause-analysis (RCA) benchmark**, not an anomaly-detection
  benchmark. Its evaluation task is **ranking root-cause services** (metric
  Avg@5), not per-tick precision/recall/FPR.
- RE1: 375 failure cases across 3 microservice systems (Online Boutique,
  Sock Shop, Train Ticket), 5 fault types (CPU, MEM, DISK, DELAY, LOSS), 5
  repetitions per fault-service pair, **metrics only** (no logs/traces).
- Official paper: arXiv:2412.17015 ("RCAEval: A Benchmark for Root Cause
  Analysis of Microservice Systems with Telemetry Data"), WWW'25 companion:
  https://dl.acm.org/doi/10.1145/3701716.3715290
- Zenodo record: https://zenodo.org/records/14590730
- Hugging Face: https://huggingface.co/datasets/phamquiluan/RCAEval
- Figshare: https://figshare.com/articles/dataset/RCAEval_A_Benchmark_for_Root_Cause_Analysis_of_Microservice_Systems/31048672

### Prior literature using RCAEval RE1

- arXiv:2606.29159 ("What a Pooled Leaderboard Does Not Say: Auditing the Scope
  and Provenance of Method Comparisons in Microservice RCA Benchmarks") —
  audits RCAEval RE1; documents schema traps (non-uniform column schema silently
  zeroes telemetry for ~250 of 375 cases):
  https://arxiv.org/html/2606.29159v2
- arXiv:2609.27069 ("Does Graph Structure Earn Its Place in Microservice
  Root-Cause Analysis? A Controlled Study on RCAEval") — controlled study on
  RCAEval; notes RE1 injects faults into only 5 of 12–70 telemetry-emitting
  services; telemetry-blind prior scores Avg@5 0.488:
  https://arxiv.org/abs/2609.27069

### What this means for the paper

RCAEval RE1 cannot produce the paper's metrics:
1. **No per-tick anomaly labels** — `data.csv` has no label column; the fault
   boundary is only in `inject_time.txt` (a single split point).
2. **Wrong task** — RCA (rank root-cause service) ≠ anomaly detection
   (per-tick classify normal vs anomalous).
3. **Different denominator** — the paper scores 1,250-row holdouts with
   260-positive/990-negative labels; RCAEval cases are 721-row multivariate
   windows with a single injection time.
4. **Faults are injected**, not naturally occurring — must not be described as
   production incidents.

Using RCAEval RE1 for anomaly detection would require constructing per-tick
labels from `inject_time.txt` (everything after injection = anomalous), which
is a **new labeling protocol**, not the paper's existing evaluation. Results
would not be comparable to Tables I–III.

---

## 3. Why combining them does not create a defensible contribution

The paper's current evaluation protocol (from `reproduction/validation_only_calibration.py`
and `main.tex`) requires:

- **5 simultaneous features** (`FEATURES` = cpu_usage_pct, memory_usage_pct,
  latency_ms, error_rate_pct, request_rate_rps) — `run_benchmark.py:61-67`
- **Per-tick labels** with a fixed 260-positive/990-negative split per 1,250-row
  holdout — `main.tex:81`
- **Validation on seeds 42–61, held-out evaluation on separate seeds** —
  `validation_only_calibration.py:65-66`

Neither real dataset satisfies these:
- Microsoft Cloud Monitoring: univariate, sparse expert labels, duplicate
  timestamps, missing values → cannot feed the multivariate detector without
  redesign.
- RCAEval RE1: multivariate but no per-tick labels; RCA ranking task; only
  RE1-OB available (RE1-SS incomplete, RE1-TT absent).

Moreover, the paper's own Threats to Validity section (`main.tex:233-234`)
correctly limits claims to "one generator, three fault regions, fixed fault
locations, and fixed labels." Adding real data would extend scope beyond what
the current implementation and protocols support.

**The three corpora must remain separate:**
1. Synthetic generator traces (seeds 42–161, pending 162–181) — the paper's
   actual evaluated evidence.
2. Microsoft Cloud Monitoring — univariate production-derived telemetry, expert
   point labels; usable only for a separate univariate anomaly-detection study.
3. RCAEval RE1 — multivariate injected-fault RCA cases; usable only for a
   separate root-cause-ranking or constructed-label anomaly study.

They must **not** be pooled into one table, **not** be paired across cohorts,
and **not** be used to claim "real-world" or "production" validation of the
hybrid detector.

---

## 4. Recommended narrowest honest position

### Title (keep current, do not broaden)

Current: **"Calibration and Baseline Comparisons for Simulated Microservice
Telemetry"** (`main.tex:9`)

**Keep this title.** It is already honest: "simulated," "baseline comparisons,"
no novelty claim, no real-data claim. Do **not** retitle to mention real data,
production, Microsoft, RCAEval, or generalizability.

### Abstract framing

Keep the primary result (validation-only calibration on seeds 102–121: −32.24%
FP ticks, −1.85pp recall). State explicitly that all results are confined to
the one synthetic generator. Do **not** add Microsoft Cloud Monitoring or
RCAEval RE1 to the abstract unless a separate, completed real-data experiment
exists. Any sentence comparing EWMA/CUSUM (seeds 122–141) or standalone IF
(seeds 142–161) to the primary hybrid (seeds 102–121) must be marked as
separate cohorts with no cross-cohort ranking claimed (consistent with
`OPENCODE_MANUSCRIPT_PLAN.md` P0-1).

### Related Work additions (cite, don't claim support)

If citing real datasets, add them strictly as prior-work context, not as
evidence for this paper:
- Microsoft Cloud Monitoring: https://github.com/microsoft/cloud-monitoring-dataset
  (67 univariate series, expert point labels); used in arXiv:2602.13288,
  arXiv:2411.09047, USENIX ATC'19, KDD'19.
- RCAEval RE1: https://zenodo.org/records/14590730 (375 injected-fault RCA
  cases, metrics only, root-cause ranking task); arXiv:2412.17015, WWW'25.

Do **not** cite these as datasets this paper evaluated.

### Claims to avoid (unsupported by current evidence)

- "Evaluated on real production telemetry" — false; only synthetic generator.
- "Validated on Microsoft Cloud Monitoring" — false; not evaluated, univariate,
  7 of 67 series missing.
- "Validated on RCAEval RE1" — false; wrong task (RCA ranking, not anomaly
  detection), no per-tick labels, only RE1-OB available.
- "Naturally occurring production incidents" — false for RCAEval (injected
  faults in staged demo systems).
- "Generalizes to production / other workloads" — explicitly disclaimed in
  `main.tex:233-234` (External validity threat).

### If real-data evaluation is desired later (separate extension)

Scope it as a new, standalone experiment with its own protocol:
- Microsoft Cloud Monitoring: univariate point-anomaly detection on a chosen
  metric, with duplicate-timestamp and missing-value handling disclosed; labels
  from the CSV `Label` column; held-out streams never used for threshold
  selection.
- RCAEval RE1: construct per-tick labels from `inject_time.txt` (post-injection
  = anomalous) **only if** the research question justifies it; evaluate on
  RE1-OB (the only complete system); disclose RE1-SS/RE1-TT unavailability.

Neither should be merged into the existing Tables I–III or the pending
shared-cohort experiment (seeds 162–181).

---

## 5. What I verified vs. did not run

### Verified (from on-disk files and official sources)

- Microsoft Cloud Monitoring: 60 CSVs + 60 JSONs across 9 domains; README
  claims 67 series → 7 missing.
- Duplicate timestamps in `application-crash-rate-1/2` files (11–13 per file in
  sample); no missing values in 5 sampled files.
- Microsoft format: `TimeStamp,Value,Label`; expert point labels (0/1);
  univariate; per-minute/hour granularity.
- RCAEval RE1: only RE1-OB extracted (125 CSVs); `RE1-SS.zip.part` is 0 bytes;
  no `RE1-TT` archive.
- RCAEval RE1 `data.csv`: 721 rows × 60 columns, **no label column**;
  `inject_time.txt` provides single fault-injection timestamp; directory path
  encodes service × fault × repetition.
- RCAEval RE1 is an RCA root-cause-ranking benchmark, not anomaly detection;
  RE1 injects faults into 5 of 12–70 services per system.
- Prior literature URLs for both datasets (official GitHub, arXiv papers, Zenodo,
  ACM DL, Hugging Face, Figshare).
- The main project `README.md` does **not** mention Microsoft Cloud Monitoring
  or RCAEval (grep found 0 matches for those terms in `README.md`,
  `references.bib`, or `main.tex`).

### Did not run / could not verify

- Did **not** exhaustively check all 60 Microsoft CSVs for missing values or
  duplicate timestamps (sampled 5 files only).
- Did **not** run any detector on Microsoft Cloud Monitoring or RCAEval RE1
  (no experiments executed; read-only review).
- Did **not** construct per-tick labels from RCAEval `inject_time.txt` (would be
  a new labeling protocol, outside scope).
- Did **not** verify checksums/hashes of downloaded dataset files.
- Did **not** access the Microsoft Cloud Monitoring or RCAEval official download
  endpoints live (relied on on-disk files + official-source documentation from
  web search).
- Did **not** evaluate whether the pending shared-cohort experiment (seeds
  162–181) should incorporate real data — that is the other agent's domain.

---

## Bottom line

**Do not add Microsoft Cloud Monitoring or RCAEval RE1 to the current paper.**
The paper's honest, defensible contribution is its single-generator
validation-only calibration result. Real-data work, if pursued at all, is a
separate experiment with its own protocol, its own held-out traces, and its own
honest scoping — never blended into the existing synthetic comparison or
presented as production validation.
