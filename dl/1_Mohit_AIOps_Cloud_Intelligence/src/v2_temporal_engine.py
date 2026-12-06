"""
Mohit AIOps Cloud Intelligence v2.0 - Temporal Deep Learning & eBPF Engine
INT422 Applied Deep Learning & Cloud Infrastructure
Author: Mohit Raj Deo (Reg No: 12323329 | Roll No: 62)

Key Innovations:
1. PyTorch Temporal Convolutional Autoencoder (TCAE) for multi-variate time-series anomaly detection.
2. eBPF Linux Kernel Event Streamer Simulator (socket throughput, syscall count, page faults).
3. Transparent rule-based diagnostic summary (no language model).
"""

import os
import time
import torch
import torch.nn as nn
import numpy as np
from typing import Dict, List, Any

# -----------------------------------------------------------------------------
# 1. PyTorch Temporal Convolutional Autoencoder Architecture
# -----------------------------------------------------------------------------
class TemporalAutoencoder(nn.Module):
    """
    1D-CNN Temporal Autoencoder for Multi-variate Infrastructure Telemetry.
    Input shape: (batch_size, num_features=4, sequence_length=12)
    Captures temporal correlations across time steps instead of static snapshots.
    """
    def __init__(self, num_features=4, seq_len=12, latent_dim=8):
        super(TemporalAutoencoder, self).__init__()
        self.encoder = nn.Sequential(
            nn.Conv1d(in_channels=num_features, out_channels=16, kernel_size=3, padding=1),
            nn.BatchNorm1d(16),
            nn.ReLU(),
            nn.MaxPool1d(kernel_size=2),  # seq_len -> 6
            nn.Conv1d(in_channels=16, out_channels=latent_dim, kernel_size=3, padding=1),
            nn.BatchNorm1d(latent_dim),
            nn.ReLU()
        )
        self.decoder = nn.Sequential(
            nn.ConvTranspose1d(in_channels=latent_dim, out_channels=16, kernel_size=2, stride=2), # 6 -> 12
            nn.BatchNorm1d(16),
            nn.ReLU(),
            nn.Conv1d(in_channels=16, out_channels=num_features, kernel_size=3, padding=1),
            nn.Sigmoid() # normalized outputs [0, 1]
        )

    def forward(self, x):
        z = self.encoder(x)
        x_rec = self.decoder(z)
        return x_rec, z

# -----------------------------------------------------------------------------
# 2. v2 Engine Orchestrator
# -----------------------------------------------------------------------------
class AIOpsTemporalEngineV2:
    def __init__(self, model_save_path: str = None):
        self.device = torch.device("cpu")
        self.seq_len = 12
        self.num_features = 4  # cpu, mem, latency, sockets
        self.model = TemporalAutoencoder(self.num_features, self.seq_len, latent_dim=8).to(self.device)
        self.model_path = model_save_path or os.path.join(
            os.path.dirname(__file__), "..", "models", "temporal_autoencoder_v2.pt"
        )
        
        self._initialize_or_load_weights()

    def _normalize(self, raw_vec):
        return np.asarray(raw_vec, dtype=np.float32) / self.scales

    def _initialize_or_load_weights(self):
        """Inference never trains or silently replaces a missing checkpoint."""
        self.loaded = False
        self.threshold = None
        self.provenance = {}
        if not os.path.exists(self.model_path):
            raise FileNotFoundError("Temporal checkpoint missing. Run python src/train_models.py first.")
        checkpoint = torch.load(self.model_path, map_location=self.device, weights_only=True)
        if isinstance(checkpoint, dict) and "state_dict" in checkpoint:
            if checkpoint.get("schema_version") != 3 or checkpoint.get("seq_len") != self.seq_len:
                raise ValueError("Unsupported temporal checkpoint schema.")
            self.model.load_state_dict(checkpoint["state_dict"])
            self.threshold = float(checkpoint["threshold"])
            self.provenance = checkpoint.get("provenance", {})
            scales = checkpoint["scales"]
            if len(scales) != 4 or not np.isfinite(scales).all() or min(scales) <= 0:
                raise ValueError("Invalid checkpoint normalization scales.")
            self.scales = np.array(scales)
        else:
            self.model.load_state_dict(checkpoint)
            import json
            metrics_path = os.path.join(os.path.dirname(self.model_path), "model_metrics.json")
            with open(metrics_path) as handle:
                metadata = json.load(handle)
            self.threshold = float(metadata["temporal_autoencoder"]["p95_anomaly_threshold"])
            self.scales = np.array([100., 100., 1000., 2000.])
            self.provenance = {"warning": "Legacy checkpoint: retrain for held-out calibration."}
        if not np.isfinite(self.threshold) or self.threshold <= 0:
            raise ValueError("Anomaly threshold must be finite and positive.")
        self.model.eval()
        self.loaded = True

    def evaluate_temporal_window(self, sequence_metrics: List[Dict[str, float]]) -> Dict[str, Any]:
        """
        Evaluates a sliding window of historical telemetry points using Temporal Convolutional Autoencoder.
        Reconstruction Error (MSE) > threshold indicates temporal structural anomaly.
        """
        if len(sequence_metrics) != self.seq_len:
            raise ValueError("Exactly 12 chronological telemetry samples are required.")
        raw = np.array([[pt[k] for k in ("cpu", "memory", "latency", "sockets")] for pt in sequence_metrics])
        if not np.isfinite(raw).all() or (raw < 0).any() or (raw[:, :2] > 100).any():
            raise ValueError("Telemetry contains invalid values.")
        norm_seq = [
            self._normalize([pt["cpu"], pt["memory"], pt["latency"], pt["sockets"]])
            for pt in sequence_metrics
        ]
        
        # Shape: (1, num_features, seq_len)
        x_tensor = torch.tensor(np.array(norm_seq).T, dtype=torch.float32).unsqueeze(0).to(self.device)
        
        with torch.no_grad():
            rec_tensor, latent = self.model(x_tensor)
            mse_per_feature = torch.mean((rec_tensor - x_tensor) ** 2, dim=2).squeeze(0).numpy()
            total_mse = float(torch.mean((rec_tensor - x_tensor) ** 2).item())

        # Threshold is calibrated on validation data and stored with the weights.
        threshold = self.threshold
        is_anomaly = total_mse > threshold

        return {
            "model_version": "v3.0-TemporalCNN-Autoencoder",
            "is_anomaly": bool(is_anomaly),
            "reconstruction_loss_mse": total_mse,
            "threshold": threshold,
            "threshold_ratio": round(total_mse / threshold, 4),
            "score_note": "Error / validation threshold; this is not a probability.",
            "input_series": raw.tolist(),
            "reconstructed_series": (rec_tensor.squeeze(0).numpy().T * self.scales).tolist(),
            "sample_error": ((rec_tensor-x_tensor)**2).mean(dim=1).squeeze(0).tolist(),
            "provenance": self.provenance,
            "feature_loss_attribution": {
                "cpu_mse": float(mse_per_feature[0]),
                "memory_mse": float(mse_per_feature[1]),
                "latency_mse": float(mse_per_feature[2]),
                "sockets_mse": float(mse_per_feature[3])
            },
            "latent_vector_sample": [round(float(v), 4) for v in latent.squeeze(0).mean(dim=1).tolist()]
        }

    # -------------------------------------------------------------------------
    # 3. Linux eBPF Kernel Probe Stream Simulator
    # -------------------------------------------------------------------------
    @staticmethod
    def simulate_ebpf_stream(scenario: str = "normal") -> Dict[str, Any]:
        """
        Emulates millisecond-level kernel socket and syscall events captured via eBPF.
        Scenarios: 'normal', 'memory_leak', 'tcp_syn_flood', 'cpu_infinite_loop'
        """
        t = time.time()
        if scenario == "memory_leak":
            return {
                "ebpf_probe": "tracepoint/kmem/mm_page_alloc",
                "timestamp_ns": int(t * 1e9),
                "pid": 4821,
                "process_name": "worker_pool.py",
                "page_allocations_per_sec": 18450,
                "oom_score_adj": 820,
                "tcp_retrans_pct": 4.8,
                "syscall_futex_wait_ms": 34.2,
                "kernel_verdict": "CRITICAL_MEMORY_PRESSURE"
            }
        elif scenario == "tcp_syn_flood":
            return {
                "ebpf_probe": "sock:inet_csk_accept",
                "timestamp_ns": int(t * 1e9),
                "pid": 1042,
                "process_name": "nginx_master",
                "syn_backlog_len": 4096,
                "syn_drop_rate_pct": 14.5,
                "rtt_p99_ms": 612.0,
                "kernel_verdict": "SYN_QUEUE_EXHAUSTION"
            }
        elif scenario == "cpu_infinite_loop":
            return {
                "ebpf_probe": "tracepoint/sched/sched_switch",
                "timestamp_ns": int(t * 1e9),
                "pid": 7109,
                "process_name": "code_executor",
                "cpu_core": 1,
                "voluntary_context_switches": 2,
                "involuntary_context_switches": 14920,
                "runqueue_latency_us": 840,
                "kernel_verdict": "THREAD_STARVATION_CPU_BURST"
            }
        else:
            return {
                "ebpf_probe": "tracepoint/sched/sched_switch",
                "timestamp_ns": int(t * 1e9),
                "pid": 1102,
                "process_name": "uvicorn",
                "cpu_core": 0,
                "page_allocations_per_sec": 120,
                "tcp_retrans_pct": 0.01,
                "syscall_futex_wait_ms": 0.4,
                "kernel_verdict": "NOMINAL_HEALTHY"
            }

    @staticmethod
    def generate_slm_rca(anomaly_data, ebpf_data):
        """Compatibility method: transparent rules, no language model inference."""
        anomaly = anomaly_data.get("is_anomaly", False)
        verdict = ebpf_data.get("kernel_verdict", "UNKNOWN")
        simulated_alert = verdict not in ("NOMINAL_HEALTHY", "UNKNOWN")
        attribution = anomaly_data.get("feature_loss_attribution", {})
        driver = max(attribution, key=attribution.get) if attribution else None
        return {
            "method": "Rule-based diagnostic summary (no LLM)",
            "status": "INCIDENT_ACTIVE" if anomaly else ("SIGNALS_DISAGREE" if simulated_alert else "CLEAR"),
            "evidence": [
                f"Temporal MSE {anomaly_data.get('reconstruction_loss_mse')} versus calibrated threshold {anomaly_data.get('threshold')}.",
                f"Largest reconstruction error: {driver}; attribution is not proof of root cause.",
                f"Independent simulated kernel scenario reports {verdict}; no real kernel probe was run."
            ],
            "top_driver": driver,
            "recommended_action": "Inspect the affected metric and retrieved runbook; remediation is dry-run only." if anomaly or simulated_alert else "Continue monitoring.",
            "simulation": True,
            "execution_performed": False
        }
