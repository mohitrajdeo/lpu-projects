"""Regression tests for scientific validity and the inference contract."""
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
import torch
from fastapi.testclient import TestClient
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from experiment import contiguous_windows, reference_bounds, benchmark_windows, load_dataset
from v2_temporal_engine import AIOpsTemporalEngineV2
from service import app

torch.set_num_threads(1)

@pytest.fixture(scope='module')
def client():
    with TestClient(app) as c:yield c

def test_windows_never_bridge_missing_timestamp():
    values=np.ones((30,4),dtype=np.float32)
    times=pd.Series(pd.date_range('2026-01-01',periods=30,freq='5min'))
    times.iloc[15:]+=pd.Timedelta(minutes=5)
    windows,starts=contiguous_windows(values,times)
    assert len(windows)>0
    assert not any(start<15 and start+12>15 for start in starts)

def test_rejecting_outlier_preserves_original_timeline():
    values=np.ones((40,4),dtype=np.float32)
    values[20,0]=100
    times=pd.Series(pd.date_range('2026-01-01',periods=40,freq='5min'))
    windows,starts=contiguous_windows(values,times,(np.zeros(4),np.ones(4)*2))
    assert not any(start<=20<start+12 for start in starts)
    assert 21 in starts

def test_recorded_partitions_and_checkpoint_agree():
    report=json.loads((ROOT/'models/model_metrics.json').read_text())
    parts=report['provenance']['split']
    assert parts['train']['row_end_exclusive']==parts['validation']['row_start']
    assert parts['validation']['row_end_exclusive']==parts['test']['row_start']
    engine=AIOpsTemporalEngineV2()
    assert engine.threshold==report['temporal_autoencoder']['validation_anomaly_threshold']
    assert engine.provenance['dataset_sha256']==report['provenance']['dataset_sha256']

@pytest.mark.parametrize('length',[0,1,11,13])
def test_invalid_temporal_length_returns_validation_error(client,length):
    point={'cpu':30,'memory':45,'latency':15,'sockets':120}
    response=client.post('/api/v2/telemetry/temporal-anomaly',json={'window':[point]*length})
    assert response.status_code==422

@pytest.mark.parametrize('field,value',[('cpu',-1),('cpu',101),('memory',101),('latency',-1),('sockets',-1)])
def test_invalid_physical_inputs_rejected(client,field,value):
    point={'cpu':30,'memory':45,'latency':15,'sockets':120}
    point[field]=value
    assert client.post('/api/aiops/telemetry',json=point).status_code==422

def test_nan_rejected_before_inference(client):
    response=client.post('/api/aiops/telemetry',content='{"cpu":NaN,"memory":45,"latency":15,"sockets":120}',headers={'Content-Type':'application/json'})
    assert response.status_code==422

def test_inference_returns_reconstruction_and_consistent_decision(client):
    response=client.get('/api/demo?scenario=memory_leak')
    assert response.status_code==200
    body=response.json();result=body['temporal_anomaly_detection']
    assert np.shape(result['input_series'])==(12,4)
    assert np.shape(result['reconstructed_series'])==(12,4)
    assert result['is_anomaly']==(result['reconstruction_loss_mse']>result['threshold'])
    assert body['ebpf_kernel_probe']['simulation'] is True
    assert body['diagnostic_summary']['execution_performed'] is False

def test_simulated_alert_does_not_become_false_clear():
    result=AIOpsTemporalEngineV2.generate_slm_rca({'is_anomaly':False}, {'kernel_verdict':'CRITICAL_MEMORY_PRESSURE'})
    assert result['status']=='SIGNALS_DISAGREE'
    assert any('CRITICAL_MEMORY_PRESSURE' in x for x in result['evidence'])

def test_missing_checkpoint_is_not_silently_trained(tmp_path):
    path=tmp_path/'missing.pt'
    with pytest.raises(FileNotFoundError):AIOpsTemporalEngineV2(str(path))
    assert not path.exists()

def test_requests_do_not_mix_client_history(client):
    low={'cpu':20,'memory':40,'latency':15,'sockets':120}
    high={**low,'cpu':95}
    client.post('/api/aiops/telemetry',json=low)
    result=client.post('/api/aiops/telemetry',json=high).json()
    assert result['monitoring']['trend_gradients']['cpu_gradient']==0
    assert result['remediation']['remediation_status'] in ('DRY_RUN_READY','NO_ACTION_REQUIRED')

def test_benchmark_labels_and_prefixes():
    ref=np.full((2,12,4),20,dtype=np.float32)
    windows,labels,records=benchmark_windows(ref)
    for w,label,r in zip(windows,labels,records):
        if label:
            assert np.array_equal(w[:6],ref[r['reference_group'],:6])
            assert not np.array_equal(w[6:],ref[r['reference_group'],6:])
        else:assert np.array_equal(w,ref[r['reference_group']])

def test_health_metrics_and_experiment(client):
    health=client.get('/health').json()
    assert health['temporal_model_loaded'] is True
    assert 'aiops_temporal_model_loaded 1' in client.get('/metrics').text
    assert client.get('/api/experiment').json()['schema_version']==3
    assert client.get('/api/demo?scenario=unknown').status_code==422
    assert client.get('/api/demo?strength=9').status_code==422

def test_saved_evaluation_matches_exported_predictions():
    from sklearn.metrics import confusion_matrix
    from experiment import file_hash
    report=json.loads((ROOT/'models/model_metrics.json').read_text())
    predictions=json.loads((ROOT/'models/benchmark_predictions.json').read_text())
    assert report['provenance']['dataset_sha256']==file_hash(ROOT/'data/telemetry_dataset.csv')
    labels=np.array(predictions['labels'])
    for name,scores in predictions['scores'].items():
        result=report['evaluation'][name]
        matrix=confusion_matrix(labels,np.array(scores)>result['threshold'],labels=[0,1]).ravel()
        assert dict(zip(['tn','fp','fn','tp'],map(int,matrix)))==result['confusion_matrix']

def test_reconstruction_evidence_reproduces_error(client):
    result=client.get('/api/demo?scenario=network_saturation').json()['temporal_anomaly_detection']
    scales=np.array([100,100,1000,2000])
    squared=((np.array(result['input_series'])-np.array(result['reconstructed_series']))/scales)**2
    assert float(squared.mean())==pytest.approx(result['reconstruction_loss_mse'],rel=1e-5)
    assert result['is_anomaly'] is True

def test_bundled_dashboard_and_openapi_are_served(client):
    assert client.get('/').status_code==200
    assert client.get('/assets/index.js').status_code==200
    schema=client.get('/openapi.json').json()
    assert '/api/demo' in schema['paths']
    assert '/api/experiment' in schema['paths']
