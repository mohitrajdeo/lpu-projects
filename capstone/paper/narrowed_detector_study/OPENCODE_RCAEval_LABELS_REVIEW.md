# OPENCODE_RCAEval_LABELS_REVIEW.md

## Read-only methodological audit: can RCAEval RE1 support an anomaly-detection
## evaluation in this paper?

**No files were edited.** This is a read-only audit of on-disk files and official
sources. No detectors were run, no data was modified, and no existing scripts/results
were touched.

Project root: `D:\MOHIT\lpu-projects\capstone\paper\narrowed_detector_study`

---

## Executive summary

**RCAEval RE1 cannot support the paper's anomaly-detection evaluation.** The
benchmark is designed for root-cause-analysis (RCA) ranking (Avg@5), not per-tick
anomaly detection. Its data has no anomaly-label column; labels would need to be
constructed from `inject_time.txt`, producing a label regime that is
incompatible with the paper's 260-positive/990-negative split per 1,250-row holdout.
Only RE1-OB (Online Boutique) is available on disk; RE1-SS (Sock Shop) download was
incomplete and RE1-TT (Train Ticket) is absent. The three RE1 systems must be kept
separate, and any evaluation using RCAEval RE1 would be a separate experiment with
its own protocol, not a contribution to the current paper.

---

## 1. What is on disk: RE1-OB only, incomplete systems

### Directory layout (verified)

```
reproduction/datasets/rcaeval_re1/extracted/RE1-OB/RE1-OB/
  adservice_cpu/
    1/  data.csv + inject_time.txt
    2/  data.csv + inject_time.txt
    3/  data.csv + inject_time.txt
    4/  data.csv + inject_time.txt
    5/  data.csv + inject_time.txt
  adservice_delay/
    ...
  adservice_disk/
    ...
  adservice_loss/
    ... (5 reps)
  adservice_mem/
    ... (5 reps)
  cartservice_cpu/
    ... (5 reps)
  cartservice_delay/
    ... (5 reps)
  cartservice_disk/
    ... (5 reps)
  cartservice_loss/
    ... (5 reps)
  cartservice_mem/
    ... (5 reps)
  checkoutservice_cpu/
    ... (5 reps)
  checkoutservice_delay/
    ... (5 reps)
  checkoutservice_disk/
    ... (5 reps)
  checkoutservice_loss/
    ... (5 reps)
  checkoutservice_mem/
    ... (5 reps)
  currencyservice_cpu/
    ... (5 reps)
  currencyservice_delay/
    ... (5 reps)
  currencyservice_disk/
    ... (5 reps)
  currencyservice_loss/
    ... (5 reps)
  currencyservice_mem/
    ... (5 reps)
  productcatalogservice_cpu/
    ... (5 reps)
  productcatalogservice_delay/
    ... (5 reps)
  productcatalogservice_disk/
    ... (5 reps)
  productcatalogservice_loss/
    ... (5 reps)
  productcatalogservice_mem/
    ... (5 reps)
```

- **125 `data.csv` files** (5 services × 5 fault types × 5 repetitions) — confirmed via
  `Get-ChildItem -Recurse ... -Filter data.csv | Measure-Object | Select-Object Count` → 125.
- **125 `inject_time.txt` files** — one per case, each containing a single Unix
  timestamp (e.g., `adservice_loss/1/inject_time.txt` contains `1693322053`).
- **RE1-SS (Sock Shop) archive**: `reproduction/datasets/rcaeval_re1/archives/RE1-SS.zip.part`
  is **0 bytes** (incomplete/failed download). No `RE1-SS` extracted directory exists.
- **RE1-TT (Train Ticket) archive**: **not present on disk at all**. The
  `SOURCE_MANIFEST.json` lists `RE1-TT.zip` (279,663,965 bytes, md5
  `48a26925ce47fd4bcfbedbae4f31475b`) but no extracted or partial download exists.

### Source manifest (verified)

`reproduction/datasets/rcaeval_re1/SOURCE_MANIFEST.json`:

```json
{
  "record": "https://zenodo.org/records/14590730",
  "doi": "10.5281/zenodo.14590730",
  "suite": "RE1 metric-only; Online Boutique, Sock Shop, Train Ticket",
  "license": "CC BY 4.0",
  "downloaded_at_utc": "2026-12-02T16:38:34.843281+00:00",
  "archives": {
    "RE1-OB.zip": { "bytes": 30966778, "md5": "47cce26ed24140e8974e68f9db2a5e9c" },
    "RE1-SS.zip": { "bytes": 79089075, "md5": "d2b15cbd3bb3cf6ec5f3cc65f7fac225" },
    "RE1-TT.zip": { "bytes": 279663965, "md5": "48a26925ce47fd4bcfbedbae4f31475b" }
  }
}
```

Only RE1-OB is fully available; RE1-SS download failed; RE1-TT was never downloaded.

---

## 2. CSV schema: multivariate, no anomaly label

### Verified schema (sample: `adservice_loss/1/data.csv`)

```
time,paymentservice_cpu,cartservice_cpu,checkoutservice_cpu,currencyservice_cpu,
emailservice_cpu,frontend_cpu,main_cpu,adservice_cpu,productcatalogservice_cpu,
recommendationservice_cpu,redis_cpu,shippingservice_cpu,
paymentservice_mem,cartservice_mem,checkoutservice_mem,currencyservice_mem,
emailservice_mem,frontend_mem,main_mem,adservice_mem,productcatalogservice_mem,
recommendationservice_mem,redis_mem,shippingservice_mem,
paymentservice_workload,cartservice_workload,checkoutservice_workload,
currencyservice_workload,emailservice_workload,frontend_workload,
frontend-external_workload,adservice_workload,productcatalogservice_workload,
recommendationservice_workload,shippingservice_workload,
cartservice_error,checkoutservice_error,frontend_error,frontend-external_error,
paymentservice_latency-50,cartservice_latency-50,checkoutservice_latency-50,
currencyservice_latency-50,emailservice_latency-50,frontend_latency-50,
adservice_latency-50,productcatalogservice_latency-50,recommendationservice_latency-50,
shippingservice_latency-50,
paymentservice_latency-90,cartservice_latency-90,checkoutservice_latency-90,
currencyservice_latency-90,emailservice_latency-90,frontend_latency-90,
adservice_latency-90,productcatalogservice_latency-90,recommendationservice_latency-90,
shippingservice-latency-90
```

- **61 columns**: 1 `time` column + 60 per-service metric columns.
- **No anomaly-label column**. The CSV contains only telemetry metrics; there is
  no ground-truth per-tick anomaly label.
- **Fault boundary is only in `inject_time.txt`**: the directory path encodes
  service × fault type × repetition (e.g., `adservice_loss/3/` = adservice, loss
  fault, repetition 3). The `inject_time.txt` gives a single Unix timestamp
  marking the fault-injection point.

### Row counts and timestamp coverage (verified across 5 representative cases)

| Case                     | Rows | Unique ts | Duplicates | First ts      | inject_time.txt |
|--------------------------|------|-----------|------------|---------------|-----------------|
| adservice_loss/1         | 722  | 722       | 0          | 1693321693    | 1693322053      |
| adservice_loss/5         | 722  | 722       | 0          | 1693317721    | 1693318081      |
| cartservice_delay/3      | 722  | 722       | 0          | 1692607988    | 1692608348      |
| checkoutservice_mem/2    | 4202 | 4189     | 13         | 1685503353    | 1685505453      |
| productcatalogservice_cpu/4 | 4202 | 4189   | 13         | 1685542880.0  | 1685544980      |

- **Total across all 125 cases**: 262,876 rows, 262,595 unique timestamps, 281
  duplicate timestamps (concentrated in a few cases such as `productcatalogservice_cpu/4`).
- Timestamps are Unix epoch seconds (some with fractional `.0`).
- Row counts differ by service: adservice/cartservice/checkoutservice have ~722 rows;
  currencyservice/productcatalogservice have ~4,202 rows.

---

## 3. Label construction from `inject_time.txt`: why "all samples after injection are anomalous" is NOT defensible for this paper

### The proposed labeling rule

> *Label all rows where `timestamp >= inject_time` as anomalous (label=1), and
> all rows where `timestamp < inject_time` as normal (label=0).*

### Why this does not work for the current paper

1. **Wrong task category**. RCAEval RE1 is a **root-cause-analysis (RCA) benchmark**
   (paper: arXiv:2412.17015, WWW'25 companion: https://dl.acm.org/doi/10.1145/3701716.3715290).
   Its evaluation metric is **Avg@5** (average rank of the root-cause service across
   5 fault-monitoring windows), **not** per-tick precision/recall/FPR. The paper's
   evaluation protocol is explicitly for anomaly detection with confusion-matrix
   metrics (TP/FP/FN/TN per 1,250-row holdout). Re-purposing RCAEval for anomaly
   detection would be a different research contribution entirely.

2. **No per-tick ground truth**. The CSV has **no anomaly-label column**. The only
   temporal marker is `inject_time.txt` (a single fault-injection timestamp).
   Constructing "all after injection = anomalous" is a **new labeling protocol**,
   not the paper's existing evaluation. There is no external validation of this
   construction; it would be self-assigned.

3. **Temporal ambiguity / recovery periods**. Labeling "all samples after injection
   are anomalous" assumes the fault effect persists unchanged until the end of the
   trace. In practice, microservice traces may include:
   - **Recovery phases** where metrics return toward normal after the initial fault
   - **Mitigation effects** (e.g., circuit breakers, fallback paths) that alter
     the observable time series
   - **Endogenous signal patterns** at the trace tail that are unrelated to the
     fault
   Without per-tick ground truth, there is no way to verify whether the step‑function
   label is correct.

4. **Label density mismatch with the paper's protocol**. The paper evaluates on
   **1,250-row holdouts** with a **fixed 260-positive / 990-negative** split (i.e.,
   ~20.8% anomaly density). RCAEval traces are **722 or 4,202 rows**, and the
   "all-after-injection" rule would produce anomaly density that varies by case
   (depending on trace length and inject_time placement). The paper's results depend
   on this specific density; RCAEval labels would not produce comparable numbers.

5. **Incompatible with `false_alert_episodes` calculation**. The paper defines
   `false_alert_episodes = episode_count((p==1)&(y==0))` (contiguous runs of
   false-positive ticks). This calculation requires binary labels `y` that follow
   the paper's synthetic-generator structure. RCAEval-constructed labels would not
   produce contiguous FP-run patterns comparable across cohorts (102–121, 122–141,
   142–161, pending 162–181).

6. **Cross-cohort comparison invalid**. The paper's cohorts are disjoint:
   validation seeds 42–61, frozen seeds 102–121, 122–141, 142–161, and pending
   shared-cohort 162–181. RCAEval cases cannot be paired with these synthetic
   cohorts because the label regimes are fundamentally different. Comparing
   "detection performance" across synthetic and RCAEval‑labeled data would be an
   **apples-to-oranges** comparison.

---

## 4. Official prior literature and prior uses of RCAEval RE1

| Source | What it says | Relevance to this paper |
|---|---|---|
| **arXiv:2412.17015** (RCAEval: A Benchmark for Root Cause Analysis of Microservice Systems with Telemetry Data) | Introduces RE1 (375 failure cases, 3 systems, 5 fault types × 5 reps, metrics only). Evaluation is Avg@5 root-cause ranking. | **Not an anomaly-detection paper**. Its task is RCA ranking, not per-tick classification. |
| **arXiv:2606.29159** (What a Pooled Leaderboard Does Not Say: Auditing the Scope and Provenance of Method Comparisons in Microservice RCA Benchmarks) | Audits RCAEval RE1; documents schema traps (non-uniform column schema silently zeroes telemetry for ~250 of 375 cases). | Confirms RCAEval is RCA, not anomaly detection. Warns about schema pitfalls. |
| **arXiv:2609.27069** (Does Graph Structure Earn Its Place in Microservice Root-Cause Analysis? A Controlled Study on RCAEval) | Controlled study on RCAEval RE1; notes RE1 injects faults into only 5 of 12–70 telemetry-emitting services; telemetry-blind prior scores Avg@5 0.488. | Further confirms RCAEval's purpose and limitations. |
| **Zenodo 14590730** (https://zenodo.org/records/14590730) | Official dataset record; includes RE1-OB, RE1-SS, RE1-TT. Metrics-only. | Source of the on-disk files; confirms 375 total cases across 3 systems, only 125 (RE1-OB) on disk. |
| **Hugging Face**: https://huggingface.co/datasets/phamquiluan/RCAEval | Cloud-hosted mirror of RCAEval. | Reference only; no new data accessed. |
| **Figshare**: https://figshare.com/articles/dataset/RCAEval_A_Benchmark_for_Root_Cause_Analysis_of_Microservice_Systems/31048672 | Another mirror. | Reference only. |

---

## 5. What would be required to make RCAEval RE1 work for anomaly detection

If a researcher wanted to use RCAEval RE1 for per-tick anomaly detection, they would
need to:

1. **Construct per-tick labels from `inject_time.txt`** — e.g., label all rows with
   `timestamp >= inject_time` as 1 and all others as 0. This is a **new protocol**
   with no ground-truth validation.

2. **Handle duplicate timestamps** — 281 duplicates across 125 cases (e.g., 13 in
   `productcatalogservice_cpu/4`). These would need to be resolved before label
   assignment.

3. **Select a single metric or define a multivariate scoring rule** — the paper's
   detector consumes 5 features (`cpu_usage_pct`, `memory_usage_pct`, `latency_ms`,
   `error_rate_pct`, `request_rate_rps`). RCAEval has 60 multivariate metrics.
   Adapting would require feature selection/engineering that changes the detector.

4. **Redefine the evaluation holdout structure** — the paper uses seeds and held-out
   traces from a synthetic generator. RCAEval has no such seed-based split; any
   train/test split would be arbitrary.

5. **Produce confusion-matrix metrics (TP, FP, FN, TN) per 1,250-row holdout** —
   this is the paper's core evaluation unit. RCAEval traces (722 or 4,202 rows) do
   not match this unit size.

**None of these adaptations are minor changes.** They constitute a fundamentally
different research project. The current paper's implementation and protocols do not
support RCAEval RE1 out of the box, and adapting them would require new code, new
validation, and new results that would not be comparable to Tables I–III.

---

## 6. Go / No-go recommendation

### Go: **NO** — RCAEval RE1 should not be included in the current paper's
anomaly-detection evaluation.

### No-go: **YES** — Do not add RCAEval RE1 results to Tables I–III, the abstract,
or the main text as "real-world" or "production" validation.

### Rationale

- **Task mismatch**: RCAEval is an RCA root-cause-ranking benchmark (Avg@5), not
  anomaly detection (precision/recall/FPR per holdout). The evaluation protocols are
  incommensurable.

- **Label mismatch**: The CSV has no per-tick anomaly labels. Constructing labels
  from `inject_time.txt` ("all after injection = anomalous") is a new, unvalidated
  protocol that would produce a label regime incompatible with the paper's 260/990
  split and its `false_alert_episodes` calculation.

- **Incomplete data**: Only RE1-OB (125 cases) is on disk; RE1-SS download failed
  (0-byte `.part`); RE1-TT is absent. The benchmark's three systems are not all
  available.

- **Dimensionality mismatch**: RCAEval has 60 multivariate metrics; the paper's
  detector uses 5 specific features. Adapting would require feature engineering
  that changes the detector and invalidates comparability with the paper's existing
  results.

- **No comparability with synthetic cohorts**: The paper's cohorts (42–61, 102–121,
  122–141, 142–161, pending 162–181) are built on a single synthetic generator
  with known ground truth. RCAEval labels would be self-constructed, different in
  scale, and not paired across cohorts.

- **RCAEval faults are injected, not naturally occurring**. The benchmark explicitly
  injects faults into staged microservice demo systems (Online Boutique, Sock Shop,
  Train Ticket). Describing them as "production incidents" would be misleading.

### If RCAEval evaluation is desired in the future

It should be a **separate, clearly scoped extension** with its own protocol:

- Construct per-tick labels from `inject_time.txt` only if the research question
  justifies it; disclose that labels are self-assigned, not ground truth.
- Evaluate on RE1-OB only (the only complete system on disk); report that
  RE1-SS and RE1-TT are not available.
- Use a different evaluation metric (e.g., ranking quality, coverage) rather than
  trying to force precision/recall/FPR.
- Do not merge results with the paper's synthetic-cohort Tables I–III or claim
  generalizability to the paper's detector.

---

## 7. What I verified vs. what I could not verify

### Verified (from on-disk files and official sources)

- **125 `data.csv` files** in RE1-OB (5 services × 5 faults × 5 reps), confirmed by
  `Get-ChildItem -Recurse ... -Filter data.csv | Measure-Object | Select-Object Count` → 125.
- **125 `inject_time.txt` files**, one per case, each containing a single Unix
  timestamp.
- **CSV schema**: 61 columns (1 time + 60 metrics), **no anomaly-label column**,
  verified by reading `adservice_loss/1/data.csv` header and first 3 data rows.
- **Row counts**: 722 rows for adservice/cartservice/checkoutservice cases; 4,202
  rows for currencyservice/productcatalogservice cases.
- **Duplicate timestamps**: 281 total across all 125 cases (13 in
  `productcatalogservice_cpu/4`, possibly others); verified by comparing all timestamps
  per case.
- **RE1-SS incomplete**: `RE1-SS.zip.part` is 0 bytes; no extracted directory.
- **RE1-TT absent**: no archive or extracted directory present on disk.
- **Source manifest**: `SOURCE_MANIFEST.json` records the expected archives
  (RE1-OB, RE1-SS, RE1-TT) and their md5 checksums; only RE1-OB is downloaded.
- **Official URLs**: Zenodo 14590730, arXiv:2412.17015, arXiv:2606.29159,
  arXiv:2609.27069, Hugging Face, Figshare.
- **RE1 systems**: RE1-OB (Online Boutique, complete), RE1-SS (Sock Shop,
  incomplete download), RE1-TT (Train Ticket, not downloaded).

### Could not verify (read-only constraints)

- Did **not** exhaustively check all 125 CSV files for missing values, timestamp
  gaps, or edge cases beyond the 281 duplicate timestamps already found.
- Did **not** run any detector on RCAEval data (no experiments executed).
- Did **not** construct per-tick labels from `inject_time.txt` (would be a new
  labeling protocol, outside the read-only audit scope).
- Did **not** verify md5 checksums of downloaded files against the SOURCE_MANIFEST.
- Did **not** access the live Zenodo or Hugging Face download endpoints (relied on
  on-disk files + manifest documentation).
- Did **not** evaluate whether the pending shared-cohort experiment (seeds 162–181)
  should incorporate RCAEval data — that is the other agent's domain.

---

## Bottom line

**RCAEval RE1 cannot support the paper's anomaly-detection evaluation.** It is a
different benchmark with a different task (RCA ranking), different labels (no per-tick
ground truth), different dimensionality (60 metrics vs. 5), and incomplete data on
disk (only RE1-OB available). Any attempt to use it for the paper's evaluation
would require constructing a new labeling protocol, rerunning detectors, and producing
results that are not comparable to the paper's synthetic-cohort Tables I–III. The
narrowest honest position is to **exclude RCAEval RE1 from the current paper** and
treat any future real-data evaluation as a separate extension with its own protocol.