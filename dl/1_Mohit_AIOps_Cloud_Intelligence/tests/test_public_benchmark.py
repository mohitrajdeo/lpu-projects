"""Public source integrity, leakage barriers, raw metrics and causal inference."""
import copy
import hashlib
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
from public_benchmark import FILES, CPUForecast, label_points, prepare, load_series, threshold_rank, event_metrics
from public_benchmark_inference import predict_cpu
from service import app


def test_vendored_sources_have_all_rows_verified_hashes_labels_and_license():
    manifest=json.loads((ROOT/'data/public_nab/manifest.json').read_text())
    assert set(manifest['files'])==set(FILES)
    for file in FILES:
        times,values,labels,windows=load_series(file)
        assert len(values)==4032 and len(windows)==2
        assert labels.sum()==402
        assert np.isfinite(values).all() and times.is_unique
    assert 'Copyright 2014-2024 Numenta Inc.' in (ROOT/'data/public_nab/LICENSE.txt').read_text()


def test_reference_windows_exclude_annotations_and_test_never_changes_fitted_scaling():
    times,values,labels,_=load_series(FILES[0])
    parts,info,mean,scale=prepare(values,labels)
    for name in ('train','validation','calibration'):
        for target in parts[name][1]:assert labels[target-12:target+1].sum()==0
        a,b=info[name]['row_start'],info[name]['row_end_exclusive']
        if not labels[a:b].any():assert info[name]['excluded_window_targets']==0
        assert np.all(parts[name][1]-12>=a) and np.all(parts[name][1]<b)
    changed=values.copy();changed[len(values)//2:]+=50
    changed_labels=labels.copy();changed_labels[len(values)//2:]=1-changed_labels[len(values)//2:]
    new_parts,new_info,new_mean,new_scale=prepare(changed,changed_labels)
    assert (mean,scale)==(new_mean,new_scale)
    for name in ('train','validation','calibration'):
        np.testing.assert_array_equal(parts[name][0],new_parts[name][0])
        assert info[name]==new_info[name]
    assert len(parts['test'][1])==2004 and len(new_parts['test'][1])==2004


def test_annotation_boundaries_and_event_hits_do_not_expand_point_predictions():
    times=pd.Series(pd.date_range('2020-01-01',periods=20,freq='5min'))
    windows=[(str(times.iloc[4]),str(times.iloc[10]))]
    labels=label_points(times,windows)
    assert labels.sum()==7 and labels[4]==labels[10]==1
    alarms=np.zeros(20,dtype=bool);alarms[6]=True
    result=event_metrics(times,labels,alarms,windows)
    assert result['detected']==1 and result['events'][0]['first_alert_delay_minutes']==10
    assert alarms.sum()==1  # No point adjustment.
    assert result['false_alert_points_per_normal_hour']==0
    assert threshold_rank(np.zeros(40))>0
    with pytest.raises(ValueError):threshold_rank(np.zeros(8))


@pytest.mark.parametrize('kind',['gru','tcn'])
def test_public_forecasters_are_causal(kind):
    torch.manual_seed(3);model=CPUForecast(kind).eval()
    x=torch.randn(2,12,1);changed=x.clone();changed[:,7:]+=50
    with torch.inference_mode():a=model(x);b=model(changed)
    torch.testing.assert_close(a[:,:7],b[:,:7],atol=0,rtol=0)


def test_saved_public_scores_reproduce_raw_metrics_and_reference_thresholds():
    from sklearn.metrics import confusion_matrix
    from public_benchmark import forecast
    report=json.loads((ROOT/'research/public_benchmark/results.json').read_text())
    assert report['seeds']==[7,42,2026] and report['epoch_budget']==200
    assert len(report['datasets'])==3
    for dataset in report['datasets']:
        times,values,labels,_=load_series(dataset['file'])
        parts,split,mean,scale=prepare(values,labels)
        assert split==dataset['split']
        np.testing.assert_array_equal(dataset['targets'],parts['test'][1])
        np.testing.assert_array_equal(dataset['labels'],labels[parts['test'][1]])
        for run in dataset['runs']:
            saved_path=ROOT/'research/public_benchmark'/run['score_file']
            assert hashlib.sha256(saved_path.read_bytes()).hexdigest()==run['score_sha256']
            for method,entry in run['methods'].items():
                scores=np.array(run['scores'][method]);ys=np.array(dataset['labels'])
                matrix=confusion_matrix(ys,scores>entry['threshold'],labels=[0,1]).ravel()
                assert dict(zip(('tn','fp','fn','tp'),map(int,matrix)))==entry['evaluation']['confusion_matrix']
                if method in ('gru','tcn'):
                    path=ROOT/'research/public_benchmark/checkpoints'/f"{Path(dataset['file']).stem}-{run['seed']}-{method}.pt"
                    checkpoint=torch.load(path,map_location='cpu',weights_only=True)
                    assert hashlib.sha256(path.read_bytes()).hexdigest()==entry['checkpoint_sha256']
                    model=CPUForecast(method);model.load_state_dict(checkpoint['state_dict']);model.eval()
                    cal=(parts['calibration'][0]-mean)/scale
                    scores=(forecast(model,cal)-cal[:,-1,0])**2
                    assert threshold_rank(scores)==pytest.approx(entry['threshold'],rel=1e-6)


def test_public_live_inference_matches_saved_predictions_and_validates_requests():
    report=json.loads((ROOT/'research/public_benchmark/results.json').read_text())
    with TestClient(app) as client:
        assert 'public_benchmark' in client.get('/health').json()['capabilities']
        for data in report['datasets']:
            for run in data['runs']:
                for method in ('gru','tcn'):
                    index=next(i for i,v in enumerate(data['labels']) if v)
                    source=data['targets'][index]
                    payload={'series':data['file'],'seed':run['seed'],'method':method,'values':data['all_values'][source-12:source+1]}
                    response=client.post('/api/public-benchmark/predict',json=payload)
                    assert response.status_code==200,response.text
                    result=response.json()
                    assert result['forecast']==pytest.approx(run['forecasts'][method][index],rel=1e-4,abs=1e-5)
                    assert result['score']==pytest.approx(run['scores'][method][index],rel=1e-4,abs=1e-5)
                    assert result['is_anomaly']==(result['score']>result['threshold'])
        bad=copy.deepcopy(payload);bad['values'][0]=101
        assert client.post('/api/public-benchmark/predict',json=bad).status_code==422
        assert client.post('/api/public-benchmark/predict',json={**payload,'values':payload['values'][:12]}).status_code==422
        assert client.post('/api/public-benchmark/predict',json={**payload,'series':'../secret'}).status_code==422
    with pytest.raises(ValueError):predict_cpu(FILES[0],7,'gru',[float('nan')]*13)
