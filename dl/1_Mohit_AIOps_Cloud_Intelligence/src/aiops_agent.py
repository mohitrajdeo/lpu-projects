"""
Autonomous Cloud Operations Intelligence (AIOps) Multi-Agent Engine v2.0
INT422 Capstone Project - Mohit Raj Deo (12323329 | Roll: 62)
Integrates:
  1. ML: Scikit-Learn Isolation Forest Telemetry Outlier Engine
  2. DL: PyTorch 1D-CNN TemporalAutoencoder (v2_temporal_engine.py)
  3. Vector RAG: Dense Sentence-Transformer (all-MiniLM-L6-v2) Runbook Retrieval
  4. Live Host Telemetry: Real psutil CPU, Memory, Socket Sampling and Explicit Latency Estimates
"""

from collections import deque
import datetime
import json
import os
import warnings

import joblib
import numpy as np
import psutil
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from runbook_kb import RUNBOOK_KNOWLEDGE_BASE

warnings.filterwarnings("ignore", category=UserWarning)


class RunbookVectorRAG:
    """Dense embedding retriever for SRE Runbooks using SentenceTransformer."""

    def __init__(self):
        self.keys = list(RUNBOOK_KNOWLEDGE_BASE.keys())
        self.docs = [
            (
                f"{RUNBOOK_KNOWLEDGE_BASE[k]['title']}. "
                f"Category: {RUNBOOK_KNOWLEDGE_BASE[k]['category']}. "
                f"Symptoms: {RUNBOOK_KNOWLEDGE_BASE[k]['symptoms']}. "
                f"Root cause: {RUNBOOK_KNOWLEDGE_BASE[k]['root_cause']}."
            )
            for k in self.keys
        ]
        self.encoder = None
        self.doc_embeddings = None
        self.backend = "tfidf"

        try:
            if os.getenv("AIOPS_RAG_BACKEND", "tfidf") != "dense":
                raise ImportError("Using offline TF-IDF backend; set AIOPS_RAG_BACKEND=dense for optional embeddings")
            from sentence_transformers import SentenceTransformer

            self.encoder = SentenceTransformer("all-MiniLM-L6-v2")
            self.doc_embeddings = self.encoder.encode(
                self.docs, normalize_embeddings=True
            )
            self.backend = "sentence-transformers/all-MiniLM-L6-v2"
        except Exception as exc:
            print(f"[AIOps RAG] SentenceTransformer unavailable ({exc}), using TF-IDF fallback.")
            self.vectorizer = TfidfVectorizer(stop_words="english")
            self.tfidf_matrix = self.vectorizer.fit_transform(self.docs)

    def retrieve(self, query: str, top_k: int = 3):
        if self.encoder is not None and self.doc_embeddings is not None:
            q_vec = self.encoder.encode([query], normalize_embeddings=True)
            scores = np.dot(self.doc_embeddings, q_vec[0])
        else:
            q_vec = self.vectorizer.transform([query])
            scores = cosine_similarity(q_vec, self.tfidf_matrix)[0]

        ranked = np.argsort(scores)[::-1][:top_k]
        return [
            {
                "incident_type": self.keys[int(idx)],
                "title": RUNBOOK_KNOWLEDGE_BASE[self.keys[int(idx)]]["title"],
                "score": round(float(scores[int(idx)]), 4),
            }
            for idx in ranked
        ]


def sample_host_telemetry() -> dict:
    """Read real live CPU, memory, and socket metrics from the host OS via psutil."""
    cpu = float(psutil.cpu_percent(interval=0.1))
    mem = float(psutil.virtual_memory().percent)
    socket_source = "psutil connection count"
    try:
        sockets = float(len(psutil.net_connections(kind="inet")))
    except (psutil.AccessDenied, PermissionError):
        # Fallback to net_io_counters-derived active estimate if OS restricts socket list
        socket_source = "synthetic fallback estimate; OS denied socket access"
        io = psutil.net_io_counters()
        sockets = float(min(1500, max(20, (io.packets_sent + io.packets_recv) % 400)))
    # Measure CPU load-adjusted local latency estimate (ms)
    load_1m = os.getloadavg()[0] if hasattr(os, "getloadavg") else 1.0
    latency = round(max(5.0, min(500.0, 8.0 + load_1m * 4.5 + cpu * 0.15)), 1)
    return {
        "cpu": round(cpu, 1),
        "memory": round(mem, 1),
        "latency": latency,
        "sockets": round(sockets, 0),
        "source": "psutil-live-host",
        "latency_source": "load-based estimate, not measured network latency",
        "sockets_source": socket_source,
    }


class AIOpsMultiAgentSystem:
    def __init__(self, model_path: str):
        self.model_path = model_path
        models_dir = os.path.dirname(model_path)
        metrics_path = os.path.join(models_dir, "model_metrics.json")

        if os.path.exists(model_path):
            self.model = joblib.load(model_path)
            print(f"[AIOps v2.0] ML Anomaly Detector loaded from {model_path}")
        else:
            self.model = None
            print("[AIOps v2.0] Warning: ML model file not found, using rule-based baseline.")

        self.training_metrics = {}
        if os.path.exists(metrics_path):
            with open(metrics_path) as f:
                self.training_metrics = json.load(f)

        self.telemetry_history = deque(maxlen=20)
        self.rag = RunbookVectorRAG()

    # -------------------------------------------------------------
    # Agent 1: Telemetry Monitoring & Gradient Agent
    # -------------------------------------------------------------
    def monitor_telemetry(self, cpu: float, mem: float, latency: float, sockets: float, track_history: bool = True):
        X = np.array([[cpu, mem, latency, sockets]], dtype=np.float32)

        if self.model is not None:
            pred = int(self.model.predict(X)[0])  # 1: normal, -1: anomaly
            raw_score = float(self.model.decision_function(X)[0])
        else:
            pred = -1 if (cpu > 75 or mem > 75 or latency > 200 or sockets > 300) else 1
            raw_score = -0.25 if pred == -1 else 0.20

        is_anomaly = pred == -1
        if track_history:
            self.telemetry_history.append((cpu, mem, latency, sockets))
        if track_history and len(self.telemetry_history) > 1:
            prev = self.telemetry_history[-2]
            cpu_gradient = round(cpu - prev[0], 2)
            mem_gradient = round(mem - prev[1], 2)
        else:
            cpu_gradient = 0.0
            mem_gradient = 0.0

        health_penalty = (
            max(0.0, cpu - 50.0) * 0.4
            + max(0.0, mem - 50.0) * 0.4
            + max(0.0, latency - 50.0) * 0.2
        )
        system_health_index = max(5.0, round(100.0 - health_penalty, 1))

        return {
            "is_anomaly": is_anomaly,
            "anomaly_score": round(raw_score, 4),
            "system_health_index": system_health_index,
            "trend_gradients": {
                "cpu_gradient": cpu_gradient,
                "mem_gradient": mem_gradient,
            },
            "telemetry": {
                "cpu": float(cpu),
                "memory": float(mem),
                "latency": float(latency),
                "sockets": float(sockets),
            },
        }

    # -------------------------------------------------------------
    # Agent 2: Incident Investigation & Dense Vector RAG Agent
    # -------------------------------------------------------------
    def investigate_incident(self, telemetry_data: dict, symptom_note: str = ""):
        tel = telemetry_data["telemetry"]
        cpu, mem, lat, sock = tel["cpu"], tel["memory"], tel["latency"], tel["sockets"]

        symptom_parts = []
        if mem > 75:
            symptom_parts.append(f"High RAM memory usage {mem}%, OOM risk")
        if cpu > 75:
            symptom_parts.append(f"CPU utilization spike {cpu}%, runaway process")
        if lat > 200:
            symptom_parts.append(f"High network latency {lat}ms, TCP or database lockup")
        if sock > 350:
            symptom_parts.append(f"Escalating active sockets {int(sock)}, socket exhaustion")
        if symptom_note:
            symptom_parts.append(symptom_note)
        if not symptom_parts:
            symptom_parts.append(
                f"Routine telemetry check CPU {cpu}%, memory {mem}%, latency {lat}ms, sockets {int(sock)}"
            )

        query_text = ". ".join(symptom_parts)
        matches = self.rag.retrieve(query_text, top_k=3)
        incident_type = matches[0]["incident_type"]
        rag_confidence = max(0.0, min(0.99, round(matches[0]["score"], 4)))

        matched_runbook = RUNBOOK_KNOWLEDGE_BASE[incident_type]
        severity = "CRITICAL" if (cpu > 85 or mem > 85 or lat > 250) else (
            "WARNING" if telemetry_data["is_anomaly"] else "HEALTHY"
        )

        return {
            "incident_type": incident_type,
            "severity": severity,
            "rag_confidence": rag_confidence,
            "rag_backend": self.rag.backend,
            "rag_query": query_text,
            "rag_matches": matches,
            "retrieved_runbook": matched_runbook,
        }

    # -------------------------------------------------------------
    # Agent 3: Diagnostic & Dry-Run Remediation Agent
    # -------------------------------------------------------------
    def execute_remediation(self, investigation_data: dict, telemetry_data: dict = None):
        rb = investigation_data["retrieved_runbook"]
        cmd = rb["action_command"]
        is_anomaly = telemetry_data["is_anomaly"] if telemetry_data else True

        host_check = {
            "host_cpu_pct": float(psutil.cpu_percent(interval=None)),
            "host_mem_pct": float(psutil.virtual_memory().percent),
        }

        return {
            "remediation_status": "DRY_RUN_READY" if is_anomaly else "NO_ACTION_REQUIRED",
            "dispatched_command": cmd,
            "steps_followed": rb["mitigation_steps"],
            "verification_status": "REQUIRES_EXECUTION_APPROVAL" if is_anomaly else "HOST_HEALTHY",
            "host_diagnostic": host_check,
            "estimated_recovery_time_sec": rb["estimated_recovery_time_sec"],
            "sla_impact_risk": rb["sla_impact_risk"],
            "fallback_strategy": rb["fallback_strategy"],
        }

    # -------------------------------------------------------------
    # Agent 4: Root Cause Analysis (RCA) Synthesizer
    # -------------------------------------------------------------
    def synthesize_rca_report(self, monitoring: dict, investigation: dict, remediation: dict):
        tel = monitoring["telemetry"]
        rb = investigation["retrieved_runbook"]
        now_str = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

        top_matches_str = "\n".join(
            f"  - {m['title']} (cosine={m['score']})"
            for m in investigation.get("rag_matches", [])
        )

        return f"""================================================================================
           AUTONOMOUS CLOUD OPERATIONS INTELLIGENCE (AIOps v2.0)
                     EXECUTIVE ROOT CAUSE ANALYSIS (RCA)
================================================================================
Timestamp               : {now_str}
Incident Classification : {investigation['incident_type']} [SEVERITY: {investigation['severity']}]
System Health Index     : {monitoring.get('system_health_index', 85.0)}% | Isolation Forest Score: {monitoring['anomaly_score']}
Monitored Telemetry     : CPU: {tel['cpu']}% | RAM: {tel['memory']}% | Latency: {tel['latency']}ms | Sockets: {tel['sockets']}

1. ANOMALY DETECTION (SCIKIT-LEARN ISOLATION FOREST):
Decision Score          : {monitoring['anomaly_score']} ({'ANOMALY' if monitoring['is_anomaly'] else 'NORMAL'})
Sample Deltas           : delta(CPU) = {monitoring['trend_gradients']['cpu_gradient']}% | delta(RAM) = {monitoring['trend_gradients']['mem_gradient']}%

2. VECTOR RAG RETRIEVAL ({investigation.get('rag_backend', 'tfidf')}):
Query                   : {investigation.get('rag_query', '')}
Top Retrieved Runbooks  :
{top_matches_str}
Probable Root Cause     : {rb['root_cause']}

3. REMEDIATION PLAN (DRY-RUN DIAGNOSTIC):
Recommended Command     : {remediation['dispatched_command']}
Status                  : {remediation['remediation_status']} ({remediation['verification_status']})
Estimated MTTR          : {remediation['estimated_recovery_time_sec']}s | SLA Risk: {remediation['sla_impact_risk']}
Fallback Strategy       : {remediation['fallback_strategy']}
================================================================================
"""


if __name__ == "__main__":
    default_model = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "models", "telemetry_anomaly_detector.pkl")
    )
    aiops = AIOpsMultiAgentSystem(default_model)
    live = sample_host_telemetry()
    mon = aiops.monitor_telemetry(live["cpu"], live["memory"], live["latency"], live["sockets"])
    inv = aiops.investigate_incident(mon)
    rem = aiops.execute_remediation(inv, mon)
    print(aiops.synthesize_rca_report(mon, inv, rem))
