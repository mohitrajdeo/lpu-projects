"""Reproduce one point of the public CPU benchmark with fresh neural inference."""
from functools import lru_cache
from pathlib import Path
import json
import numpy as np
import torch
from experiment import file_hash
from public_benchmark import CPUForecast, FILES
ROOT=Path(__file__).resolve().parents[1]

@lru_cache(maxsize=18)
def load_cpu(series,seed,method):
    if series not in FILES or seed not in (7,42,2026) or method not in ('gru','tcn'):raise ValueError('Choose a recorded CPU series, seed and neural method.')
    path=ROOT/'research/public_benchmark/checkpoints'/f'{Path(series).stem}-{seed}-{method}.pt'
    if not path.exists():raise FileNotFoundError('Run src/public_benchmark.py to create the public benchmark checkpoints.')
    report=json.loads((ROOT/'research/public_benchmark/results.json').read_text())
    dataset=next(d for d in report['datasets'] if d['file']==series)
    entry=next(r for r in dataset['runs'] if r['seed']==seed)['methods'][method]
    if file_hash(path)!=entry['checkpoint_sha256']:raise ValueError('Checkpoint hash does not match the recorded study.')
    saved=torch.load(path,map_location='cpu',weights_only=True)
    model=CPUForecast(method);model.load_state_dict(saved['state_dict']);model.eval()
    return model,float(saved['mean']),float(saved['scale']),float(saved['threshold'])

def predict_cpu(series,seed,method,values):
    x=np.asarray(values,dtype=np.float32)
    if x.shape!=(13,) or not np.isfinite(x).all() or (x<0).any() or (x>100).any():raise ValueError('Provide 13 finite CPU readings between 0 and 100.')
    model,mean,scale,threshold=load_cpu(series,seed,method)
    normalized=(x-mean)/scale
    with torch.inference_mode():pred=float(model(torch.tensor(normalized[:-1]).reshape(1,12,1))[0,-1,0])
    score=float((pred-float(normalized[-1]))**2)
    return {'series':series,'seed':seed,'method':method,'forecast':pred*scale+mean,'actual':float(x[-1]),'score':score,'threshold':threshold,'is_anomaly':score>threshold,
            'provenance':'Live inference from the exact public-benchmark checkpoint; current CPU is excluded from prediction inputs.'}
