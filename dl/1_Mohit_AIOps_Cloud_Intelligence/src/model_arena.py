"""Live comparisons using independently fitted models and saved calibration rules."""
from functools import lru_cache
import json
from pathlib import Path
import time
import joblib
import numpy as np
import torch
from research_suite import GRUForecaster,StaticAutoencoder,METHODS,neural_scores,reorder_tail
from temporal_models import TCNForecaster
from advanced_lab import bootstrap,KEYS

ROOT=Path(__file__).resolve().parents[1]

@lru_cache(maxsize=6)
def load_bundle(dataset,seed):
    if dataset not in ('csv_reference','controlled_dynamics') or not isinstance(seed,int) or not 0<=seed<=2147483647:
        raise ValueError('Unsupported dataset or seed.')
    stem=ROOT/'research/checkpoints'/f'{dataset}-seed-{seed}'
    checkpoint=torch.load(str(stem)+'.pt',map_location='cpu',weights_only=True)
    if 'tcn_state_dict' not in checkpoint or 'fusion_scaling' not in checkpoint:
        raise FileNotFoundError('Retrain the seven-model research suite with python src/research_suite.py.')
    models={'gru_forecaster':GRUForecaster(),'static_autoencoder':StaticAutoencoder(),'tcn_forecaster':TCNForecaster()}
    for key,state_key in [('gru_forecaster','gru_state_dict'),('static_autoencoder','static_state_dict'),('tcn_forecaster','tcn_state_dict')]:
        models[key].load_state_dict(checkpoint[state_key]);models[key].eval()
    ml=joblib.load(str(stem)+'-ml.joblib')
    models.update(ml)
    return models,checkpoint

def score_bundle(models,checkpoint,raw):
    mean=np.asarray(checkpoint['mean'],dtype=np.float32);scale=np.asarray(checkpoint['scale'],dtype=np.float32)
    x=(np.asarray(raw,dtype=np.float32)-mean)/scale
    scores={key:neural_scores(models[key],x,key!='static_autoencoder') for key in ('gru_forecaster','static_autoencoder','tcn_forecaster')}
    for key in ('isolation_forest','one_class_svm'):
        scores[key]=(-models[key].score_samples(x.reshape(-1,4))).reshape(len(x),12).mean(axis=1)
    scores['persistence']=((x[:,1:]-x[:,:-1])**2).mean(axis=(1,2))
    evidence=[np.maximum(0,(scores[key]-parameters['center'])/parameters['width']) for key,parameters in checkpoint['fusion_scaling'].items()]
    scores['score_fusion']=np.median(np.stack(evidence),axis=0)
    return scores

def arena_window(dataset,scenario,seed=7):
    source=bootstrap(dataset,seed)
    window=np.array([[p[k] for k in KEYS] for p in source['points'][:12]],dtype=np.float32)
    original=window.copy();scale=np.asarray(source['training_std'])
    if scenario=='memory_drift':window[6:,1]+=4*scale[1]*np.linspace(.1,1.,6)
    elif scenario=='cpu_spike':window[6:,0]+=4*scale[0]
    elif scenario=='temporal_reorder':window=reorder_tail(window)
    elif scenario!='reference':raise ValueError('Unknown classroom scenario.')
    window[:,:2]=np.clip(window[:,:2],0,100)
    return {'window':[dict(zip(KEYS,map(float,row))) for row in window],
            'original_window':[dict(zip(KEYS,map(float,row))) for row in original],
            'dataset':dataset,'seed':seed,'scenario':scenario,'source':source['source'],
            'sample_interval_seconds':300,
            'interpretation':'Unlabelled order-sensitivity probe' if dataset=='csv_reference' and scenario=='temporal_reorder' else 'Controlled classroom input example; not a real cloud incident'}

def compare_models(window,dataset,seed):
    raw=np.asarray([[p[k] for k in KEYS] for p in window],dtype=np.float32)
    if raw.shape!=(12,4) or not np.isfinite(raw).all() or (raw<0).any() or (raw[:,:2]>100).any():
        raise ValueError('Provide 12 valid chronological telemetry readings.')
    started=time.perf_counter();models,checkpoint=load_bundle(dataset,seed)
    scores=score_bundle(models,checkpoint,raw[None])
    decisions={key:{'name':METHODS[key],'score':float(values[0]),'threshold':float(checkpoint['thresholds'][key]),
                    'is_anomaly':bool(values[0]>checkpoint['thresholds'][key]),
                    'decision_margin':float(values[0]-checkpoint['thresholds'][key])} for key,values in scores.items()}
    mean=np.asarray(checkpoint['mean'],dtype=np.float32);scale=np.asarray(checkpoint['scale'],dtype=np.float32)
    x=torch.tensor((raw-mean)/scale).unsqueeze(0)
    with torch.inference_mode():
        forecasts={key:(models[key](x[:,:-1]).squeeze(0).numpy()*scale+mean).tolist() for key in ('gru_forecaster','tcn_forecaster')}
    report=json.loads((ROOT/'research/results.json').read_text())
    # Recorded seeds only. No seed is chosen by how well it predicts this example.
    seeds=report['seeds'][:3];predictions=[]
    for fit_seed in seeds:
        bundle,metadata=load_bundle(dataset,int(fit_seed))
        center=np.array(metadata['mean'],dtype=np.float32);spread=np.array(metadata['scale'],dtype=np.float32)
        standardized=torch.tensor((raw-center)/spread).unsqueeze(0)
        with torch.inference_mode():predictions.append(bundle['gru_forecaster'](standardized[:,:-1]).squeeze(0).numpy()*spread+center)
    predictions=np.asarray(predictions)
    votes=sum(d['is_anomaly'] for d in decisions.values())
    return {'dataset':dataset,'seed':seed,'actual':raw.tolist(),'decisions':decisions,'forecasts':forecasts,
            'agreement':{'anomaly_votes':votes,'model_count':len(decisions),
                         'note':'Correlated model decisions, not an anomaly probability or calibrated confidence.'},
            'gru_seed_spread':{'seeds':seeds,'minimum':predictions.min(axis=0).tolist(),
                               'maximum':predictions.max(axis=0).tolist(),'mean':predictions.mean(axis=0).tolist(),
                               'note':'Range across recorded GRU initializations on the same data. Not a calibrated prediction interval; a narrow range can still be wrong.'},
            'fusion':{'method':'Median nonnegative validation-scaled excess evidence from GRU, TCN, Isolation Forest and One-Class SVM.',
                      'validation_scaling':checkpoint['fusion_scaling'],
                      'note':'Fixed score fusion; independently threshold-calibrated. It can underperform individual models.'},
            'request_compute_ms':(time.perf_counter()-started)*1000,
            'score_note':'Scores have different signs and scales. Compare each score with its own threshold; higher means more unusual. Scores are not probabilities.',
            'execution_performed':False}
