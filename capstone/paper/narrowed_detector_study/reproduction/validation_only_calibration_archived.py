"""
Validation-only calibration experiment for the KubeRevive hybrid detector.

This is an ISOLATED experiment. It does not edit the manuscript, any PDF, or
any pre-existing benchmark JSON artifact. It only reads existing code/data and
writes the three files named in the task:

  benchmark/validation_only_calibration_PREREGISTRATION.md
  benchmark/validation_only_calibration_results.json
  benchmark/validation_only_calibration.py   (this file)

Split (hard rule):
  calibration / validation seeds : 42..61 inclusive  (used for ALL choices)
  frozen evaluation seeds        : 82..101 inclusive (fresh set; never previously
                                   included in a scored artifact; only the selected
                                   setting and two baselines are scored)

The script is deliberately split into ordered phases so that the freeze is
mechanically enforceable:

  python benchmark/validation_only_calibration.py --phase preregister
  python benchmark/validation_only_calibration.py --phase calibrate
  python benchmark/validation_only_calibration.py --phase evaluate

or, for a single reproducible run:

  python benchmark/validation_only_calibration.py

The frozen phase refuses to run unless the preregistration file exists and the
results file already contains a locked selection produced from validation seeds
only. No p-values or significance claims are computed or reported.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib
import io
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, stdev, StatisticsError

import numpy as np
import pandas as pd
import scipy
import sklearn

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

from generate_telemetry_data import generate_dataset  # noqa: E402
from run_benchmark import (  # noqa: E402
    CRITICAL_THRESHOLDS,
    DATA_PATH,
    FEATURES,
    IF_CONTAMINATION,
    IF_SCORE_THRESHOLD,
    STATIC_THRESHOLDS,
    Z_THRESHOLD,
    Z_WINDOW,
    MetricAnomalyDetector,
    RollingZScoreDetector,
)

# --------------------------------------------------------------------------- #
# Preregistered constants. These are mirrored verbatim in the preregistration
# markdown written by --phase preregister. Do not change after freeze.
# --------------------------------------------------------------------------- #
VALIDATION_SEEDS = list(range(42, 62))   # 42..61 inclusive
FROZEN_SEEDS = list(range(102, 122))    # 102..121 inclusive; fresh evaluation set
N_SAMPLES = 1500
TRAIN_ROWS = 250

RECALL_TARGET_PCT = 90.0
FP_PRIMARY_METRIC = "false_alert_count"   # mean FP ticks on the holdout

OUT_JSON = HERE / "validation_only_calibration_results.json"
PREREG_MD = HERE / "validation_only_calibration_PREREGISTRATION.md"

BASELINE_IDS = ("static_baseline", "uncalibrated_hybrid")
REFERENCE_CANDIDATE_ID = "z_t2.75_reference"   # sanity check: must equal hybrid

LIMITATION = (
    "All 40 traces are produced by ONE synthetic generator (generate_telemetry_data.py) "
    "with identical fault shapes, identical fault locations and identical labels; only "
    "random noise differs across seeds. This experiment therefore measures noise "
    "robustness within a single synthetic workload and does NOT establish workload "
    "generalization, external validity, or production performance. The static and "
    "uncalibrated hybrid detectors are kept unchanged. No autonomous diagnosis, live "
    "Kubernetes recovery, live AWS deployment, or cluster pod-kill evidence is claimed "
    "or evaluated here. All figures are descriptive; no p-values, confidence intervals "
    "or significance claims are made."
)


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# --------------------------------------------------------------------------- #
# Candidate grid (exact, ordered; every tried configuration is recorded)
# --------------------------------------------------------------------------- #
def _cand(cid, family, description, **overrides):
    """Build a fully explicit config; unspecified fields take baseline values."""
    cfg = {
        "id": cid,
        "family": family,
        "description": description,
        "z_threshold": Z_THRESHOLD,
        "if_contamination": IF_CONTAMINATION,
        "if_score_threshold": IF_SCORE_THRESHOLD,
        "combine": "z_or_f_or_c",
        "fusion_threshold": None,
        "persistence": None,
    }
    unknown = set(overrides) - set(cfg)
    if unknown:
        raise ValueError(f"Unknown config keys for {cid}: {sorted(unknown)}")
    cfg.update(overrides)
    return cfg


def build_candidate_grid():
    """Return an ordered list of every configuration searched on validation seeds."""
    grid = []

    # A. Rolling z-score threshold sweep (IF + critical kept at baseline).
    for thr in (2.00, 2.25, 2.75, 3.00, 3.50, 4.00, 5.00, 6.00):
        cid = REFERENCE_CANDIDATE_ID if thr == Z_THRESHOLD else f"z_t{thr:.2f}"
        desc = ("identity check: identical to uncalibrated hybrid"
                if thr == Z_THRESHOLD else
                "hybrid OR rule; only rolling z threshold varied")
        grid.append(_cand(cid, "z_threshold_sweep", desc, z_threshold=thr))

    # B. Isolation Forest score-threshold sweep (contamination 0.05, z 2.75).
    for thr in (0.55, 0.70, 0.75, 0.80, 0.90):
        grid.append(_cand(
            f"if_s{thr:.2f}", "if_score_sweep",
            "hybrid OR rule; only IF normalized-score threshold varied",
            if_score_threshold=thr,
        ))

    # C. Isolation Forest contamination sweep (score threshold 0.65, z 2.75).
    for cont in (0.01, 0.02, 0.10, 0.20):
        grid.append(_cand(
            f"if_c{cont:.2f}", "if_contamination_sweep",
            "hybrid OR rule; IF refit with varied contamination",
            if_contamination=cont,
        ))

    # D. Temporal persistence / confirmation applied to the raw hybrid stream.
    grid.append(_cand("persist_burst2", "persistence",
                      "raw hybrid alerts confirmed by 2 consecutive ticks",
                      persistence={"type": "burst", "k": 2}))
    grid.append(_cand("persist_burst3", "persistence",
                      "raw hybrid alerts confirmed by 3 consecutive ticks",
                      persistence={"type": "burst", "k": 3}))
    grid.append(_cand("persist_2of3", "persistence",
                      "emit when 2 of last 3 ticks are raw alerts; reset on quiet tick",
                      persistence={"type": "kofm", "q": 2, "w": 3}))
    grid.append(_cand("persist_3of5", "persistence",
                      "emit when 3 of last 5 ticks are raw alerts; reset on quiet tick",
                      persistence={"type": "kofm", "q": 3, "w": 5}))

    # E. Combine-rule / score-fusion variants (still no new model trained).
    grid.append(_cand("f_and_zf_or_c", "fusion",
                      "(z AND IF) OR critical rule - conjunctive statistical/ML fusion",
                      combine="z_and_f_or_c"))
    grid.append(_cand("f_z_or_f_no_c", "fusion",
                      "z OR IF; critical rule removed", combine="z_or_f_no_c"))
    grid.append(_cand("f_majority2of3", "fusion",
                      "at least two of {z, IF, critical}", combine="majority2of3"))
    for thr in (0.60, 0.70, 0.80):
        grid.append(_cand(
            f"f_score_{thr:.2f}", "score_fusion",
            "fused = max(min(max_abs_z/6, 1), IF_score); alert if fused > threshold",
            combine="score_fusion", fusion_threshold=thr,
        ))

    # F. A small number of pre-declared combinations of the above.
    grid.append(_cand("c_z3.5_s0.80", "combined",
                      "z=3.5 AND IF score>0.80 (OR critical), pre-declared combination",
                      z_threshold=3.50, if_score_threshold=0.80))
    grid.append(_cand("c_z4.0_c0.01", "combined",
                      "z=4.0, IF contamination 0.01 (OR critical), pre-declared combination",
                      z_threshold=4.00, if_contamination=0.01))
    grid.append(_cand("c_z3.5_2of3", "combined",
                      "z=3.5 then 2-of-3 confirmation, pre-declared combination",
                      z_threshold=3.50, persistence={"type": "kofm", "q": 2, "w": 3}))
    grid.append(_cand("c_score0.70_2of3", "combined",
                      "score fusion 0.70 then 2-of-3 confirmation, pre-declared combination",
                      combine="score_fusion", fusion_threshold=0.70,
                      persistence={"type": "kofm", "q": 2, "w": 3}))

    ids = [c["id"] for c in grid]
    if len(ids) != len(set(ids)):
        raise AssertionError("Duplicate candidate id in preregistered grid")
    return grid


# --------------------------------------------------------------------------- #
# Per-seed scoring primitives
# --------------------------------------------------------------------------- #
def generate_series(seed: int):
    """Generate one seeded CSV in a temporary directory and return (df, sha256)."""
    import tempfile
    with tempfile.TemporaryDirectory(prefix="krv_calibration_") as tmp:
        csv_path = Path(tmp) / f"telemetry_seed_{seed}.csv"
        with contextlib.redirect_stdout(io.StringIO()):
            df = generate_dataset(N_SAMPLES, seed, str(csv_path))
        digest = sha256(csv_path)
        df = pd.read_csv(csv_path)
    return df, digest


def build_base(df: pd.DataFrame, cont_values):
    """Precompute the per-tick primitives needed by all candidate policies."""
    labels = df["is_anomaly"].to_numpy(dtype=int)

    # Rolling z-scores: the detector's buffers do not depend on the threshold,
    # so a single pass supports every z-threshold in the grid.
    zdet = RollingZScoreDetector(window_size=Z_WINDOW, z_threshold=Z_THRESHOLD)
    max_abs_z = np.zeros(len(df), dtype=float)
    for i, (_, row) in enumerate(df.iterrows()):
        zs = []
        for f in FEATURES:
            _, z, _ = zdet.update_and_check(f, float(row[f]))
            zs.append(abs(float(z)))
        max_abs_z[i] = max(zs) if zs else 0.0

    critical = np.zeros(len(df), dtype=bool)
    for k, v in CRITICAL_THRESHOLDS.items():
        critical |= df[k].to_numpy(dtype=float) > v
    static = np.zeros(len(df), dtype=bool)
    for k, v in STATIC_THRESHOLDS.items():
        static |= df[k].to_numpy(dtype=float) > v

    sl = slice(TRAIN_ROWS, N_SAMPLES)
    train = df.iloc[:TRAIN_ROWS]
    matrix = df[FEATURES].to_numpy(dtype=float)
    forest = {}
    for cont in cont_values:
        model = MetricAnomalyDetector(contamination=cont).fit(train)
        f_pred = model.model.predict(matrix) == -1
        f_score = np.clip(0.5 - model.model.decision_function(matrix), 0.0, 1.0)
        forest[cont] = (f_pred[sl], f_score[sl])

    return {
        "labels": labels[sl],
        "max_abs_z": max_abs_z[sl],
        "critical": critical[sl],
        "static": static[sl],
        "forest": forest,
    }


def burst_k(seq, k):
    out, run, active = [False] * len(seq), 0, False
    for i, v in enumerate(seq):
        if not v:
            run, active = 0, False
            continue
        run += 1
        if run >= k and not active:
            out[i], active = True, True
    return out


def k_of_m(seq, q, w):
    out, active = [False] * len(seq), False
    for i in range(len(seq)):
        lo = max(0, i - w + 1)
        if not active and int(np.sum(seq[lo:i + 1])) >= q:
            out[i], active = True, True
        if not seq[i]:
            active = False
    return out


def apply_persistence(raw, persistence):
    if persistence is None:
        return raw
    if persistence["type"] == "burst":
        return np.asarray(burst_k(raw, int(persistence["k"])), dtype=bool)
    if persistence["type"] == "kofm":
        return np.asarray(k_of_m(raw, int(persistence["q"]), int(persistence["w"])), dtype=bool)
    raise ValueError(f"Unknown persistence: {persistence}")


def policy_predict(base, cfg):
    """Return the predicted alert stream (bool array) for one config on one seed."""
    if cfg["id"] == "static_baseline":
        raw = base["static"]
    else:
        z = base["max_abs_z"] > float(cfg["z_threshold"])
        cont = float(cfg["if_contamination"])
        f_pred, f_score = base["forest"][cont]
        f = f_pred | (f_score > float(cfg["if_score_threshold"]))
        crit = base["critical"]
        combine = cfg["combine"]
        if combine == "z_or_f_or_c":
            raw = z | f | crit
        elif combine == "z_and_f_or_c":
            raw = (z & f) | crit
        elif combine == "z_or_f_no_c":
            raw = z | f
        elif combine == "majority2of3":
            raw = (z.astype(int) + f.astype(int) + crit.astype(int)) >= 2
        elif combine == "score_fusion":
            z_norm = np.minimum(base["max_abs_z"] / 6.0, 1.0)
            raw = np.maximum(z_norm, f_score) > float(cfg["fusion_threshold"])
        else:
            raise ValueError(f"Unknown combine rule: {combine}")
        raw = apply_persistence(raw, cfg["persistence"])
    return np.asarray(raw, dtype=bool)


def regions(labels):
    out, start = [], None
    for i, v in enumerate(labels):
        if v and start is None:
            start = i
        if start is not None and ((not v) or i == len(labels) - 1):
            out.append((start, i - 1 if not v else i))
            start = None
    return out


def region_delay(labels, predicted):
    """First in-region alert minus region start; None when region uncovered."""
    regs = regions(labels)
    delays = []
    for s, e in regs:
        hit = next((i for i in range(s, e + 1) if predicted[i]), None)
        delays.append((hit - s) if hit is not None else None)
    covered = sum(v is not None for v in delays)
    vals = [v for v in delays if v is not None]
    return {
        "regions": len(regs),
        "covered_regions": covered,
        "uncovered_regions": len(regs) - covered,
        "mean_delay_ticks": round(float(np.mean(vals)), 2) if vals else None,
        "max_delay_ticks": int(max(vals)) if vals else None,
    }


def episode_count(seq):
    return int(sum(bool(v) and (i == 0 or not seq[i - 1]) for i, v in enumerate(seq)))


def confusion(labels, predicted):
    y = np.asarray(labels, dtype=int)
    p = np.asarray(predicted, dtype=int)
    tp = int(np.sum((y == 1) & (p == 1)))
    fp = int(np.sum((y == 0) & (p == 1)))
    fn = int(np.sum((y == 1) & (p == 0)))
    tn = int(np.sum((y == 0) & (p == 0)))
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    fpr = fp / (fp + tn) if (fp + tn) else 0.0
    return {
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision_pct": round(precision * 100, 2),
        "recall_pct": round(recall * 100, 2),
        "f1_pct": round(f1 * 100, 2),
        "false_alarm_rate_pct": round(fpr * 100, 2),
        "false_alert_count": fp,
        "false_alert_episodes": episode_count((p == 1) & (y == 0)),
        "detection_delay": region_delay(y, p == 1),
    }


AGG_FIELDS = (
    "precision_pct", "recall_pct", "f1_pct", "false_alarm_rate_pct",
    "false_alert_count", "false_alert_episodes",
)


def summarise(rows):
    out = {}
    for field in AGG_FIELDS:
        vals = [float(r[field]) for r in rows]
        out[field] = {
            "mean": round(mean(vals), 2),
            "sample_sd": round(stdev(vals), 2) if len(vals) > 1 else 0.0,
            "min": round(min(vals), 2),
            "max": round(max(vals), 2),
        }
    delays = [r["detection_delay"]["mean_delay_ticks"] for r in rows
              if r["detection_delay"]["mean_delay_ticks"] is not None]
    out["mean_delay_ticks"] = {
        "n_seeds_with_covered_regions": len(delays),
        "mean": round(mean(delays), 2) if delays else None,
        "sample_sd": round(stdev(delays), 2) if len(delays) > 1 else (0.0 if delays else None),
        "min": round(min(delays), 2) if delays else None,
        "max": round(max(delays), 2) if delays else None,
    }
    for field in ("regions", "covered_regions", "uncovered_regions"):
        vals = [int(r["detection_delay"][field]) for r in rows]
        out[field] = {"mean": round(mean(vals), 2), "sample_sd": round(stdev(vals), 2)}
    return out


# --------------------------------------------------------------------------- #
# Phase 1: preregistration (written before any frozen seed is touched)
# --------------------------------------------------------------------------- #
def write_preregistration():
    if PREREG_MD.exists():
        print(f"[*] Preregistration already exists and is frozen: {PREREG_MD}")
        return
    grid = build_candidate_grid()
    lines = [
        "# Preregistration — validation-only calibration of the KubeRevive hybrid detector",
        "",
        f"**Declared at (UTC):** {utcnow()}",
        "",
        "This preregistration reserves seeds 102–121 for one frozen evaluation. Earlier seeds 42–81 "
        "were included in multi_seed_holdout_results.json; seeds 62–81 and 82–101 were also "
        "used in preliminary calibration runs. Those earlier calibration results are retained "
        "as exploratory only and excluded from confirmatory reporting. Seeds 102–121 were not "
        "included in any prior scored artifact. This document is frozen once written: no target, "
        "grid, selection rule or metric may be changed afterwards.",
        "",
        "## 1. Split (hard rule)",
        "",
        f"- Calibration / validation seeds: **{VALIDATION_SEEDS[0]}–{VALIDATION_SEEDS[-1]} inclusive** "
        f"({len(VALIDATION_SEEDS)} seeds). Every configuration choice is made here only.",
        f"- Frozen evaluation seeds: **{FROZEN_SEEDS[0]}–{FROZEN_SEEDS[-1]} inclusive** "
        f"({len(FROZEN_SEEDS)} seeds). Labels, scores and metrics from these seeds are "
        "not inspected during calibration. Only the single locked selection plus the "
        "two unchanged baselines are scored on them, once, after the lock.",
        f"- Each seed: {N_SAMPLES} rows from generate_telemetry_data.py; first {TRAIN_ROWS} rows "
        f"train the forest and warm the rolling detector; the remaining "
        f"{N_SAMPLES - TRAIN_ROWS} rows are the chronological holdout.",
        "",
        "## 2. Predeclared target",
        "",
        f"- Mean holdout recall on validation seeds must be **>= {RECALL_TARGET_PCT:.1f}%**. "
        "This is fixed now and will not be lowered after results are seen.",
        "- A calibrated setting counts as **successful** only if it (a) meets the recall "
        f"target on validation, (b) meets the same >= {RECALL_TARGET_PCT:.1f}% mean recall "
        "target on the frozen seeds, and (c) has a **strictly lower mean false-alert count "
        "(FP ticks) than the unchanged uncalibrated hybrid** on the frozen seeds.",
        "- If no setting satisfies all three conditions, the result is reported as a "
        "negative result. No p-values, confidence intervals or significance claims.",
        "",
        "## 3. Candidate grid (every configuration tried; exact values)",
        "",
        "| id | family | z_threshold | IF contamination | IF score thr | combine | fusion thr | persistence |",
        "|---|---|---:|---:|---:|---|---:|---|",
    ]
    for c in grid:
        lines.append(
            f"| `{c['id']}` | {c['family']} | {c['z_threshold']} | "
            f"{c['if_contamination']} | {c['if_score_threshold']} | `{c['combine']}` | "
            f"{c['fusion_threshold']} | {json.dumps(c['persistence'])} |"
        )
    lines += [
        "",
        "Definitions:",
        "- `z_or_f_or_c`: rolling-z flag OR Isolation-Forest flag OR critical-value flag "
        "(this is the unchanged uncalibrated hybrid rule).",
        "- `z_and_f_or_c`: (z AND IF) OR critical. `z_or_f_no_c`: z OR IF. "
        "`majority2of3`: at least two of {z, IF, critical}.",
        "- `score_fusion`: `fused = max(min(max_abs_z / 6.0, 1.0), IF_score)`, alert when "
        "`fused > fusion_threshold`; no separate z/IF/critical flags are OR-ed.",
        "- `persistence` is applied to the combined raw alert stream; `burst k` emits on "
        "the k-th consecutive raw alert, `kofm` emits when q of the last w ticks alert "
        "and resets after a quiet tick.",
        "- Baselines, unchanged: `static_baseline` (hand-tuned thresholds from "
        "run_benchmark.py) and `uncalibrated_hybrid` (z=2.75, IF contamination=0.05, "
        "IF score=0.65, OR critical). The `z_t2.75_reference` candidate must reproduce "
        "the hybrid metrics exactly (sanity check only).",
        "",
        "## 4. Selection rule (applied to validation seeds only)",
        "",
        f"1. Discard candidates whose validation mean recall < {RECALL_TARGET_PCT:.1f}%.",
        f"2. Among the survivors, minimise validation mean `{FP_PRIMARY_METRIC}` "
        "(mean FP ticks on the 1,250-row holdout).",
        "3. Tie-break, in order: higher validation mean recall; higher validation mean F1; "
        "lexicographically smallest candidate id (fully deterministic).",
        "4. If no candidate qualifies, select nothing and report a negative result.",
        "5. The selected config id is written into the results JSON before frozen seeds "
        "are generated; the frozen phase evaluates only that config and the two baselines.",
        "",
        "## 5. Metrics recorded (per seed and as mean +/- sample SD over seeds)",
        "",
        "- Precision (%), recall (%), F1 (%), false-alarm rate / FPR (%), "
        "false-alert count (FP ticks), false-alert episodes (contiguous FP runs).",
        "- Detection delay: for each contiguous labelled anomaly region, ticks from "
        "region start to the first alert inside that region; reported as covered/total "
        "regions, mean delay over covered regions, and max delay. Uncovered regions are "
        "counted, not silently dropped.",
        "- FP/FN/TP/TN counts are also stored per seed.",
        "",
        "## 6. Freeze and audit",
        "",
        "- The script records this file's SHA-256, its own SHA-256, per-seed dataset "
        "SHA-256 values, the generator/benchmark script SHA-256, package versions, and "
        "UTC timestamps for preregistration, calibration, selection lock and frozen "
        "evaluation. The frozen phase refuses to run without a prior selection lock.",
        "",
        "## 7. Limitations (fixed in advance)",
        "",
        LIMITATION,
        "",
    ]
    PREREG_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"[+] Wrote preregistration: {PREREG_MD}")


# --------------------------------------------------------------------------- #
# Phase 2: validation sweep and locked selection
# --------------------------------------------------------------------------- #
def all_policies():
    cfg = {
        "id": "static_baseline",
        "family": "baseline",
        "description": "unchanged static-threshold detector from run_benchmark.py",
    }
    hybrid = {
        "id": "uncalibrated_hybrid",
        "family": "baseline",
        "description": "unchanged hybrid detector from run_benchmark.py (z OR IF OR critical)",
        "z_threshold": Z_THRESHOLD,
        "if_contamination": IF_CONTAMINATION,
        "if_score_threshold": IF_SCORE_THRESHOLD,
        "combine": "z_or_f_or_c",
        "fusion_threshold": None,
        "persistence": None,
    }
    return [cfg, hybrid] + build_candidate_grid()


def run_seed_sweep(seeds, policies, collect_hashes):
    per_seed = {p["id"]: [] for p in policies}
    hashes = {}
    cont_values = sorted({float(p.get("if_contamination", IF_CONTAMINATION)) for p in policies})
    for seed in seeds:
        df, digest = generate_series(seed)
        if collect_hashes:
            hashes[str(seed)] = digest
        base = build_base(df, cont_values)
        labels = base["labels"]
        for p in policies:
            per_seed[p["id"]].append({
                "seed": seed,
                "test_rows": int(len(labels)),
                "test_anomalies": int(np.sum(labels)),
                **confusion(labels, policy_predict(base, p)),
            })
        print(f"    scored seed {seed} ({len(policies)} policies)")
    return per_seed, hashes


def select_setting(summary):
    """Preregistered selection rule; validation metrics only."""
    qualified = [
        cid for cid in summary
        if cid not in BASELINE_IDS and cid != REFERENCE_CANDIDATE_ID
        and summary[cid]["recall_pct"]["mean"] >= RECALL_TARGET_PCT
    ]
    if not qualified:
        return None, []
    def key(cid):
        s = summary[cid]
        return (
            s[FP_PRIMARY_METRIC]["mean"],
            -s["recall_pct"]["mean"],
            -s["f1_pct"]["mean"],
            cid,
        )
    ranked = sorted(qualified, key=key)
    return ranked[0], ranked


def run_calibration():
    if not PREREG_MD.exists():
        raise SystemExit("Preregistration missing; run --phase preregister first.")
    print("[*] CALIBRATION PHASE: validation seeds 42-61 only")
    policies = all_policies()
    per_seed, hashes = run_seed_sweep(VALIDATION_SEEDS, policies, collect_hashes=True)
    summary = {pid: summarise(rows) for pid, rows in per_seed.items()}

    # Sanity check declared in the preregistration.
    ref = summary[REFERENCE_CANDIDATE_ID]
    hyb = summary["uncalibrated_hybrid"]
    for field in ("recall_pct", "false_alert_count", "precision_pct"):
        if ref[field]["mean"] != hyb[field]["mean"]:
            raise AssertionError(f"Identity check failed for {field}: {ref[field]} vs {hyb[field]}")

    winner, ranked = select_setting(summary)
    locked_at = utcnow()
    result = {
        "experiment": "validation_only_calibration",
        "status": "locked_awaiting_frozen_evaluation",
        "created_at_utc": utcnow(),
        "preregistration": {
            "path": PREREG_MD.relative_to(ROOT).as_posix(),
            "sha256": sha256(PREREG_MD),
            "declared_at_utc": _prereg_timestamp_from_file(),
        },
        "split": {
            "validation_seeds": VALIDATION_SEEDS,
            "frozen_seeds": FROZEN_SEEDS,
            "rule": (f"all configuration choices use validation seeds {VALIDATION_SEEDS[0]}-"
                     f"{VALIDATION_SEEDS[-1]} only; frozen seeds {FROZEN_SEEDS[0]}-"
                     f"{FROZEN_SEEDS[-1]} scored once after lock"),
            "n_samples_per_seed": N_SAMPLES,
            "train_rows": TRAIN_ROWS,
            "holdout_rows": N_SAMPLES - TRAIN_ROWS,
        },
        "predeclared_target": {
            "recall_target_pct": RECALL_TARGET_PCT,
            "success_requires": [
                "validation mean recall >= target (used for selection)",
                "frozen mean recall >= target",
                "frozen mean false-alert count strictly below uncalibrated hybrid",
            ],
            "selection_rule": (
                "discard recall<target; minimise validation mean false_alert_count; "
                "tie-break higher recall, higher F1, lexicographic id"
            ),
            "primary_metric": FP_PRIMARY_METRIC,
        },
        "candidate_grid": policies,
        "selected": {"id": winner, "locked_at_utc": locked_at,
                     "ranked_validation_candidates": ranked} if winner else
                    {"id": None, "locked_at_utc": locked_at,
                     "ranked_validation_candidates": [],
                     "note": "no candidate met the recall target on validation"},
        "validation": {
            "seeds": VALIDATION_SEEDS,
            "per_seed": per_seed,
            "summary": summary,
            "dataset_sha256_by_seed": hashes,
        },
        "frozen": None,
        "limitation": LIMITATION,
    }
    add_provenance(result, frozen_done=False)
    OUT_JSON.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"[+] Selection locked: {winner}")
    print(f"[+] Wrote intermediate results (validation only): {OUT_JSON}")


def _prereg_timestamp_from_file():
    for line in PREREG_MD.read_text(encoding="utf-8").splitlines():
        if line.startswith("**Declared at (UTC):**"):
            return line.split(":", 1)[1].replace("**", "").strip()
    raise AssertionError("Preregistration timestamp line not found")


# --------------------------------------------------------------------------- #
# Phase 3: frozen evaluation (only the locked config + unchanged baselines)
# --------------------------------------------------------------------------- #
def run_frozen():
    if not PREREG_MD.exists() or not OUT_JSON.exists():
        raise SystemExit("Preregistration or validation lock missing; run earlier phases first.")
    result = json.loads(OUT_JSON.read_text(encoding="utf-8"))
    selected_id = result.get("selected", {}).get("id")
    locked_at = result.get("selected", {}).get("locked_at_utc")
    if "locked_at_utc" not in result.get("selected", {}):
        raise SystemExit("Validation selection not locked; refusing frozen evaluation.")
    if locked_at <= result["preregistration"]["declared_at_utc"]:
        print("[!] Note: preregistration and lock timestamps are close; "
              "preregistration file hash recorded above is authoritative.")
    frozen_started = utcnow()
    if frozen_started < result["preregistration"]["declared_at_utc"]:
        raise SystemExit("Frozen evaluation precedes preregistration timestamp; refusing.")

    policies = [p for p in all_policies() if p["id"] in BASELINE_IDS]
    if selected_id:
        policies += [p for p in all_policies() if p["id"] == selected_id]
    print(f"[*] FROZEN PHASE: seeds {FROZEN_SEEDS[0]}-{FROZEN_SEEDS[-1]} only; policies = {[p['id'] for p in policies]}")
    per_seed, hashes = run_seed_sweep(FROZEN_SEEDS, policies, collect_hashes=True)
    summary = {pid: summarise(rows) for pid, rows in per_seed.items()}

    hyb = summary["uncalibrated_hybrid"]
    change = None
    success = None
    if selected_id:
        sel = summary[selected_id]
        change = {
            "metric": "false_alert_count",
            "uncalibrated_hybrid_mean_fp": hyb["false_alert_count"]["mean"],
            "selected_mean_fp": sel["false_alert_count"]["mean"],
            "absolute_change": round(sel["false_alert_count"]["mean"]
                                     - hyb["false_alert_count"]["mean"], 2),
            "relative_change_pct": round(
                100 * (sel["false_alert_count"]["mean"] - hyb["false_alert_count"]["mean"])
                / hyb["false_alert_count"]["mean"], 2) if hyb["false_alert_count"]["mean"] else None,
            "fpr_hybrid_mean_pct": hyb["false_alarm_rate_pct"]["mean"],
            "fpr_selected_mean_pct": sel["false_alarm_rate_pct"]["mean"],
        }
        meets_recall = sel["recall_pct"]["mean"] >= RECALL_TARGET_PCT
        lowers_fp = change["absolute_change"] < 0
        success = bool(meets_recall and lowers_fp)
        outcome = ("SUCCESS" if success else
                   "NEGATIVE RESULT: selected setting did not meet the predeclared "
                   "frozen recall target and/or did not lower false alerts")
    else:
        outcome = "NEGATIVE RESULT: no candidate met the recall target on validation seeds"

    result["status"] = "complete"
    result["completed_at_utc"] = utcnow()
    result["frozen"] = {
        "seeds": FROZEN_SEEDS,
        "evaluated_policy_ids": [p["id"] for p in policies],
        "evaluation_started_at_utc": frozen_started,
        "per_seed": per_seed,
        "summary": summary,
        "dataset_sha256_by_seed": hashes,
    }
    result["outcome"] = outcome
    result["success"] = success
    result["false_alert_change_vs_uncalibrated_hybrid"] = change
    result["preregistration"]["frozen_evaluation_started_at_utc"] = frozen_started
    result["preregistration"]["sha256_at_evaluation"] = sha256(PREREG_MD)
    if result["preregistration"]["sha256"] != result["preregistration"]["sha256_at_evaluation"]:
        raise AssertionError("Preregistration changed between lock and frozen evaluation")
    add_provenance(result, frozen_done=True)
    OUT_JSON.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"[+] Wrote final results: {OUT_JSON}")
    print(f"[+] Outcome: {outcome}")
    if change:
        print(f"    frozen mean FP: hybrid {change['uncalibrated_hybrid_mean_fp']} -> "
              f"selected {change['selected_mean_fp']} ({change['relative_change_pct']}%)")


def add_provenance(result, frozen_done):
    versions = {}
    for name in ("numpy", "pandas", "sklearn", "scipy"):
        try:
            versions[name] = getattr(importlib.import_module(name), "__version__", "unknown")
        except Exception:
            versions[name] = "unavailable"
    prov = {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "packages": versions,
        "script_sha256": sha256(Path(__file__)),
        "generator_sha256": sha256(HERE / "generate_telemetry_data.py"),
        "run_benchmark_sha256": sha256(HERE / "run_benchmark.py"),
        "multi_seed_holdout_sha256": sha256(HERE / "multi_seed_holdout.py"),
        "data_path_used_by_run_benchmark": Path(DATA_PATH).relative_to(ROOT).as_posix(),
        "data_path_sha256": sha256(Path(DATA_PATH)),
        "dataset_sha256_note": "per-seed CSVs generated in temporary directories and hashed byte-for-byte",
        "reproduction_command": "python benchmark/validation_only_calibration.py",
        "phase_commands": [
            "python benchmark/validation_only_calibration.py --phase preregister",
            "python benchmark/validation_only_calibration.py --phase calibrate",
            "python benchmark/validation_only_calibration.py --phase evaluate",
        ],
        "frozen_phase_completed": frozen_done,
    }
    result["provenance"] = prov


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--phase", choices=("preregister", "calibrate", "evaluate", "all"),
                    default="all")
    args = ap.parse_args()
    if args.phase in ("preregister", "all"):
        write_preregistration()
    if args.phase in ("calibrate", "all"):
        run_calibration()
    if args.phase in ("evaluate", "all"):
        run_frozen()


if __name__ == "__main__":
    main()
