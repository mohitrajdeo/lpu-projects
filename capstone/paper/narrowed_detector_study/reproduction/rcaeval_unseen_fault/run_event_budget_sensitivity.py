#!/usr/bin/env python3
"""Frozen, normal-only, unseen-fault event response experiment on RCAEval RE1."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import platform
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import IsolationForest

ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = ROOT / "datasets" / "rcaeval_re1" / "extracted"
OUT = Path(__file__).with_name("event_budget_results.json")
SYSTEMS = ("RE1-OB", "RE1-SS", "RE1-TT")
FAULTS = ("cpu", "mem", "disk", "delay", "loss")
FIT_REPS = ("1", "2", "3")
CAL_REP = "4"
PERSISTENCE = 3
CALIBRATION_TAIL = 0.005
EVENT_BUDGETS_PER_HOUR = (1.0, 5.0, 10.0)
EWMA_LAMBDA = 0.2
SEED = 42


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def parse_case(path: Path, system_root: Path) -> tuple[str, str, str]:
    rel = path.relative_to(system_root)
    # Archive layout includes a duplicated system directory, then
    # <service>_<fault>/<rep>/data.csv.
    folder, rep = rel.parts[-3], rel.parts[-2]
    service, fault = folder.rsplit("_", 1)
    return service, fault, rep


def read_case(path: Path, system_root: Path, features: list[str]) -> dict:
    service, fault, rep = parse_case(path, system_root)
    inject_path = path.with_name("inject_time.txt")
    inject = float(inject_path.read_text(encoding="utf-8").strip())
    # pandas disambiguates the duplicate Online Boutique header as time.1.
    frame = pd.read_csv(path, low_memory=False, usecols=lambda c: c == "time" or c in features)
    time_cols = [c for c in frame.columns if c == "time" or re.fullmatch(r"time\.\d+", c)]
    if not time_cols:
        raise ValueError(f"No time column in {path}")
    times = pd.to_numeric(frame[time_cols[0]], errors="coerce").to_numpy(dtype=np.float64)
    x = frame.reindex(columns=features).apply(pd.to_numeric, errors="coerce").to_numpy(dtype=np.float32)
    valid = np.isfinite(times)
    times, x = times[valid], x[valid]
    if len(times) < 5 or np.any(np.diff(times) < 0):
        raise ValueError(f"Too few rows or non-monotonic time in {path}")
    delta_t = np.diff(times)
    delta_x = np.diff(x, axis=0)
    with np.errstate(invalid="ignore", divide="ignore"):
        delta_x = delta_x / delta_t[:, None].astype(np.float32)
    delta_x[(delta_t <= 0), :] = np.nan
    delta_times = times[1:]
    return {
        "system": system_root.name,
        "service": service,
        "fault": fault,
        "rep": rep,
        "path": str(path),
        "inject_time": inject,
        "times": delta_times,
        "dx": delta_x.astype(np.float32, copy=False),
        "n_rows": int(len(times)),
        "input_sha256": sha256(path),
        "injection_sha256": sha256(inject_path),
    }


def common_feature_names(files: list[Path]) -> list[str]:
    common: set[str] | None = None
    for path in files:
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            header = next(csv.reader(f))
        names = {c for c in header if c.lower() != "time"}
        common = names if common is None else common.intersection(names)
    if not common:
        raise ValueError("No common metric columns")
    return sorted(common)


def rows_before(case: dict, boundary: float) -> np.ndarray:
    return case["dx"][case["times"] < boundary]


def finite_rows(x: np.ndarray) -> np.ndarray:
    return x[np.isfinite(x).any(axis=1)]


def fit_scaler(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    med = np.nanmedian(x, axis=0).astype(np.float32)
    mad = (1.4826 * np.nanmedian(np.abs(x - med), axis=0)).astype(np.float32)
    q25 = np.nanpercentile(x, 25, axis=0).astype(np.float32)
    q75 = np.nanpercentile(x, 75, axis=0).astype(np.float32)
    fallback = (q75 - q25) / 1.349
    scale = np.where(np.isfinite(mad) & (mad > 1e-8), mad, fallback)
    scale = np.where(np.isfinite(scale) & (scale > 1e-8), scale, 1.0).astype(np.float32)
    med = np.where(np.isfinite(med), med, 0.0).astype(np.float32)
    return med, scale


def transform(x: np.ndarray, med: np.ndarray, scale: np.ndarray) -> np.ndarray:
    z = (x - med) / scale
    z[~np.isfinite(z)] = 0.0
    return np.clip(z, -1e4, 1e4).astype(np.float32, copy=False)


def ewma_score(z: np.ndarray) -> np.ndarray:
    raw = np.max(np.abs(z), axis=1)
    result = np.empty(len(raw), dtype=np.float32)
    state = 0.0
    for i, value in enumerate(raw):
        state = EWMA_LAMBDA * float(value) + (1.0 - EWMA_LAMBDA) * state
        result[i] = state
    return result


def episode_starts(flags: np.ndarray, persistence: int = PERSISTENCE) -> list[int]:
    out = []
    n = len(flags)
    i = 0
    while i <= n - persistence:
        if flags[i:i + persistence].all() and (i == 0 or not flags[i - 1]):
            out.append(i)
            i += persistence
        else:
            i += 1
    return out


def calibrated_threshold(scores: list[np.ndarray], method: str) -> float:
    values = np.concatenate([s[np.isfinite(s)] for s in scores if len(s)])
    if not len(values):
        raise ValueError("No calibration scores")
    q = 1.0 - CALIBRATION_TAIL if method != "iforest" else CALIBRATION_TAIL
    return float(np.quantile(values, q, method="higher" if method != "iforest" else "lower"))


def is_alert(score: np.ndarray, threshold: float, method: str) -> np.ndarray:
    # Keep float64 thresholds exact; scores are often stored as float32.
    score = np.asarray(score, dtype=np.float64)
    return score >= threshold if method != "iforest" else score <= threshold


def event_rate(scores: list[np.ndarray], durations_hours: list[float], threshold: float, method: str) -> float:
    episodes = sum(len(episode_starts(is_alert(score, threshold, method))) for score in scores)
    duration = sum(durations_hours)
    return episodes / duration if duration > 0 else 0.0


def event_budget_threshold(scores: list[np.ndarray], durations_hours: list[float], method: str, budget: float) -> float:
    """Choose the most sensitive threshold on 1001 empirical quantiles under the event budget."""
    values = np.concatenate([s[np.isfinite(s)] for s in scores if len(s)])
    candidates = np.unique(np.quantile(values, np.linspace(0.0, 1.0, 1001)))
    if method == "iforest":
        candidates = np.concatenate(([np.nextafter(float(candidates[0]), -np.inf)], candidates))
    else:
        candidates = np.concatenate((candidates, [np.nextafter(float(candidates[-1]), np.inf)]))
    counts = np.zeros(len(candidates), dtype=np.int64)
    for run in scores:
        run = np.asarray(run, dtype=np.float64)
        if len(run) < PERSISTENCE:
            continue
        alarms = run[None, :] <= candidates[:, None] if method == "iforest" else run[None, :] >= candidates[:, None]
        windows = np.lib.stride_tricks.sliding_window_view(alarms, PERSISTENCE, axis=1).all(axis=-1)
        prev_false = np.concatenate((np.ones((len(candidates), 1), dtype=bool), ~alarms[:, :-1]), axis=1)
        starts = windows & prev_false[:, :windows.shape[1]]
        counts += starts.sum(axis=1)
    total_hours = sum(durations_hours)
    if total_hours <= 0:
        raise ValueError("Calibration duration must be positive")
    valid = np.flatnonzero(counts / total_hours <= budget)
    if not len(valid):
        raise ValueError(f"No calibration threshold satisfies {method} budget {budget}")
    # Upper-tail: smallest qualifying threshold; lower-tail: largest qualifying one.
    idx = int(valid[-1] if method == "iforest" else valid[0])
    threshold = float(candidates[idx])
    # Check the vectorized grid count against direct episode counting.
    direct = event_rate(scores, durations_hours, threshold, method)
    if direct > budget + 1e-12 or not math.isclose(direct, float(counts[idx] / total_hours), rel_tol=1e-9, abs_tol=1e-9):
        direct_count = sum(len(episode_starts(is_alert(score, threshold, method))) for score in scores)
        raise AssertionError(f"Calibration count mismatch {method}/{budget}: threshold={threshold}, direct={direct} ({direct_count}), grid={counts[idx]} rate={counts[idx] / total_hours}, idx={idx}/{len(candidates)}, qrange=({candidates[0]},{candidates[-1]}), maxscore={max(float(np.max(s)) for s in scores)}")
    return threshold


def score_case(case: dict, med: np.ndarray, scale: np.ndarray, forest: IsolationForest):
    z = transform(case["dx"], med, scale)
    robust = np.max(np.abs(z), axis=1)
    smooth = ewma_score(z)
    # sklearn score_samples is higher for more normal observations.
    iso = forest.score_samples(z)
    return {"robust_maxz": robust, "ewma": smooth, "iforest": iso}


def main() -> None:
    started = time.time()
    manifest = ROOT / "datasets" / "rcaeval_re1" / "SOURCE_MANIFEST.json"
    all_results = []
    fold_threshold_audit = []
    audit = {}
    for system in SYSTEMS:
        system_root = DATA_ROOT / system
        files = sorted(system_root.rglob("data.csv"))
        if len(files) != 125:
            raise ValueError(f"Expected 125 runs in {system}, found {len(files)}")
        features = common_feature_names(files)
        cases = [read_case(p, system_root, features) for p in files]
        case_map = {(c["fault"], c["service"], c["rep"]): c for c in cases}
        if len(case_map) != 125 or {c["fault"] for c in cases} != set(FAULTS):
            raise ValueError(f"Unexpected factor design for {system}")
        audit[system] = {
            "runs": len(cases), "common_metric_features": len(features),
            "feature_names_sha256": hashlib.sha256("\n".join(features).encode()).hexdigest(),
            "input_files": [{"data": c["path"], "data_sha256": c["input_sha256"], "inject_sha256": c["injection_sha256"], "n_rows": c["n_rows"]} for c in cases],
        }
        print(f"{system}: loaded {len(cases)} runs, {len(features)} common metrics", flush=True)
        for held_fault in FAULTS:
            train_cases = [c for c in cases if c["fault"] != held_fault and c["rep"] in FIT_REPS]
            cal_cases = [c for c in cases if c["fault"] != held_fault and c["rep"] == CAL_REP]
            test_cases = [c for c in cases if c["fault"] == held_fault]
            fit_mats = [finite_rows(rows_before(c, c["inject_time"])) for c in train_cases]
            fit_x = np.concatenate([x for x in fit_mats if len(x)], axis=0)
            fit_x = finite_rows(fit_x)
            if len(fit_x) > 30000:
                rng = np.random.default_rng(SEED)
                fit_x = fit_x[rng.choice(len(fit_x), 30000, replace=False)]
            med, scale = fit_scaler(fit_x)
            fit_z = transform(fit_x, med, scale)
            forest = IsolationForest(
                n_estimators=100, max_samples=256, max_features=0.1,
                contamination="auto", random_state=SEED, n_jobs=-1,
            )
            forest.fit(fit_z)
            cal_scores = {"robust_maxz": [], "ewma": [], "iforest": []}
            cal_hours = []
            for c in cal_cases:
                z = transform(finite_rows(rows_before(c, c["inject_time"])), med, scale)
                # For EWMA, score each calibration run independently (state reset).
                cal_scores["robust_maxz"].append(np.max(np.abs(z), axis=1))
                cal_scores["ewma"].append(ewma_score(z))
                cal_scores["iforest"].append(forest.score_samples(z))
                cal_hours.append(float((c["inject_time"] - c["times"][0]) / 3600.0))
            thresholds = {
                budget: {m: event_budget_threshold(cal_scores[m], cal_hours, m, budget) for m in cal_scores}
                for budget in EVENT_BUDGETS_PER_HOUR
            }
            for budget, method_thresholds in thresholds.items():
                for method, threshold in method_thresholds.items():
                    realized_rate = event_rate(cal_scores[method], cal_hours, threshold, method)
                    if realized_rate > budget + 1e-12:
                        raise AssertionError(f"Calibration alert budget exceeded: {system}/{held_fault}/{method}/{budget}: {realized_rate}")
                    fold_threshold_audit.append({
                        "system": system,
                        "held_out_fault": held_fault,
                        "method": method,
                        "target_notifications_per_hour": budget,
                        "selected_threshold": threshold,
                        "calibration_hours": float(sum(cal_hours)),
                        "calibration_notifications": int(round(realized_rate * sum(cal_hours))),
                        "realized_calibration_notifications_per_hour": realized_rate,
                    })
            fold_case_results = []
            for c in test_cases:
                scores = score_case(c, med, scale, forest)
                result = {"system": system, "held_out_fault": held_fault, "service": c["service"], "rep": int(c["rep"]), "n_rows": c["n_rows"], "inject_time": c["inject_time"]}
                pre = c["times"] < c["inject_time"]
                result["event_budget_per_hour"] = {}
                for budget in EVENT_BUDGETS_PER_HOUR:
                    key = str(budget)
                    result["event_budget_per_hour"][key] = {}
                    for method, score in scores.items():
                        threshold = thresholds[budget][method]
                        flags = is_alert(score, threshold, method)
                        pre_flags = flags[pre]
                        starts = episode_starts(flags)
                        pre_starts = [i for i in starts if c["times"][i + PERSISTENCE - 1] < c["inject_time"]]
                        straddling = [i for i in starts if c["times"][i] < c["inject_time"] <= c["times"][i + PERSISTENCE - 1]]
                        post_starts = [i for i in starts if c["times"][i] >= c["inject_time"]]
                        delay = None
                        within60 = False
                        if post_starts:
                            emitted_at = c["times"][post_starts[0] + PERSISTENCE - 1]
                            delay = max(0.0, float(emitted_at - c["inject_time"]))
                            within60 = delay <= 60.0
                        result["event_budget_per_hour"][key][method] = {
                            "threshold": threshold,
                            "pre_injection_false_ticks": int(pre_flags.sum()),
                            "pre_injection_false_episodes": len(pre_starts),
                            "pre_injection_hours": float((c["inject_time"] - c["times"][0]) / 3600.0) if len(c["times"]) else 0.0,
                            "pre_injection_straddling_sequences": len(straddling),
                            "post_injection_detected": bool(post_starts),
                            "detected_within_60s": bool(within60),
                            "delay_seconds": delay,
                            "post_injection_alert_episodes": len(post_starts),
                        }
                fold_case_results.append(result)
            all_results.extend(fold_case_results)
            print(f"  held out {held_fault}: {len(fold_case_results)} cases; fit={len(fit_x)} rows, cal={len(cal_cases)} runs", flush=True)

    summary = {}
    for system in SYSTEMS:
        summary[system] = {}
        for budget in EVENT_BUDGETS_PER_HOUR:
            key = str(budget)
            summary[system][key] = {}
            for method in ("robust_maxz", "ewma", "iforest"):
                cases = [r for r in all_results if r["system"] == system]
                summary[system][key][method] = {
                    "n_cases": len(cases),
                    "detected_within_60s": sum(r["event_budget_per_hour"][key][method]["detected_within_60s"] for r in cases),
                    "detected_any_post_injection": sum(r["event_budget_per_hour"][key][method]["post_injection_detected"] for r in cases),
                    "median_delay_seconds_among_detected": float(np.median([r["event_budget_per_hour"][key][method]["delay_seconds"] for r in cases if r["event_budget_per_hour"][key][method]["delay_seconds"] is not None])) if any(r["event_budget_per_hour"][key][method]["delay_seconds"] is not None for r in cases) else None,
                    "total_pre_injection_false_ticks": sum(r["event_budget_per_hour"][key][method]["pre_injection_false_ticks"] for r in cases),
                    "total_pre_injection_false_episodes": sum(r["event_budget_per_hour"][key][method]["pre_injection_false_episodes"] for r in cases),
                    "mean_pre_injection_false_episodes_per_hour": float(np.mean([r["event_budget_per_hour"][key][method]["pre_injection_false_episodes"] / r["event_budget_per_hour"][key][method]["pre_injection_hours"] if r["event_budget_per_hour"][key][method]["pre_injection_hours"] > 0 else 0 for r in cases])),
                }
                summary[system][key][method]["by_held_out_fault"] = {}
                for fault in FAULTS:
                    subset = [r for r in cases if r["held_out_fault"] == fault]
                    summary[system][key][method]["by_held_out_fault"][fault] = {
                        "n_cases": len(subset),
                        "detected_within_60s": sum(r["event_budget_per_hour"][key][method]["detected_within_60s"] for r in subset),
                        "detected_any_post_injection": sum(r["event_budget_per_hour"][key][method]["post_injection_detected"] for r in subset),
                        "median_delay_seconds_among_detected": float(np.median([r["event_budget_per_hour"][key][method]["delay_seconds"] for r in subset if r["event_budget_per_hour"][key][method]["delay_seconds"] is not None])) if any(r["event_budget_per_hour"][key][method]["delay_seconds"] is not None for r in subset) else None,
                        "pre_injection_false_episodes": sum(r["event_budget_per_hour"][key][method]["pre_injection_false_episodes"] for r in subset),
                    }
    protocol_path = Path(__file__).with_name("EVENT_BUDGET_PROTOCOL.md")
    result = {
        "study": "Exploratory event-budget sensitivity on RCAEval RE1 unseen-fault event response",
        "interpretation": "Injection timestamps are event boundaries, not per-row anomaly ground truth. This reports event response and pre-injection false alarms only.",
        "status": "completed",
        "protocol_sha256": sha256(protocol_path),
        "analysis_sha256": sha256(Path(__file__)),
        "source_manifest_sha256": sha256(manifest),
        "runtime": {"python": sys.version, "platform": platform.platform(), "numpy": np.__version__, "pandas": pd.__version__, "scikit_learn": sklearn.__version__},
        "configuration": {"systems": list(SYSTEMS), "fault_families": list(FAULTS), "fit_repetitions": list(FIT_REPS), "calibration_repetition": CAL_REP, "unused_known_repetition": "5", "test_repetitions": ["1", "2", "3", "4", "5"], "persistence_samples": PERSISTENCE, "calibration_method": "most sensitive empirical threshold satisfying pooled notification-rate cap on known-family calibration normals", "event_budgets_notifications_per_hour": list(EVENT_BUDGETS_PER_HOUR), "ewma_lambda": EWMA_LAMBDA, "iforest": {"n_estimators": 100, "max_samples": 256, "max_features": 0.1, "contamination": "auto", "random_state": SEED}, "test_window_seconds": "full post-injection trace; 60-second target reported separately"},
        "input_audit": audit,
        "fold_threshold_audit": fold_threshold_audit,
        "summary": summary,
        "per_case": all_results,
        "elapsed_seconds": time.time() - started,
    }
    OUT.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"Wrote {OUT}; elapsed {result['elapsed_seconds']:.1f}s", flush=True)


if __name__ == "__main__":
    main()
