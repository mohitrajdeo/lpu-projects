"""Inference for validation-selected checkpoints from the isolated training study."""
from functools import lru_cache
from pathlib import Path
import numpy as np
import torch
from training_study import build_model
ROOT=Path(__file__).resolve().parents[1]

@lru_cache(maxsize=6)
def load_selected(dataset,seed):
    if dataset not in ('csv_reference','controlled_dynamics') or seed not in (7,42,2026):
        raise ValueError('Choose an available dataset and training seed (7, 42, or 2026).')
    path=ROOT/'research/extended_training/checkpoints'/f'{dataset}-seed-{seed}.pt'
    if not path.exists(): raise FileNotFoundError('Extended training is not finished. Run python src/training_study.py first.')
    checkpoint=torch.load(path,map_location='cpu',weights_only=True)
    model=build_model(checkpoint['model_key']); model.load_state_dict(checkpoint['state_dict']); model.eval()
    mean=np.asarray(checkpoint['mean'],dtype=np.float32); scale=np.asarray(checkpoint['scale'],dtype=np.float32)
    threshold=float(checkpoint['threshold'])
    if not np.isfinite(mean).all() or not np.isfinite(scale).all() or (scale<=0).any() or not np.isfinite(threshold) or threshold<=0:
        raise ValueError('Invalid training-study normalization or threshold.')
    return model,mean,scale,threshold,checkpoint['model_key']

def predict_selected(window,dataset,seed):
    raw=np.array([[p[k] for k in ('cpu','memory','latency','sockets')] for p in window],dtype=np.float32)
    if raw.shape!=(12,4) or not np.isfinite(raw).all() or (raw<0).any() or (raw[:,:2]>100).any():
        raise ValueError('Provide 12 finite, nonnegative readings with valid percentages.')
    model,mean,scale,threshold,key=load_selected(dataset,seed)
    x=torch.tensor((raw-mean)/scale).unsqueeze(0)
    with torch.inference_mode():
        forecast=model(x[:,:-1]); errors=(forecast-x[:,1:])**2
    score=float(errors.mean())
    return {'dataset':dataset,'seed':seed,'model_key':key,'actual':raw.tolist(),
            'forecast':(forecast.squeeze(0).numpy()*scale+mean).tolist(), 'score':score,
            'threshold':threshold,'is_anomaly':score>threshold,
            'feature_error':dict(zip(('cpu','memory','latency','sockets'),map(float,errors.mean(dim=(0,1))))),
            'provenance':'Live inference from the validation-selected extended-study checkpoint. Predictions for reading t use only earlier readings.'}
