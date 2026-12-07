"""Run with Python 3.8+ from any directory. No packages or network needed."""
from pathlib import Path
from collections import defaultdict
from statistics import median, mean
from math import sqrt
import json, csv
from aggregation import compare
here=Path(__file__).resolve().parent
def read(name):
    return json.loads((here/'evidence'/(name+'_results.json')).read_text())
def dump_csv(name,rows):
    with (here/name).open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0]);writer.writeheader();writer.writerows(rows)
def ranks(v):
    order=sorted(range(len(v)),key=v.__getitem__); r=[0]*len(v); i=0
    while i<len(v):
        j=i+1
        while j<len(v) and v[order[j]]==v[order[i]]:j+=1
        for idx in order[i:j]:r[idx]=(i+j-1)/2
        i=j
    return r
def rho(x,y):
    a,b=ranks(x),ranks(y);aa=mean(a);bb=mean(b)
    return sum((i-aa)*(j-bb) for i,j in zip(a,b))/sqrt(sum((i-aa)**2 for i in a)*sum((j-bb)**2 for j in b))
def paired(name,a,b):
    n=a['fp']+a['tn']
    if n!=b['fp']+b['tn'] or a['tp']+a['fn']!=b['tp']+b['fn']:raise ValueError(name)
    return name,n,a['fp'],b['fp']
ms=read('microsoft_validation_tail')['per_series']; details=[]; comparisons={}
for fam in ['union','z','if']:
    comparisons['ms_'+fam]=compare([paired(s['series'],s['counts'][fam+'_fixed'],s['counts'][fam+'_tail99']) for s in ms])
for s in ms:
    c=s['counts'];name,n,a,b=paired(s['series'],c['union_fixed'],c['union_tail99'])
    dz=s['thresholds']['z_tail99']-4;df=s['thresholds']['if_tail99']
    group='both no higher' if max(dz,df)<=0 else ('both no lower' if min(dz,df)>=0 else 'opposite directions')
    assert not ((group=='both no higher' and b<a) or (group=='both no lower' and b>a))
    details.append(dict(series=name,domain=name.split('/')[0],negative=n,fixed_fp=a,cal_fp=b,change_fp=b-a,delta=100*(b-a)/n,
        suffix_length=s['test_points'],prevalence=(s['test_points']-n)/s['test_points'],cal_length=s['calibration_points'],
        cal_contamination=s['calibration_positive_labels_posthoc']/s['calibration_points'],threshold_group=group,
        delta_if=c['if_tail99']['fp']-c['if_fixed']['fp'],delta_z_only=(b-a)-(c['if_tail99']['fp']-c['if_fixed']['fp'])))
def grouped(key):
    subsets=defaultdict(list)
    for r in details:subsets[r[key]].append(r)
    return [{key:k,'n':len(rs),'up':sum(r['delta']>0 for r in rs),'down':sum(r['delta']<0 for r in rs),'same':sum(r['delta']==0 for r in rs),'median':median(r['delta'] for r in rs),'net_fp':sum(r['change_fp'] for r in rs)} for k,rs in sorted(subsets.items())]
nab=read('nab_validation_tail')['per_series']
comparisons['nab_union']=compare([(s['series'],s['outside_window_points'],s['metrics']['union_fixed']['outside_window_alert_points'],s['metrics']['union_tail99']['outside_window_alert_points']) for s in nab])
smd=read('smd_multivariate_external_eval')['per_machine']
comparisons['smd_if_to_pca']=compare([paired(name,s['metrics']['multivariate_iforest_c0.01'],s['metrics']['pca_reconstruction_q99']) for name,s in smd.items()])
summary=dict(comparisons=comparisons,threshold_groups=grouped('threshold_group'),domains=grouped('domain'),
    spearman={key:rho([r[key] for r in details],[r['delta'] for r in details]) for key in ['suffix_length','prevalence','cal_length','cal_contamination']},
    delta_if=sum(r['delta_if'] for r in details),delta_z_only=sum(r['delta_z_only'] for r in details))
dump_csv('series.csv',sorted(details,key=lambda r:r['delta']))
(here/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))
dump_csv('domains.csv',summary['domains'])
dump_csv('threshold_groups.csv',summary['threshold_groups'])
control=sorted(details,key=lambda r:r['delta'])
coords=[' '.join(f"({i},{r[key]/scale:.6f})" for i,r in enumerate(control,1)) for key,scale in [('delta',1),('negative',1000)]]
tex=(here/'main.tex').read_text()
for plot in coords:
    if plot not in tex:
        raise AssertionError('Manuscript figure differs from archived counts')
print('Both embedded series in Figure 1 match the recomputed coordinates.')
