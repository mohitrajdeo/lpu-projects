"""Advanced demonstrations must use real inference and keep simulations explicit."""
import sys
from pathlib import Path
import numpy as np
import pytest
import torch
from fastapi.testclient import TestClient
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from advanced_lab import bootstrap,drift_summary,sensitivity,analyze,KEYS
from research_inference import load_forecaster,predict_window
from service import app

torch.set_num_threads(1)

@pytest.fixture(scope='module')
def source():return bootstrap()

def telemetry(points):return [{key:p[key] for key in KEYS} for p in points]

def test_replay_uses_held_out_source_rows_with_explicit_timing(source):
    assert len(source['points'])==96
    assert source['points'][0]['source_row']==5100
    assert source['sample_interval_seconds']==300
    assert 'synthetic' in source['source'].lower()
    assert all(p['injected_fault']=='none' for p in source['points'])

def test_drift_waits_for_enough_current_data():
    rng=np.random.default_rng(19);reference=rng.normal(10,1,(300,4))
    result=drift_summary(reference,reference[:29])
    assert result['status']=='INSUFFICIENT_DATA' and result['features']=={}

def test_matching_distributions_have_zero_psi_and_shift_is_detected():
    rng=np.random.default_rng(19);reference=rng.normal(10,1,(300,4))
    same=drift_summary(reference,reference)
    assert all(abs(f['psi'])<1e-12 for f in same['features'].values())
    changed=reference.copy();changed[:,1]+=10
    shift=drift_summary(reference,changed)
    assert shift['status']=='SHIFT_DETECTED'
    assert shift['features']['memory']['psi']>.2
    assert shift['features']['memory']['standardized_mean_shift']>5
    assert shift['features']['cpu']['psi']==pytest.approx(0)

def test_sensitivity_is_finite_and_does_not_accumulate_weight_gradients(source):
    model,_,_,_=load_forecaster('controlled_dynamics',7)
    window=telemetry(source['points'][:12])
    before={key:value.clone() for key,value in model.state_dict().items()}
    result=sensitivity(window,'controlled_dynamics',7)
    values=np.array(result['sample_feature_sensitivity'])
    assert values.shape==(12,4) and np.isfinite(values).all() and (values>=0).all()
    assert sum(result['feature_share'].values())==pytest.approx(1)
    assert all(parameter.grad is None for parameter in model.parameters())
    assert all(torch.equal(before[key],value) for key,value in model.state_dict().items())

def test_gradient_agrees_with_independent_finite_difference(source):
    window=telemetry(source['points'][:12])
    result=sensitivity(window,'controlled_dynamics',7)
    _,_,scale,_=load_forecaster('controlled_dynamics',7)
    eps=.01
    plus=[p.copy() for p in window];minus=[p.copy() for p in window]
    plus[-1]['cpu']+=float(scale[0])*eps;minus[-1]['cpu']-=float(scale[0])*eps
    high=predict_window(plus,'controlled_dynamics',7)['prediction_mse']
    low=predict_window(minus,'controlled_dynamics',7)['prediction_mse']
    estimate=abs((high-low)/(2*eps))
    assert result['sample_feature_sensitivity'][-1][0]==pytest.approx(estimate,rel=.01,abs=1e-5)

def test_combined_analysis_keeps_drift_separate_from_neural_verdict(source):
    points=telemetry(source['points'][:40]);window=points[-12:]
    result=analyze(window,points,'controlled_dynamics',7,False)
    assert result['is_anomaly']==(result['prediction_mse']>result['threshold'])
    assert result['drift']['current_rows']==40
    assert result['execution_performed'] is False and 'sensitivity' not in result

def test_advanced_endpoints_validate_and_analyze(source):
    points=telemetry(source['points'][:36])
    payload={'dataset':'controlled_dynamics','seed':7,'window':points[-12:],'recent':points,'explain':True}
    with TestClient(app) as client:
        assert 'advanced_lab' in client.get('/health').json()['capabilities']
        assert client.get('/api/lab/bootstrap').status_code==200
        response=client.post('/api/lab/analyze',json=payload)
        assert response.status_code==200
        result=response.json()
        assert len(result['sensitivity']['sample_feature_sensitivity'])==12
        assert result['drift']['current_rows']==36
        assert client.post('/api/lab/analyze',json={**payload,'recent':[points[0]]*121}).status_code==422
        assert client.post('/api/lab/analyze',json={**payload,'window':[]}).status_code==422
        assert client.get('/api/lab/bootstrap?dataset=unknown').status_code==422

def test_what_if_scores_a_copy_without_modifying_the_source(source):
    original=telemetry(source['points'][:12]);changed=[p.copy() for p in original]
    for p in changed[6:]:p['memory']=min(100,p['memory']+25)
    before=predict_window(original,'controlled_dynamics',7)
    after=analyze(changed,original,'controlled_dynamics',7,True)
    assert after['prediction_mse']>before['prediction_mse']
    assert after['is_anomaly'] is True
    assert original==telemetry(source['points'][:12])
    assert after['drift']['current_rows']==12
