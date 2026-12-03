#!/usr/bin/env python3
"""Run-held-out, normal-only metric evaluation on the LO2v2 processed archive.

The script streams each CSV member from the official ZIP, validates every row
against the official run/test index, then constructs frozen window features.
Raw dataset files are never extracted or copied into this repository.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import statistics
import sys
import time
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import rankdata
from sklearn.decomposition import PCA
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import RobustScaler
from sklearn.svm import OneClassSVM

FAMILIES = ("host", "container")
METHODS = ("robust_max_z", "isolation_forest", "pca_reconstruction", "one_class_svm")
COUNTER_SUFFIXES = ("_total", "_count", "_sum")
EXCLUDE_EXACT = {"node_boot_time_seconds", "container_start_time_seconds", "container_last_seen"}
EXCLUDE_PREFIXES = ("node_time_", "node_timex_")
EXCLUDE_SUFFIXES = ("_info",)
EXCLUDE_NAMES = {"process_start_time_seconds"}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def md5(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def excluded_metric(name: str) -> bool:
    n = name.lower().split("&", 1)[0]
    return (n in EXCLUDE_EXACT or n in EXCLUDE_NAMES or
            n.startswith(EXCLUDE_PREFIXES) or n.endswith(EXCLUDE_SUFFIXES))


def index_maps(index_path: Path):
    root = json.loads(index_path.read_text(encoding="utf-8"))
    runs = root.get("LO2v2")
    if not isinstance(runs, list) or len(runs) != 115:
        raise ValueError("Expected exactly 115 runs under index key 'LO2v2'")
    ordered = sorted(runs, key=lambda r: (int(r["start"]), str(r["run"])))
    run_ids = [str(r["run"]) for r in ordered]
    if len(set(run_ids)) != 115:
        raise ValueError("Duplicate run IDs in index")
    expected = {}
    test_names = set()
    for r in ordered:
        tests = r.get("tests", [])
        names = [str(t["test"]) for t in tests]
        if len(names) != 54 or len(set(names)) != 54 or names.count("correct") != 1:
            raise ValueError(f"Unexpected test list for run {r['run']}")
        test_names.update(names)
        for t in tests:
            key = (str(r["run"]), str(t["test"]))
            if key in expected:
                raise ValueError(f"Duplicate index key: {key}")
            expected[key] = (int(t["start"]), int(t["end"]))
    if len(test_names) != 54:
        raise ValueError(f"Expected stable 54 test names, got {len(test_names)}")
    return ordered, run_ids, expected, sorted(test_names - {"correct"})


def metric_columns(header, family):
    metadata = {"timestamp", "run", "test"}
    if family == "container":
        metadata.add("container")
    return [c for c in header if c not in metadata and not excluded_metric(c)]


def summarize_window(df: pd.DataFrame, metric_names: list[str], prefix: str):
    """Vectorized statistics for a window; rates are per elapsed second."""
    if not metric_names:
        return {}
    ordered = df.sort_values("timestamp", kind="stable")
    values = ordered[metric_names].apply(pd.to_numeric, errors="coerce").to_numpy(dtype=np.float64, copy=True)
    ts = ordered["timestamp"].to_numpy(dtype=np.float64)
    counters = np.array([c.lower().split("&", 1)[0].endswith(COUNTER_SUFFIXES) for c in metric_names])
    if counters.any():
        if values.shape[0] < 2:
            values[:, counters] = np.nan
        else:
            dt = np.diff(ts)
            rates = np.diff(values[:, counters], axis=0) / dt[:, None]
            rates[rates < 0] = np.nan  # discard intervals crossing a reset
            values[0, counters] = np.nan
            values[1:, counters] = rates
    finite_cols = np.isfinite(values).any(axis=0)
    if not finite_cols.any():
        return {}
    use = np.flatnonzero(finite_cols)
    data = values[:, use]
    with np.errstate(all="ignore"):
        q25, med, q75, p95 = np.nanquantile(data, [0.25, 0.5, 0.75, 0.95], axis=0)
        maxima = np.nanmax(data, axis=0)
    out = {}
    for j, source_col in enumerate(use):
        key = sys.intern(f"{prefix}{metric_names[source_col]}")
        out[sys.intern(key + "|median")] = float(med[j])
        out[sys.intern(key + "|iqr")] = float(q75[j] - q25[j])
        out[sys.intern(key + "|p95")] = float(p95[j])
        out[sys.intern(key + "|max")] = float(maxima[j])
    return out


def parse_member(zf, member, family, expected, row_audit, schema_audit, training_run_ids):
    # Read member to dataframe. Host files are the largest; each is only one run.
    with zf.open(member, "r") as raw:
        df = pd.read_csv(raw, low_memory=False)
    if not {"timestamp", "run", "test"}.issubset(df.columns):
        raise ValueError(f"Missing required metadata columns in {member}")
    if family == "container" and "container" not in df.columns:
        raise ValueError(f"Missing container identity column in {member}")
    if df.empty:
        raise ValueError(f"Empty CSV: {member}")
    run_vals = df["run"].dropna().astype(str).unique()
    if len(run_vals) != 1:
        raise ValueError(f"Expected one run per file, found {run_vals} in {member}")
    run_id = run_vals[0]
    if run_id not in {k[0] for k in expected}:
        raise ValueError(f"Unexpected run ID {run_id} in {member}")
    if not member.split("/")[-1].startswith(run_id + "-"):
        raise ValueError(f"Filename/run mismatch: {member}")
    if family == "host":
        if not member.endswith("-node-metrics.csv"):
            raise ValueError(f"Unexpected host member name: {member}")
        entity = "host"
    else:
        fname = member.split("/")[-1]
        entity = fname[len(run_id) + 1:-len("-metrics.csv")]
        if not entity or entity.endswith("node"):
            raise ValueError(f"Cannot infer container identity from {member}")
    df["timestamp"] = pd.to_numeric(df["timestamp"], errors="coerce")
    if df["timestamp"].isna().any():
        raise ValueError(f"Non-numeric timestamp in {member}")
    df["test"] = df["test"].astype(str)
    if family == "container":
        ids = df["container"].dropna().astype(str).unique()
        if len(ids) != 1 or ids[0] != entity:
            raise ValueError(f"Container identity mismatch in {member}: {ids} != {entity}")
    mcols = metric_columns(list(df.columns), family)
    if family == "host":
        schema_audit["host_metric_count_by_file"][member] = len(mcols)
    else:
        schema_audit["container_metric_count_by_file"][member] = len(mcols)
    grouped = df.groupby("test", sort=False, dropna=False)
    found_tests = set()
    per_window = {}
    for test_name, g in grouped:
        key = (run_id, str(test_name))
        if key not in expected:
            raise ValueError(f"Unexpected run/test key {key} in {member}")
        start, end = expected[key]
        ts = g["timestamp"].to_numpy(dtype=np.float64)
        if np.any(ts < start) or np.any(ts > end):
            nbad = int(np.sum((ts < start) | (ts > end)))
            raise ValueError(f"{nbad} timestamps outside index interval for {key} in {member}")
        if g["timestamp"].duplicated().any():
            raise ValueError(f"Duplicate timestamp in {key}, file {member}")
        found_tests.add(str(test_name))
        row_audit["rows_by_family"][family] += len(g)
        row_audit["windows_by_family"][family].add(key)
        row_audit["row_count_by_window_family"][family][key] += len(g)
        prefix = ("host|" if family == "host" else f"container|{entity}|")
        per_window[key] = summarize_window(g, mcols, prefix)
    row_audit["files_by_run_family"][family][run_id] += 1
    missing_tests = {test for (rid, test) in expected if rid == run_id} - found_tests
    if missing_tests and run_id not in training_run_ids:
        raise ValueError(f"Missing indexed tests outside training-only runs in {member}: {sorted(missing_tests)}")
    row_audit["tests_by_file"][run_id].append(sorted(found_tests))
    if missing_tests:
        row_audit["missing_tests_by_run"][run_id] = sorted(missing_tests)
    return run_id, entity, per_window


def build_family_records(zip_path, expected, run_ids):
    training_run_ids = set(run_ids[:69])
    host = {}
    container = {}
    audit = {"rows_by_family": Counter(), "windows_by_family": {f: set() for f in FAMILIES},
             "row_count_by_window_family": {f: Counter() for f in FAMILIES},
             "files_by_run_family": {f: Counter() for f in FAMILIES},
             "tests_by_file": defaultdict(list), "missing_tests_by_run": {}}
    schema = {"host_metric_count_by_file": {}, "container_metric_count_by_file": {}}
    with zipfile.ZipFile(zip_path) as zf:
        members = [n for n in zf.namelist() if n.endswith(".csv")]
        host_members = [n for n in members if n.endswith("-node-metrics.csv")]
        cont_members = [n for n in members if n.endswith("-metrics.csv") and not n.endswith("-node-metrics.csv")]
        if len(members) != 1495 or len(host_members) != 115 or len(cont_members) != 1380:
            raise ValueError(f"Unexpected archive member counts: total={len(members)}, host={len(host_members)}, containers={len(cont_members)}")
        for i, member in enumerate(host_members + cont_members, 1):
            fam = "host" if member in set(host_members) else "container"
            run, entity, windows = parse_member(zf, member, fam, expected, audit, schema, training_run_ids)
            dst = host if fam == "host" else container
            for key, feats in windows.items():
                if fam == "host":
                    if key in dst:
                        raise ValueError(f"Duplicate host window {key}")
                    dst[key] = feats
                else:
                    dst.setdefault(key, {})
                    overlap = set(dst[key]).intersection(feats)
                    if overlap:
                        raise ValueError(f"Duplicate container feature names in {key}: {list(overlap)[:3]}")
                    dst[key].update(feats)
            if i % 100 == 0:
                print(f"Validated and featurized {i}/{len(members)} CSV files", flush=True)
    expected_keys = set(expected)
    for fam, source in (("host", host), ("container", container)):
        required_keys = {(rid, test) for rid, test in expected_keys
                         if rid not in training_run_ids or (test == "correct" and (rid, test) in source)}
        if not required_keys.issubset(source) or not set(source).issubset(expected_keys):
            missing, extra = required_keys - set(source), set(source) - expected_keys
            raise ValueError(f"{fam} required-window mismatch: {len(missing)} missing, {len(extra)} extra")
    # All 13 files for a given run must expose the same test subset. Partial
    # coverage is acceptable only in the training block, where only `correct`
    # is used; it is never tolerated in calibration or final evaluation.
    for rid, lists in audit["tests_by_file"].items():
        if len(lists) != 13 or any(x != lists[0] for x in lists[1:]):
            raise ValueError(f"Metric families have inconsistent per-test coverage for run {rid}")
    for fam in FAMILIES:
        counts = audit["files_by_run_family"][fam]
        want = 1 if fam == "host" else 12
        bad = {r: n for r, n in counts.items() if n != want}
        if set(counts) != set(run_ids) or bad:
            raise ValueError(f"Unexpected {fam} files/run: missing runs={set(run_ids)-set(counts)}, bad={bad}")
    # Every window should receive 1 host file and 12 per-container files; this catches gaps.
    for fam, expected_per in (("host", 1), ("container", 12)):
        bad = {k: n for k, n in audit["row_count_by_window_family"][fam].items()
               if k in required_keys and n < expected_per}
        if not required_keys.issubset(audit["windows_by_family"][fam]) or bad:
            raise ValueError(f"Missing required {fam} observations: windows={len(audit['windows_by_family'][fam])}, bad={len(bad)}")
    audit_out = {
        "csv_files_total": 1495, "host_files": 115, "container_files": 1380,
        "runs": len(run_ids), "tests_per_run_indexed": 54,
        "partial_training_runs": audit["missing_tests_by_run"],
        "observed_window_counts_by_family": {f: len(audit["windows_by_family"][f]) for f in FAMILIES},
        "required_evaluation_and_training_correct_windows": len(expected_keys) - (len(training_run_ids) - 68) * 54 - 3 * 53,
        "rows_by_family": dict(audit["rows_by_family"]),
        "unique_run_test_windows_by_family": {f: len(audit["windows_by_family"][f]) for f in FAMILIES},
        "files_per_run_by_family": {f: sorted(set(audit["files_by_run_family"][f].values())) for f in FAMILIES},
        "host_metric_count_distribution": dict(Counter(schema["host_metric_count_by_file"].values())),
        "container_metric_count_distribution": dict(Counter(schema["container_metric_count_by_file"].values())),
        "per_file_schema_counts": schema,
    }
    return host, container, audit_out


def make_matrix(records, train_keys, all_keys, family_name):
    vocab = sorted(set().union(*(records[k].keys() for k in train_keys)))
    if not vocab:
        raise ValueError(f"Empty training feature vocabulary for {family_name}")
    vocab_hash = hashlib.sha256("\n".join(vocab).encode()).hexdigest()
    arr = np.full((len(all_keys), len(vocab)), np.nan, dtype=np.float32)
    col = {name: i for i, name in enumerate(vocab)}
    for i, key in enumerate(all_keys):
        for name, val in records[key].items():
            j = col.get(name)
            if j is not None and np.isfinite(val):
                arr[i, j] = val
    key_to_row = {k: i for i, k in enumerate(all_keys)}
    train_idx = np.array([key_to_row[k] for k in train_keys], dtype=int)
    finite_train = np.isfinite(arr[train_idx]).any(axis=0)
    dropped = int((~finite_train).sum())
    arr = arr[:, finite_train]
    vocab = [x for x, keep in zip(vocab, finite_train) if keep]
    if arr.shape[1] == 0:
        raise ValueError(f"No finite training features for {family_name}")
    # Median imputation fitted on training correct windows only.
    med = np.nanmedian(arr[train_idx], axis=0)
    bad = ~np.isfinite(med)
    if bad.any():
        raise ValueError("All-missing feature survived train-only feature filtering")
    rows, cols = np.where(~np.isfinite(arr))
    arr[rows, cols] = med[cols]
    return arr.astype(np.float32, copy=False), vocab, vocab_hash, dropped


def model_scores(X_train, X_cal, X_test):
    center = np.median(X_train, axis=0)
    mad = np.median(np.abs(X_train - center), axis=0) * 1.4826
    mad[mad == 0] = 1.0
    ztrain = np.max(np.abs((X_train - center) / mad), axis=1)
    zcal = np.max(np.abs((X_cal - center) / mad), axis=1)
    ztest = np.max(np.abs((X_test - center) / mad), axis=1)

    scaler = RobustScaler(quantile_range=(25.0, 75.0), unit_variance=False)
    Xtr = scaler.fit_transform(X_train)
    Xca = scaler.transform(X_cal)
    Xte = scaler.transform(X_test)
    Xtr[:, ~np.isfinite(Xtr).all(axis=0)] = 0
    Xca[:, ~np.isfinite(Xca).all(axis=0)] = 0
    Xte[:, ~np.isfinite(Xte).all(axis=0)] = 0
    Xtr = np.nan_to_num(Xtr, nan=0.0, posinf=0.0, neginf=0.0)
    Xca = np.nan_to_num(Xca, nan=0.0, posinf=0.0, neginf=0.0)
    Xte = np.nan_to_num(Xte, nan=0.0, posinf=0.0, neginf=0.0)

    if_model = IsolationForest(n_estimators=200, max_samples=min(256, len(Xtr)),
                               random_state=42, n_jobs=1, contamination="auto")
    if_model.fit(Xtr)
    ifcal, iftest = -if_model.score_samples(Xca), -if_model.score_samples(Xte)

    ncomp_max = min(Xtr.shape[0] - 1, Xtr.shape[1])
    if ncomp_max < 1:
        raise ValueError("Insufficient training samples for PCA")
    pca = PCA(n_components=None, svd_solver="full")
    pca.fit(Xtr)
    # Choose the smallest number reaching 95%, capped at n_train-1 as declared.
    cumulative = np.cumsum(pca.explained_variance_ratio_)
    needed = int(np.searchsorted(cumulative, 0.95, side="left") + 1)
    comps = pca.components_[:min(needed, ncomp_max)]
    mean = pca.mean_
    def reconstruction(x):
        projection = (x - mean) @ comps.T
        recon = projection @ comps + mean
        return np.mean((x - recon) ** 2, axis=1)
    pcal, ptest = reconstruction(Xca), reconstruction(Xte)

    svm = OneClassSVM(kernel="rbf", nu=0.10, gamma="scale")
    svm.fit(Xtr)
    scal, stest = -svm.decision_function(Xca).ravel(), -svm.decision_function(Xte).ravel()
    return {
        "robust_max_z": (zcal, ztest),
        "isolation_forest": (ifcal, iftest),
        "pca_reconstruction": (pcal, ptest),
        "one_class_svm": (scal, stest),
    }, {"pca_components": int(comps.shape[0]), "pca_explained_variance_ratio": float(pca.explained_variance_ratio_[:len(comps)].sum())}


def auc_binary(scores, labels):
    labels = np.asarray(labels, dtype=bool)
    scores = np.asarray(scores, dtype=float)
    pos, neg = scores[labels], scores[~labels]
    if not len(pos) or not len(neg):
        return float("nan")
    ranks = rankdata(np.r_[pos, neg], method="average")
    return float((ranks[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def paired_auc_bootstrap(scores_a, scores_b, method, error_types, runs, n=10000, seed=42):
    """Paired run bootstrap, recomputing scenario-macro AUROC in every replicate."""
    def macro(scores, sampled):
        correct = [scores[r][method]["correct"] for r in sampled]
        vals = []
        for typ in error_types:
            errors = [scores[r][method][typ] for r in sampled]
            vals.append(auc_binary(np.r_[correct, errors],
                                   np.r_[np.zeros(len(correct), dtype=bool), np.ones(len(errors), dtype=bool)]))
        return float(np.mean(vals))
    obs_a, obs_b = macro(scores_a, runs), macro(scores_b, runs)
    rng = np.random.default_rng(seed)
    boot = np.empty(n, dtype=np.float64)
    for i in range(n):
        sampled = [runs[j] for j in rng.integers(0, len(runs), size=len(runs))]
        boot[i] = macro(scores_a, sampled) - macro(scores_b, sampled)
    return {"mean_difference": obs_a - obs_b,
            "ci95_percentile": [float(np.quantile(boot, .025)), float(np.quantile(boot, .975))],
            "n_runs": len(runs), "bootstrap_replicates": n, "seed": seed,
            "resampling_unit": "paired run ID; scenario-macro AUROC recomputed per replicate"}


def evaluate_family(name, records, ordered_runs, error_types):
    train_runs = [str(r["run"]) for r in ordered_runs[:69]]
    cal_runs = [str(r["run"]) for r in ordered_runs[69:92]]
    test_runs = [str(r["run"]) for r in ordered_runs[92:]]
    record_sets = records if isinstance(records, tuple) else (records,)
    train_keys = [(r, "correct") for r in train_runs if all((r, "correct") in rec for rec in record_sets)]
    if len(train_keys) != 68:
        raise ValueError(f"Expected 68 observed training correct windows after index-only exclusion; got {len(train_keys)}")
    cal_keys = [(r, "correct") for r in cal_runs]
    test_keys = [(r, "correct") for r in test_runs]
    eval_keys = [(r, t) for r in test_runs for t in ("correct", *error_types)]
    all_needed = train_keys + cal_keys + eval_keys
    if len(record_sets) == 1:
        X, vocab, vocab_hash, dropped = make_matrix(record_sets[0], train_keys, all_needed, name)
    else:
        parts = [make_matrix(rec, train_keys, all_needed, name + "_part") for rec in record_sets]
        X = np.concatenate([part[0] for part in parts], axis=1)
        vocab = [name for part in parts for name in part[1]]
        vocab_hash = hashlib.sha256("\n".join(vocab).encode()).hexdigest()
        dropped = sum(part[3] for part in parts)
    ix = {k: i for i, k in enumerate(all_needed)}
    tr = X[[ix[k] for k in train_keys]]
    ca = X[[ix[k] for k in cal_keys]]
    te = X[[ix[k] for k in eval_keys]]
    score_pairs, model_info = model_scores(tr, ca, te)
    result = {"feature_count": len(vocab), "dropped_all_missing_train_features": dropped,
              "feature_vocabulary_sha256": vocab_hash, "models": {}, "scores_by_run_test": {}}
    for m, (cal_scores, test_scores) in score_pairs.items():
        threshold = float(np.quantile(cal_scores, .90, method="linear"))
        correct_scores = []
        per_type = {}
        all_error_scores = []
        for ei, run in enumerate(test_runs):
            base = ei * (1 + len(error_types))
            cs = float(test_scores[base])
            correct_scores.append(cs)
            result["scores_by_run_test"].setdefault(run, {}).setdefault(m, {})["correct"] = cs
            for j, typ in enumerate(error_types, 1):
                es = float(test_scores[base + j])
                result["scores_by_run_test"][run][m][typ] = es
                per_type.setdefault(typ, []).append(es)
                all_error_scores.append(es)
        type_metrics = {}
        all_type_aucs = []
        all_type_tpr = []
        type_over_half = 0
        for typ in error_types:
            vals = np.asarray(per_type[typ], dtype=float)
            # Pair each error scenario's 23 run scores against the matching 23 correct scores.
            auc = auc_binary(np.r_[correct_scores, vals], np.r_[np.zeros(len(correct_scores), dtype=bool), np.ones(len(vals), dtype=bool)])
            tpr = float(np.mean(vals >= threshold))
            type_metrics[typ] = {"auc_vs_correct": auc, "tpr_at_threshold": tpr,
                                 "n_error_windows": int(len(vals))}
            all_type_aucs.append(auc); all_type_tpr.append(tpr)
            if auc > .5: type_over_half += 1
        result["models"][m] = {
            "calibration_threshold_q90": threshold,
            "calibration_correct_n": int(len(cal_scores)),
            "test_correct_n": int(len(correct_scores)),
            "test_error_windows_n": int(len(all_error_scores)),
            "test_fpr": float(np.mean(np.asarray(correct_scores) >= threshold)),
            "overall_error_tpr": float(np.mean(np.asarray(all_error_scores) >= threshold)),
            "macro_auc_over_error_types": float(np.mean(all_type_aucs)),
            "median_auc_over_error_types": float(np.median(all_type_aucs)),
            "error_type_fraction_auc_above_0_5": float(type_over_half / len(error_types)),
            "macro_tpr_over_error_types": float(np.mean(all_type_tpr)),
            "per_error_type": type_metrics,
            **model_info,
        }
    result["scores_by_run_test"] = result.pop("scores_by_run_test")
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--archive", type=Path, required=True)
    ap.add_argument("--index", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--official-archive-md5", default="056aeac14eedc2cb67f1b527e1a08512")
    ap.add_argument("--official-index-md5", default="2efcff67820ba1df40fae362919271eb")
    args = ap.parse_args()
    here = Path(__file__).resolve().parent
    protocol = here / "LO2V2_METRIC_EVALUATION_PROTOCOL.md"
    print("Hashing inputs...", flush=True)
    archive_md5, index_md5 = md5(args.archive), md5(args.index)
    if archive_md5.lower() != args.official_archive_md5.lower():
        raise ValueError(f"Archive MD5 mismatch: {archive_md5}")
    if index_md5.lower() != args.official_index_md5.lower():
        raise ValueError(f"Index MD5 mismatch: {index_md5}")
    print("Loading official index and validating all metric CSV rows...", flush=True)
    ordered_runs, run_ids, expected, error_types = index_maps(args.index)
    host, container, structural_audit = build_family_records(args.archive, expected, run_ids)
    print("Structural validation passed; fitting and scoring frozen policies...", flush=True)
    outputs = {}
    for fam, records in (("host", host), ("container", container), ("combined", (host, container))):
        outputs[fam] = evaluate_family(fam, records, ordered_runs, error_types)
        print(f"Finished {fam}", flush=True)
    boot = {}
    for method in METHODS:
        boot[method] = {
            "host_minus_container": paired_auc_bootstrap(outputs["host"]["scores_by_run_test"], outputs["container"]["scores_by_run_test"], method, error_types, [str(r["run"]) for r in ordered_runs[92:]]),
            "combined_minus_host": paired_auc_bootstrap(outputs["combined"]["scores_by_run_test"], outputs["host"]["scores_by_run_test"], method, error_types, [str(r["run"]) for r in ordered_runs[92:]]),
            "combined_minus_container": paired_auc_bootstrap(outputs["combined"]["scores_by_run_test"], outputs["container"]["scores_by_run_test"], method, error_types, [str(r["run"]) for r in ordered_runs[92:]]),
        }
    result = {
        "study": "LO2v2 run-held-out normal-only metric evaluation",
        "label_semantics": "Intentional client-side invalid API test scenarios with expected error responses versus correct-only API test; not server faults/outages.",
        "source": {"zenodo_record": "18937117", "dataset_doi": "10.5281/zenodo.16982695", "license": "CC BY 4.0",
                   "archive": str(args.archive), "archive_bytes": args.archive.stat().st_size,
                   "archive_md5": archive_md5, "archive_sha256": sha256(args.archive),
                   "index": str(args.index), "index_bytes": args.index.stat().st_size,
                   "index_md5": index_md5, "index_sha256": sha256(args.index)},
        "protocol": {"path": str(protocol), "sha256": sha256(protocol), "script_sha256": sha256(Path(__file__).resolve()),
                     "split": {"train_candidate_run_count": 69, "train_correct_window_count": 68,
                               "calibration_run_count": 23, "test_run_count": 23,
                               "train_run_ids": run_ids[:69], "calibration_run_ids": run_ids[69:92], "test_run_ids": run_ids[92:]},
                     "seeds": {"isolation_forest": 42, "bootstrap": 42},
                     "command": f'python "{Path(__file__).resolve()}" --archive "{args.archive}" --index "{args.index}" --output "{args.output}"'},
        "validation": structural_audit,
        "families": outputs,
        "paired_run_bootstrap_95pct": boot,
        "environment": {"python": sys.version, "numpy": np.__version__, "pandas": pd.__version__},
        "caveats": ["One microservice and one collection campaign.", "Positive labels are API error-test scenarios, not server failures.", "Only 23 runs in the final chronological test block and 23 correct calibration windows.", "No generalization to other workloads or production incidents is evaluated."],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False), encoding="utf-8")
    print(f"Wrote {args.output}", flush=True)
    for fam, fo in outputs.items():
        print(f"[{fam}]")
        for m, row in fo["models"].items():
            print(f"  {m}: macro-AUROC={row['macro_auc_over_error_types']:.4f}, FPR={row['test_fpr']:.4f}, TPR={row['overall_error_tpr']:.4f}")


if __name__ == "__main__":
    main()
