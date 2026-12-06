"""Local teaching API: learned anomaly detection, explainable evidence and dry-run plans."""
from contextlib import asynccontextmanager
from pathlib import Path
from typing import List, Literal
import json
import logging
import os
import sys
import numpy as np
import torch
from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, PlainTextResponse, JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, ConfigDict
import uvicorn
sys.path.insert(0, str(Path(__file__).parent))
from aiops_agent import AIOpsMultiAgentSystem, sample_host_telemetry
from v2_temporal_engine import AIOpsTemporalEngineV2
from experiment import load_dataset, contiguous_windows, inject_fault, API_FEATURES

ROOT = Path(__file__).resolve().parents[1]
log = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app):
    torch.set_num_threads(1)
    app.state.aiops = AIOpsMultiAgentSystem(str(ROOT/'models/telemetry_anomaly_detector.pkl'))
    app.state.temporal = AIOpsTemporalEngineV2()
    yield

app = FastAPI(title='Temporal Deep Learning for Cloud Telemetry', version='3.0.0', lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=['http://localhost:3001','http://127.0.0.1:3001'],
                   allow_credentials=False, allow_methods=['GET','POST'], allow_headers=['Content-Type'])

@app.middleware('http')
async def fresh_application_response(request, call_next):
    response = await call_next(request)
    if request.url.path == '/' or request.url.path == '/health' or request.url.path.startswith('/api/'):
        response.headers['Cache-Control'] = 'no-store'
    return response

@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    # Do not echo raw NaN/Infinity in JSON error payloads.
    return JSONResponse(status_code=422, content={'detail':[
        {'loc':list(e['loc']), 'msg':e['msg'], 'type':e['type']} for e in exc.errors()
    ]})

Scenario = Literal['normal','memory_leak','cpu_spike','network_saturation','mixed_resource']
KernelScenario = Literal['normal','memory_leak','cpu_infinite_loop','tcp_syn_flood']

class TelemetryRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra='forbid')
    cpu: float = Field(ge=0, le=100)
    memory: float = Field(ge=0, le=100)
    latency: float = Field(ge=0, le=60000)
    sockets: float = Field(ge=0, le=1000000)
    symptom_note: str = Field(default='', max_length=2000)

class TemporalWindowRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    window: List[TelemetryRequest] = Field(min_length=12, max_length=12)
    scenario: KernelScenario = 'normal'

@app.get('/health')
def health_check():
    return {'status':'UP','model_loaded':app.state.aiops.model is not None,
            'temporal_model_loaded':app.state.temporal.loaded,'rag_backend':app.state.aiops.rag.backend,
            'version':'3.0.0','capabilities':['temporal_autoencoder','runbook_retrieval','research_gru','advanced_lab','model_arena','training_study','public_benchmark'],'remediation_mode':'dry-run','kernel_events':'simulated'}

@app.get('/metrics', response_class=PlainTextResponse)
def prometheus_metrics():
    return f'# TYPE aiops_service_up gauge\naiops_service_up 1\n# TYPE aiops_model_loaded gauge\naiops_model_loaded {int(app.state.aiops.model is not None)}\n# TYPE aiops_temporal_model_loaded gauge\naiops_temporal_model_loaded {int(app.state.temporal.loaded)}\n'

@app.get('/api/aiops/live-host')
def live_host():
    return sample_host_telemetry()

@app.post('/api/aiops/telemetry')
def process_telemetry(req:TelemetryRequest):
    try:
        engine=app.state.aiops
        mon=engine.monitor_telemetry(req.cpu,req.memory,req.latency,req.sockets,track_history=False)
        inv=engine.investigate_incident(mon,req.symptom_note)
        rem=engine.execute_remediation(inv,mon)
        return {'monitoring':mon,'investigation':inv,'remediation':rem,
                'rca_report':engine.synthesize_rca_report(mon,inv,rem)}
    except Exception:
        log.exception('Telemetry analysis failed')
        raise HTTPException(500,'Analysis failed. Check the server log and model files.')

def temporal_response(window,scenario='normal'):
    engine=app.state.temporal
    result=engine.evaluate_temporal_window(window)
    kernel=engine.simulate_ebpf_stream(scenario)
    kernel['simulation']=True
    diagnostic=engine.generate_slm_rca(result,kernel)
    return {'status':'SUCCESS','version':'3.0.0','temporal_anomaly_detection':result,
            'ebpf_kernel_probe':kernel,'diagnostic_summary':diagnostic,
            'slm_chain_of_thought_rca':diagnostic} # old clients remain compatible

@app.post('/api/v2/telemetry/temporal-anomaly')
def temporal(req:TemporalWindowRequest):
    return temporal_response([p.model_dump() for p in req.window],req.scenario)

@app.get('/api/v2/telemetry/ebpf-stream')
def kernel_stream(scenario:KernelScenario='normal'):
    return {**app.state.temporal.simulate_ebpf_stream(scenario),'simulation':True}

@app.get('/api/experiment')
def experiment_report():
    with open(ROOT/'models/model_metrics.json') as f:report=json.load(f)
    if report.get('schema_version')!=3:
        raise HTTPException(409,'Retrain with python src/train_models.py to generate an evaluated checkpoint.')
    return report

@app.get('/api/demo')
def demo(scenario:Scenario='normal',strength:float=Query(default=1.,ge=.25,le=1.5)):
    df,times,values=load_dataset(ROOT/'data/telemetry_dataset.csv')
    start=int(len(df)*.8)
    provenance=app.state.temporal.provenance
    bounds=provenance.get('reference_bounds')
    limits=(np.array(bounds['lower']),np.array(bounds['upper'])) if bounds else None
    windows,_=contiguous_windows(values[start:],times.iloc[start:],limits,stride=12)
    if len(windows)==0:raise HTTPException(409,'No held-out reference windows available.')
    window,onset=inject_fault(windows[0],scenario,strength)
    points=[dict(zip(API_FEATURES,map(float,row))) for row in window]
    kernel={'cpu_spike':'cpu_infinite_loop','network_saturation':'tcp_syn_flood','mixed_resource':'memory_leak'}.get(scenario,scenario)
    return {**temporal_response(points,kernel),'scenario':scenario,'onset_index':onset,
            'source':'Held-out CSV reference window with controlled synthetic fault injection',
            'sample_interval_seconds':300,'strength':strength}

class ResearchWindowRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    window: List[TelemetryRequest] = Field(min_length=12, max_length=12)
    dataset: Literal['csv_reference','controlled_dynamics'] = 'csv_reference'
    seed: int = Field(default=7,ge=0,le=2147483647)

@app.post('/api/research/predict')
def research_predict(req:ResearchWindowRequest):
    from research_inference import predict_window
    try:
        return predict_window([p.model_dump() for p in req.window],req.dataset,req.seed)
    except FileNotFoundError as exc:
        raise HTTPException(409,str(exc))

@app.post('/api/training/predict')
def training_predict(req:ResearchWindowRequest):
    from training_inference import predict_selected
    try:
        return predict_selected([p.model_dump() for p in req.window],req.dataset,req.seed)
    except FileNotFoundError as exc:
        raise HTTPException(409,str(exc))
    except ValueError as exc:
        raise HTTPException(422,str(exc))

class PublicCPURequest(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    series: Literal['ec2_cpu_utilization_24ae8d.csv','ec2_cpu_utilization_53ea38.csv','ec2_cpu_utilization_5f5533.csv']
    seed: Literal[7,42,2026] = 7
    method: Literal['gru','tcn'] = 'gru'
    values: List[float] = Field(min_length=13,max_length=13)

@app.post('/api/public-benchmark/predict')
def public_cpu_predict(req:PublicCPURequest):
    from public_benchmark_inference import predict_cpu
    try:
        return predict_cpu(req.series,req.seed,req.method,req.values)
    except FileNotFoundError as exc:
        raise HTTPException(409,str(exc))
    except ValueError as exc:
        raise HTTPException(422,str(exc))

@app.get('/api/lab/bootstrap')
def lab_bootstrap(dataset:Literal['csv_reference','controlled_dynamics']='controlled_dynamics',
                  seed:int=Query(default=7,ge=0,le=2147483647)):
    from advanced_lab import bootstrap
    try:return bootstrap(dataset,seed)
    except FileNotFoundError as exc:raise HTTPException(409,str(exc))

class LabAnalysisRequest(ResearchWindowRequest):
    recent: List[TelemetryRequest] = Field(default_factory=list,max_length=120)
    explain: bool = False

@app.post('/api/lab/analyze')
def lab_analyze(req:LabAnalysisRequest):
    from advanced_lab import analyze
    try:
        return analyze([p.model_dump() for p in req.window],
                       [p.model_dump() for p in req.recent],req.dataset,req.seed,req.explain)
    except FileNotFoundError as exc:raise HTTPException(409,str(exc))

@app.get('/api/arena/window')
def arena_source(dataset:Literal['csv_reference','controlled_dynamics']='controlled_dynamics',
                 scenario:Literal['reference','memory_drift','cpu_spike','temporal_reorder']='reference',
                 seed:int=Query(default=7,ge=0,le=2147483647)):
    from model_arena import arena_window
    try:return arena_window(dataset,scenario,seed)
    except FileNotFoundError as exc:raise HTTPException(409,str(exc))

@app.post('/api/arena/compare')
def arena_compare(req:ResearchWindowRequest):
    from model_arena import compare_models
    try:return compare_models([p.model_dump() for p in req.window],req.dataset,req.seed)
    except FileNotFoundError as exc:raise HTTPException(409,str(exc))

DIST=ROOT/'ui/dist'
if (DIST/'assets').is_dir():app.mount('/assets',StaticFiles(directory=DIST/'assets'),name='assets')
@app.get('/')
def index():
    if not (DIST/'index.html').exists():raise HTTPException(503,'Build the dashboard: cd ui && npm ci && npm run build')
    return FileResponse(DIST/'index.html')

if __name__=='__main__':
    uvicorn.run(app,host='127.0.0.1',port=5001)
