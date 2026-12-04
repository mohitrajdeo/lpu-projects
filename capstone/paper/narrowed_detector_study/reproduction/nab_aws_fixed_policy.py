from pathlib import Path
import argparse,hashlib,json,platform
import numpy as np,pandas as pd,sklearn
from microsoft_cloud_monitoring_external_eval import detectors
H=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('--data-root',type=Path,required=True);a=p.parse_args();root=a.data_root.resolve()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
files=sorted(root.glob('*.csv')); assert len(files)==17
windows=json.loads((root/'combined_windows.json').read_text(encoding='utf-8'))
per={}; allnames=None
for f in files:
 df=pd.read_csv(f); assert list(df.columns)==['timestamp','value']; t=pd.to_datetime(df.timestamp,utc=True);v=df.value.to_numpy(dtype=float)
 assert np.isfinite(v).all() and t.is_monotonic_increasing
 n=int(len(df)*.2); assert n>=30 and n<len(df); test_t=t.iloc[n:].reset_index(drop=True); preds=detectors(v[:n],v[n:]); names=list(preds); allnames=names
 raw=windows['realAWSCloudwatch/'+f.name]; ww=[(pd.to_datetime(x,utc=True),pd.to_datetime(y,utc=True)) for x,y in raw]
 mask=np.zeros(len(test_t),dtype=bool); eligible=[]
 for start,end in ww:
  w=(test_t>=start)&(test_t<=end); mask |= w.to_numpy()
  if start>t.iloc[n-1] and end<=t.iloc[-1] and w.any(): eligible.append(w.to_numpy())
 outcome={}
 for name,pr in preds.items():
  onset=pr & ~np.r_[False,pr[:-1]]; onset[0]=False
  outcome[name]={'windows_hit_any':sum(bool(np.any(pr&w)) for w in eligible),'windows_hit_new_onset':sum(bool(np.any(onset&w)) for w in eligible),'outside_window_alert_points':int(np.sum(pr&~mask)),'alert_points':int(pr.sum())}
 per[f.name]={'source_sha256':sha(f),'rows':len(df),'duplicate_timestamp_rows':int(t.duplicated().sum()),'fit_rows':n,'test_rows':len(test_t),'eligible_windows':len(eligible),'windows_overlapping_fit':sum(start<=t.iloc[n-1] and end>=t.iloc[0] for start,end in ww),'outside_window_test_rows':int((~mask).sum()),'metrics':outcome}
 print(f.name,len(eligible),flush=True)
total={'eligible_windows':sum(x['eligible_windows'] for x in per.values()),'test_rows':sum(x['test_rows'] for x in per.values()),'outside_window_test_rows':sum(x['outside_window_test_rows'] for x in per.values()),'windows_overlapping_fit':sum(x['windows_overlapping_fit'] for x in per.values())}
summary={}
for name in allnames:
 sums={k:sum(x['metrics'][name][k] for x in per.values()) for k in ('windows_hit_any','windows_hit_new_onset','outside_window_alert_points','alert_points')}
 sums['outside_window_alert_point_share_pct']=100*sums['outside_window_alert_points']/total['outside_window_test_rows']
 summary[name]=sums
out={'status':'complete','scope':'Exploratory fixed univariate component comparison; NAB windows and outside-window activity are not official NAB scores or operational FPR.','source_commit':'ea702d75cc2258d9d7dd35ca8e5e2539d71f3140','protocol_sha256':sha(H/'nab_aws_fixed_policy_PROTOCOL.md'),'script_sha256':sha(Path(__file__)),'detector_sha256':sha(H/'microsoft_cloud_monitoring_external_eval.py'),'labels_sha256':sha(root/'combined_windows.json'),'python':platform.python_version(),'numpy':np.__version__,'pandas':pd.__version__,'sklearn':sklearn.__version__,'totals':total,'summary':summary,'per_series':per,'command':'python reproduction/nab_aws_fixed_policy.py --data-root <nab_cloud_snapshot>'}
(H/'nab_aws_fixed_policy_results.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8');print(json.dumps({'totals':total,'summary':summary},indent=2),flush=True)
