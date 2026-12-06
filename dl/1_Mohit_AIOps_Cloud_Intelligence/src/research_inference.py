"""Live causal inference for the research GRU; no training during requests."""
from functools import lru_cache
from pathlib import Path
import numpy as np
import torch
from research_suite import GRUForecaster

ROOT=Path(__file__).resolve().parents[1]

@lru_cache(maxsize=6)
def load_forecaster(dataset,seed):
    if dataset not in ('csv_reference','controlled_dynamics') or not isinstance(seed,int) or not 0<=seed<=2147483647:
        raise ValueError('Choose an available dataset and a nonnegative integer seed.')
    path=ROOT/'research/checkpoints'/f'{dataset}-seed-{seed}.pt'
    if not path.exists():raise FileNotFoundError(f'No trained checkpoint for {dataset}, seed {seed}. Run python src/research_suite.py with this seed first.')
    checkpoint=torch.load(path,map_location='cpu',weights_only=True)
    model=GRUForecaster();model.load_state_dict(checkpoint['gru_state_dict']);model.eval()
    mean=np.asarray(checkpoint['mean'],dtype=np.float32);scale=np.asarray(checkpoint['scale'],dtype=np.float32)
    threshold=float(checkpoint['thresholds']['gru_forecaster'])
    if not np.isfinite(mean).all() or not np.isfinite(scale).all() or (scale<=0).any() or not np.isfinite(threshold) or threshold<=0:
        raise ValueError('Invalid research checkpoint normalization or threshold.')
    return model,mean,scale,threshold

def predict_window(window,dataset,seed):
    raw=np.asarray([[p[k] for k in ('cpu','memory','latency','sockets')] for p in window],dtype=np.float32)
    if raw.shape!=(12,4) or not np.isfinite(raw).all() or (raw<0).any() or (raw[:,:2]>100).any():
        raise ValueError('Provide exactly 12 finite, nonnegative readings with valid percentages.')
    model,mean,scale,threshold=load_forecaster(dataset,seed)
    x=torch.tensor((raw-mean)/scale,dtype=torch.float32).unsqueeze(0)
    with torch.inference_mode():
        forecast=model(x[:,:-1]);errors=(forecast-x[:,1:])**2
    score=float(errors.mean().item())
    return {'method':'Live PyTorch GRU next-step inference','dataset':dataset,'seed':seed,
            'is_anomaly':score>threshold,'prediction_mse':score,'threshold':threshold,
            'threshold_ratio':score/threshold,'actual':raw.tolist(),
            'next_step_predictions':(forecast.squeeze(0).numpy()*scale+mean).tolist(),
            'feature_error':dict(zip(('cpu','memory','latency','sockets'),map(float,errors.mean(dim=(0,1)).tolist()))),
            'causality':'Prediction for reading t uses only readings before t. Window error summarizes predictions for readings 2–12.'}
