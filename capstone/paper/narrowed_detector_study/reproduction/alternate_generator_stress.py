from __future__ import annotations
from pathlib import Path
import hashlib,json,platform
import numpy as np,pandas as pd,sklearn
from validation_only_calibration import FEATURES,TRAIN_ROWS,build_base,confusion,policy_predict,CRITICAL_THRESHOLDS,STATIC_THRESHOLDS,MetricAnomalyDetector
from expanded_control_chart_extension import ewma_alerts,cusum_alerts,standalone_if_alerts
H=Path(__file__).resolve().parent;P=H/'alternate_generator_stress_PROTOCOL.md';F=H/'expanded_control_chart_results.json';OUT=H/'alternate_generator_stress_results.json'
if OUT.exists():raise RuntimeError('Refusing to overwrite existing stress results')
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
frozen=json.loads(F.read_text());cfg=frozen['policy_configs']; et=float(frozen['selection']['ewma']['threshold']);ct=float(frozen['selection']['cusum']['threshold']);assert et==10 and ct==25
seeds=list(range(302,322)); families=['burst','ramp','drop']; N=1500
GEN_FEATURES=['request_rate_rps','cpu_usage_pct','memory_usage_pct','latency_ms','error_rate_pct'];assert set(GEN_FEATURES)==set(FEATURES)

def generate(seed,family):
 rng=np.random.default_rng(seed+10000*families.index(family));t=np.arange(N);common=np.zeros(N); noise=np.zeros((N,5))
 for i in range(1,N):
  common[i]=.85*common[i-1]+rng.normal(0,.55);noise[i]=.65*noise[i-1]+rng.normal(0,1,5)
 phase=rng.uniform(0,2*np.pi);cycle=np.sin(t/155+phase)
 x=np.column_stack([100+12*cycle+3*common+3*noise[:,0],32+5*cycle+2*common+2.2*noise[:,1],42+2*np.sin(t/450+phase)+.7*common+1.0*noise[:,2],55+5*cycle+2*common+3*noise[:,3],np.maximum(.05,.5+.18*common+.2*noise[:,4])]);labels=np.zeros(N,dtype=int);events=[]
 for j,base in enumerate([390,770,1100]):
  start=int(base+rng.integers(-25,26));length=80 if family!='ramp' else 110;end=start+length;u=np.ones(length) if family!='ramp' else np.linspace(0,1,length)
  if family=='burst':
   if j==0: changes={1:float(rng.uniform(32,48)),3:float(rng.uniform(100,220))}
   elif j==1:changes={4:float(rng.uniform(6,15)),3:float(rng.uniform(200,450))}
   else:changes={2:float(rng.uniform(35,48))}
  elif family=='ramp':
   if j==0:changes={1:float(rng.uniform(22,40)),3:float(rng.uniform(70,140))}
   elif j==1:changes={2:float(rng.uniform(22,40))}
   else:changes={3:float(rng.uniform(150,350)),4:float(rng.uniform(3,8))}
  else:changes={0:-float(rng.uniform(40,65)),1:-float(rng.uniform(10,20))}
  for col,amount in changes.items():x[start:end,col]+=amount*u
  labels[start:end]=1;events.append({'start_inclusive':start,'end_exclusive':end,'feature_changes':{GEN_FEATURES[k]:v for k,v in changes.items()}})
 for j,(low,high) in enumerate([(1,500),(1,100),(5,100),(5,5000),(0,100)]):x[:,j]=np.clip(x[:,j],low,high)
 frame=pd.DataFrame(np.round(x,2),columns=GEN_FEATURES)[FEATURES];frame['is_anomaly']=labels;return frame,events

def fast_base(df,conts):
 values=df[FEATURES];mu=values.rolling(30,min_periods=30).mean().shift(1);sd=values.rolling(30,min_periods=30).std(ddof=1).shift(1).clip(lower=1e-4);z=((values-mu).abs()/sd).max(axis=1).fillna(0).to_numpy()
 def bounds(thresholds):
  b=np.zeros(len(df),dtype=bool)
  for k,v in thresholds.items():b|=df[k].to_numpy()>v
  return b[TRAIN_ROWS:]
 forest={}
 for c in conts:
  model=MetricAnomalyDetector(contamination=c).fit(df.iloc[:TRAIN_ROWS]);mat=df[FEATURES].to_numpy(dtype=float);forest[c]=((model.model.predict(mat)==-1)[TRAIN_ROWS:],np.clip(.5-model.model.decision_function(mat),0,1)[TRAIN_ROWS:])
 return {'labels':df.is_anomaly.to_numpy(dtype=int)[TRAIN_ROWS:],'max_abs_z':z[TRAIN_ROWS:],'critical':bounds(CRITICAL_THRESHOLDS),'static':bounds(STATIC_THRESHOLDS),'forest':forest}
rows=[];verified=False
for family in families:
 for seed in seeds:
  frame,events=generate(seed,family);conts={float(cfg[x]['if_contamination']) for x in ('uncalibrated_hybrid','calibrated_hybrid','standalone_iforest')};base=fast_base(frame,conts)
  if not verified:
   reference=build_base(frame,conts)
   assert np.allclose(base['max_abs_z'],reference['max_abs_z'],rtol=1e-7,atol=1e-7) and np.array_equal(base['static'],reference['static']) and np.array_equal(base['critical'],reference['critical'])
   for c in conts:assert np.array_equal(base['forest'][c][0],reference['forest'][c][0]) and np.allclose(base['forest'][c][1],reference['forest'][c][1])
   verified=True
  pred={'static':policy_predict(base,cfg['static']),'uncalibrated_hybrid':policy_predict(base,cfg['uncalibrated_hybrid']),'calibrated_hybrid':policy_predict(base,cfg['calibrated_hybrid']),'ewma':ewma_alerts(frame,et),'cusum':cusum_alerts(frame,ct),'standalone_iforest':standalone_if_alerts(frame,float(cfg['standalone_iforest']['if_contamination']),float(cfg['standalone_iforest']['if_score_threshold']))}
  metrics={k:confusion(base['labels'],v) for k,v in pred.items()};digest=hashlib.sha256(frame.to_csv(index=False,lineterminator='\n').encode()).hexdigest();rows.append({'family':family,'seed':seed,'events':events,'trace_sha256':digest,'metrics':metrics});print(family,seed,flush=True)
summary={}
for family in families:
 summary[family]={}
 for k in pred:
  per=[x['metrics'][k] for x in rows if x['family']==family]
  summary[family][k]={field:{'mean':float(np.mean([m[field] for m in per])),'sample_sd':float(np.std([m[field] for m in per],ddof=1))} for field in ('precision_pct','recall_pct','f1_pct','false_alarm_rate_pct','false_alert_count')}
out={'status':'complete','scope':'Post-hoc researcher-designed synthetic stress test with alternate generator; no real workload generalization.','protocol_sha256':sha(P),'script_sha256':sha(Path(__file__)),'frozen_config_sha256':sha(F),'validation_source_sha256':sha(H/'validation_only_calibration.py'),'control_source_sha256':sha(H/'expanded_control_chart_extension.py'),'python':platform.python_version(),'numpy':np.__version__,'pandas':pd.__version__,'sklearn':sklearn.__version__,'families':families,'seeds':seeds,'optimized_base_checked_against_existing_on_first_trace':verified,'summary':summary,'per_trace':rows,'command':'python reproduction/alternate_generator_stress.py'}
OUT.write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8');print(json.dumps(summary,indent=2),flush=True)
