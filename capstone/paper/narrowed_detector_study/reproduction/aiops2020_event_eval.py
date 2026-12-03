#!/usr/bin/env python3
"""Evaluate frozen univariate detectors on documented AIOps 2020 fault events."""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import math
import platform
import re
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import openpyxl
import sklearn


HERE = Path(__file__).resolve().parent
PROTOCOL = HERE / "aiops2020_event_eval_PROTOCOL.md"
PROTOCOL_SHA256 = "1304937BC9A2A50135554F21EAD98A5229807FF5105E32624E618E8E7E0F8F15"
DATA_REPO_REVISION = "5dcea9688794f3787a9b7e4a8931c6e70fa0ec78"
PUBLISHED_ARCHIVE_MD5 = "fac7fe1b4e048c81ef88874334b73534"
TZ = ZoneInfo("Asia/Shanghai")
EXPECTED_DAYS = [f"2020_05_{day:02d}" for day in range(22, 32)]


def digest(path: Path, algorithm: str) -> str:
    h = hashlib.new(algorithm)
    with path.open("rb") as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def load_detector_function():
    evaluator = HERE / "microsoft_cloud_monitoring_external_eval.py"
    sys.path.insert(0, str(HERE))
    from microsoft_cloud_monitoring_external_eval import detectors  # pylint: disable=import-outside-toplevel
    return detectors, evaluator


def parse_event_time(value) -> dt.datetime:
    if isinstance(value, dt.datetime):
        parsed = value
    else:
        parsed = dt.datetime.strptime(str(value), "%Y-%m-%d %H:%M:%S")
    return parsed.replace(tzinfo=TZ)


def load_events(root: Path):
    event_csv = next(root.glob("*.csv"), None)
    workbook_path = next(root.rglob("0故障说明.xlsx"), None)
    if event_csv is None or workbook_path is None:
        raise FileNotFoundError("Expected event CSV and 0故障说明.xlsx under data root")

    table = {}
    with event_csv.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row.get("index", "").isdigit():
                event_id = int(row["index"])
                if 100 <= event_id <= 169:
                    if event_id in table:
                        raise ValueError(f"Duplicate event id {event_id} in event CSV")
                    table[event_id] = row

    wb = openpyxl.load_workbook(workbook_path, read_only=True, data_only=True)
    sheet = wb.worksheets[0]
    workbook_events = {}
    for fault_id, start_time, duration in sheet.iter_rows(
        min_row=2, max_row=80, values_only=True
    ):
        if fault_id is None:
            continue
        event_id = int(fault_id)
        if 100 <= event_id <= 169:
            workbook_events[event_id] = (parse_event_time(start_time), str(duration))

    expected = set(range(100, 170))
    if set(table) != expected or set(workbook_events) != expected:
        raise ValueError(
            f"Event join is incomplete: CSV={len(table)} workbook={len(workbook_events)}"
        )

    events = []
    for event_id in sorted(expected):
        row = table[event_id]
        start, duration_text = workbook_events[event_id]
        csv_start = dt.datetime.strptime(row["start_time"], "%Y/%m/%d %H:%M").replace(tzinfo=TZ)
        if csv_start != start:
            raise ValueError(f"Event {event_id} timestamp mismatch: CSV={csv_start}, XLSX={start}")
        match = re.fullmatch(r"\s*(\d+)\s*min\s*", duration_text, re.IGNORECASE)
        if not match:
            raise ValueError(f"Unsupported duration for event {event_id}: {duration_text!r}")
        duration_seconds = int(match.group(1)) * 60
        if duration_seconds != 300:
            raise ValueError(f"Protocol expects five-minute events; event {event_id}={duration_text}")
        targets = [x.strip() for x in row.get("kpi", "").split(";") if x.strip()]
        events.append(
            {
                "event_id": event_id,
                "fault_type": row.get("fault_desrcibtion", "").strip(),
                "component_id": row.get("name", "").strip(),
                "container_id": row.get("container", "").strip(),
                "targets": targets,
                "start_time": start,
                "start_ms": int(start.timestamp() * 1000),
                "end_ms": int(start.timestamp() * 1000) + duration_seconds * 1000,
                "duration_seconds": duration_seconds,
            }
        )
    return events, event_csv, workbook_path


def read_target_series(data_root: Path, events):
    target_keys = {
        (event["component_id"], target)
        for event in events
        for target in event["targets"]
    }
    series = defaultdict(list)
    row_order = 0
    data_dir = data_root / "AIOps挑战赛数据"
    for day in EXPECTED_DAYS:
        archive = data_dir / f"{day}.zip"
        if not archive.is_file():
            raise FileNotFoundError(f"Missing daily archive {archive}")
        with zipfile.ZipFile(archive) as daily:
            for info in daily.infolist():
                if info.is_dir() or not info.filename.lower().endswith(".csv"):
                    continue
                with daily.open(info) as raw:
                    reader = csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8", newline=""))
                    if not reader.fieldnames or not {
                        "cmdb_id", "name", "timestamp", "value"
                    }.issubset(reader.fieldnames):
                        continue
                    for row in reader:
                        key = (row.get("cmdb_id", "").strip(), row.get("name", "").strip())
                        if key not in target_keys:
                            continue
                        try:
                            timestamp = int(row["timestamp"])
                            value = float(row["value"])
                        except (TypeError, ValueError):
                            continue
                        if not math.isfinite(value):
                            continue
                        series[key].append((timestamp, row_order, value))
                        row_order += 1
    for key in series:
        # Python's sort is stable, so duplicate timestamps retain archive/row order.
        series[key].sort(key=lambda item: item[0])
    return series, target_keys


def qtile(values, q):
    return float(np.quantile(np.asarray(values, dtype=float), q)) if values else None


def evaluate(data_root: Path, output: Path):
    archive = data_root.parent / "aiops2020_stage1.zip"
    if not archive.is_file():
        raise FileNotFoundError(f"Missing downloaded source archive: {archive}")
    archive_md5 = digest(archive, "md5").lower()
    if archive_md5 != PUBLISHED_ARCHIVE_MD5:
        raise ValueError(f"Published archive MD5 mismatch: {archive_md5}")
    protocol_sha = digest(PROTOCOL, "sha256").upper()
    if protocol_sha != PROTOCOL_SHA256:
        raise ValueError(f"Frozen protocol changed: {protocol_sha}")

    events, event_csv, workbook_path = load_events(data_root)
    series, target_keys = read_target_series(data_root, events)
    detectors, evaluator_path = load_detector_function()

    predictions = {}
    series_audit = {}
    eligible_keys = set()
    annotated_intervals = defaultdict(list)

    for event in events:
        for target in event["targets"]:
            key = (event["component_id"], target)
            annotated_intervals[key].append((event["start_ms"], event["end_ms"], event["event_id"]))

    for key in sorted(target_keys):
        rows = series.get(key, [])
        if len(rows) < 30:
            series_audit[f"{key[0]}::{key[1]}"] = {
                "finite_rows": len(rows), "eligible": False, "reason": "fewer_than_30_rows"
            }
            continue
        split = int(len(rows) * 0.20)
        train_rows, test_rows = rows[:split], rows[split:]
        if len(train_rows) < 30 or not test_rows:
            series_audit[f"{key[0]}::{key[1]}"] = {
                "finite_rows": len(rows), "training_rows": len(train_rows),
                "eligible": False, "reason": "insufficient_training_or_test_rows"
            }
            continue
        train = np.asarray([r[2] for r in train_rows], dtype=float)
        test_values = np.asarray([r[2] for r in test_rows], dtype=float)
        preds = detectors(train, test_values)
        test_times = np.asarray([r[0] for r in test_rows], dtype=np.int64)
        method_rows = {}
        for method, pred_raw in preds.items():
            pred = np.asarray(pred_raw, dtype=bool)
            onset = pred.copy()
            if len(onset) > 1:
                onset[1:] &= ~pred[:-1]
            method_rows[method] = {"pred": pred, "onset": onset}

        contaminated_train_points = 0
        for start_ms, end_ms, _ in annotated_intervals.get(key, []):
            contaminated_train_points += sum(start_ms <= r[0] < end_ms for r in train_rows)
        name = f"{key[0]}::{key[1]}"
        series_audit[name] = {
            "finite_rows": len(rows),
            "training_rows": len(train_rows),
            "test_rows": len(test_rows),
            "training_fraction": len(train_rows) / len(rows),
            "train_last_timestamp_ms": int(train_rows[-1][0]),
            "test_first_timestamp_ms": int(test_rows[0][0]),
            "documented_target_fault_points_in_training_prefix": contaminated_train_points,
            "eligible": True,
        }
        eligible_keys.add(key)
        predictions[key] = (test_times, method_rows)

    per_event = []
    excluded = []
    for event in events:
        available = []
        unavailable = []
        unavailable_reasons = {}
        for target in event["targets"]:
            key = (event["component_id"], target)
            item = predictions.get(key)
            if item is None:
                unavailable.append(target)
                full_rows = series.get(key, [])
                if not full_rows:
                    unavailable_reasons[target] = "no_matching_series_or_finite_rows"
                elif len(full_rows) < 30 or int(len(full_rows) * 0.20) < 30:
                    unavailable_reasons[target] = "insufficient_training_history"
                else:
                    unavailable_reasons[target] = "series_not_scored"
                continue
            times, _ = item
            mask = (times >= event["start_ms"]) & (times < event["end_ms"])
            if np.any(mask):
                available.append((target, key, np.flatnonzero(mask)))
            else:
                unavailable.append(target)
                full_rows = series.get(key, [])
                full_mask = [event["start_ms"] <= row[0] < event["end_ms"] for row in full_rows]
                if any(full_mask):
                    split = int(len(full_rows) * 0.20)
                    if all(index < split for index, is_event in enumerate(full_mask) if is_event):
                        unavailable_reasons[target] = "event_in_training_prefix"
                    else:
                        unavailable_reasons[target] = "no_target_sample_in_scored_suffix"
                else:
                    unavailable_reasons[target] = "no_target_sample_in_fault_window"
        if not event["targets"]:
            excluded.append({"event_id": event["event_id"], "reason": "no_explicit_kpi_annotation"})
            continue
        if not available:
            reasons = set(unavailable_reasons.values())
            reason = (
                "event_in_training_prefix"
                if reasons and reasons == {"event_in_training_prefix"}
                else "no_target_kpi_samples_in_held_out_fault_window"
            )
            excluded.append(
                {
                    "event_id": event["event_id"],
                    "reason": reason,
                    "unavailable_kpis": unavailable,
                    "unavailable_kpi_reasons": unavailable_reasons,
                }
            )
            continue

        outcome = {
            "event_id": event["event_id"],
            "fault_type": event["fault_type"],
            "component_id": event["component_id"],
            "annotated_kpis": event["targets"],
            "scored_kpis": [x[0] for x in available],
            "unavailable_kpis": unavailable,
            "unavailable_kpi_reasons": unavailable_reasons,
            "start_time_asia_shanghai": event["start_time"].isoformat(),
            "duration_seconds": event["duration_seconds"],
            "methods": {},
        }
        for method in next(iter(predictions.values()))[1]:
            onset_times = []
            preactive = False
            hit_alert_samples = []
            for target, key, event_indices in available:
                times, method_data = predictions[key]
                pred = method_data[method]["pred"]
                onset = method_data[method]["onset"]
                first_index = int(event_indices[0])
                if first_index > 0 and pred[first_index - 1]:
                    preactive = True
                elif first_index == 0:
                    # No scored observation precedes this window; do not infer pre-active state.
                    pass
                for idx in event_indices:
                    if pred[idx]:
                        hit_alert_samples.append(int(times[idx]))
                    if onset[idx]:
                        onset_times.append(int(times[idx]))
            onset_times.sort()
            detected = bool(onset_times)
            outcome["methods"][method] = {
                "new_onset_hit": detected,
                "preactive_at_event_start": preactive,
                "delay_seconds_to_first_new_onset": (
                    (onset_times[0] - event["start_ms"]) / 1000.0 if detected else None
                ),
                "any_alert_sample_in_event_window": bool(hit_alert_samples),
            }
        per_event.append(outcome)

    if len(per_event) != 33:
        raise ValueError(f"Revised frozen event-eligibility audit expected 33 events; got {len(per_event)}")
    methods = list(next(iter(predictions.values()))[1]) if predictions else []
    summary = {}
    for method in methods:
        hits = [e for e in per_event if e["methods"][method]["new_onset_hit"]]
        delays = [e["methods"][method]["delay_seconds_to_first_new_onset"] for e in hits]
        preactive_count = sum(e["methods"][method]["preactive_at_event_start"] for e in per_event)
        total_points = sum(len(predictions[key][0]) for key in eligible_keys)
        # Compute alert-point burden for this method across unique scored KPI series.
        alert_points = sum(int(np.sum(predictions[key][1][method]["pred"])) for key in eligible_keys)
        alert_onsets = sum(int(np.sum(predictions[key][1][method]["onset"])) for key in eligible_keys)
        span_hours = 0.0
        for key in eligible_keys:
            times = predictions[key][0]
            if len(times) > 1:
                span_hours += max(0.0, (int(times[-1]) - int(times[0])) / 3_600_000.0)
        summary[method] = {
            "n_events": len(per_event),
            "events_with_new_onset": len(hits),
            "event_recall_pct": round(100.0 * len(hits) / len(per_event), 4) if per_event else None,
            "preactive_events": int(preactive_count),
            "median_delay_seconds_among_new_onset_hits": round(float(np.median(delays)), 4) if delays else None,
            "delay_q1_seconds": round(qtile(delays, 0.25), 4) if delays else None,
            "delay_q3_seconds": round(qtile(delays, 0.75), 4) if delays else None,
            "scored_stream_alert_point_fraction_pct": round(100.0 * alert_points / total_points, 6) if total_points else None,
            "alert_points": alert_points,
            "scored_stream_new_transitions": alert_onsets,
            "scored_stream_transitions_per_100_series_hours": round(100.0 * alert_onsets / span_hours, 4) if span_hours else None,
            "alert_burden_note": "Descriptive; not FPR or operator notifications.",
        }

    event_by_type = {}
    for fault_type in sorted({e["fault_type"] for e in per_event}):
        group = [e for e in per_event if e["fault_type"] == fault_type]
        event_by_type[fault_type] = {
            "n_events": len(group),
            "methods": {
                method: {
                    "events_with_new_onset": sum(e["methods"][method]["new_onset_hit"] for e in group),
                    "event_recall_pct": round(100.0 * sum(e["methods"][method]["new_onset_hit"] for e in group) / len(group), 4) if group else None,
                }
                for method in methods
            },
        }

    data_dir = data_root / "AIOps挑战赛数据"
    daily_hashes = {
        f"{day}.zip": digest(data_dir / f"{day}.zip", "sha256")
        for day in EXPECTED_DAYS
    }
    source_hashes = {
        "event_csv_sha256": digest(event_csv, "sha256"),
        "fault_workbook_sha256": digest(workbook_path, "sha256"),
        "source_evaluator_sha256": digest(evaluator_path, "sha256"),
        "analysis_script_sha256": digest(Path(__file__), "sha256"),
        "protocol_sha256": protocol_sha,
        "protocol_sha256_at_evaluation_end": digest(PROTOCOL, "sha256").upper(),
    }
    if source_hashes["protocol_sha256_at_evaluation_end"] != PROTOCOL_SHA256:
        raise ValueError("Protocol changed during evaluation")

    result = {
        "experiment": "aiops2020_known_target_kpi_event_detection",
        "status": "complete",
        "scope": "Fixed univariate detector component evaluation on documented injected microservice faults; not full-pipeline or natural-production evaluation.",
        "selection_status": "all detector settings frozen from the existing Microsoft component evaluator; no AIOps labels used to fit or tune",
        "protocol_revision": 2,
        "prior_protocol_sha256": "FFA71A09BE72DA711B5B2F895225E0CFFCA5B5A1280E330600D23864D5460876",
        "protocol_revision_note": "Eligibility-count audit corrected before final result recording; the first run stopped at its denominator assertion, wrote no result JSON, and no detector outcome values were inspected.",
        "protocol_sha256": PROTOCOL_SHA256,
        "protocol_unchanged": True,
        "dataset": {
            "repository": "https://github.com/NetManAIOps/AIOps-Challenge-2020-Data",
            "repository_revision": DATA_REPO_REVISION,
            "published_archive_md5": PUBLISHED_ARCHIVE_MD5,
            "actual_archive_md5": archive_md5,
            "actual_archive_sha256": digest(archive, "sha256").upper(),
            "selected_days": EXPECTED_DAYS,
            "timezone_for_event_table": "Asia/Shanghai (UTC+08:00)",
            "daily_archive_sha256": daily_hashes,
            "event_table_ids": [100, 169],
            "event_table_rows": len(events),
            "event_workbook_rows": len(events),
            "exact_event_time_joins": len(events),
            "event_duration_seconds": sorted({e["duration_seconds"] for e in events}),
            "event_type_counts_all_ids_100_169": dict(Counter(e["fault_type"] for e in events)),
            "events_with_explicit_kpi": sum(bool(e["targets"]) for e in events),
            "events_without_explicit_kpi": sum(not bool(e["targets"]) for e in events),
            "annotated_unique_target_series": len(target_keys),
            "available_target_series": len(series),
        },
        "split": {
            "type": "first 20% of finite chronological observations per component-KPI series, then remaining suffix",
            "rows_sorted_by_timestamp_stably": True,
            "duplicate_timestamps_preserved": True,
            "labels_used_for_fit_or_predictions": False,
            "candidate_events_after_split_and_with_observed_target_samples": len(per_event),
            "training_prefix_target_fault_points": sum(v.get("documented_target_fault_points_in_training_prefix", 0) for v in series_audit.values()),
        },
        "frozen_settings": {
            "static_3sigma": {"threshold": 3.0, "sides": "two-sided", "fit": "training-prefix mean and sample SD"},
            "prior_rolling_z4": {"window_samples": 30, "minimum_history": 10, "threshold": 4.0, "update": "append each finite observation after scoring"},
            "two_sided_ewma_a0.20_h5": {"alpha": 0.20, "threshold": 5.0, "initial_state": 0.0},
            "two_sided_cusum_k0.5_h20": {"allowance_k": 0.5, "threshold_h": 20.0, "reset": "both states reset after crossing"},
            "isolation_forest_c0.01": {"n_estimators": 100, "contamination": 0.01, "random_state": 42},
            "rolling_z4_or_iforest": "prior_rolling_z4 OR isolation_forest_c0.01",
        },
        "summary": summary,
        "summary_by_fault_type": event_by_type,
        "per_event": per_event,
        "excluded_events": excluded,
        "series_audit": series_audit,
        "provenance": {
            **source_hashes,
            "runtime": {
                "python": platform.python_version(),
                "platform": platform.platform(),
                "numpy": np.__version__,
                "scikit_learn": sklearn.__version__,
                "openpyxl": openpyxl.__version__,
            },
            "command": "python reproduction/aiops2020_event_eval.py --data-root <stage1_extracted> --output reproduction/aiops2020_event_eval_results.json",
        },
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"status": result["status"], "events_scored": len(per_event), "excluded": excluded, "summary": summary}, indent=2))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-root", type=Path, required=True, help="Extracted Stage One directory")
    parser.add_argument("--output", type=Path, default=HERE / "aiops2020_event_eval_results.json")
    args = parser.parse_args()
    evaluate(args.data_root.resolve(), args.output.resolve())


if __name__ == "__main__":
    main()
