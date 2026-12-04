"""Evaluate fixed pointwise baselines on all official SMD machine entities."""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
from pathlib import Path

import numpy as np
import sklearn
from sklearn.decomposition import PCA
from sklearn.ensemble import IsolationForest
from sklearn.metrics import average_precision_score


HERE = Path(__file__).resolve().parent
EXPECTED_REVISION = "7fb0e0acf89ea49908896bcc9f9e80fcfff6baf4"
PROTOCOL_SHA256 = "7D1EF1190EE2F2463DBAC573F307E03821CACFF7FA1AFAC6AC5B1C2C6DDC1F57"
EXPECTED_TRAIN_ROWS = 708405
EXPECTED_TEST_ROWS = 708420
N_FEATURES = 38
FIT_FRACTION = 0.80
METHODS = (
    "static_3sigma_or",
    "prior_rolling_z4_or",
    "multivariate_iforest_c0.01",
    "pca_reconstruction_q99",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest().upper()


def metrics(labels: np.ndarray, predicted: np.ndarray, scores: np.ndarray) -> dict:
    y = np.asarray(labels, dtype=bool)
    p = np.asarray(predicted, dtype=bool)
    tp = int(np.sum(y & p))
    fp = int(np.sum(~y & p))
    fn = int(np.sum(y & ~p))
    tn = int(np.sum(~y & ~p))
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    fpr = fp / (fp + tn) if fp + tn else 0.0
    return {
        "n_points": int(len(y)),
        "positive_points": int(np.sum(y)),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision_pct": round(100 * precision, 6),
        "recall_pct": round(100 * recall, 6),
        "f1_pct": round(100 * f1, 6),
        "fpr_pct": round(100 * fpr, 6),
        "alert_point_fraction_pct": round(100 * float(np.mean(p)), 6),
        "average_precision_pct": round(100 * float(average_precision_score(y, scores)), 6),
    }


def rolling_z_max(train: np.ndarray, test: np.ndarray, window: int = 30) -> np.ndarray:
    """Vectorized prior-only rolling max-|z| using the previous 30 vectors."""
    history = np.concatenate((train[-window:], test), axis=0)
    cumulative = np.vstack((np.zeros((1, history.shape[1])), np.cumsum(history, axis=0)))
    cumulative_sq = np.vstack((np.zeros((1, history.shape[1])), np.cumsum(history * history, axis=0)))
    n = len(test)
    sums = cumulative[window:window + n] - cumulative[:n]
    sums_sq = cumulative_sq[window:window + n] - cumulative_sq[:n]
    mean = sums / window
    variance = np.maximum((sums_sq - sums * sums / window) / (window - 1), 1e-12)
    z = np.abs((test - mean) / np.sqrt(variance))
    return np.max(z, axis=1)


def load_matrix(path: Path, *, labels: bool = False) -> np.ndarray:
    data = np.loadtxt(path, delimiter=",", dtype=float)
    if labels:
        data = np.asarray(data).reshape(-1)
        if not np.all(np.isin(data, [0, 1])):
            raise ValueError(f"Non-binary test labels in {path}")
        return data.astype(np.uint8)
    data = np.atleast_2d(data)
    if data.ndim != 2 or data.shape[1] != N_FEATURES:
        raise ValueError(f"Expected {N_FEATURES} columns in {path}, got {data.shape}")
    if not np.all(np.isfinite(data)):
        raise ValueError(f"Non-finite telemetry values in {path}; protocol forbids silent filtering")
    return data


def evaluate(data_root: Path, output: Path) -> dict:
    repo_root = data_root.parent
    revision = subprocess.check_output(
        ["git", "-C", str(repo_root), "rev-parse", "HEAD"], text=True
    ).strip()
    if revision != EXPECTED_REVISION:
        raise ValueError(f"Unexpected SMD repository revision: {revision}")
    protocol = HERE / "smd_multivariate_external_eval_PROTOCOL.md"
    protocol_sha = sha256(protocol)
    if protocol_sha != PROTOCOL_SHA256:
        raise ValueError(f"Frozen protocol hash mismatch: {protocol_sha}")

    train_dir, test_dir, label_dir = (data_root / name for name in ("train", "test", "test_label"))
    train_files = {p.stem: p for p in train_dir.glob("*.txt")}
    test_files = {p.stem: p for p in test_dir.glob("*.txt")}
    label_files = {p.stem: p for p in label_dir.glob("*.txt")}
    if not (len(train_files) == len(test_files) == len(label_files) == 28):
        raise ValueError("Expected exactly 28 train, test, and test-label files")
    if set(train_files) != set(test_files) or set(train_files) != set(label_files):
        raise ValueError("Machine IDs differ across train/test/label folders")

    file_hashes = {"LICENSE": sha256(data_root / "LICENSE")}
    per_machine = {}
    pooled_labels = {name: [] for name in METHODS}
    pooled_predictions = {name: [] for name in METHODS}
    pooled_scores = {name: [] for name in METHODS}
    total_train = total_test = total_positive = 0

    for machine in sorted(train_files):
        train_path, test_path, label_path = train_files[machine], test_files[machine], label_files[machine]
        for role, path in (("train", train_path), ("test", test_path), ("test_label", label_path)):
            file_hashes[f"{role}/{path.name}"] = sha256(path)
        official_train = load_matrix(train_path)
        test = load_matrix(test_path)
        labels = load_matrix(label_path, labels=True)
        if len(test) != len(labels):
            raise ValueError(f"Test/label length mismatch for {machine}")
        fit_end = int(len(official_train) * FIT_FRACTION)
        fit, calibration = official_train[:fit_end], official_train[fit_end:]
        if len(fit) < 30 or not len(calibration):
            raise ValueError(f"Insufficient SMD fit/calibration rows for {machine}")

        mean = np.mean(fit, axis=0)
        std = np.std(fit, axis=0, ddof=1)
        std[~np.isfinite(std) | (std <= 1e-12)] = 1.0
        fit_scaled = (fit - mean) / std
        calibration_scaled = (calibration - mean) / std
        test_scaled = (test - mean) / std

        static_scores = np.max(np.abs(test_scaled), axis=1)
        rolling_scores = rolling_z_max(official_train, test)

        forest = IsolationForest(
            n_estimators=100,
            contamination=0.01,
            random_state=42,
            n_jobs=-1,
        ).fit(fit_scaled)
        forest_scores = -forest.decision_function(test_scaled)
        forest_pred = forest.predict(test_scaled) == -1

        pca = PCA(svd_solver="full").fit(fit_scaled)
        n_components = int(np.searchsorted(np.cumsum(pca.explained_variance_ratio_), 0.95) + 1)
        reduced = PCA(n_components=n_components, svd_solver="full").fit(fit_scaled)

        def reconstruction_error(values: np.ndarray) -> np.ndarray:
            projected = reduced.transform(values)
            reconstructed = reduced.inverse_transform(projected)
            return np.mean((values - reconstructed) ** 2, axis=1)

        calibration_error = reconstruction_error(calibration_scaled)
        pca_scores = reconstruction_error(test_scaled)
        pca_threshold = float(np.quantile(calibration_error, 0.99, method="linear"))
        score_map = {
            "static_3sigma_or": static_scores,
            "prior_rolling_z4_or": rolling_scores,
            "multivariate_iforest_c0.01": forest_scores,
            "pca_reconstruction_q99": pca_scores,
        }
        prediction_map = {
            "static_3sigma_or": static_scores > 3.0,
            "prior_rolling_z4_or": rolling_scores > 4.0,
            "multivariate_iforest_c0.01": forest_pred,
            "pca_reconstruction_q99": pca_scores > pca_threshold,
        }
        machine_results = {
            name: metrics(labels, prediction_map[name], score_map[name]) for name in METHODS
        }
        per_machine[machine] = {
            "train_rows": int(len(official_train)),
            "fit_rows": int(len(fit)),
            "calibration_rows": int(len(calibration)),
            "test_rows": int(len(test)),
            "features": int(test.shape[1]),
            "positive_test_points": int(np.sum(labels)),
            "pca_components": n_components,
            "pca_threshold": pca_threshold,
            "metrics": machine_results,
        }
        total_train += len(official_train)
        total_test += len(test)
        total_positive += int(np.sum(labels))
        for name in METHODS:
            pooled_labels[name].append(labels)
            pooled_predictions[name].append(prediction_map[name])
            pooled_scores[name].append(score_map[name])

    if total_train != EXPECTED_TRAIN_ROWS or total_test != EXPECTED_TEST_ROWS:
        raise ValueError(f"Unexpected aggregate sizes: train={total_train}, test={total_test}")

    aggregate = {}
    metric_names = (
        "precision_pct", "recall_pct", "f1_pct", "fpr_pct",
        "alert_point_fraction_pct", "average_precision_pct",
    )
    for name in METHODS:
        ys = np.concatenate(pooled_labels[name])
        ps = np.concatenate(pooled_predictions[name])
        ss = np.concatenate(pooled_scores[name])
        pooled = metrics(ys, ps, ss)
        macro = {}
        for metric_name in metric_names:
            values = [per_machine[m]["metrics"][name][metric_name] for m in sorted(per_machine)]
            macro[metric_name] = {
                "mean": round(float(np.mean(values)), 6),
                "sample_sd": round(float(np.std(values, ddof=1)), 6),
            }
        aggregate[name] = {"pooled": pooled, "macro_across_28_machines": macro}

    result = {
        "experiment": "smd_fixed_multivariate_and_channelwise_baselines",
        "status": "complete",
        "scope": "Separate exploratory pointwise evaluation on public server-machine telemetry; not a microservice or full-application validation.",
        "dataset": {
            "repository": "https://github.com/NetManAIOps/OmniAnomaly",
            "subdirectory": "ServerMachineDataset",
            "revision": revision,
            "machines": len(per_machine),
            "features_per_machine": N_FEATURES,
            "total_training_rows": total_train,
            "total_test_rows": total_test,
            "positive_test_points": total_positive,
            "positive_test_fraction_pct": round(100 * total_positive / total_test, 6),
            "data_redistributed": False,
            "test_labels_used_for_selection_or_thresholds": False,
            "interpretation_labels_used": False,
        },
        "protocol_sha256": protocol_sha,
        "configuration": {
            "official_training_split_fit_fraction": FIT_FRACTION,
            "calibration_tail_fraction": 1.0 - FIT_FRACTION,
            "static_threshold": 3.0,
            "rolling_z": {"prior_window_rows": 30, "minimum_history": 10, "threshold": 4.0},
            "isolation_forest": {"n_estimators": 100, "contamination": 0.01, "random_state": 42, "max_samples": "sklearn default"},
            "pca": {"retained_variance": 0.95, "calibration_quantile": 0.99, "error": "mean squared reconstruction error"},
            "point_adjustment": False,
        },
        "summary": aggregate,
        "per_machine": per_machine,
        "provenance": {
            "analysis_script_sha256": sha256(Path(__file__)),
            "protocol_sha256": protocol_sha,
            "source_file_sha256": file_hashes,
            "python": platform.python_version(),
            "numpy": np.__version__,
            "scikit_learn": sklearn.__version__,
            "command": "python reproduction/smd_multivariate_external_eval.py --data-root <OmniAnomaly-repo>/ServerMachineDataset",
        },
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-root", type=Path, required=True, help="Official ServerMachineDataset directory")
    parser.add_argument("--output", type=Path, default=HERE / "smd_multivariate_external_eval_results.json")
    args = parser.parse_args()
    result = evaluate(args.data_root.resolve(), args.output.resolve())
    print(json.dumps({"machines": result["dataset"]["machines"], "test_rows": result["dataset"]["total_test_rows"], "summary": result["summary"]}, indent=2))


if __name__ == "__main__":
    main()
