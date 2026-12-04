from pathlib import Path
import argparse,hashlib,json,platform
import numpy as np,pandas as pd,sklearn
from sklearn.ensemble import IsolationForest
H=Path(__file__).resolve().parent; parser=argparse.ArgumentParser(); parser.add_argument('--data-root',type=Path,required=True); R=parser.parse_args().data_root.resolve(); P=H/'nab_validation_tail_PROTOCOL.md'; OUT=H/'nab_validation_tail_results.json';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
labels=json.loads((R/'combined_windows.json').read_text());files=sorted(R.glob('*.csv'));assert len(files)==17
names=['z_fixed','z_tail99','if_fixed','if_tail99','union_fixed','union_tail99'];rows=[]
def zs(history,values):
 a=pd.Series(np.r_[history[-30:],values]);mu=a.rolling(30,min_periods=30).mean().shift(1).to_numpy()[30:];sd=a.rolling(30,min_periods=30).std(ddof=1).shift(1).to_numpy()[30:];return np.abs((values-mu)/np.maximum(sd,1e-12))
for p in files:
 d=pd.read_csv(p);assert list(d.columns)==['timestamp','value'];t=pd.to_datetime(d.timestamp,utc=True);v=d.value.to_numpy(dtype=float);assert t.is_monotonic_increasing and np.isfinite(v).all();cut=int(.2*len(v));fitend=int(.8*cut);fit=v[:fitend];cal=v[fitend:cut];test=v[cut:];tt=t.iloc[cut:].reset_index(drop=True);assert len(fit)>=30 and len(cal)>0
 m=IsolationForest(n_estimators=100,contamination=.01,random_state=42,n_jobs=1).fit(fit.reshape(-1,1));zc=zs(fit,cal);zt=zs(v[:cut],test);ic=-m.decision_function(cal.reshape(-1,1));it=-m.decision_function(test.reshape(-1,1));qz=float(np.quantile(zc,.99));qi=float(np.quantile(ic,.99));zf=zt>4;ztail=zt>qz;ff=it>0;ftail=it>qi
 preds={'z_fixed':zf,'z_tail99':ztail,'if_fixed':ff,'if_tail99':ftail,'union_fixed':zf|ff,'union_tail99':ztail|ftail};ww=[(pd.to_datetime(a,utc=True),pd.to_datetime(b,utc=True)) for a,b in labels['realAWSCloudwatch/'+p.name]];mask=np.zeros(len(test),bool);eligible=[]
 for a,b in ww:
  w=((tt>=a)&(tt<=b)).to_numpy();mask|=w
  if a>t.iloc[cut-1] and b<=t.iloc[-1] and w.any():eligible.append(w)
 out={}
 for k,pr in preds.items():
  onset=pr&~np.r_[False,pr[:-1]];onset[0]=False
  out[k]={'any_window_hits':sum(bool((pr&w).any()) for w in eligible),'new_onset_window_hits':sum(bool((onset&w).any()) for w in eligible),'outside_window_alert_points':int((pr&~mask).sum())}
 rows.append({'series':p.name,'sha256':sha(p),'fit_points':len(fit),'calibration_points':len(cal),'test_points':len(test),'eligible_windows':len(eligible),'outside_window_points':int((~mask).sum()),'calibration_overlapping_windows':sum(a<=t.iloc[cut-1] and b>=t.iloc[fitend] for a,b in ww),'thresholds':{'z':qz,'if':qi},'metrics':out});print(p.name,flush=True)
summary={};den=sum(x['outside_window_points'] for x in rows)
for k in names:
 v={'any_window_hits':sum(x['metrics'][k]['any_window_hits'] for x in rows),'new_onset_window_hits':sum(x['metrics'][k]['new_onset_window_hits'] for x in rows),'outside_window_alert_points':sum(x['metrics'][k]['outside_window_alert_points'] for x in rows)}
 v['pooled_outside_window_alert_pct']=100*v['outside_window_alert_points']/den;v['macro_outside_window_alert_pct']=float(np.mean([100*x['metrics'][k]['outside_window_alert_points']/x['outside_window_points'] for x in rows if x['outside_window_points']]));summary[k]=v
comparison={}
for k in ('z','if','union'):
 counts=[x['metrics'][k+'_tail99']['outside_window_alert_points']-x['metrics'][k+'_fixed']['outside_window_alert_points'] for x in rows];comparison[k]={'less':sum(x<0 for x in counts),'more':sum(x>0 for x in counts),'equal':sum(x==0 for x in counts)}
out={'scope':'Post-hoc same-rule validation-tail sensitivity on 17 NAB AWS series. Outside-window activity is not an FPR or official NAB score.','status':'complete','source_commit':'ea702d75cc2258d9d7dd35ca8e5e2539d71f3140','protocol_sha256':sha(P),'script_sha256':sha(Path(__file__)),'labels_sha256':sha(R/'combined_windows.json'),'python':platform.python_version(),'numpy':np.__version__,'pandas':pd.__version__,'sklearn':sklearn.__version__,'totals':{'series':len(rows),'eligible_windows':sum(x['eligible_windows'] for x in rows),'outside_window_points':den,'calibration_overlapping_windows':sum(x['calibration_overlapping_windows'] for x in rows)},'summary':summary,'per_series_comparison':comparison,'per_series':rows,'command':'python reproduction/nab_validation_tail.py --data-root <nab_cloud_snapshot>'}
OUT.write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8');print(json.dumps({'totals':out['totals'],'summary':summary,'comparison':comparison},indent=2),flush=True)
