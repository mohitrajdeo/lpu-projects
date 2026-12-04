"""Offline, two-feature adaptation of the application hybrid; see protocol."""
import hashlib, json, platform, sys, time
from pathlib import Path
import numpy as np
import pandas as pd
import sklearn

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
import kuberevive.anomaly_detection.metrics_detector as md
md.TemporalAnomalyEngine = None
FILES = sorted((HERE / 'datasets/rcaeval_re1/extracted/RE1-OB').rglob('data.csv'))
FEATURES = ['frontend_cpu', 'frontend_mem']
PROTOCOL = HERE / 'rcaeval_frontend_adapter_PROTOCOL.md'
OUTPUT = HERE / 'rcaeval_frontend_adapter_results.json'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def run_case(path):
    frame = pd.read_csv(path, usecols=lambda c: c in ['time'] + FEATURES).iloc[::5].copy()
    for c in ['time'] + FEATURES: frame[c] = pd.to_numeric(frame[c], errors='coerce')
    total = len(frame)
    frame = frame.dropna().loc[lambda d: np.isfinite(d[['time'] + FEATURES]).all(axis=1)]
    t = frame['time'].to_numpy(float); x = frame[FEATURES].to_numpy(float)
    if np.any(np.diff(t) <= 0): raise ValueError('duplicate or nonmonotonic sampled timestamps')
    inject_file = path.with_name('inject_time.txt'); inj = float(inject_file.read_text().strip())
    pre = int(np.searchsorted(t, inj)); fit = pre // 2
    if fit < 30 or pre-fit < 10 or len(t)-pre < 10: raise ValueError('insufficient data')
    mu = x[:fit].mean(axis=0); sd = np.maximum(x[:fit].std(axis=0, ddof=1), 1e-4)
    z = (x-mu)/sd
    static = np.any(np.abs(z) > 3, axis=1)
    ewma = np.zeros_like(z); cp = np.zeros_like(z); cn = np.zeros_like(z)
    for i in range(fit, len(x)):
        ewma[i] = .2*z[i]+.8*ewma[i-1]
        cp[i] = np.maximum(0, cp[i-1]+z[i]-.5)
        cn[i] = np.maximum(0, cn[i-1]-z[i]-.5)
    ewma_flag = np.any(np.abs(ewma)>5, axis=1)
    cusum_flag = np.any(np.maximum(cp,cn)>20, axis=1)
    scorer = md.HybridAnomalyScorer(window_size=30, z_threshold=2.75)
    scorer.ml_detector = md.MetricAnomalyDetector(feature_names=FEATURES)
    scorer.ml_detector.fit(pd.DataFrame(x[:fit], columns=FEATURES))
    forest = scorer.ml_detector.model
    pred = forest.predict(x) == -1
    scores = np.clip(.5-forest.decision_function(x),0,1)
    rolling = pd.DataFrame(x).rolling(30, min_periods=10).agg(['mean','std']).shift(1)
    means = rolling.xs('mean', axis=1, level=1).to_numpy()
    std = np.maximum(rolling.xs('std', axis=1, level=1).to_numpy(),1e-4)
    high = np.sum(np.abs((x-means)/std)>2.75,axis=1)>=2
    hybrid = pred | (scores>.65) | high
    # Compare the vectorized decision to actual application calls on the initial
    # samples, including both the rolling warm-up and fitted forest branches.
    for i in range(min(50,len(x))):
        actual = scorer.evaluate_telemetry(dict(zip(FEATURES, map(float,x[i]))))['is_anomaly']
        if bool(actual) != bool(hybrid[i]): raise AssertionError('application decision mismatch')
    result = {'path': str(path.relative_to(HERE)), 'sha256': sha(path), 'inject_sha256': sha(inject_file),
              'fault': path.parent.parent.name.rsplit('_',1)[-1], 'fit_rows':fit,
              'pretest_rows':pre-fit, 'post_rows':len(t)-pre, 'rows_dropped':total-len(t), 'policies':{}}
    for name,flags in [('static_3sigma',static),('ewma',ewma_flag),('cusum',cusum_flag),('adapted_application_hybrid',hybrid)]:
        onset = flags & ~np.r_[False, flags[:-1]]
        pre_count = int(onset[fit:pre].sum())
        eligible = np.flatnonzero(onset & (t >= inj) & (t <= inj+60))
        duration = (inj-t[fit])/3600
        result['policies'][name] = {'pre_alert_episodes':pre_count,'pre_hours':duration,
          'event_onset_60s':bool(len(eligible)), 'delay_s':float(t[eligible[0]]-inj) if len(eligible) else None,
          'active_at_injection':bool(pre>0 and flags[pre-1])}
    return result

def main():
    if OUTPUT.exists(): raise RuntimeError('Refusing to overwrite existing result')
    start=time.time(); results=[]; failures=[]
    for n,path in enumerate(FILES,1):
        try: results.append(run_case(path))
        except Exception as e: failures.append({'path':str(path.relative_to(HERE)),'error':repr(e)})
        if n%25==0: print(n,'/',len(FILES),'processed; failures',len(failures),flush=True)
    summary={}
    for policy in ['static_3sigma','ewma','cusum','adapted_application_hybrid']:
        rows=[r['policies'][policy] for r in results]
        summary[policy]={'event_onsets_60s':sum(r['event_onset_60s'] for r in rows), 'cases':len(rows),
          'pre_alert_episodes':sum(r['pre_alert_episodes'] for r in rows),
          'pre_hours':sum(r['pre_hours'] for r in rows),
          'pooled_episodes_per_hour':sum(r['pre_alert_episodes'] for r in rows)/sum(r['pre_hours'] for r in rows) if rows else None,
          'active_at_injection':sum(r['active_at_injection'] for r in rows)}
    out={'scope':'post-hoc adapted 2-feature frontend component, not full application',
         'features':FEATURES,'files_found':len(FILES),'cases':results,'failures':failures,'summary':summary,
         'provenance':{'protocol_sha256':sha(PROTOCOL),'script_sha256':sha(Path(__file__)),
          'application_sha256':sha(ROOT/'kuberevive/anomaly_detection/metrics_detector.py'),
          'python':platform.python_version(),'numpy':np.__version__,'pandas':pd.__version__,'sklearn':sklearn.__version__,
          'seconds':time.time()-start}}
    OUTPUT.write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary,indent=2),flush=True)

if __name__ == '__main__': main()
