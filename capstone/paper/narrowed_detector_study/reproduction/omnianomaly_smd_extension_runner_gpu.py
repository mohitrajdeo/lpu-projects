#!/usr/bin/env python
"""Run the frozen OmniAnomaly-on-SMD extension without opening test labels early.

Intended for the TensorFlow 1.12 / Python 3.5 compatibility container.  The
runner first creates every machine's score, calibration threshold, and binary
prediction artifact.  It opens test-label files only after all 28 predictions
have completed, then checks source hashes and computes pointwise metrics.
"""
from __future__ import print_function

import argparse
import datetime
import hashlib
import json
import math
import os
import pickle
import shutil
import subprocess
import sys
import tempfile
import time
import traceback

import numpy as np
import tensorflow as tf
from sklearn.preprocessing import MinMaxScaler


SOURCE_REVISION = "7fb0e0acf89ea49908896bcc9f9e80fcfff6baf4"
SEED = 42
WINDOW = 100
FIT_FRACTION = 0.80
CALIBRATION_QUANTILE = 99.0
FIXED_CONFIG = {
    "rnn_cell": "GRU",
    "z_dim": 3,
    "rnn_num_hidden": 500,
    "dense_dim": 500,
    "window_length": 100,
    "posterior_flow_type": "nf",
    "nf_layers": 20,
    "batch_size": 50,
    "max_epoch": 10,
    "early_stop": True,
    "test_n_z": 1,
    "initial_lr": 0.001,
    "valid_step_freq": 100,
    "seed_per_machine": 42,
}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            block = f.read(1024 * 1024)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def sha256_tree(root, relative_paths):
    h = hashlib.sha256()
    for relative_path in sorted(relative_paths):
        path = os.path.join(root, relative_path)
        h.update(relative_path.replace(os.sep, "/").encode("utf-8"))
        h.update(b"\0")
        with open(path, "rb") as f:
            while True:
                block = f.read(1024 * 1024)
                if not block:
                    break
                h.update(block)
        h.update(b"\0")
    return h.hexdigest()


def source_files(root):
    paths = ["main.py"]
    package_root = os.path.join(root, "omni_anomaly")
    for directory, _, names in os.walk(package_root):
        for name in names:
            if name.endswith(".py"):
                paths.append(os.path.relpath(os.path.join(directory, name), root))
    return sorted(paths)


def prepare_patched_source(upstream_root, work_root):
    original_paths = source_files(upstream_root)
    original_hash = sha256_tree(upstream_root, original_paths)
    patched_root = os.path.join(work_root, "patched_upstream")
    if os.path.isdir(patched_root):
        shutil.rmtree(patched_root)
    os.makedirs(os.path.join(patched_root, "omni_anomaly"))
    for relative_path in original_paths:
        destination = os.path.join(patched_root, relative_path)
        parent = os.path.dirname(destination)
        if not os.path.isdir(parent):
            os.makedirs(parent)
        shutil.copy2(os.path.join(upstream_root, relative_path), destination)

    main_path = os.path.join(patched_root, "main.py")
    with open(main_path, "r") as f:
        main_text = f.read()
    data_call = "test_start=config.test_start)"
    if main_text.count(data_call) != 1:
        raise RuntimeError("Could not apply the single expected data-loader patch")
    main_text = main_text.replace(
        data_call, "test_start=config.test_start, do_preprocess=False)", 1)
    seed_anchor = "def main():\n    logging.basicConfig("
    if main_text.count(seed_anchor) != 1:
        raise RuntimeError("Could not apply the single expected seed patch")
    main_text = main_text.replace(
        seed_anchor,
        "def main():\n"
        "    seed = int(os.environ.get('OMNI_SEED', '42'))\n"
        "    np.random.seed(seed)\n"
        "    tf.set_random_seed(seed)\n"
        "    logging.basicConfig(",
        1,
    )
    with open(main_path, "w") as f:
        f.write(main_text)

    utils_path = os.path.join(patched_root, "omni_anomaly", "utils.py")
    with open(utils_path, "r") as f:
        utils_text = f.read()
    label_print = 'print("test set label shape: ", test_label.shape)'
    if utils_text.count(label_print) != 1:
        raise RuntimeError("Could not apply the single expected missing-label patch")
    utils_text = utils_text.replace(
        label_print,
        'print("test set label shape: ", None if test_label is None else test_label.shape)',
        1,
    )
    with open(utils_path, "w") as f:
        f.write(utils_text)

    patched_paths = source_files(patched_root)
    return patched_root, original_hash, sha256_tree(patched_root, patched_paths)


def atomic_json(path, value):
    parent = os.path.dirname(path)
    if parent and not os.path.isdir(parent):
        os.makedirs(parent)
    temporary = path + ".tmp"
    with open(temporary, "w") as f:
        json.dump(value, f, indent=2, sort_keys=True)
        f.write("\n")
    os.replace(temporary, path)


def load_matrix(path):
    values = np.loadtxt(path, delimiter=",", dtype=np.float64)
    values = np.atleast_2d(values)
    if values.ndim != 2 or not np.all(np.isfinite(values)):
        raise ValueError("Invalid/nonfinite telemetry matrix: " + path)
    return values


def load_vector(path):
    values = np.loadtxt(path, delimiter=",", dtype=np.int64)
    values = np.asarray(values).reshape(-1)
    if not np.all(np.logical_or(values == 0, values == 1)):
        raise ValueError("SMD labels must be binary: " + path)
    return values


def point_metrics(y_true, y_pred):
    y_true = np.asarray(y_true, dtype=np.bool_)
    y_pred = np.asarray(y_pred, dtype=np.bool_)
    tp = int(np.sum(np.logical_and(y_true, y_pred)))
    fp = int(np.sum(np.logical_and(np.logical_not(y_true), y_pred)))
    fn = int(np.sum(np.logical_and(y_true, np.logical_not(y_pred))))
    tn = int(np.sum(np.logical_and(np.logical_not(y_true), np.logical_not(y_pred))))
    precision = float(tp) / (tp + fp) if tp + fp else 0.0
    recall = float(tp) / (tp + fn) if tp + fn else 0.0
    f1 = 2.0 * precision * recall / (precision + recall) if precision + recall else 0.0
    fpr = float(fp) / (fp + tn) if fp + tn else 0.0
    return {
        "n_points": int(len(y_true)),
        "positive_points": int(np.sum(y_true)),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision_pct": round(100.0 * precision, 6),
        "recall_pct": round(100.0 * recall, 6),
        "f1_pct": round(100.0 * f1, 6),
        "fpr_pct": round(100.0 * fpr, 6),
        "alert_point_fraction_pct": round(100.0 * float(np.sum(y_pred)) / len(y_true), 6),
    }


def aggregate_metrics(per_machine):
    pooled_counts = dict((key, 0) for key in ("n_points", "positive_points", "tp", "fp", "fn", "tn"))
    for result in per_machine.values():
        metrics = result["metrics"]
        for key in pooled_counts:
            pooled_counts[key] += metrics[key]
    pooled = point_metrics_from_counts(pooled_counts)

    macro = {}
    for metric in ("precision_pct", "recall_pct", "f1_pct", "fpr_pct", "alert_point_fraction_pct"):
        values = np.asarray([result["metrics"][metric] for result in per_machine.values()], dtype=np.float64)
        macro[metric] = {
            "mean": round(float(np.mean(values)), 6),
            "sample_sd": round(float(np.std(values, ddof=1)), 6),
        }
    return {"pooled": pooled, "macro_across_28_machines": macro}


def point_metrics_from_counts(c):
    tp, fp, fn, tn = c["tp"], c["fp"], c["fn"], c["tn"]
    precision = float(tp) / (tp + fp) if tp + fp else 0.0
    recall = float(tp) / (tp + fn) if tp + fn else 0.0
    f1 = 2.0 * precision * recall / (precision + recall) if precision + recall else 0.0
    fpr = float(fp) / (fp + tn) if fp + tn else 0.0
    return dict(c, **{
        "precision_pct": round(100.0 * precision, 6),
        "recall_pct": round(100.0 * recall, 6),
        "f1_pct": round(100.0 * f1, 6),
        "fpr_pct": round(100.0 * fpr, 6),
        "alert_point_fraction_pct": round(100.0 * float(tp + fp) / c["n_points"], 6),
    })


def write_scores(machine, x_train, x_cal, x_test, scaler, source_path,
                 patched_main, out_dir, patched_root, env):
    fit_rows = int(math.floor(len(x_train) * FIT_FRACTION))
    calibration_rows = len(x_train) - fit_rows
    if fit_rows < WINDOW or calibration_rows <= WINDOW - 1:
        raise ValueError("Insufficient fit/calibration observations for " + machine)

    scaled_fit = scaler.fit_transform(x_train[:fit_rows]).astype(np.float32)
    scaled_cal = scaler.transform(x_cal).astype(np.float32)
    scaled_test = scaler.transform(x_test).astype(np.float32)
    stream = np.concatenate((scaled_cal, scaled_test), axis=0)

    run_dir = os.path.join(out_dir, "_work", machine)
    if os.path.isdir(run_dir):
        shutil.rmtree(run_dir)
    os.makedirs(os.path.join(run_dir, "processed"))
    with open(os.path.join(run_dir, "processed", machine + "_train.pkl"), "wb") as f:
        pickle.dump(scaled_fit, f, protocol=2)
    with open(os.path.join(run_dir, "processed", machine + "_test.pkl"), "wb") as f:
        pickle.dump(stream, f, protocol=2)
    # Deliberately do not create a *_test_label.pkl file in the model workdir.

    command = [
        sys.executable, patched_main,
        "--dataset", machine,
        "--rnn_cell", "GRU",
        "--z_dim", "3",
        "--rnn_num_hidden", "500",
        "--dense_dim", "500",
        "--window_length", "100",
        "--posterior_flow_type", "nf",
        "--nf_layers", "20",
        "--batch_size", "50",
        "--max_epoch", "10",
        "--test_n_z", "1",
        "--initial_lr", "0.001",
        "--valid_step_freq", "100",
    ]
    log_path = os.path.join(out_dir, "logs", machine + ".log")
    if not os.path.isdir(os.path.dirname(log_path)):
        os.makedirs(os.path.dirname(log_path))
    start = time.time()
    with open(log_path, "w") as log_file:
        completed = subprocess.run(
            command, cwd=run_dir, env=env, stdout=log_file,
            stderr=subprocess.STDOUT, check=False)
    train_seconds = time.time() - start
    if completed.returncode != 0:
        raise RuntimeError("upstream process exit=" + str(completed.returncode) + "; see " + log_path)

    score_path = os.path.join(run_dir, "result", "test_score.pkl")
    with open(score_path, "rb") as f:
        reconstruction_log_probability = np.asarray(pickle.load(f)).reshape(-1)
    if not np.all(np.isfinite(reconstruction_log_probability)):
        raise ValueError("Nonfinite OmniAnomaly scores for " + machine)

    anomaly_stream_scores = -reconstruction_log_probability.astype(np.float64)
    cal_score_count = calibration_rows - (WINDOW - 1)
    if cal_score_count <= 0:
        raise ValueError("No complete calibration windows for " + machine)
    if len(anomaly_stream_scores) != cal_score_count + len(x_test):
        raise ValueError(
            "Unexpected score alignment for %s: got %d, expected %d" %
            (machine, len(anomaly_stream_scores), cal_score_count + len(x_test)))
    calibration_scores = anomaly_stream_scores[:cal_score_count]
    test_scores = anomaly_stream_scores[cal_score_count:]
    threshold = float(np.percentile(calibration_scores, CALIBRATION_QUANTILE,
                                    interpolation="linear"))
    predictions = (test_scores > threshold).astype(np.uint8)

    score_file = os.path.join(out_dir, "scores", machine + ".npz")
    if not os.path.isdir(os.path.dirname(score_file)):
        os.makedirs(os.path.dirname(score_file))
    np.savez_compressed(
        score_file,
        calibration_anomaly_scores=calibration_scores.astype(np.float32),
        test_anomaly_scores=test_scores.astype(np.float32),
        threshold=np.asarray([threshold], dtype=np.float64),
        predictions=predictions,
    )
    record = {
        "status": "scores_and_predictions_complete",
        "train_rows": int(len(x_train)),
        "fit_rows": int(fit_rows),
        "calibration_rows": int(calibration_rows),
        "test_rows": int(len(x_test)),
        "features": int(x_train.shape[1]),
        "calibration_score_count": int(cal_score_count),
        "test_score_count": int(len(test_scores)),
        "calibration_quantile_pct": CALIBRATION_QUANTILE,
        "anomaly_score": "negative reconstruction log probability",
        "threshold": threshold,
        "prediction_rule": "anomaly_score > calibration q99",
        "train_and_score_seconds": round(float(train_seconds), 6),
        "scores_file": os.path.relpath(score_file, out_dir).replace(os.sep, "/"),
        "scores_file_sha256": sha256_file(score_file),
        "test_labels_opened": False,
        "scaler_fit_rows": int(fit_rows),
        "scaler_feature_min": [float(x) for x in scaler.data_min_],
        "scaler_feature_max": [float(x) for x in scaler.data_max_],
    }
    shutil.rmtree(run_dir)
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-root", required=True)
    parser.add_argument("--upstream-root", required=True)
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--baseline-results", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--source-revision", default=SOURCE_REVISION)
    parser.add_argument("--limit", type=int, default=None,
                        help="Score only the first N machines; labels remain unopened.")
    parser.add_argument("--device", choices=("cpu", "gpu"), default="gpu")
    args = parser.parse_args()

    out_dir = os.path.dirname(args.output)
    if not out_dir:
        out_dir = "."
    if not os.path.isdir(out_dir):
        os.makedirs(out_dir)
    work_root = tempfile.mkdtemp(prefix="omnianomaly_source_")
    patched_root, original_code_hash, patched_code_hash = prepare_patched_source(
        args.upstream_root, work_root)
    protocol_hash = sha256_file(args.protocol)
    runner_hash = sha256_file(__file__)

    train_dir = os.path.join(args.data_root, "train")
    test_dir = os.path.join(args.data_root, "test")
    label_dir = os.path.join(args.data_root, "test_label")
    machine_names = sorted(
        name[:-4] for name in os.listdir(train_dir)
        if name.startswith("machine-") and name.endswith(".txt"))
    if len(machine_names) != 28:
        raise RuntimeError("Expected 28 SMD training entities, found %d" % len(machine_names))
    for machine in machine_names:
        if not os.path.isfile(os.path.join(test_dir, machine + ".txt")):
            raise RuntimeError("Missing SMD test file for " + machine)
        if not os.path.isfile(os.path.join(label_dir, machine + ".txt")):
            raise RuntimeError("Missing SMD label file for " + machine)

    environment = os.environ.copy()
    environment["PYTHONPATH"] = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + os.pathsep + environment.get("PYTHONPATH", "")
    # The original import tree is the patched temporary copy, not a modified
    # project or upstream checkout.
    environment["PYTHONPATH"] = patched_root + os.pathsep + environment.get("PYTHONPATH", "")
    environment["CUDA_VISIBLE_DEVICES"] = "0" if args.device == "gpu" else "-1"
    environment["OMNI_SEED"] = str(SEED)
    environment["PYTHONHASHSEED"] = str(SEED)
    environment["PYTHONIOENCODING"] = "utf-8:backslashreplace"
    environment.setdefault("OMP_NUM_THREADS", "4")
    environment.setdefault("TF_NUM_INTRAOP_THREADS", "4")
    environment.setdefault("TF_NUM_INTEROP_THREADS", "2")
    if args.device == "gpu" and not tf.test.is_gpu_available(cuda_only=True):
        raise RuntimeError("GPU was requested but TensorFlow cannot access a CUDA GPU; refusing CPU fallback")

    identity = {
        "protocol_sha256": protocol_hash,
        "runner_sha256": runner_hash,
        "upstream_source_revision": args.source_revision,
        "upstream_code_sha256": original_code_hash,
        "patched_code_sha256": patched_code_hash,
        "fixed_config": FIXED_CONFIG,
        "device": args.device,
    }
    if os.path.isfile(args.output):
        with open(args.output, "r") as f:
            payload = json.load(f)
        for key, value in identity.items():
            if payload.get("provenance", {}).get(key) != value:
                raise RuntimeError("Existing result identity differs at " + key + "; choose a new output path")
    else:
        payload = {
            "experiment": "omnianomaly_smd_learned_baseline",
            "status": "running_scores_only",
            "scope": "Exploratory pointwise component evaluation on SMD server telemetry; not microservice validation.",
            "protocol": {
                "protocol_file": os.path.basename(args.protocol),
                "sha256": protocol_hash,
                "test_labels_opened": False,
            },
            "dataset": {
                "repository": "https://github.com/NetManAIOps/OmniAnomaly",
                "revision": args.source_revision,
                "subdirectory": "ServerMachineDataset",
                "machine_count": 28,
                "feature_count": 38,
                "label_policy": "labels are not opened until every machine score, threshold, and prediction has been persisted",
            },
            "model": FIXED_CONFIG,
            "metric_definition": "unadjusted pointwise binary metrics; threshold is the 99th percentile of negative reconstruction log probability over the unlabeled calibration tail",
            "provenance": identity,
            "runtime": {
                "python": sys.version,
                "tensorflow": tf.__version__,
                "numpy": np.__version__,
                "device_policy": ("GPU 0 requested (CUDA_VISIBLE_DEVICES=0)" if args.device == "gpu" else "CPU only (CUDA_VISIBLE_DEVICES=-1)"),
                "requested_device": args.device,
                "thread_settings": {
                    "OMP_NUM_THREADS": environment.get("OMP_NUM_THREADS"),
                    "TF_NUM_INTRAOP_THREADS": environment.get("TF_NUM_INTRAOP_THREADS"),
                    "TF_NUM_INTEROP_THREADS": environment.get("TF_NUM_INTEROP_THREADS"),
                },
                "platform": sys.platform,
                "command": "python omnianomaly_smd_extension_runner.py --data-root ... --upstream-root ... --protocol ... --baseline-results ... --output ...",
            },
            "per_machine": {},
        }

    if "per_machine" not in payload:
        payload["per_machine"] = {}
    patched_main = os.path.join(patched_root, "main.py")
    to_run = machine_names if args.limit is None else machine_names[:args.limit]
    for machine in to_run:
        existing = payload["per_machine"].get(machine, {})
        score_file = os.path.join(out_dir, "scores", machine + ".npz")
        if existing.get("status") == "scores_and_predictions_complete" and os.path.isfile(score_file):
            if sha256_file(score_file) == existing.get("scores_file_sha256"):
                print("RESUME: keeping verified scores for", machine)
                continue
        print("SCORING", machine, flush=True)
        payload["per_machine"][machine] = {"status": "running", "test_labels_opened": False}
        atomic_json(args.output, payload)
        try:
            train_path = os.path.join(train_dir, machine + ".txt")
            test_path = os.path.join(test_dir, machine + ".txt")
            x_train = load_matrix(train_path)
            x_test = load_matrix(test_path)
            if x_train.shape[1] != 38 or x_test.shape[1] != 38:
                raise ValueError("Expected 38 features for " + machine)
            fit_rows = int(math.floor(len(x_train) * FIT_FRACTION))
            x_cal = x_train[fit_rows:]
            scaler = MinMaxScaler(feature_range=(0.0, 1.0))
            record = write_scores(machine, x_train, x_cal, x_test, scaler,
                                  train_path, patched_main, out_dir, patched_root,
                                  environment)
            record["train_file_sha256"] = sha256_file(train_path)
            record["test_file_sha256"] = sha256_file(test_path)
            record["test_labels_opened"] = False
            payload["per_machine"][machine] = record
            atomic_json(args.output, payload)
            print("SCORES_READY", machine, "seconds=", record["train_and_score_seconds"], flush=True)
        except Exception as exc:
            payload["per_machine"][machine] = {
                "status": "failed",
                "test_labels_opened": False,
                "error": repr(exc),
                "traceback": traceback.format_exc(),
            }
            atomic_json(args.output, payload)
            print("FAILED", machine, repr(exc), flush=True)

    completed = [
        machine for machine in machine_names
        if payload["per_machine"].get(machine, {}).get("status") == "scores_and_predictions_complete"
    ]
    if len(completed) != 28 or args.limit is not None:
        payload["status"] = "partial_scores_only"
        payload["labels_opened"] = False
        payload["completed_machine_count"] = len(completed)
        payload["failed_or_pending_machine_count"] = 28 - len(completed)
        atomic_json(args.output, payload)
        print("PARTIAL: labels remain unopened; completed", len(completed), "of 28", flush=True)
        return 0

    # Only now read the previous artifact and label-file bytes. The latter are
    # checked against known hashes before label values are parsed.
    with open(args.baseline_results, "r") as f:
        baseline = json.load(f)
    expected_hashes = baseline["provenance"]["source_file_sha256"]
    integrity_errors = []
    label_hashes = {}
    for machine in machine_names:
        for split, folder in (("train", train_dir), ("test", test_dir), ("test_label", label_dir)):
            rel = split + "/" + machine + ".txt"
            actual = sha256_file(os.path.join(folder, machine + ".txt"))
            if split == "test_label":
                label_hashes[rel] = actual
            if expected_hashes.get(rel, "").lower() != actual.lower():
                integrity_errors.append("data hash mismatch: " + rel)
    if integrity_errors:
        payload["status"] = "integrity_error"
        payload["labels_opened"] = True
        payload["integrity_errors"] = integrity_errors
        payload["label_file_sha256"] = label_hashes
        atomic_json(args.output, payload)
        print("INTEGRITY_ERROR: refusing to score labels", flush=True)
        return 2

    per_machine_metrics = {}
    total_positive = 0
    for machine in machine_names:
        record = payload["per_machine"][machine]
        expected = baseline["per_machine"][machine]
        y_true = load_vector(os.path.join(label_dir, machine + ".txt"))
        score_file = os.path.join(out_dir, "scores", machine + ".npz")
        with np.load(score_file) as saved:
            y_pred = saved["predictions"].astype(np.bool_)
        if len(y_true) != record["test_rows"] or len(y_pred) != len(y_true):
            raise RuntimeError("Label/prediction length mismatch for " + machine)
        if int(np.sum(y_true)) != expected["positive_test_points"]:
            raise RuntimeError("Unexpected positive-label count for " + machine)
        metrics = point_metrics(y_true, y_pred)
        if metrics["n_points"] != expected["test_rows"]:
            raise RuntimeError("Unexpected test-row count for " + machine)
        record["metrics"] = metrics
        record["positive_test_points"] = int(np.sum(y_true))
        per_machine_metrics[machine] = record
        total_positive += int(np.sum(y_true))

    payload["status"] = "complete"
    payload["labels_opened"] = True
    payload["label_open_policy"] = "all 28 score, threshold, and prediction artifacts were persisted before reading label values"
    payload["label_file_sha256"] = label_hashes
    payload["summary"] = aggregate_metrics(per_machine_metrics)
    payload["dataset"]["total_test_rows"] = int(sum(x["test_rows"] for x in per_machine_metrics.values()))
    payload["dataset"]["positive_test_points"] = int(total_positive)
    payload["completed_machine_count"] = 28
    payload["provenance"]["baseline_data_hashes_match"] = True
    payload["completed_utc"] = datetime.datetime.utcnow().isoformat() + "Z"
    atomic_json(args.output, payload)
    print("COMPLETE", json.dumps(payload["summary"], sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
