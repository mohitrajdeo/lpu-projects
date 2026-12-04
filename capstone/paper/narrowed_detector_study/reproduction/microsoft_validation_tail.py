from pathlib import Path
import hashlib,json,platform
import numpy as np,pandas as pd,sklearn
from sklearn.ensemble import IsolationForest
H=Path(__file__).resolve().parent; DATA=H/'datasets/microsoft_cloud_monitoring/data';OUT=H/'microsoft_validation_tail_results.json';P=H/'microsoft_validation_tail_PROTOCOL.md'
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
files=sorted(DATA.rglob('*.csv'));assert len(files)==60
names=['z_fixed','z_tail99','if_fixed','if_tail99','union_fixed','union_tail99']; rows=[];excluded=[]
def count(y,p):
 y=np.asarray(y,dtype=bool);p=np.asarray(p,dtype=bool)
 return {'tp':int((y&p).sum()),'fp':int((~y&p).sum()),'fn':int((y&~p).sum()),'tn':int((~y&~p).sum())}
def met(c):
 a,b,c1,d=(c[k] for k in ('tp','fp','fn','tn'))
 return {'precision_pct':100*a/(a+b) if a+b else None,'recall_pct':100*a/(a+c1) if a+c1 else None,'f1_pct':200*a/(2*a+b+c1) if 2*a+b+c1 else None,'fpr_pct':100*b/(b+d) if b+d else None}
def zscore(history,values):
 allv=pd.Series(np.r_[history[-30:],values]); mu=allv.rolling(30,min_periods=30).mean().shift(1).to_numpy()[30:];sd=allv.rolling(30,min_periods=30).std(ddof=1).shift(1).to_numpy()[30:];return np.abs((values-mu)/np.maximum(sd,1e-12))
for f in files:
 d=pd.read_csv(f);values=pd.to_numeric(d.Value,errors='coerce').to_numpy(dtype=float);labels=d.Label.fillna(0).to_numpy(dtype=int);cut=max(30,int(len(d)*.2)); mask=np.isfinite(values[:cut]);prefix=values[:cut][mask]; prefix_labels=labels[:cut][mask]; tm=np.isfinite(values[cut:]);test=values[cut:][tm];y=labels[cut:][tm]; name=f.relative_to(DATA).as_posix()
 if len(prefix)<50:excluded.append({'series':name,'reason':'fewer than 50 finite prefix values','prefix_points':len(prefix),'sha256':sha(f)});continue
 fc=int(len(prefix)*.8);fit=prefix[:fc];cal=prefix[fc:];assert len(fit)>=30 and len(cal)>0 and len(test)>0
 model=IsolationForest(n_estimators=100,contamination=.01,random_state=42,n_jobs=1).fit(fit.reshape(-1,1))
 zcal=zscore(fit,cal);zt=zscore(prefix,test);ical=-model.decision_function(cal.reshape(-1,1));it=-model.decision_function(test.reshape(-1,1));zq=float(np.quantile(zcal,.99));iq=float(np.quantile(ical,.99));zf=zt>4;zc=zt>zq;iff=it>0;ic=it>iq
 preds={'z_fixed':zf,'z_tail99':zc,'if_fixed':iff,'if_tail99':ic,'union_fixed':zf|iff,'union_tail99':zc|ic};counts={k:count(y,v) for k,v in preds.items()}
 rows.append({'series':name,'sha256':sha(f),'fit_points':len(fit),'calibration_points':len(cal),'test_points':len(test),'fit_positive_labels_posthoc':int((prefix_labels[:fc]==1).sum()),'calibration_positive_labels_posthoc':int((prefix_labels[fc:]==1).sum()),'thresholds':{'z_tail99':zq,'if_tail99':iq},'counts':counts})
 print(name,flush=True)
summary={}
for k in names:
 cc={m:sum(v['counts'][k][m] for v in rows) for m in ('tp','fp','fn','tn')};summary[k]={'counts':cc,'metrics':met(cc)}
out={'scope':'Exploratory within-prefix threshold sensitivity; component methods only; no test-label tuning.','status':'complete','protocol_sha256':sha(P),'script_sha256':sha(Path(__file__)),'source_revision':'6a07a53c2fac495fb6831811df4c980d6c04bd10','python':platform.python_version(),'numpy':np.__version__,'pandas':pd.__version__,'scikit_learn':sklearn.__version__,'n_series':len(rows),'excluded':excluded,'fit_positive_labels_posthoc':sum(x['fit_positive_labels_posthoc'] for x in rows),'calibration_positive_labels_posthoc':sum(x['calibration_positive_labels_posthoc'] for x in rows),'summary':summary,'per_series':rows,'command':'python reproduction/microsoft_validation_tail.py'}
OUT.write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8');print(json.dumps({'n':len(rows),'excluded':excluded,'summary':summary},indent=2),flush=True)
