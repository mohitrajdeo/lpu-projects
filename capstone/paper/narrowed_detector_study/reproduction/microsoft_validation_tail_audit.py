from pathlib import Path
import json,hashlib
import numpy as np
H=Path(__file__).resolve().parent;P=H/'microsoft_validation_tail_results.json';d=json.loads(P.read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();assert d['status']=='complete'
out={}
for prefix in ('z','if','union'):
 a=prefix+'_fixed';b=prefix+'_tail99';fa=[];fb=[];less=more=equal=0
 for row in d['per_series']:
  x=row['counts'][a];y=row['counts'][b];den=x['fp']+x['tn'];assert den==y['fp']+y['tn'] and den>0
  fa.append(100*x['fp']/den);fb.append(100*y['fp']/den)
  less+=y['fp']<x['fp'];more+=y['fp']>x['fp'];equal+=y['fp']==x['fp']
 out[prefix]={'fixed_macro_fpr_pct':float(np.mean(fa)),'calibrated_macro_fpr_pct':float(np.mean(fb)),'fixed_median_fpr_pct':float(np.median(fa)),'calibrated_median_fpr_pct':float(np.median(fb)),'series_with_fewer_fp_ticks':int(less),'series_with_more_fp_ticks':int(more),'series_with_equal_fp_ticks':int(equal)}
res={'scope':'Post-hoc per-series aggregation of the validation-tail sensitivity result; not independently rerun.','parent_sha256':sha(P),'analysis_sha256':sha(Path(__file__)),'n_series':len(d['per_series']),'summary':out}
(H/'microsoft_validation_tail_audit_results.json').write_text(json.dumps(res,indent=2)+'\n');print(json.dumps(out,indent=2))
