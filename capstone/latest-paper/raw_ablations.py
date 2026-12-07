"""Run: python3 raw_ablations.py /path/to/pinned/microsoft/data"""
import argparse, csv, hashlib, json, math
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.neural_network import MLPRegressor
from aggregation import compare

HERE=Path(__file__).resolve().parent
def produce(path, s):
    frame=pd.read_csv(path)
    values=pd.to_numeric(frame.Value,errors='coerce').to_numpy(dtype=float)
    labels=frame.Label.fillna(0).to_numpy(dtype=int)
    if not np.isin(labels,[0,1]).all():raise ValueError('Nonbinary labels')
    cutoff=max(30,int(.2*len(frame)))
    finite=np.flatnonzero(np.isfinite(values))
    v,y=values[finite],labels[finite]
    prefix=int((finite<cutoff).sum())
    fit_end=int(.8*prefix)
    z=pd.Series(v)
    mu=z.rolling(30).mean().shift();sd=z.rolling(30).std().shift()
    rolling=np.abs((v-mu.to_numpy())/np.maximum(sd.to_numpy(),1e-12))
    rows=[]
    for clean in [False,True]:
        fit_idx=np.arange(fit_end)
        if clean:fit_idx=fit_idx[y[fit_idx]==0]
        forest=IsolationForest(n_estimators=100,contamination=.01,random_state=42,n_jobs=1).fit(v[fit_idx,None])
        f=-forest.decision_function(v[:,None])
        def evaluate(design,cal,test):
            if clean:cal=cal[y[cal]==0]
            if not len(cal) or not len(test):raise ValueError('Empty split for '+s)
            def record(method,baseline,pred):
                neg=y[test]==0;pos=~neg
                rows.append(dict(series=s,design=design,clean=clean,method=method,
                    n=int(neg.sum()),a=int(baseline[neg].sum()),b=int(pred[neg].sum()),pos=int(pos.sum()),
                    tp_a=int(baseline[pos].sum()),tp_b=int(pred[pos].sum()),cal_n=len(cal)))
            fixed=(rolling[test]>4)|(f[test]>0)
            for method,q in [('q95',.95),('q99',.99),('q995',.995),('mad',None),('rank99',None)]:
                def threshold(vals):
                    if method=='mad':
                        m=np.median(vals);return m+3*1.4826*np.median(np.abs(vals-m))
                    if method=='rank99':
                        k=math.ceil((len(vals)+1)*.99)
                        return np.sort(vals)[k-1] if k<=len(vals) else np.inf
                    return np.quantile(vals,q)
                record(method,fixed,(rolling[test]>threshold(rolling[cal]))|(f[test]>threshold(f[cal])))
            if design=='original' and not clean:
                # Nonlinear lag-window autoencoder. All training windows end before calibration.
                w=12;windows=np.lib.stride_tricks.sliding_window_view(v,w)
                train=windows[:fit_end-w+1];center=train.mean(0);scale=np.maximum(train.std(0),1e-8)
                x=(windows-center)/scale
                net=MLPRegressor(hidden_layer_sizes=(4,),activation='tanh',max_iter=300,random_state=42)
                net.fit(x[:len(train)],x[:len(train)])
                scores=np.r_[np.full(w-1,np.nan),((x-net.predict(x))**2).mean(axis=1)]
                base=scores[test]>np.quantile(scores[w-1:fit_end],.99)
                record('autoencoder_q99',base,scores[test]>np.quantile(scores[cal],.99))
                rows[-1]['training_iterations']=net.n_iter_
        evaluate('original',np.arange(fit_end,prefix),np.arange(prefix,len(v)))
        test=finite>=int(.60*len(frame))
        for pct in [5,10,20,40]:
            cal=(finite>=int((60-pct)*len(frame)/100))&~test
            evaluate('window_'+str(pct),np.flatnonzero(cal),np.flatnonzero(test))
    return rows
def main():
    parser=argparse.ArgumentParser();parser.add_argument('data',type=Path);args=parser.parse_args()
    original=json.loads((HERE/'evidence/microsoft_validation_tail_results.json').read_text())
    rows=[]
    for s in original['per_series']:
        path=args.data/s['series']
        if hashlib.sha256(path.read_bytes()).hexdigest()!=s['sha256']:raise ValueError('Snapshot mismatch: '+str(path))
        rows.extend(produce(path,s['series']))
    # Require identical exposure in the original design; flag software-related prediction differences.
    reference={s['series']:s['counts'] for s in original['per_series']}
    differences=0
    for r in rows:
        if (r['design'],r['clean'],r['method'])==('original',False,'q99'):
            a,b=(reference[r['series']][k] for k in ('union_fixed','union_tail99'))
            assert r['n']==a['tn']+a['fp'] and r['pos']==a['tp']+a['fn']
            differences+=int((r['a'],r['b'],r['tp_a'],r['tp_b'])!=(a['fp'],b['fp'],a['tp'],b['tp']))
    groups={}
    for r in rows:
        key=(r['design'],r['clean'],r['method'])
        groups.setdefault(key,[]).append(r)
    report={}
    for key,rs in groups.items():
        v=compare([(r['series'],r['n'],r['a'],r['b']) for r in rs])
        v['recall_change_pp']=100*sum(r['tp_b']-r['tp_a'] for r in rs)/sum(r['pos'] for r in rs)
        report[str(key)]=v
    for design in ['original']+['window_'+str(n) for n in (5,10,20,40)]:
        dirty=groups[(design,False,'q99')];clean=groups[(design,True,'q99')]
        assert [(r['series'],r['n']) for r in dirty]==[(r['series'],r['n']) for r in clean]
        report[design+' calibrated clean minus contaminated']=compare([(a['series'],a['n'],a['b'],b['b']) for a,b in zip(dirty,clean)])
    with (HERE/'raw_results.csv').open('w',newline='') as fp:
        writer=csv.DictWriter(fp,fieldnames=list(rows[0])+['training_iterations']);writer.writeheader();writer.writerows(rows)
    (HERE/'raw_summary.json').write_text(json.dumps(dict(historical_count_mismatches=differences,groups=report),indent=2))
    fractions=[groups[('window_'+str(p),False,'q99')] for p in [5,10,20,40]]
    coords=' '.join(f'({p},{100*sum(r["b"]>r["a"] for r in g)/len(g):.6f})' for p,g in zip([5,10,20,40],fractions))
    (HERE/'window_curve.tex').write_text(r'\begin{tikzpicture}\begin{axis}[xlabel={Calibration window (\% of series)},ylabel={Series with higher FPR (\%)},ymin=0,ymax=100]\addplot coordinates {'+coords+r'};\end{axis}\end{tikzpicture}')
if __name__=='__main__':main()
