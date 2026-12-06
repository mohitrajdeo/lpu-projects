"""Interactive teaching tools: replay source, distribution drift and gradient sensitivity.

No shell commands, retraining or production-cloud actions are performed.
"""
from functools import lru_cache
from pathlib import Path
import numpy as np
import torch
from experiment import load_dataset, reference_bounds
from research_inference import load_forecaster, predict_window

ROOT=Path(__file__).resolve().parents[1]
KEYS=('cpu','memory','latency','sockets')

@lru_cache(maxsize=2)
def source_data(dataset):
    if dataset not in ('csv_reference','controlled_dynamics'):
        raise ValueError('Unsupported dataset.')
    path=ROOT/('data/telemetry_dataset.csv' if dataset=='csv_reference' else 'research/controlled_dynamics.csv')
    _,times,values=load_dataset(path)
    training=values[:int(len(values)*.6)]
    if dataset=='csv_reference':
        lo,hi=reference_bounds(training)
        training=training[((training>=lo)&(training<=hi)).all(axis=1)]
    return times,values,training

def bootstrap(dataset='controlled_dynamics',seed=7):
    times,values,training=source_data(dataset)
    _,mean,scale,threshold=load_forecaster(dataset,seed)
    start=int(len(values)*.85)
    points=[]
    for i in range(start,min(start+96,len(values))):
        points.append({**dict(zip(KEYS,map(float,values[i]))),'timestamp':str(times.iloc[i]),
                       'source_row':i,'injected_fault':'none'})
    return {'dataset':dataset,'seed':seed,'points':points,'threshold':threshold,
            'training_mean':mean.tolist(),'training_std':scale.tolist(),
            'source':'Generated coupled dynamics (synthetic)' if dataset=='controlled_dynamics' else 'Unlabelled educational telemetry CSV',
            'sample_interval_seconds':300,'reference_rows':len(training),
            'alert_policy':{'open_after_consecutive_high':2,'close_after_consecutive_low':3,'high_ratio':1.,'low_ratio':.8},
            'note':'Accelerated playback of held-out source rows. New neural inference is computed for each moving window. No cloud incident is created.'}

def drift_summary(reference,current):
    """Descriptive histogram PSI with explicit minimum sample and heuristic cutoff."""
    reference=np.asarray(reference,dtype=np.float64)
    current=np.asarray(current,dtype=np.float64).reshape(-1,4)
    if len(reference)<30:raise ValueError('At least 30 reference rows required.')
    if not np.isfinite(current).all():raise ValueError('Drift input must be finite.')
    base={'reference_rows':len(reference),'current_rows':len(current),'minimum_current_rows':30,
          'psi_threshold':.2,'threshold_kind':'Illustrative PSI heuristic, not a calibrated statistical test',
          'note':'Feature distribution shift is not model-accuracy loss or proof of an incident. Small, dependent samples can produce noisy estimates.'}
    if len(current)<30:return {**base,'status':'INSUFFICIENT_DATA','features':{}}
    features={}
    for i,key in enumerate(KEYS):
        internal=np.unique(np.quantile(reference[:,i],np.arange(.1,1.,.1)))
        edges=np.r_[-np.inf,internal,np.inf]
        p=np.histogram(reference[:,i],bins=edges)[0].astype(float)+.5
        q=np.histogram(current[:,i],bins=edges)[0].astype(float)+.5
        p/=p.sum();q/=q.sum()
        psi=float(np.sum((q-p)*np.log(q/p)))
        std=max(float(reference[:,i].std()),1e-6)
        features[key]={'psi':psi,'standardized_mean_shift':float((current[:,i].mean()-reference[:,i].mean())/std),
                       'reference_mean':float(reference[:,i].mean()),'current_mean':float(current[:,i].mean()),
                       'shift_flag':psi>=.2}
    return {**base,'status':'SHIFT_DETECTED' if any(x['shift_flag'] for x in features.values()) else 'NO_SHIFT_FLAG',
            'features':features}

def sensitivity(window,dataset,seed):
    """Differentiate prediction-error score w.r.t. standardized input AND targets."""
    model,mean,scale,_=load_forecaster(dataset,seed)
    raw=np.asarray([[p[k] for k in KEYS] for p in window],dtype=np.float32)
    x=torch.tensor((raw-mean)/scale,dtype=torch.float32).unsqueeze(0).requires_grad_(True)
    with torch.enable_grad():
        forecast=model(x[:,:-1])
        loss=((forecast-x[:,1:])**2).mean()
        gradient=torch.autograd.grad(loss,x)[0].detach().squeeze(0).abs().numpy()
    importance=gradient.mean(axis=0);total=float(importance.sum())
    return {'method':'Absolute gradient of window prediction MSE with respect to standardized telemetry',
            'feature_share':dict(zip(KEYS,map(float,importance/max(total,1e-12)))),
            'sample_feature_sensitivity':gradient.tolist(),
            'note':'Local sensitivity of this score, including target readings. Not causal attribution, confidence, or proof of root cause.'}

def analyze(window,recent,dataset,seed,explain=False):
    result=predict_window(window,dataset,seed)
    _,_,reference=source_data(dataset)
    current=np.array([[p[k] for k in KEYS] for p in recent],dtype=float).reshape(-1,4)
    result['drift']=drift_summary(reference,current)
    if explain:result['sensitivity']=sensitivity(window,dataset,seed)
    result['execution_performed']=False
    return result
