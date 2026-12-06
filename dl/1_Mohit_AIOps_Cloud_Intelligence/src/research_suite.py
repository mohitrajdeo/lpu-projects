"""Research extension: independent neural baselines, four-way splits and seed stability.

Runs without modifying the classroom v3 models. All faults are controlled; source
CSV reference health is assumed. Order changes on the unlabelled CSV are stress
probes, NOT labelled incidents. Generated dynamics provide known synthetic context.
"""
import argparse
import copy
import json
import math
import platform
import sklearn
import joblib
from pathlib import Path
import time
import numpy as np
import pandas as pd
import torch
from torch import nn
from sklearn.ensemble import IsolationForest
from sklearn.metrics import roc_auc_score,roc_curve,precision_recall_curve
from sklearn.svm import OneClassSVM
from temporal_models import TCNForecaster
from experiment import load_dataset, reference_bounds, contiguous_windows, file_hash
from train_models import metrics

ROOT=Path(__file__).resolve().parents[1]
METHODS={'gru_forecaster':'GRU next-step predictor','static_autoencoder':'Independent static autoencoder',
         'isolation_forest':'Isolation Forest','persistence':'Previous-reading predictor',
         'tcn_forecaster':'Causal dilated TCN predictor','one_class_svm':'RBF One-Class SVM',
         'score_fusion':'Validation-scaled score fusion'}

class GRUForecaster(nn.Module):
    """Causal prediction: only x[:t] can inform the prediction for x[t]."""
    def __init__(self):
        super().__init__()
        self.recurrent=nn.GRU(4,16,batch_first=True)
        self.output=nn.Linear(16,4)
    def forward(self,x):
        hidden,_=self.recurrent(x)
        return self.output(hidden)

class StaticAutoencoder(nn.Module):
    """Separately trained 4→16→2→16→4 network; no temporal information."""
    def __init__(self):
        super().__init__()
        self.network=nn.Sequential(nn.Linear(4,16),nn.ReLU(),nn.Linear(16,2),
                                   nn.Linear(2,16),nn.ReLU(),nn.Linear(16,4))
    def forward(self,x):return self.network(x)

def generate_dynamics(rows=6000,seed=31415):
    """Explicitly synthetic stable, coupled autoregression; no production provenance."""
    rng=np.random.default_rng(seed)
    transition=np.array([[.88,.07,0,0],[.14,.72,.04,0],[0,.15,.68,.04],[.07,0,.12,.72]])
    states=np.zeros((rows+200,4))
    for i in range(1,len(states)):
        states[i]=transition@states[i-1]+rng.normal(0,.23,4)
    raw=np.array([40,50,35,150])+states[200:]*np.array([7,6,9,20])
    return raw.astype(np.float32)

def partition(values,timestamps,filtered):
    n=len(values);cuts=[0,int(n*.6),int(n*.75),int(n*.85),n]
    bounds=reference_bounds(values[:cuts[1]]) if filtered else None
    parts,info={},{}
    for i,name in enumerate(('train','validation','calibration','test')):
        a,b=cuts[i:i+2]
        parts[name],starts=contiguous_windows(values[a:b],timestamps.iloc[a:b],bounds,
                                             stride=4 if name=='train' else 12)
        if len(starts)<8:raise ValueError(f'Not enough {name} windows: {len(starts)}')
        info[name]={'row_start':a,'row_end_exclusive':b,'reference_windows':len(starts)}
    # Training observations alone determine the normalizer for all methods.
    points=parts['train'].reshape(-1,4)
    mean=points.mean(axis=0);scale=np.maximum(points.std(axis=0),1e-3)
    return parts,info,mean,scale

def reorder_tail(window):
    """Preserve every multivariate point; alternate low/high CPU in the final six."""
    out=window.copy();tail=window[6:]
    order=np.argsort(tail[:,0],kind='stable')
    zigzag=np.array([order[0],order[-1],order[1],order[-2],order[2],order[-3]])
    out[6:]=tail[zigzag]
    return out

def benchmark(reference,scale,include_order):
    windows=[];labels=[];records=[]
    for group,base in enumerate(reference):
        variants=[('reference',1.,base.copy())]
        for strength in (.5,1.):
            ramp=np.linspace(.1,1.,6)*strength
            w=base.copy();w[6:,0]+=4*scale[0]*strength;w[:,:2]=np.clip(w[:,:2],0,100)
            variants.append(('cpu_spike',strength,w))
            w=base.copy();w[6:,1]+=4*scale[1]*ramp;w[:,:2]=np.clip(w[:,:2],0,100)
            variants.append(('memory_drift',strength,w))
        if include_order:variants.append(('temporal_reorder',1.,reorder_tail(base)))
        for scenario,strength,w in variants:
            windows.append(w);labels.append(int(scenario!='reference'))
            records.append({'group':group,'scenario':scenario,'strength':strength})
    return np.asarray(windows),np.asarray(labels),records

def rank_threshold(scores,alpha=.1):
    """Finite-sample calibration rank; no guarantee under temporal dependence."""
    rank=math.ceil((len(scores)+1)*(1-alpha))
    if rank>len(scores):raise ValueError('Too few calibration windows for chosen alpha.')
    return float(np.sort(scores)[rank-1])

def neural_scores(model,windows,temporal):
    scores=[]
    with torch.inference_mode():
        for batch in torch.tensor(windows,dtype=torch.float32).split(256):
            prediction=model(batch[:,:-1] if temporal else batch)
            target=batch[:,1:] if temporal else batch
            scores.extend(((prediction-target)**2).mean(dim=(1,2)).tolist())
    return np.asarray(scores)

def fit_network(model,train,validation,temporal,epochs,seed):
    torch.manual_seed(seed)
    optimizer=torch.optim.AdamW(model.parameters(),lr=.003,weight_decay=1e-4)
    x=torch.tensor(train,dtype=torch.float32)
    generator=torch.Generator().manual_seed(seed)
    best=None;best_loss=float('inf');stale=0;history=[]
    for epoch in range(epochs):
        model.train();total=0.
        for indices in torch.randperm(len(x),generator=generator).split(128):
            batch=x[indices]
            optimizer.zero_grad()
            prediction=model(batch[:,:-1] if temporal else batch)
            target=batch[:,1:] if temporal else batch
            loss=((prediction-target)**2).mean();loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(),1.)
            optimizer.step();total+=loss.item()*len(batch)
        model.eval();val=float(neural_scores(model,validation,temporal).mean())
        history.append({'epoch':epoch+1,'train_mse':total/len(x),'validation_mse':val})
        if val<best_loss-1e-6:
            best_loss=val;best=copy.deepcopy(model.state_dict());stale=0
        else:stale+=1
        if stale>=15:break
    model.load_state_dict(best);model.eval()
    return history

def cluster_intervals(labels,scores,threshold,records,repeats=400):
    """Bootstrap whole reference families, keeping correlated variants together."""
    group=np.array([r['group'] for r in records]);pred=scores>threshold
    counts=[]
    for g in np.unique(group):
        y=labels[group==g];p=pred[group==g]
        counts.append([np.sum((y==0)&~p),np.sum((y==0)&p),np.sum((y==1)&~p),np.sum((y==1)&p)])
    counts=np.asarray(counts);rng=np.random.default_rng(8102)
    totals=counts[rng.integers(0,len(counts),(repeats,len(counts)))].sum(axis=1)
    tn,fp,fn,tp=totals.T
    f1=2*tp/np.maximum(1,2*tp+fp+fn)
    balanced=.5*(tp/np.maximum(1,tp+fn)+tn/np.maximum(1,tn+fp))
    return {'f1':np.quantile(f1,[.025,.975]).tolist(),
            'balanced_accuracy':np.quantile(balanced,[.025,.975]).tolist(),
            'method':'400 source-window-cluster bootstrap resamples; conditional, descriptive intervals. Adjacent windows can remain dependent.'}

def run_dataset(name,values,timestamps,filtered,seeds,epochs,out):
    parts,split,mean,scale=partition(values,timestamps,filtered)
    normalized={k:(v-mean)/scale for k,v in parts.items()}
    raw,labels,records=benchmark(parts['test'],scale,include_order=not filtered)
    x=(raw-mean)/scale
    runs=[]
    for seed in seeds:
        print(f'{name}: training seed {seed}',flush=True)
        torch.manual_seed(seed);np.random.seed(seed)
        gru=GRUForecaster()
        gru_history=fit_network(gru,normalized['train'],normalized['validation'],True,epochs,seed)
        torch.manual_seed(seed+101)
        static=StaticAutoencoder()
        static_history=fit_network(static,normalized['train'],normalized['validation'],False,epochs,seed+101)
        torch.manual_seed(seed+202)
        tcn=TCNForecaster()
        tcn_history=fit_network(tcn,normalized['train'],normalized['validation'],True,epochs,seed+202)
        forest=IsolationForest(n_estimators=150,random_state=seed,contamination='auto')
        forest.fit(normalized['train'].reshape(-1,4))
        svm_points=normalized['train'].reshape(-1,4)
        # Deterministic train-only budget keeps kernel fitting practical on CPU.
        svm_points=svm_points[np.linspace(0,len(svm_points)-1,min(2000,len(svm_points)),dtype=int)]
        svm=OneClassSVM(kernel='rbf',nu=.05,gamma='scale').fit(svm_points)
        def svm_score(w):return (-svm.score_samples(w.reshape(-1,4))).reshape(len(w),12).mean(axis=1)
        def forest_score(w):return (-forest.score_samples(w.reshape(-1,4))).reshape(len(w),12).mean(axis=1)
        scorers={'gru_forecaster':lambda w:neural_scores(gru,w,True),
                 'static_autoencoder':lambda w:neural_scores(static,w,False),
                 'isolation_forest':forest_score,
                 'persistence':lambda w:((w[:,1:]-w[:,:-1])**2).mean(axis=(1,2)),
                 'tcn_forecaster':lambda w:neural_scores(tcn,w,True),'one_class_svm':svm_score}
        fusion_keys=['gru_forecaster','tcn_forecaster','isolation_forest','one_class_svm']
        fusion_scaling={}
        for key in fusion_keys:
            validation_scores=scorers[key](normalized['validation'])
            center=float(np.median(validation_scores))
            width=max(float(np.quantile(validation_scores,.9)-center),1e-8)
            fusion_scaling[key]={'center':center,'width':width}
        def fused_score(w):
            evidence=[np.maximum(0,(scorers[key](w)-fusion_scaling[key]['center'])/fusion_scaling[key]['width']) for key in fusion_keys]
            return np.median(np.stack(evidence),axis=0)
        scorers['score_fusion']=fused_score
        results={};saved_scores={}
        original=(parts['test']-mean)/scale
        reordered=(np.array([reorder_tail(w) for w in parts['test']])-mean)/scale
        for key,scorer in scorers.items():
            threshold=rank_threshold(scorer(normalized['calibration']))
            scores=scorer(x);result=metrics(labels,scores,threshold)
            fpr,tpr,_=roc_curve(labels,scores)
            precision,recall,_=precision_recall_curve(labels,scores)
            result['curves']={'roc':{'fpr':fpr.tolist(),'tpr':tpr.tolist()},'precision_recall':{'recall':recall.tolist(),'precision':precision.tolist()},
                              'note':'Descriptive test-set curves; not used to select thresholds or model weights.'}
            result['cluster_interval_95']=cluster_intervals(labels,scores,threshold,records)
            result['per_scenario_recall']={s:float(np.mean(scores[[r['scenario']==s for r in records]]>threshold)) for s in sorted({r['scenario'] for r in records}-{'reference'})}
            normal_scores=scorer(original);order_scores=scorer(reordered)
            result['order_probe']={'mean_original_score':float(normal_scores.mean()),
                'mean_reordered_score':float(order_scores.mean()),
                'maximum_absolute_score_change':float(np.abs(normal_scores-order_scores).max()),
                'interpretation':'Controlled synthetic dynamics violation' if not filtered else 'Unlabelled order-sensitivity stress probe; no anomaly labels or accuracy claim'}
            results[key]=result;saved_scores[key]=scores.tolist()
        example_index=next((i for i,r in enumerate(records) if r['scenario']=='temporal_reorder'),
                           next(i for i,r in enumerate(records) if r['scenario']=='memory_drift'))
        with torch.inference_mode():
            example=torch.tensor(x[example_index:example_index+1],dtype=torch.float32)
            prediction=gru(example[:,:-1]).squeeze(0).numpy()*scale+mean
        run={'seed':seed,'evaluation':results,'learning_curves':{'gru_forecaster':gru_history,'static_autoencoder':static_history,'tcn_forecaster':tcn_history},
             'parameter_counts':{'gru_forecaster':sum(p.numel() for p in gru.parameters()),'static_autoencoder':sum(p.numel() for p in static.parameters()),'tcn_forecaster':sum(p.numel() for p in tcn.parameters())},
             'example':{'scenario':records[example_index]['scenario'],'actual':raw[example_index].tolist(),
                        'next_step_predictions':prediction.tolist(),'onset_index':6,
                        'note':'Saved inference from this exact checkpoint; predictions for samples 2–12 use only preceding inputs.'}}
        runs.append(run)
        model_dir=out/'checkpoints';model_dir.mkdir(exist_ok=True)
        joblib.dump({'isolation_forest':forest,'one_class_svm':svm},model_dir/f'{name}-seed-{seed}-ml.joblib')
        torch.save({'gru_state_dict':gru.state_dict(),'static_state_dict':static.state_dict(),'tcn_state_dict':tcn.state_dict(),
                    'fusion_scaling':fusion_scaling,'svm_training_points':len(svm_points),
                    'mean':mean.tolist(),'scale':scale.tolist(),'seed':seed,
                    'thresholds':{k:r['threshold'] for k,r in results.items()}},model_dir/f'{name}-seed-{seed}.pt')
        (out/f'{name}-seed-{seed}-predictions.json').write_text(json.dumps({'labels':labels.tolist(),'records':records,'scores':saved_scores},indent=2))
    summary={}
    for method in METHODS:
        summary[method]={}
        for metric in ('f1','recall','precision','balanced_accuracy','reference_false_positive_rate','roc_auc'):
            observations=[r['evaluation'][method][metric] for r in runs]
            summary[method][metric]={'mean':float(np.mean(observations)),'std_across_seeds':float(np.std(observations,ddof=1)) if len(observations)>1 else 0.}
    return {'name':name,'data_kind':'Unlabelled educational CSV with controlled amplitude injections' if filtered else 'Explicitly generated coupled-autoregressive telemetry with controlled contextual and amplitude faults',
            'rows':len(values),'split':split,'normalizer':{'train_mean':mean.tolist(),'train_std':scale.tolist()},
            'benchmark_windows':len(labels),'reference_groups':len(parts['test']),
            'class_counts':{'reference':int((labels==0).sum()),'fault':int(labels.sum())},
            'labelled_scenarios':sorted({r['scenario'] for r in records}),
            'runs':runs,'summary':summary}

def main(seeds=(7,42,2026),epochs=100,output_dir=None):
    torch.set_num_threads(1);torch.use_deterministic_algorithms(True)
    out=Path(output_dir) if output_dir else ROOT/'research';out.mkdir(parents=True,exist_ok=True)
    csv_path=ROOT/'data/telemetry_dataset.csv'
    _,times,values=load_dataset(csv_path)
    synthetic=generate_dynamics()
    synthetic_times=pd.Series(pd.date_range('2026-01-01',periods=len(synthetic),freq='5min'))
    generated=pd.DataFrame(synthetic,columns=['cpu_usage_pct','memory_usage_pct','socket_latency_ms','active_sockets'])
    generated.insert(0,'timestamp',synthetic_times)
    generated.to_csv(out/'controlled_dynamics.csv',index=False)
    datasets=[run_dataset('csv_reference',values,times,True,seeds,epochs,out),
              run_dataset('controlled_dynamics',synthetic,synthetic_times,False,seeds,epochs,out)]
    report={'schema_version':1,'title':'Independent baselines and temporal-context research extension',
            'methods':METHODS,'seeds':list(seeds),'epoch_budget':epochs,'datasets':datasets,
            'versions':{'python':platform.python_version(),'torch':str(torch.__version__),'numpy':np.__version__,'sklearn':sklearn.__version__},
            'protocol':{'split':'60% training / 15% model validation / 10% threshold calibration / 15% final test',
              'normalization':'Training-only mean and standard deviation; shared across all methods.',
              'calibration':'Finite-sample rank ceil((n+1)*0.9), calibrated on a separate partition; nominal 10% alert budget.',
              'ensemble':'Median of nonnegative validation-scaled excess scores from GRU, TCN, IF and SVM; fixed fusion, no test-label training or probability interpretation.',
              'svm':'RBF kernel, nu=0.05, gamma=scale; deterministic maximum 2000 training points; nu is not the calibrated alert rate.',
              'model_selection':'Minimum validation MSE, patience 15, AdamW lr=0.003, weight decay=0.0001, gradient clipping=1.',
              'order_probe':'Reorder the last six whole multivariate points, preserving exactly the full-window point multiset. Static mean-score methods must be invariant.',
              'seed_interpretation':'Different initialization/training-order seeds on the SAME dataset and split, not independent datasets.',
              'interval_interpretation':'Source-family cluster bootstrap describes test-sample uncertainty within each fitted run; not a population guarantee.',
              'synthetic_generator_seed':31415,'csv_sha256':file_hash(csv_path),
              'generated_csv_sha256':file_hash(out/'controlled_dynamics.csv')},
            'limitations':['No independently sourced labelled production dataset is available.',
                'Order changes in the original unlabelled CSV are stress probes, not verified faults.',
                'The contextual benchmark uses synthetic dynamics designed to have temporal dependence.',
                'Calibration ranks do not provide a distribution-free guarantee under temporal dependence or distribution shift.',
                'Variants share source windows. Adjacent source windows can remain correlated even with cluster bootstrap.',
                f'{len(seeds)} seeds measure training stability on one split; they do not establish cross-dataset generalization.',
                'Neural predictors have different parameter counts. Comparisons are task baselines, not capacity-matched ablations.',
                'Fixed score fusion is a heuristic and can perform worse than its components; model agreement is not probability.',
                'All experiment examples are saved model outputs; the research tab does not run new inference in the browser.']}
    (out/'results.json').write_text(json.dumps(report,indent=2))
    if output_dir is None:
        for assets in (ROOT/'ui/dist/assets',ROOT/'ui/public/assets'):
            assets.mkdir(parents=True,exist_ok=True)
            (assets/'research-results.json').write_text(json.dumps(report))
    print('Research complete. Results: research/results.json',flush=True)
    for d in datasets:
        print(d['name'],{k:round(v['balanced_accuracy']['mean'],3) for k,v in d['summary'].items()},flush=True)
    return report

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--epochs',type=int,default=100)
    parser.add_argument('--seeds',type=int,nargs='+',default=[7,42,2026]);parser.add_argument('--output-dir')
    args=parser.parse_args()
    if args.epochs<1 or len(set(args.seeds))!=len(args.seeds) or any(s<0 or s>2147483647 for s in args.seeds):parser.error('Use positive epochs and unique seeds.')
    main(tuple(args.seeds),args.epochs,args.output_dir)
