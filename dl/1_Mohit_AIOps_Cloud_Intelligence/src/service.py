import os
import sys
from typing import List, Dict, Any
import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, PlainTextResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn

# Setup module path
sys.path.insert(0, os.path.dirname(__file__))
from aiops_agent import AIOpsMultiAgentSystem
from v2_temporal_engine import AIOpsTemporalEngineV2

app = FastAPI(title="Mohit AIOps Cloud Intelligence Microservice v2.0", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

model_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'models', 'telemetry_anomaly_detector.pkl'))
aiops_engine = AIOpsMultiAgentSystem(model_path)
temporal_engine_v2 = AIOpsTemporalEngineV2()

runtime_metrics = {
    "total_requests": 0,
    "last_anomaly": 0,
    "last_health_index": 100.0,
    "last_temporal_mse": 0.0,
    "last_temporal_anomaly": 0
}

def to_safe_json(obj):
    if isinstance(obj, dict):
        return {str(k): to_safe_json(v) for k, v in obj.items()}
    elif isinstance(obj, (list, tuple)):
        return [to_safe_json(v) for v in obj]
    elif isinstance(obj, np.generic):
        return obj.item()
    elif isinstance(obj, np.ndarray):
        return [to_safe_json(v) for v in obj.tolist()]
    return obj

class TelemetryRequest(BaseModel):
    cpu: float
    memory: float
    latency: float
    sockets: float

@app.get("/health")
async def health_check():
    return JSONResponse(content={
        "status": "UP",
        "service": "AIOps Cloud Intelligence Group Microservice",
        "port": 5001,
        "model_loaded": os.path.exists(model_path),
        "team": [
            "Mohit Raj Deo (12323329 | Roll: 62)",
            "Akash Choudhary (12301625 | Roll: 11)",
            "Saif Siddique (12308813 | Roll: 44)"
        ]
    })

@app.get("/metrics")
async def prometheus_metrics():
    # Return Prometheus text exposition format
    metrics_text = f"""# HELP aiops_service_up Status of AIOps Microservice
# TYPE aiops_service_up gauge
aiops_service_up 1
# HELP aiops_model_loaded Machine learning anomaly detector model status
# TYPE aiops_model_loaded gauge
aiops_model_loaded {1 if os.path.exists(model_path) else 0}
# HELP aiops_port Serving port
# TYPE aiops_port gauge
aiops_port 5001
# HELP aiops_total_requests Total telemetry evaluations processed
# TYPE aiops_total_requests counter
aiops_total_requests {runtime_metrics["total_requests"]}
# HELP aiops_last_health_index Latest computed system health index
# TYPE aiops_last_health_index gauge
aiops_last_health_index {runtime_metrics["last_health_index"]}
# HELP aiops_last_anomaly Latest Isolation Forest anomaly flag (1=anomaly, 0=normal)
# TYPE aiops_last_anomaly gauge
aiops_last_anomaly {runtime_metrics["last_anomaly"]}
# HELP aiops_last_temporal_mse Latest PyTorch Temporal Autoencoder MSE
# TYPE aiops_last_temporal_mse gauge
aiops_last_temporal_mse {runtime_metrics["last_temporal_mse"]}
"""
    return PlainTextResponse(content=metrics_text, media_type="text/plain; version=0.0.4")

@app.post("/api/aiops/telemetry")
async def process_telemetry(req: TelemetryRequest):
    try:
        mon = aiops_engine.monitor_telemetry(req.cpu, req.memory, req.latency, req.sockets)
        inv = aiops_engine.investigate_incident(mon)
        rem = aiops_engine.execute_remediation(inv)
        rca = aiops_engine.synthesize_rca_report(mon, inv, rem)
        runtime_metrics["total_requests"] += 1
        runtime_metrics["last_anomaly"] = 1 if mon["is_anomaly"] else 0
        runtime_metrics["last_health_index"] = mon["system_health_index"]
        return JSONResponse(content=to_safe_json({
            "monitoring": mon,
            "investigation": inv,
            "remediation": rem,
            "rca_report": rca
        }))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

class TemporalWindowRequest(BaseModel):
    window: List[TelemetryRequest]
    scenario: str = "auto"

@app.post("/api/v2/telemetry/temporal-anomaly")
async def evaluate_temporal_v2(req: TemporalWindowRequest):
    try:
        dict_window = [pt.model_dump() if hasattr(pt, "model_dump") else pt.dict() for pt in req.window]
        anomaly_res = temporal_engine_v2.evaluate_temporal_window(dict_window)
        scenario = req.scenario
        if scenario == "auto" and dict_window:
            latest = dict_window[-1]
            if latest["memory"] > 80 and latest["cpu"] > 75:
                scenario = "memory_leak"
            elif latest["sockets"] > 800 or latest["latency"] > 400:
                scenario = "tcp_syn_flood"
            elif latest["cpu"] > 85:
                scenario = "cpu_infinite_loop"
            else:
                scenario = "normal"
        ebpf_res = temporal_engine_v2.simulate_ebpf_stream(scenario)
        slm_res = temporal_engine_v2.generate_slm_rca(anomaly_res, ebpf_res)
        runtime_metrics["last_temporal_mse"] = anomaly_res["reconstruction_loss_mse"]
        runtime_metrics["last_temporal_anomaly"] = 1 if anomaly_res["is_anomaly"] else 0
        return JSONResponse(content=to_safe_json({
            "status": "SUCCESS",
            "version": "2.0.0",
            "temporal_anomaly_detection": anomaly_res,
            "ebpf_kernel_probe": ebpf_res,
            "slm_chain_of_thought_rca": slm_res
        }))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/v2/telemetry/ebpf-stream")
async def get_ebpf_stream(scenario: str = "normal"):
    stream = temporal_engine_v2.simulate_ebpf_stream(scenario)
    return JSONResponse(content=to_safe_json(stream))

# Mount React UI production distribution
ui_dist_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'ui', 'dist'))
if os.path.exists(ui_dist_path):
    assets_path = os.path.join(ui_dist_path, 'assets')
    if os.path.exists(assets_path):
        app.mount("/assets", StaticFiles(directory=assets_path), name="assets")

    @app.get("/")
    async def serve_react_app():
        return FileResponse(os.path.join(ui_dist_path, 'index.html'))

if __name__ == '__main__':
    uvicorn.run(app, host="0.0.0.0", port=5001)

