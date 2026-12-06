"""Selection integrity, causal inference and exported extended-study evidence."""
from pathlib import Path
import copy
import hashlib
import json
import sys
import numpy as np
import pytest
import torch
from fastapi.testclient import TestClient
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from service import app
from training_study import StackedGRU, select_candidate
from training_inference import predict_selected

REPORT=ROOT/'research/extended_training/results.json'

def test_candidate_selection_ignores_test_performance():
    candidates={'a':{'validation_mse':.3,'evaluation':{'f1':1.}},'b':{'validation_mse':.2,'evaluation':{'f1':0.}}}
    assert select_candidate(candidates)=='b'
    swapped=copy.deepcopy(candidates)
    swapped['a']['evaluation']['f1']=0.;swapped['b']['evaluation']['f1']=1.
    assert select_candidate(swapped)=='b'

def test_stacked_gru_cannot_see_future_input():
    torch.manual_seed(8);model=StackedGRU().eval()
    x=torch.randn(2,11,4);changed=x.clone();changed[:,7:]+=100
    with torch.inference_mode():original=model(x);altered=model(changed)
    torch.testing.assert_close(original[:,:7],altered[:,:7],rtol=0,atol=0)
    assert not torch.allclose(original[:,7:],altered[:,7:])

def test_extended_report_preserves_original_study_and_selects_by_validation():
    report=json.loads(REPORT.read_text())
    assert report['baseline_report_sha256']==hashlib.sha256((ROOT/'research/results.json').read_bytes()).hexdigest()
    assert (ROOT/'ui/public/assets/training-study.json').read_bytes()==REPORT.read_bytes()
    assert report['epoch_budget']==300 and report['seeds']==[7,42,2026]
    fits=0
    original=json.loads((ROOT/'research/results.json').read_text())
    for dataset in report['datasets']:
        old=next(d for d in original['datasets'] if d['name']==dataset['name'])
        assert dataset['split']==old['split']
        for run in dataset['runs']:
            assert run['selected']==select_candidate(run['candidates'])
            for key,entry in run['candidates'].items():
                if entry['history']:
                    fits+=1
                    assert 1<=entry['best_epoch']<=entry['epochs_run']<=300
                    assert entry['validation_mse']==pytest.approx(min(p['validation_mse'] for p in entry['history']),abs=1e-6)
            old_run=next(r for r in old['runs'] if r['seed']==run['seed'])
            for key,old_key in [('gru_original','gru_forecaster'),('tcn_original','tcn_forecaster')]:
                assert run['candidates'][key]['evaluation']['f1']==old_run['evaluation'][old_key]['f1']
    assert fits==18

def test_exported_confusion_counts_include_fresh_streams_and_match_scores():
    from sklearn.metrics import confusion_matrix
    report=json.loads(REPORT.read_text())
    for dataset in report['datasets']:
        for run in dataset['runs']:
            path=REPORT.parent/run['score_file'];saved=json.loads(path.read_text())
            assert hashlib.sha256(path.read_bytes()).hexdigest()==run['score_sha256']
            if dataset['name']=='controlled_dynamics':
                assert {r['stream_seed'] for r in saved['fresh_records']}=={137,2718,9001}
                assert len(saved['fresh_labels'])==3600
            for key,c in run['candidates'].items():
                for labels_key,scores_key,metrics_key in [('labels','scores','evaluation'),('fresh_labels','fresh_scores','fresh_evaluation')]:
                    if not saved[labels_key]:continue
                    matrix=confusion_matrix(saved[labels_key],np.asarray(saved[scores_key][key])>c['threshold'],labels=[0,1]).ravel()
                    assert dict(zip(('tn','fp','fn','tp'),map(int,matrix)))==c[metrics_key]['confusion_matrix']

def test_live_selected_checkpoints_reproduce_saved_outputs_and_reject_bad_requests():
    report=json.loads(REPORT.read_text())
    with TestClient(app) as client:
        assert 'training_study' in client.get('/health').json()['capabilities']
        for dataset in report['datasets']:
            for run in dataset['runs']:
                for example in run['examples']:
                    points=[dict(zip(('cpu','memory','latency','sockets'),row)) for row in example['actual']]
                    payload={'dataset':dataset['name'],'seed':run['seed'],'window':points}
                    result=client.post('/api/training/predict',json=payload)
                    assert result.status_code==200,result.text
                    value=result.json()
                    assert value['model_key']==run['selected']
                    np.testing.assert_allclose(value['forecast'],example['forecast'],rtol=1e-5,atol=1e-5)
                    assert value['score']==pytest.approx(example['score'],abs=1e-6)
                    assert value['is_anomaly']==(value['score']>value['threshold'])
        assert client.post('/api/training/predict',json={**payload,'seed':99}).status_code==422
        assert client.post('/api/training/predict',json={**payload,'window':points[:11]}).status_code==422
        bad=copy.deepcopy(payload);bad['window'][0]['cpu']=101
        assert client.post('/api/training/predict',json=bad).status_code==422
    with pytest.raises(ValueError):predict_selected([dict(cpu=float('nan'),memory=20,latency=2,sockets=4)]*12,'csv_reference',7)
