from __future__ import annotations
import datetime, hashlib, json, os, platform, subprocess, sys, time, urllib.request, urllib.error
from pathlib import Path
from kubernetes import client, config
from kubernetes.client.rest import ApiException
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
from kuberevive.anomaly_detection.metrics_detector import RollingZScoreDetector
from kuberevive.actuators.remediation_engine import RemediationEngine
NS='krevive-research-pilot'; OUT=ROOT/'benchmark'/'detector_recovery_pilot_repeat_results.json'; ARMS=['static','native','rolling','static','native','rolling']
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
contexts,active=config.list_kube_config_contexts()
if not active or active.get('name')!='k3d-kuberevive': raise RuntimeError('Wrong Kubernetes context')
config.load_kube_config(context='k3d-kuberevive');core=client.CoreV1Api(); discovery=client.DiscoveryV1Api()
def now():return {'epoch':time.time(),'monotonic_ns':time.monotonic_ns()}
def pods():return core.list_namespaced_pod(NS,label_selector='app=pilot-app').items
def isready(p):return not p.metadata.deletion_timestamp and p.status.phase=='Running' and any(c.type=='Ready' and c.status=='True' for c in p.status.conditions or [])
def wait_one(exclude=None,timeout=90):
 deadline=time.monotonic()+timeout
 while time.monotonic()<deadline:
  good=[p for p in pods() if isready(p) and p.metadata.uid != exclude]
  if len(good)==1:return good[0]
  time.sleep(.5)
 raise TimeoutError('No single distinct Ready app pod')
def endpoint_ready(uid):
 for item in discovery.list_namespaced_endpoint_slice(NS,label_selector='kubernetes.io/service-name=pilot-service').items:
  for ep in item.endpoints or []:
   if ep.target_ref and ep.target_ref.uid==uid and ep.conditions.ready is True:return True
 return False
def client_pod():
 p=core.list_namespaced_pod(NS,label_selector='app=pilot-client').items
 good=[x for x in p if isready(x)]
 if len(good)!=1:raise RuntimeError('Expected one Ready independent client')
 return good[0]
def logs(name,since):
 text=core.read_namespaced_pod_log(name,NS,timestamps=False)
 rows=[]
 for line in text.splitlines():
  try:r=json.loads(line)
  except (ValueError,TypeError):continue
  if r.get('t',0)>=since:rows.append(r)
 return rows
def request(path):
 try:
  with urllib.request.urlopen('http://127.0.0.1:18082'+path,timeout=2) as r:return r.status
 except urllib.error.HTTPError as e:return e.code
 except Exception:return 0
class Adapter:
 def __init__(self,pod):self.pod=pod;self.called=None
 def restart(self):
  current=core.read_namespaced_pod(self.pod.metadata.name,NS)
  if current.metadata.uid!=self.pod.metadata.uid:raise RuntimeError('victim UID changed')
  self.called=now(); self.uid=current.metadata.uid; self.rv=current.metadata.resource_version
  core.delete_namespaced_pod(current.metadata.name,NS,body=client.V1DeleteOptions(grace_period_seconds=0,preconditions=client.V1Preconditions(uid=self.uid,resource_version=self.rv)))
def cleanup(victim):
 try:
  p=core.read_namespaced_pod(victim.metadata.name,NS)
  if p.metadata.uid==victim.metadata.uid and not p.metadata.deletion_timestamp:
   core.delete_namespaced_pod(p.metadata.name,NS,body=client.V1DeleteOptions(grace_period_seconds=0,preconditions=client.V1Preconditions(uid=p.metadata.uid,resource_version=p.metadata.resource_version)))
 except ApiException as e:
  if e.status!=404:raise
 return wait_one(victim.metadata.uid)
def fresh_baseline(cp,since):
 deadline=time.monotonic()+15
 while time.monotonic()<deadline:
  x=logs(cp,since)
  if len(x)>=5 and all(t.get('status')==200 for t in x[-5:]):return x
  time.sleep(.5)
 raise TimeoutError('Client baseline unavailable')
def wait_port(p):
 deadline=time.monotonic()+20
 while time.monotonic()<deadline:
  if p.poll() is not None:raise RuntimeError('port-forward exited')
  if request('/healthz')==200:return
  time.sleep(.25)
 raise TimeoutError('port-forward not ready')
def after(logrows,start,expected_uid=None):
 rows=[r for r in logrows if r.get('t',0)>=start]; first_error=next((r for r in rows if r.get('status')!=200),None); success=None
 if first_error:
  good=[]
  for r in rows:
   if r['t']<first_error['t']:continue
   if r.get('status')==200 and (expected_uid is None or r.get('uid')==expected_uid):
    good.append(r)
    if len(good)>=3:success=good[0];break
   else:good=[]
 return first_error,success
records=[]
for i,arm in enumerate(ARMS,1):
 rec={'trial':i,'arm':arm,'started':now(),'status':'started','observations':[]}; victim=None; pf=None; cp=None
 try:
  victim=wait_one();rec['victim']={'name':victim.metadata.name,'uid':victim.metadata.uid,'rv':victim.metadata.resource_version}; cp=client_pod().metadata.name
  start=time.time(); base=fresh_baseline(cp,start);rec['baseline_client_requests']=base
  pf=subprocess.Popen(['kubectl','-n',NS,'port-forward','pod/'+victim.metadata.name,'18082:8080'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);wait_port(pf)
  detector=RollingZScoreDetector(window_size=30,z_threshold=4,min_history=10)
  for j in range(12):
   status=request('/work');err=0.0 if status==200 else 100.0; flag,z,_=detector.update_and_check('error_rate_pct',err)
   rec['observations'].append({'phase':'baseline','time':now(),'status':status,'error_pct':err,'rolling_alert':flag,'z':z})
   if status!=200 or (arm=='rolling' and flag) or (arm=='static' and err>5):raise RuntimeError('healthy pre-injection alert or request failure')
   time.sleep(.5)
  rec['inject_request']=now();code=request('/inject');rec['inject_ack']=now();rec['inject_status']=code
  if code!=200:raise RuntimeError('injection failed')
  deadline=time.monotonic()+12
  adapter=Adapter(victim); engine=RemediationEngine(cooldown_seconds=0,dry_run=False)
  while time.monotonic()<deadline:
   status=request('/work'); err=0.0 if status==200 else 100.0;flag,z,_=detector.update_and_check('error_rate_pct',err); alert=flag if arm=='rolling' else (err>5 if arm=='static' else False)
   rec['observations'].append({'phase':'fault','time':now(),'status':status,'error_pct':err,'rolling_alert':flag,'z':z,'policy_alert':alert})
   if alert:
    rec['decision_time']=now();rec['action']=engine.execute_plan({'target_service':'pilot-app','primary_action':'restart_service','plan_id':f'pilot-{i}'},service_instance=adapter)
    rec['delete']={'time':adapter.called,'uid':adapter.uid,'rv':adapter.rv}
    break
   time.sleep(.5)
  if arm!='native' and 'action' not in rec:raise TimeoutError('no detector action within observation window')
  if arm!='native':
   replacement=wait_one(victim.metadata.uid,timeout=60);rec['replacement']={'uid':replacement.metadata.uid,'name':replacement.metadata.name,'ready_observed':now()}
   end=time.monotonic()+30
   while time.monotonic()<end and not endpoint_ready(replacement.metadata.uid):time.sleep(.5)
   rec['replacement']['endpoint_ready']=endpoint_ready(replacement.metadata.uid);rec['replacement']['endpoint_observed']=now()
   if not rec['replacement']['endpoint_ready']:raise TimeoutError('endpoint not ready')
   end=time.monotonic()+15
   while time.monotonic()<end:
    rows=logs(cp,rec['inject_request']['epoch']-2);err,success=after(rows,rec['inject_request']['epoch'],replacement.metadata.uid)
    if success:break
    time.sleep(.5)
   rec['client_error'],rec['client_recovery']=err,success;rec['client_requests']=rows
   rec['status']='ok' if err and success else 'client_recovery_unobserved'
  else:
   rows=logs(cp,rec['inject_request']['epoch']-2);err,success=after(rows,rec['inject_request']['epoch']);rec['client_error'],rec['client_recovery']=err,success;rec['client_requests']=rows;rec['status']='censored_no_action'
  rec['observed_end']=now()
 except Exception as e:rec['status']='failed';rec['error']=repr(e);rec['observed_end']=now()
 finally:
  if pf:pf.terminate();pf.wait(timeout=5)
  if victim:
   try:
    existing=[x for x in pods() if isready(x) and x.metadata.uid != victim.metadata.uid]
    if existing:rec['cleanup']={'replacement_already_present':existing[0].metadata.uid}
    else:rec['cleanup']={'manual_reset_uid':cleanup(victim).metadata.uid,'after_observation':True}
   except Exception as e:rec['cleanup_error']=repr(e)
  records.append(rec);OUT.parent.mkdir(parents=True,exist_ok=True)
  out={'scope':'Exploratory single-fault Kubernetes pilot using one detector component and fixed restart action; not full-system or production validation.','context':'k3d-kuberevive','namespace':NS,'schedule':ARMS,'protocol_sha256':sha(ROOT/'cluster/detector_recovery_pilot_PROTOCOL.md'),'script_sha256':sha(Path(__file__)),'manifest_sha256':sha(ROOT/'cluster/k8s/detector_recovery_pilot.yaml'),'rolling_detector_sha256':sha(ROOT/'kuberevive/anomaly_detection/metrics_detector.py'),'remediation_engine_sha256':sha(ROOT/'kuberevive/actuators/remediation_engine.py'),'python':platform.python_version(),'trials':records}
  OUT.write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8'); print(i,arm,rec['status'],rec.get('error',''),flush=True)
print('saved',OUT,flush=True)
