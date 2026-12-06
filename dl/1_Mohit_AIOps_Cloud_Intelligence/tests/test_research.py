"""Scientific validity of the extension, including causal inference and controls."""
import json
from pathlib import Path
import sys
import numpy as np
import pandas as pd
import pytest
import torch
from fastapi.testclient import TestClient
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from research_suite import (generate_dynamics,partition,reorder_tail,rank_threshold,
                            GRUForecaster,StaticAutoencoder,neural_scores)
from service import app

torch.set_num_threads(1)

def test_future_readings_cannot_change_prior_gru_predictions():
    torch.manual_seed(17);model=GRUForecaster().eval()
    original=torch.randn(2,11,4);changed=original.clone();changed[:,6:]+=100
    with torch.inference_mode():a=model(original);b=model(changed)
    assert torch.equal(a[:,:6],b[:,:6])
    assert not torch.equal(a[:,6:],b[:,6:])

def test_order_probe_preserves_multivariate_points_and_prefix():
    original=generate_dynamics(12)
    altered=reorder_tail(original)
    assert np.array_equal(original[:6],altered[:6])
    assert sorted(map(tuple,original))==sorted(map(tuple,altered))
    assert not np.array_equal(original,altered)

def test_static_model_cannot_detect_whole_point_reordering():
    original=generate_dynamics(120).reshape(10,12,4)
    altered=np.array([reorder_tail(w) for w in original])
    model=StaticAutoencoder().eval()
    np.testing.assert_allclose(neural_scores(model,original,False),neural_scores(model,altered,False),rtol=1e-6)

def test_synthetic_generator_is_reproducible_and_explicitly_varies_by_seed():
    assert np.array_equal(generate_dynamics(50,1),generate_dynamics(50,1))
    assert not np.array_equal(generate_dynamics(50,1),generate_dynamics(50,2))

def test_test_data_does_not_change_normalization_or_calibration_data():
    values=generate_dynamics(1200)
    times=pd.Series(pd.date_range('2026-01-01',periods=1200,freq='5min'))
    parts,info,mean,scale=partition(values,times,False)
    changed=values.copy();changed[1020:]*=1.2
    changed_parts,_,changed_mean,changed_scale=partition(changed,times,False)
    assert np.array_equal(mean,changed_mean) and np.array_equal(scale,changed_scale)
    assert np.array_equal(parts['calibration'],changed_parts['calibration'])
    assert info['validation']['row_end_exclusive']==info['calibration']['row_start']
    assert info['calibration']['row_end_exclusive']==info['test']['row_start']

def test_calibration_handles_small_sample_budget_explicitly():
    with pytest.raises(ValueError,match='Too few'):rank_threshold(np.arange(8))
    assert rank_threshold(np.arange(9))==8

def test_csv_order_probe_is_excluded_from_labelled_accuracy():
    report=json.loads((ROOT/'research/results.json').read_text())
    csv=report['datasets'][0];synthetic=report['datasets'][1]
    assert 'temporal_reorder' not in csv['labelled_scenarios']
    assert 'temporal_reorder' in synthetic['labelled_scenarios']
    assert len(csv['runs'])==len(synthetic['runs'])==3
    for dataset in report['datasets']:
        for run in dataset['runs']:
            assert run['evaluation']['static_autoencoder']['order_probe']['maximum_absolute_score_change']<1e-5
            assert run['evaluation']['isolation_forest']['order_probe']['maximum_absolute_score_change']<1e-8

def test_live_gru_matches_exported_predictions_and_rejects_bad_seed():
    report=json.loads((ROOT/'research/results.json').read_text())
    example=report['datasets'][0]['runs'][0]['example']
    keys=['cpu','memory','latency','sockets']
    window=[dict(zip(keys,row)) for row in example['actual']]
    payload={'window':window,'dataset':'csv_reference','seed':7}
    with TestClient(app) as client:
        assert 'research_gru' in client.get('/health').json()['capabilities']
        response=client.post('/api/research/predict',json=payload)
        assert response.status_code==200
        result=response.json()
        np.testing.assert_allclose(result['next_step_predictions'],example['next_step_predictions'],rtol=1e-5,atol=1e-5)
        assert result['is_anomaly']==(result['prediction_mse']>result['threshold'])
        assert client.post('/api/research/predict',json={**payload,'seed':999}).status_code==409
        assert client.post('/api/research/predict',json={**payload,'seed':-1}).status_code==422
        assert client.get('/assets/research-results.json').status_code==200

def test_all_research_score_exports_match_measured_confusion_counts():
    from sklearn.metrics import confusion_matrix
    from experiment import file_hash
    report=json.loads((ROOT/'research/results.json').read_text())
    assert report['protocol']['csv_sha256']==file_hash(ROOT/'data/telemetry_dataset.csv')
    assert report['protocol']['generated_csv_sha256']==file_hash(ROOT/'research/controlled_dynamics.csv')
    for dataset in report['datasets']:
        for run in dataset['runs']:
            saved=json.loads((ROOT/f"research/{dataset['name']}-seed-{run['seed']}-predictions.json").read_text())
            assert len(saved['labels'])==dataset['benchmark_windows']
            for method,scores in saved['scores'].items():
                measured=run['evaluation'][method]
                matrix=confusion_matrix(saved['labels'],np.array(scores)>measured['threshold'],labels=[0,1]).ravel()
                assert dict(zip(['tn','fp','fn','tp'],map(int,matrix)))==measured['confusion_matrix']
