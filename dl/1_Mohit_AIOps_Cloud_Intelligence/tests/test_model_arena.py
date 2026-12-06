"""Causality, independent baselines and live/offline comparison consistency."""
import json
from pathlib import Path
import sys
import numpy as np
import pytest
import torch
from fastapi.testclient import TestClient
from sklearn.metrics import auc,roc_auc_score,average_precision_score
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from temporal_models import TCNForecaster
from model_arena import arena_window,compare_models,load_bundle,score_bundle
from research_suite import reorder_tail
from service import app

torch.set_num_threads(1)

def test_tcn_has_no_future_leakage_and_preserves_sequence_length():
    torch.manual_seed(21);model=TCNForecaster().eval()
    x=torch.randn(2,11,4);changed=x.clone();changed[:,6:]+=100
    with torch.inference_mode():a=model(x);b=model(changed);prefix=model(x[:,:6])
    assert a.shape==(2,11,4)
    assert torch.equal(a[:,:6],b[:,:6])
    assert not torch.equal(a[:,6:],b[:,6:])
    torch.testing.assert_close(a[:,:6],prefix,rtol=1e-5,atol=1e-6)

@pytest.mark.parametrize('dataset',['csv_reference','controlled_dynamics'])
def test_live_scores_match_all_seven_exported_benchmark_scores(dataset):
    window=arena_window(dataset,'reference',7)
    live=compare_models(window['window'],dataset,7)
    saved=json.loads((ROOT/f'research/{dataset}-seed-7-predictions.json').read_text())
    assert len(live['decisions'])==7
    for method,decision in live['decisions'].items():
        assert decision['score']==pytest.approx(saved['scores'][method][0],rel=1e-5,abs=1e-6)
        assert decision['is_anomaly']==(decision['score']>decision['threshold'])
    assert live['agreement']['anomaly_votes']==sum(x['is_anomaly'] for x in live['decisions'].values())

def test_fusion_uses_saved_validation_transform_and_no_test_labels():
    source=arena_window('controlled_dynamics','memory_drift',7)
    live=compare_models(source['window'],'controlled_dynamics',7)
    evidence=[max(0,(live['decisions'][key]['score']-v['center'])/v['width']) for key,v in live['fusion']['validation_scaling'].items()]
    assert live['decisions']['score_fusion']['score']==pytest.approx(float(np.median(evidence)),rel=1e-5)
    assert 'not an anomaly probability' in live['agreement']['note']

def test_all_static_ml_methods_are_invariant_to_whole_point_order():
    source=arena_window('controlled_dynamics','reference',7)
    original=np.array([[p[k] for k in ('cpu','memory','latency','sockets')] for p in source['window']],dtype=np.float32)
    models,checkpoint=load_bundle('controlled_dynamics',7)
    scores=score_bundle(models,checkpoint,np.stack([original,reorder_tail(original)]))
    for key in ('static_autoencoder','isolation_forest','one_class_svm'):
        assert scores[key][0]==pytest.approx(scores[key][1],rel=1e-5,abs=1e-6)

def test_seed_range_is_reported_as_fit_variation_not_probability():
    source=arena_window('controlled_dynamics','reference',7)
    result=compare_models(source['window'],'controlled_dynamics',7)
    spread=result['gru_seed_spread']
    assert spread['seeds']==[7,42,2026]
    low=np.array(spread['minimum']);high=np.array(spread['maximum']);mean=np.array(spread['mean'])
    assert low.shape==high.shape==mean.shape==(11,4)
    assert (low<=mean+1e-5).all() and (mean<=high+1e-5).all()
    assert 'Not a calibrated prediction interval' in spread['note']

def test_recorded_curves_describe_the_saved_scores():
    report=json.loads((ROOT/'research/results.json').read_text())
    for dataset in report['datasets']:
        for run in dataset['runs']:
            predictions=json.loads((ROOT/f"research/{dataset['name']}-seed-{run['seed']}-predictions.json").read_text())
            for method,result in run['evaluation'].items():
                roc=result['curves']['roc']
                assert auc(roc['fpr'],roc['tpr'])==pytest.approx(result['roc_auc'])
                assert roc_auc_score(predictions['labels'],predictions['scores'][method])==pytest.approx(result['roc_auc'])
                assert average_precision_score(predictions['labels'],predictions['scores'][method])==pytest.approx(result['average_precision'])

def test_arena_routes_and_unlabelled_order_probe():
    with TestClient(app) as client:
        assert 'model_arena' in client.get('/health').json()['capabilities']
        response=client.get('/api/arena/window?dataset=csv_reference&scenario=temporal_reorder')
        assert response.status_code==200
        source=response.json()
        assert 'Unlabelled' in source['interpretation']
        result=client.post('/api/arena/compare',json={'dataset':'csv_reference','seed':7,'window':source['window']})
        assert result.status_code==200 and len(result.json()['decisions'])==7
        assert client.get('/api/arena/window?scenario=unknown').status_code==422
        assert client.post('/api/arena/compare',json={'window':[]}).status_code==422
