from pathlib import Path
import argparse, json, platform, sys
import numpy as np
import sklearn
from sklearn.ensemble import IsolationForest
from smd_multivariate_external_eval import load_matrix, rolling_z_max, sha256

H=Path(__file__).resolve().parent
parser=argparse.ArgumentParser()
parser.add_argument('--data-root', required=True, type=Path)
root=parser.parse_args().data_root.resolve()
original=H/'smd_multivariate_external_eval_results.json'
old=json.loads(original.read_text(encoding='utf-8'))
protocol=H/'smd_union_posthoc_PROTOCOL.md'
per={}; hashes={}; sums=np.zeros(4,dtype=np.int64)

def counts(y,p):
    y=y.astype(bool); p=p.astype(bool)
    return {'tp':int((y&p).sum()),'fp':int((~y&p).sum()),'fn':int((y&~p).sum()),'tn':int((~y&~p).sum())}
def measures(c):
    tp,fp,fn,tn=(c[x] for x in ('tp','fp','fn','tn'))
    return {'precision_pct':100*tp/(tp+fp) if tp+fp else 0.,'recall_pct':100*tp/(tp+fn) if tp+fn else 0.,'f1_pct':200*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.,'fpr_pct':100*fp/(fp+tn) if fp+tn else 0.}
for m in sorted(old['per_machine']):
    paths={part:root/part/(m+'.txt') for part in ('train','test','test_label')}
    for part,p in paths.items():
        h=sha256(p); hashes[f'{part}/{p.name}']=h
        if h != old['provenance']['source_file_sha256'][f'{part}/{p.name}']: raise ValueError(f'data mismatch {p}')
    train=load_matrix(paths['train']); test=load_matrix(paths['test']); y=load_matrix(paths['test_label'],labels=True)
    fit=train[:int(len(train)*.8)]; mean=fit.mean(axis=0); std=fit.std(axis=0,ddof=1); std[~np.isfinite(std)|(std<=1e-12)]=1.
    forest=IsolationForest(n_estimators=100,contamination=.01,random_state=42,n_jobs=-1).fit((fit-mean)/std)
    fpred=forest.predict((test-mean)/std)==-1
    zpred=rolling_z_max(train,test)>4
    for name,p in [('multivariate_iforest_c0.01',fpred),('prior_rolling_z4_or',zpred)]:
        c=counts(y,p); expected=old['per_machine'][m]['metrics'][name]
        if any(c[k]!=expected[k] for k in c): raise ValueError(f'baseline mismatch {m} {name} {c}')
    c=counts(y,zpred|fpred); sums += np.array([c[k] for k in ('tp','fp','fn','tn')]); per[m]={'counts':c,'metrics':measures(c)}
    print(m, flush=True)
c=dict(zip(('tp','fp','fn','tn'),map(int,sums)))
macro={k:{'mean':float(np.mean([v['metrics'][k] for v in per.values()])), 'sample_sd':float(np.std([v['metrics'][k] for v in per.values()],ddof=1))} for k in measures(c)}
result={'scope':'Post-hoc component union; 38-channel rolling-z plus multivariate Isolation Forest. Not the full hybrid or a transfer test.','protocol_sha256':sha256(protocol),'analysis_sha256':sha256(Path(__file__)),'baseline_artifact_sha256':sha256(original),'dataset_hashes':hashes,'python':platform.python_version(),'numpy':np.__version__,'scikit_learn':sklearn.__version__,'baseline_confusion_counts_matched_all_machines':True,'machines':len(per),'pooled':{'counts':c,'metrics':measures(c)},'macro':macro,'per_machine':per,'command':'python reproduction/smd_union_posthoc.py --data-root <ServerMachineDataset>'}
(H/'smd_union_posthoc_results.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result['pooled'],indent=2),flush=True)
