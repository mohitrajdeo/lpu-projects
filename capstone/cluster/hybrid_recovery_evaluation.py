from __future__ import annotations
import hashlib,json,platform,subprocess,sys,time,urllib.request,urllib.error
from pathlib import Path
import numpy as np,pandas as pd,sklearn
from kubernetes import client,config
from kubernetes.client.rest import ApiException
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from kuberevive.anomaly_detection.metrics_detector import HybridAnomalyScorer
from kuberevive.actuators.remediation_engine import RemediationEngine
NS='krevive-hybrid-eval';OUT=ROOT/'benchmark/hybrid_recovery_evaluation_results.json'
if OUT.exists():raise RuntimeError('Existing result will not be overwritten')
SCHEDULE=[(fault,arm) for repeat in range(2) for fault in ('error','latency') for arm in ('static','native','hybrid')]
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
contexts,active=config.list_kube_config_contexts()
if not active or active.get('name')!='k3d-kuberevive':raise RuntimeError('Wrong Kubernetes context')
config.load_kube_config(context='k3d-kuberevive');core=client.CoreV1Api();discovery=client.DiscoveryV1Api()
def now():return {'epoch':time.time(),'monotonic_ns':time.monotonic_ns()}
def pods():return core.list_namespaced_pod(NS,label_selector='app=hybrid-app').items
def ready(p):return not p.metadata.deletion_timestamp and p.status.phase=='Running' and any(c.type=='Ready' and c.status=='True' for c in p.status.conditions or [])
def wait_one(exclude=None,timeout=90):
 end=time.monotonic()+timeout
 while time.monotonic()<end:
  x=[p for p in pods() if ready(p) and p.metadata.uid!=exclude]
  if len(x)==1:return x[0]
  time.sleep(.5)
 raise TimeoutError('No distinct ready pod')
def endpoint(uid):
 for item in discovery.list_namespaced_endpoint_slice(NS,label_selector='kubernetes.io/service-name=hybrid-service').items:
  for ep in item.endpoints or []:
   if ep.target_ref and ep.target_ref.uid==uid and ep.conditions.ready is True:return True
 return False
def client_pod():
 x=[p for p in core.list_namespaced_pod(NS,label_selector='app=hybrid-client').items if ready(p)]
 if len(x)!=1:raise RuntimeError('Independent client is unavailable')
 return x[0].metadata.name
def logs(name,since):
 text=core.read_namespaced_pod_log(name,NS);out=[]
 for line in text.splitlines():
  try:x=json.loads(line)
  except (TypeError,ValueError):continue
  if x.get('t',0)>=since:out.append(x)
 return out
def request(path,timeout=3):
 start=time.monotonic()
 try:
  with urllib.request.urlopen('http://127.0.0.1:18083'+path,timeout=timeout) as r: status=r.status;body=r.read()
 except urllib.error.HTTPError as e:status=e.code;body=e.read()
 except Exception:status=0;body=b''
 return status,body,1000*(time.monotonic()-start)
def measure(previous_start):
 started=time.monotonic();status,_,lat=request('/work');mstatus,body,_=request('/telemetry')
 if mstatus!=200:raise RuntimeError('real cgroup telemetry unavailable')
 x=json.loads(body);rate=1/(started-previous_start) if previous_start is not None else None
 if rate is None: return None,started
 telemetry={'cpu_usage_pct':float(x['cpu_usage_pct']),'memory_usage_pct':float(x['memory_usage_pct']),'latency_ms':lat,'error_rate_pct':0.0 if status==200 else 100.0,'request_rate_rps':rate}
 if not all(np.isfinite(v) for v in telemetry.values()):raise ValueError('Nonfinite observed telemetry')
 return {'time':now(),'status':status,'pod_uid':x['uid'],'telemetry':telemetry},started
class Adapter:
 def __init__(self,pod):self.pod=pod;self.called=None
 def restart(self):
  p=core.read_namespaced_pod(self.pod.metadata.name,NS)
  if p.metadata.uid!=self.pod.metadata.uid:raise RuntimeError('victim UID changed')
  self.called=now();self.uid=p.metadata.uid;self.rv=p.metadata.resource_version
  core.delete_namespaced_pod(p.metadata.name,NS,body=client.V1DeleteOptions(grace_period_seconds=0,preconditions=client.V1Preconditions(uid=self.uid,resource_version=self.rv)))
def cleanup(victim):
 try:
  p=core.read_namespaced_pod(victim.metadata.name,NS)
  if p.metadata.uid==victim.metadata.uid and not p.metadata.deletion_timestamp:core.delete_namespaced_pod(p.metadata.name,NS,body=client.V1DeleteOptions(grace_period_seconds=0,preconditions=client.V1Preconditions(uid=p.metadata.uid,resource_version=p.metadata.resource_version)))
 except ApiException as e:
  if e.status!=404:raise
 return wait_one(victim.metadata.uid)
def wait_port(p):
 end=time.monotonic()+20
 while time.monotonic()<end:
  if p.poll() is not None:raise RuntimeError('port-forward exited')
  if request('/healthz')[0]==200:return
  time.sleep(.25)
 raise TimeoutError('port-forward not ready')
def fresh_client(cp,since):
 end=time.monotonic()+15
 while time.monotonic()<end:
  x=logs(cp,since)
  if len(x)>=5 and all(y['status']==200 and y['latency_ms']<=500 for y in x[-5:]):return x
  time.sleep(.5)
 raise TimeoutError('independent client baseline missing')
def observed(rows,start,uid=None):
 rows=[r for r in rows if r.get('t',0)>=start];bad=next((x for x in rows if x['status']!=200 or x['latency_ms']>500),None);good=[];first=None
 if bad:
  for x in rows:
   if x['t']<bad['t']:continue
   if x['status']==200 and x['latency_ms']<=500 and (uid is None or x.get('uid')==uid):
    good.append(x)
    if len(good)>=3:first=good[0];break
   else:good=[]
 return bad,first
records=[]
for i,(fault,arm) in enumerate(SCHEDULE,1):
 rec={'trial':i,'fault':fault,'arm':arm,'started':now(),'status':'started','fit_samples':[],'healthy_samples':[],'fault_samples':[]};victim=pf=None
 try:
  victim=wait_one();rec['victim']={'name':victim.metadata.name,'uid':victim.metadata.uid,'rv':victim.metadata.resource_version};cp=client_pod();rec['client_baseline']=fresh_client(cp,time.time())
  pf=subprocess.Popen(['kubectl','-n',NS,'port-forward','pod/'+victim.metadata.name,'18083:8080'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);wait_port(pf)
  prev=None
  for j in range(31):
   sample,prev=measure(prev)
   if sample is not None:
    if sample['status']!=200 or sample['pod_uid']!=victim.metadata.uid:raise RuntimeError('fit observation invalid')
    rec['fit_samples'].append(sample)
   time.sleep(.2)
  assert len(rec['fit_samples'])==30
  scorer=HybridAnomalyScorer(window_size=30,z_threshold=2.75)
  if scorer.temporal_engine is not None:raise RuntimeError('Temporal engine unexpectedly enabled')
  scorer.ml_detector.fit(pd.DataFrame([x['telemetry'] for x in rec['fit_samples']]))
  for j in range(12):
   sample,prev=measure(prev)
   if sample['status']!=200 or sample['pod_uid']!=victim.metadata.uid:raise RuntimeError('healthy observation invalid')
   sample['hybrid']=scorer.evaluate_telemetry(sample['telemetry']);sample['static_alert']=sample['telemetry']['error_rate_pct']>5 or sample['telemetry']['latency_ms']>500;rec['healthy_samples'].append(sample);time.sleep(.2)
  rec['inject_request']=now();status,_,_=request('/inject?kind='+fault);rec['inject_ack']=now();rec['inject_status']=status
  if status!=200:raise RuntimeError('injection failed')
  end=time.monotonic()+12;adapter=Adapter(victim);engine=RemediationEngine(cooldown_seconds=0)
  while time.monotonic()<end:
   sample,prev=measure(prev);sample['hybrid']=scorer.evaluate_telemetry(sample['telemetry']);sample['static_alert']=sample['telemetry']['error_rate_pct']>5 or sample['telemetry']['latency_ms']>500
   alert=sample['hybrid']['is_anomaly'] if arm=='hybrid' else (sample['static_alert'] if arm=='static' else False);sample['policy_alert']=bool(alert);rec['fault_samples'].append(sample)
   if alert:
    rec['decision']=now();rec['action']=engine.execute_plan({'target_service':'hybrid-app','primary_action':'restart_service','plan_id':f'hybrid-eval-{i}'},service_instance=adapter);rec['delete']={'time':adapter.called,'uid':adapter.uid,'rv':adapter.rv};break
   time.sleep(.2)
  if arm!='native' and 'action' not in rec:raise TimeoutError('No action in 12s')
  if arm!='native':
   replacement=wait_one(victim.metadata.uid,60);rec['replacement']={'uid':replacement.metadata.uid,'name':replacement.metadata.name,'ready_observed':now()}
   end=time.monotonic()+30
   while time.monotonic()<end and not endpoint(replacement.metadata.uid):time.sleep(.5)
   rec['replacement']['endpoint_ready']=endpoint(replacement.metadata.uid)
   if not rec['replacement']['endpoint_ready']:raise TimeoutError('Endpoint not ready')
   end=time.monotonic()+20
   while time.monotonic()<end:
    rows=logs(cp,rec['inject_ack']['epoch']-2);bad,good=observed(rows,rec['inject_ack']['epoch'],replacement.metadata.uid)
    if good:break
    time.sleep(.5)
   rec['client_incident']=bad;rec['client_recovery']=good;rec['client_requests']=rows;rec['status']='ok' if bad and good else 'client_recovery_unobserved'
  else:
   rows=logs(cp,rec['inject_ack']['epoch']-2);bad,good=observed(rows,rec['inject_ack']['epoch']);rec['client_incident']=bad;rec['client_recovery']=good;rec['client_requests']=rows;rec['status']='censored_no_action'
  rec['observed_end']=now()
 except Exception as e:rec['status']='failed';rec['error']=repr(e);rec['observed_end']=now()
 finally:
  if pf:pf.terminate();pf.wait(timeout=5)
  if victim:
   try:
    p=[x for x in pods() if ready(x) and x.metadata.uid!=victim.metadata.uid]
    rec['cleanup']={'replacement_already_present':p[0].metadata.uid} if p else {'manual_reset_uid':cleanup(victim).metadata.uid,'after_observation':True}
   except Exception as e:rec['cleanup_error']=repr(e)
  records.append(rec)
  out={'scope':'Exploratory k3d hybrid-without-optional-temporal evaluation; no RCA or full pipeline.','context':'k3d-kuberevive','namespace':NS,'schedule':SCHEDULE,'protocol_sha256':sha(ROOT/'cluster/hybrid_recovery_evaluation_PROTOCOL.md'),'manifest_sha256':sha(ROOT/'cluster/k8s/hybrid_recovery_evaluation.yaml'),'script_sha256':sha(Path(__file__)),'detector_sha256':sha(ROOT/'kuberevive/anomaly_detection/metrics_detector.py'),'remediation_sha256':sha(ROOT/'kuberevive/actuators/remediation_engine.py'),'python':platform.python_version(),'numpy':np.__version__,'pandas':pd.__version__,'sklearn':sklearn.__version__,'trials':records}
  OUT.write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8');print(i,fault,arm,rec['status'],rec.get('error',''),flush=True)
print('saved',OUT,flush=True)
