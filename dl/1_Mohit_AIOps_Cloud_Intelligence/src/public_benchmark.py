"""Separate univariate benchmark on a fixed subset of NAB AWS CPU recordings.

Published windows curate normal reference data in fitting prefixes only. Test labels
are used for scoring, never model/threshold selection. This is not official NAB scoring.
"""
import argparse
import copy
import json
import time
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
import torch
from torch import nn
from torch.nn import functional as F
from sklearn.ensemble import IsolationForest
from experiment import file_hash
from train_models import metrics

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data/public_nab'
OUT=ROOT/'research/public_benchmark'
FILES=('ec2_cpu_utilization_24ae8d.csv','ec2_cpu_utilization_53ea38.csv','ec2_cpu_utilization_5f5533.csv')
METHODS={'gru':'Univariate GRU predictor','tcn':'Univariate causal TCN predictor','isolation_forest':'Isolation Forest · current CPU','persistence':'Previous-value predictor'}
CONTEXT=12
ALPHA=.05

class CPUForecast(nn.Module):
    def __init__(self,kind):
        super().__init__();self.kind=kind
        if kind=='gru':self.encoder=nn.GRU(1,16,batch_first=True);self.output=nn.Linear(16,1)
        elif kind=='tcn':
            self.project=nn.Conv1d(1,16,1)
            self.blocks=nn.ModuleList(nn.Conv1d(16,16,3,dilation=d) for d in (1,2,4))
            self.output=nn.Conv1d(16,1,1)
        else:raise ValueError('Choose gru or tcn.')
    def forward(self,x):
        if self.kind=='gru':return self.output(self.encoder(x)[0])
        hidden=F.relu(self.project(x.transpose(1,2)))
        for dilation,block in zip((1,2,4),self.blocks):hidden=hidden+F.relu(block(F.pad(hidden,(2*dilation,0))))
        return self.output(hidden).transpose(1,2)

def load_series(file):
    if file not in FILES:raise ValueError('Unknown public benchmark series.')
    manifest=json.loads((DATA/'manifest.json').read_text())
    path=DATA/file
    if file_hash(path)!=manifest['files'][file]['normalized_csv_sha256']:raise ValueError('Public data hash mismatch.')
    df=pd.read_csv(path);times=pd.to_datetime(df.timestamp)
    values=df.value.to_numpy(dtype=np.float32)
    if len(values)!=4032 or not np.isfinite(values).all() or (values<0).any() or (values>100).any():raise ValueError('Invalid CPU data.')
    if not times.diff().iloc[1:].eq(pd.Timedelta(minutes=5)).all():raise ValueError('Missing or nonuniform timestamps.')
    annotations=json.loads((DATA/'anomaly_windows.json').read_text())
    if file_hash(DATA/'anomaly_windows.json')!=manifest['labels_sha256']:raise ValueError('Public annotation hash mismatch.')
    windows=annotations['realAWSCloudwatch/'+file]
    labels=label_points(times,windows)
    return times,values,labels,windows

def label_points(times,windows):
    labels=np.zeros(len(times),dtype=np.int64)
    for start,end in windows:labels|=((times>=pd.Timestamp(start))&(times<=pd.Timestamp(end))).to_numpy(dtype=np.int64)
    return labels

def prepare(values,labels):
    n=len(values);cuts=(0,int(n*.3),int(n*.4),int(n*.5),n)
    parts={};info={}
    for index,name in enumerate(('train','validation','calibration','test')):
        a,b=cuts[index:index+2];targets=np.arange(a+CONTEXT,b)
        windows=np.array([values[t-CONTEXT:t+1] for t in targets],dtype=np.float32)[...,None]
        clean=np.array([not labels[t-CONTEXT:t+1].any() for t in targets])
        keep=clean.copy() if name!='test' else np.ones(len(targets),dtype=bool)
        # Train stride 4 reduces redundant optimization; reference selection stays chronological.
        if name=='train':keep &= np.arange(len(targets))%4==0
        parts[name]=(windows[keep],targets[keep])
        info[name]={'row_start':a,'row_end_exclusive':b,'scored_targets':int(keep.sum()),'annotated_points_in_period':int(labels[a:b].sum()),'excluded_window_targets':int((~clean).sum()) if name!='test' else 0,'subsampled_training_targets':int((clean&~keep).sum()) if name=='train' else 0}
        if keep.sum()<20:raise ValueError(f'Insufficient {name} windows.')
    observations=parts['train'][0].reshape(-1)
    mean=float(observations.mean());scale=max(float(observations.std()),1e-4)
    return parts,info,mean,scale

def forecast(model,windows):
    outputs=[]
    with torch.inference_mode():
        for batch in torch.tensor(windows,dtype=torch.float32).split(256):outputs.extend(model(batch[:,:-1])[:,-1,0].tolist())
    return np.asarray(outputs)

def fit(model,train,validation,seed,epochs):
    torch.manual_seed(seed);rng=torch.Generator().manual_seed(seed)
    x=torch.tensor(train);optimizer=torch.optim.AdamW(model.parameters(),lr=.001,weight_decay=.001)
    scheduler=torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer,factor=.5,patience=8,min_lr=1e-5)
    best_loss=float('inf');best=None;best_epoch=0;stale=0;history=[]
    for epoch in range(1,epochs+1):
        model.train();total=0.
        for indices in torch.randperm(len(x),generator=rng).split(128):
            batch=x[indices];optimizer.zero_grad()
            loss=((model(batch[:,:-1])-batch[:,1:])**2).mean()
            loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.);optimizer.step();total+=float(loss.detach())*len(batch)
        model.eval();val=float(((forecast(model,validation)-validation[:,-1,0])**2).mean())
        history.append({'epoch':epoch,'train_mse':total/len(x),'validation_mse':val,'learning_rate':optimizer.param_groups[0]['lr']})
        scheduler.step(val)
        if val<best_loss-1e-8:best_loss=val;best=copy.deepcopy(model.state_dict());best_epoch=epoch;stale=0
        else:stale+=1
        if stale>=30:break
    model.load_state_dict(best);model.eval()
    return history,best_epoch

def threshold_rank(scores,alpha=ALPHA):
    rank=int(np.ceil((len(scores)+1)*(1-alpha)))
    if not 1<=rank<=len(scores):raise ValueError('Insufficient calibration scores.')
    return max(float(np.sort(scores)[rank-1]),1e-12)

def event_metrics(times,labels,alarms,windows):
    events=[]
    for start,end in windows:
        indices=np.flatnonzero(((times>=pd.Timestamp(start))&(times<=pd.Timestamp(end))).to_numpy())
        if not len(indices):continue
        hits=indices[alarms[indices]]
        events.append({'start':start,'end':end,'detected':bool(len(hits)),
                       'first_alert_delay_minutes':float((times.iloc[hits[0]]-pd.Timestamp(start)).total_seconds()/60) if len(hits) else None})
    false=int((alarms&(labels==0)).sum());normal_hours=float((labels==0).sum()*5/60)
    return {'events':events,'detected':sum(e['detected'] for e in events),'total':len(events),'false_alert_points_per_normal_hour':false/max(normal_hours,1e-9),
            'note':'Event hit means at least one raw alert inside a published window. Point predictions are NEVER expanded. Delay is from window start, not confirmed incident onset.'}

def run(file,seeds,epochs):
    times,values,labels,windows=load_series(file)
    parts,split,mean,scale=prepare(values,labels)
    norm={k:(w-mean)/scale for k,(w,_) in parts.items()}
    test_targets=parts['test'][1];ys=labels[test_targets];test_times=times.iloc[test_targets].reset_index(drop=True)
    runs=[]
    for seed in seeds:
        models={};entries={};predictions={};scores={}
        for offset,key in enumerate(('gru','tcn')):
            torch.manual_seed(seed+offset*101);model=CPUForecast(key)
            history,best_epoch=fit(model,norm['train'],norm['validation'],seed+offset*101,epochs)
            models[key]=model;entries[key]={'history':history,'best_epoch':best_epoch,'parameters':sum(p.numel() for p in model.parameters())}
        forest=IsolationForest(n_estimators=150,random_state=seed,contamination='auto').fit(norm['train'][:,-1,:])
        def score(method,w):
            if method in models:return (forecast(models[method],w)-w[:,-1,0])**2
            if method=='persistence':return (w[:,-1,0]-w[:,-2,0])**2
            return -forest.score_samples(w[:,-1,:])
        for key in METHODS:
            threshold=threshold_rank(score(key,norm['calibration']))
            point_scores=score(key,norm['test']);alarms=point_scores>threshold
            entries.setdefault(key,{})
            entries[key].update({'threshold':threshold,'evaluation':metrics(ys,point_scores,threshold),'event_evaluation':event_metrics(test_times,ys,alarms,windows)})
            scores[key]=point_scores.tolist()
            if key in models:
                predictions[key]=(forecast(models[key],norm['test'])*scale+mean).tolist()
                path=OUT/'checkpoints'/f'{Path(file).stem}-{seed}-{key}.pt'
                torch.save({'kind':key,'state_dict':models[key].state_dict(),'mean':mean,'scale':scale,'threshold':threshold,'seed':seed,'series':file},path)
                entries[key]['checkpoint_sha256']=file_hash(path)
        exported={'targets':test_targets.tolist(),'labels':ys.tolist(),'scores':scores,'forecasts':predictions}
        score_path=OUT/f'{Path(file).stem}-{seed}-scores.json';score_path.write_text(json.dumps(exported,indent=2,allow_nan=False))
        runs.append({'seed':seed,'methods':entries,'scores':scores,'forecasts':predictions,'score_file':score_path.name,'score_sha256':file_hash(score_path)})
        print(f'{file} seed {seed}: '+', '.join(f'{k} F1={v["evaluation"]["f1"]:.3f}' for k,v in entries.items()),flush=True)
    return {'file':file,'rows':len(values),'split':split,'normalizer':{'mean':mean,'scale':scale},'annotation_windows':windows,'timestamps':[str(t) for t in test_times],
            'targets':test_targets.tolist(),'actual':values[test_targets].tolist(),'labels':ys.tolist(),'runs':runs,'all_values':values.tolist(),
            'normalization_note':'Training reference windows only; prefix windows touching published annotations are excluded before fitting.'}

def main(epochs=200):
    torch.set_num_threads(1);torch.use_deterministic_algorithms(True)
    (OUT/'checkpoints').mkdir(parents=True,exist_ok=True);started=time.time()
    seeds=(7,42,2026)
    datasets=[run(file,seeds,epochs) for file in FILES]
    report={'schema_version':1,'created_at':datetime.now(timezone.utc).isoformat(),'title':'Public AWS CPU benchmark · fixed three-series NAB subset',
            'seeds':list(seeds),'epoch_budget':epochs,'elapsed_seconds':time.time()-started,'methods':METHODS,'context':CONTEXT,
            'manifest_sha256':file_hash(DATA/'manifest.json'),'datasets':datasets,
            'protocol':{'split':'30% training / 10% model validation / 10% threshold calibration / 50% final chronological evaluation. Each period starts with a 12-reading warm-up.',
            'labels':'Published NAB combined anomaly windows, inclusive endpoints. Prefix labels curate normal-only train/validation/calibration windows. Test labels score every eligible test point and never select weights or thresholds.',
            'threshold':'95% finite-sample reference calibration rank; fixed before evaluation. Dependence and shift can invalidate the nominal alert budget.',
            'selection':'Minimum clean-validation next-step MSE selects epochs. Architectures, split, context, seeds and threshold rule are fixed across all three series; test results are not used to choose a model.',
            'scoring':'Raw point-wise precision, recall, F1, ROC AUC and average precision; no point adjustment. Event hits and delays are reported separately. This does not implement the official NAB scoring function.',
            'architecture':'Separate one-input GRU (16 hidden units) and causal residual TCN (16 channels, dilations 1/2/4); current-point Isolation Forest; previous-value residual baseline. These are not the four-feature demo models.'},
            'limitations':['Only three fixed AWS CPU series from NAB; not the full corpus or a representative cloud fleet.', 'Published annotation windows are benchmark judgements, not verified root-cause labels.', 'Normal-only reference curation uses labels in the fitting prefixes; this is label-assisted reference selection.', 'Overlapping windows, related source data and three reused evaluation streams limit uncertainty claims.', 'Training seeds measure optimization variation, not independent datasets. A method that misses events remains visible.', 'No production-readiness, official NAB-score, or cross-feature-transfer claim is supported.'],
            'sources':[{'title':'NAB AWS data description','url':'https://github.com/numenta/NAB/blob/master/data/README.md'}, {'title':'Published anomaly windows','url':'https://github.com/numenta/NAB/blob/master/labels/combined_windows.json'}, {'title':'NAB benchmark paper','url':'https://arxiv.org/abs/1510.03336'}]}
    content=json.dumps(report,indent=2,allow_nan=False);(OUT/'results.json').write_text(content)
    (ROOT/'ui/public/assets/public-benchmark.json').write_text(content)
    print(f'Public benchmark complete: {report["elapsed_seconds"]:.1f}s',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--epochs',type=int,default=200);args=p.parse_args()
    if not 1<=args.epochs<=1000:p.error('Use 1–1000 epochs.')
    main(args.epochs)
