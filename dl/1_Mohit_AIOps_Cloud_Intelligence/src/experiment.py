"""Leakage-aware data preparation and explicitly synthetic fault benchmark.

The source CSV has no ground-truth labels. Reference selection uses bounds learned
ONLY from training data; it is an assumption, not a claim of verified health.
"""
from pathlib import Path
import hashlib
import numpy as np
import pandas as pd

FEATURES = ['cpu_usage_pct', 'memory_usage_pct', 'socket_latency_ms', 'active_sockets']
API_FEATURES = ['cpu', 'memory', 'latency', 'sockets']
SCALES = np.array([100., 100., 1000., 2000.], dtype=np.float32)
SEQ_LEN = 12
SCENARIOS = ('normal', 'memory_leak', 'cpu_spike', 'network_saturation', 'mixed_resource')

def load_dataset(path):
    df = pd.read_csv(path)
    timestamps = pd.to_datetime(df['timestamp'], errors='raise')
    values = df[FEATURES].to_numpy(dtype=np.float32)
    if not np.isfinite(values).all() or (values < 0).any():
        raise ValueError('Telemetry must contain finite, nonnegative numbers.')
    if (values[:, :2] > 100).any():
        raise ValueError('CPU and memory percentages must not exceed 100.')
    if not timestamps.is_monotonic_increasing or timestamps.duplicated().any():
        raise ValueError('Timestamps must be strictly increasing and unique.')
    return df, timestamps, values

def reference_bounds(training):
    median = np.median(training, axis=0)
    mad = np.median(np.abs(training - median), axis=0)
    radius = 6 * np.maximum(1.4826 * mad, 1e-3)
    return np.maximum(0, median-radius), median+radius

def contiguous_windows(values, timestamps, bounds=None, stride=1, cadence_seconds=300):
    """Reject complete windows; never remove rows and join different times."""
    result, starts = [], []
    for start in range(0, len(values)-SEQ_LEN+1, stride):
        window = values[start:start+SEQ_LEN]
        times = timestamps.iloc[start:start+SEQ_LEN]
        if not (times.diff().iloc[1:].dt.total_seconds() == cadence_seconds).all():
            continue
        if bounds is not None and not ((window >= bounds[0]) & (window <= bounds[1])).all():
            continue
        result.append(window)
        starts.append(start)
    return np.asarray(result, dtype=np.float32).reshape(-1, SEQ_LEN, 4), starts

def normalize(windows):
    # Keep out-of-range evidence; do not silently clip large incidents.
    return np.asarray(windows, dtype=np.float32) / SCALES

def inject_fault(window, scenario, strength=1.):
    """Known injected labels only; onset is halfway through a held-out window."""
    out = np.array(window, copy=True)
    onset = SEQ_LEN//2
    ramp = np.linspace(.15, 1., SEQ_LEN-onset, dtype=np.float32) * strength
    if scenario == 'memory_leak':
        out[onset:, 1] += 42*ramp
    elif scenario == 'cpu_spike':
        out[onset:, 0] += 55*strength
    elif scenario == 'network_saturation':
        out[onset:, 2] += 500*ramp
        out[onset:, 3] += 950*ramp
    elif scenario == 'mixed_resource':
        out[onset:] += ramp[:, None]*np.array([40, 35, 300, 600])
    elif scenario != 'normal':
        raise ValueError('Unknown scenario: '+scenario)
    out[:, :2] = np.clip(out[:, :2], 0, 100)
    return out, (None if scenario == 'normal' else onset)

def benchmark_windows(reference):
    windows, labels, records = [], [], []
    for group, base in enumerate(reference):
        for scenario in SCENARIOS:
            strengths = (1.,) if scenario == 'normal' else (.1, .25, .5, 1., 1.5)
            for strength in strengths:
                window, onset = inject_fault(base, scenario, strength)
                windows.append(window)
                labels.append(int(scenario != 'normal'))
                records.append({'reference_group': group, 'scenario': scenario,
                                'strength': strength, 'onset_index': onset})
    return np.asarray(windows), np.asarray(labels), records

def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
