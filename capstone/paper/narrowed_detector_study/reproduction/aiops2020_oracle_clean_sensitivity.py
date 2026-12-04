"""Post-hoc label-informed clean-prefix sensitivity for AIOps 2020.

This is deliberately separate from aiops2020_event_eval.py and does not
replace its primary, label-blind fitting protocol or result artifact.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
from pathlib import Path

import numpy as np

import aiops2020_event_eval as primary


HERE = Path(__file__).resolve().parent


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest().upper()


def run(data_root: Path, output: Path) -> dict:
    primary_path = HERE / "aiops2020_event_eval_results.json"
    original = json.loads(primary_path.read_text(encoding="utf-8"))
    archive = data_root.parent / "aiops2020_stage1.zip"
    if not archive.is_file():
        raise FileNotFoundError(f"Missing source archive: {archive}")
    archive_md5 = primary.digest(archive, "md5").lower()
    archive_sha256 = primary.digest(archive, "sha256").upper()
    if archive_md5 != original["dataset"]["actual_archive_md5"]:
        raise ValueError("Source archive MD5 differs from the primary evaluation")
    if archive_sha256 != original["dataset"]["actual_archive_sha256"]:
        raise ValueError("Source archive SHA-256 differs from the primary evaluation")

    protocol_path = HERE / "aiops2020_event_eval_PROTOCOL.md"
    protocol_sha256 = primary.digest(protocol_path, "sha256").upper()
    if protocol_sha256 != original["protocol_sha256"]:
        raise ValueError("AIOps primary protocol differs from the frozen result")
    daily_dir = data_root / "AIOps挑战赛数据"
    daily_hashes = {
        f"{day}.zip": primary.digest(daily_dir / f"{day}.zip", "sha256").upper()
        for day in primary.EXPECTED_DAYS
    }
    if {
        name: value.lower() for name, value in daily_hashes.items()
    } != {
        name: value.lower()
        for name, value in original["dataset"]["daily_archive_sha256"].items()
    }:
        raise ValueError("Extracted daily archives differ from the primary evaluation")

    events, event_csv, workbook_path = primary.load_events(data_root)
    series, target_keys = primary.read_target_series(data_root, events)
    detector_fn, detector_path = primary.load_detector_function()
    checked_sources = {
        "event_csv_sha256": primary.digest(event_csv, "sha256").upper(),
        "fault_workbook_sha256": primary.digest(workbook_path, "sha256").upper(),
        "source_evaluator_sha256": sha256(detector_path),
        "analysis_script_sha256": sha256(HERE / "aiops2020_event_eval.py"),
        "protocol_sha256": protocol_sha256,
        "protocol_sha256_at_evaluation_end": protocol_sha256,
    }
    for name, value in checked_sources.items():
        if value.upper() != original["provenance"][name].upper():
            raise ValueError(f"Frozen primary provenance mismatch: {name}")

    intervals: dict[tuple[str, str], list[tuple[int, int]]] = {}
    for event in events:
        for target in event["targets"]:
            intervals.setdefault((event["component_id"], target), []).append(
                (event["start_ms"], event["end_ms"])
            )

    test_predictions = {}
    audit = {}
    for key in sorted(target_keys):
        rows = series.get(key, [])
        if len(rows) < 30:
            continue
        split = int(len(rows) * 0.20)
        train_rows, test_rows = rows[:split], rows[split:]
        if len(train_rows) < 30 or not test_rows:
            continue
        known_fault = intervals.get(key, [])
        clean_rows = [
            row for row in train_rows
            if not any(start <= row[0] < end for start, end in known_fault)
        ]
        removed = len(train_rows) - len(clean_rows)
        if len(clean_rows) < 30:
            raise ValueError(f"Clean prefix has fewer than 30 rows for {key}: {len(clean_rows)}")
        train = np.asarray([row[2] for row in clean_rows], dtype=float)
        values = np.asarray([row[2] for row in test_rows], dtype=float)
        preds = detector_fn(train, values)
        times = np.asarray([row[0] for row in test_rows], dtype=np.int64)
        onset_by_method = {}
        for method, raw in preds.items():
            pred = np.asarray(raw, dtype=bool)
            onset = pred.copy()
            if len(onset) > 1:
                onset[1:] &= ~pred[:-1]
            onset_by_method[method] = (pred, onset)
        name = f"{key[0]}::{key[1]}"
        audit[name] = {
            "original_training_rows": len(train_rows),
            "removed_documented_fault_rows": removed,
            "clean_training_rows": len(clean_rows),
            "test_rows_unchanged": len(test_rows),
        }
        test_predictions[key] = (times, onset_by_method)

    primary_events = original["per_event"]
    if len(primary_events) != 33:
        raise ValueError("Expected the frozen primary cohort of 33 eligible events")
    expected_eligible_series = {
        name for name, row in original["series_audit"].items() if row.get("eligible")
    }
    if set(audit) != expected_eligible_series:
        raise ValueError("Oracle-clean and primary runs do not contain the same eligible series")
    for name, row in audit.items():
        ref = original["series_audit"][name]
        if row["original_training_rows"] != ref["training_rows"] or row["test_rows_unchanged"] != ref["test_rows"]:
            raise ValueError(f"Primary split mismatch for series {name}")
    per_event = []
    for event in events:
        reference = next((e for e in primary_events if e["event_id"] == event["event_id"]), None)
        if reference is None:
            continue
        available = []
        for target in event["targets"]:
            key = (event["component_id"], target)
            item = test_predictions.get(key)
            if item is None:
                continue
            times, _ = item
            mask = (times >= event["start_ms"]) & (times < event["end_ms"])
            if np.any(mask):
                available.append((target, key, np.flatnonzero(mask)))
        if not available:
            raise ValueError(f"Primary-eligible event lost its target samples: {event['event_id']}")
        outcome = {"event_id": event["event_id"], "methods": {}}
        for method in next(iter(test_predictions.values()))[1]:
            starts, preactive = [], False
            alert_samples = False
            for _, key, indices in available:
                times, method_data = test_predictions[key]
                pred, onset = method_data[method]
                first = int(indices[0])
                if first > 0 and pred[first - 1]:
                    preactive = True
                for idx in indices:
                    alert_samples |= bool(pred[idx])
                    if onset[idx]:
                        starts.append(int(times[idx]))
            starts.sort()
            outcome["methods"][method] = {
                "new_onset_hit": bool(starts),
                "preactive_at_event_start": preactive,
                "delay_seconds_to_first_new_onset": (
                    (starts[0] - event["start_ms"]) / 1000.0 if starts else None
                ),
                "any_alert_sample_in_event_window": alert_samples,
            }
        per_event.append(outcome)
    if len(per_event) != 33:
        raise ValueError(f"Sensitivity denominator changed: {len(per_event)}")
    if [e["event_id"] for e in per_event] != [e["event_id"] for e in primary_events]:
        raise ValueError("Oracle-clean and primary event cohorts differ")

    methods = list(per_event[0]["methods"])
    summary = {}
    # Match the primary evaluator's scored-stream denominator: every eligible
    # target series, including series whose annotated events fell in training.
    scored_keys = set(test_predictions)
    total_points = sum(len(test_predictions[key][0]) for key in scored_keys)
    for method in methods:
        hits = [e for e in per_event if e["methods"][method]["new_onset_hit"]]
        delays = [e["methods"][method]["delay_seconds_to_first_new_onset"] for e in hits]
        alert_points = sum(int(np.sum(test_predictions[k][1][method][0])) for k in scored_keys)
        transitions = sum(int(np.sum(test_predictions[k][1][method][1])) for k in scored_keys)
        summary[method] = {
            "n_events": len(per_event),
            "new_onset_events": len(hits),
            "event_recall_pct": round(100 * len(hits) / len(per_event), 4),
            "preactive_events": sum(e["methods"][method]["preactive_at_event_start"] for e in per_event),
            "median_delay_seconds": primary.qtile(delays, 0.5),
            "delay_q1_seconds": primary.qtile(delays, 0.25),
            "delay_q3_seconds": primary.qtile(delays, 0.75),
            "any_alert_events": sum(e["methods"][method]["any_alert_sample_in_event_window"] for e in per_event),
            "alert_point_fraction_pct": round(100 * alert_points / total_points, 6),
            "alert_points": alert_points,
            "new_transitions": transitions,
        }

    primary_by_id = {e["event_id"]: e for e in primary_events}
    clean_by_id = {e["event_id"]: e for e in per_event}
    paired_hit_changes = {}
    for method in methods:
        primary_hits = {
            event_id for event_id, row in primary_by_id.items()
            if row["methods"][method]["new_onset_hit"]
        }
        clean_hits = {
            event_id for event_id, row in clean_by_id.items()
            if row["methods"][method]["new_onset_hit"]
        }
        lost = sorted(primary_hits - clean_hits)
        if lost:
            raise ValueError(f"Oracle-clean refit lost primary hits for {method}: {lost}")
        paired_hit_changes[method] = {
            "retained_primary_hit_event_ids": sorted(primary_hits & clean_hits),
            "lost_primary_hit_event_ids": lost,
            "gained_event_ids": sorted(clean_hits - primary_hits),
        }

    removed_total = sum(row["removed_documented_fault_rows"] for row in audit.values())
    if removed_total != original["split"]["training_prefix_target_fault_points"]:
        raise ValueError(
            f"Removed-row count {removed_total} != primary documented count "
            f"{original['split']['training_prefix_target_fault_points']}"
        )
    result = {
        "experiment": "aiops2020_oracle_clean_prefix_sensitivity",
        "status": "complete",
        "scope": "Post-hoc label-informed refit sensitivity; not deployable, not primary, and not used for selection.",
        "protocol": {
            "evaluation_suffix_unchanged": True,
            "eligible_event_ids_unchanged": [e["event_id"] for e in primary_events],
            "training_rule": "Remove from each original 20% prefix only samples within documented target-KPI fault windows; retain all remaining prefix rows.",
            "settings": "Frozen unchanged from the primary AIOps/Microsoft component protocol.",
            "label_use": "Documented event windows are used only for this explicitly oracle-clean sensitivity refit.",
        },
        "removed_documented_fault_rows": removed_total,
        "primary_event_counts": {k: v["events_with_new_onset"] for k, v in original["summary"].items()},
        "paired_hit_changes": paired_hit_changes,
        "summary": summary,
        "per_event": per_event,
        "series_audit": audit,
        "provenance": {
            "primary_results_sha256": sha256(primary_path),
            "primary_script_sha256": sha256(HERE / "aiops2020_event_eval.py"),
            "detector_script_sha256": sha256(detector_path),
            "protocol_sha256": protocol_sha256,
            "dataset_archive_md5": archive_md5,
            "dataset_archive_sha256": archive_sha256,
            "daily_archive_sha256": daily_hashes,
            **checked_sources,
            "analysis_script_sha256": sha256(Path(__file__)),
            "python": platform.python_version(),
            "numpy": np.__version__,
            "command": "python reproduction/aiops2020_oracle_clean_sensitivity.py --data-root <stage1_extracted>",
        },
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=HERE / "aiops2020_oracle_clean_sensitivity_results.json")
    args = parser.parse_args()
    result = run(args.data_root.resolve(), args.output.resolve())
    print(json.dumps({"removed_fault_rows": result["removed_documented_fault_rows"], "summary": result["summary"]}, indent=2))


if __name__ == "__main__":
    main()
