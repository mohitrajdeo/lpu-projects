import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from aiops_agent import AIOpsMultiAgentSystem, sample_host_telemetry
from v2_temporal_engine import AIOpsTemporalEngineV2


def test_live_host_telemetry_bounds():
    live = sample_host_telemetry()
    assert 0.0 <= live["cpu"] <= 100.0
    assert 0.0 <= live["memory"] <= 100.0
    assert live["latency"] >= 1.0
    assert live["source"] == "psutil-live-host"


def test_isolation_forest_and_vector_rag():
    model_path = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "models", "telemetry_anomaly_detector.pkl")
    )
    aiops = AIOpsMultiAgentSystem(model_path)
    mon = aiops.monitor_telemetry(94.0, 95.0, 450.0, 420.0)
    assert mon["is_anomaly"] is True

    inv = aiops.investigate_incident(mon, "High RAM memory usage and OOM risk")
    assert inv["incident_type"] in {"MEMORY_LEAK", "CPU_SPIKE", "NETWORK_SATURATION", "DATABASE_DEADLOCK", "DISK_IO_BOTTLENECK", "TLS_CERT_EXPIRY"}
    assert len(inv["rag_matches"]) == 3


def test_temporal_autoencoder_window():
    engine = AIOpsTemporalEngineV2()
    normal_window = [{"cpu": 30.0, "memory": 45.0, "latency": 15.0, "sockets": 120.0}] * 12
    spike_window = [{"cpu": 98.0, "memory": 96.0, "latency": 850.0, "sockets": 1800.0}] * 12
    res_norm = engine.evaluate_temporal_window(normal_window)
    res_spike = engine.evaluate_temporal_window(spike_window)
    assert res_spike["reconstruction_loss_mse"] > res_norm["reconstruction_loss_mse"]
    assert res_spike["is_anomaly"] is True
