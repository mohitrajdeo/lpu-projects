"""Reproducible chronological training, calibration and held-out fault evaluation."""
import argparse
import copy
import json
import platform
import time
from pathlib import Path
import joblib
import numpy as np
import sklearn
import torch
from sklearn.ensemble import IsolationForest
from sklearn.metrics import precision_recall_fscore_support, confusion_matrix, roc_auc_score, average_precision_score
from experiment import (load_dataset, reference_bounds, contiguous_windows, normalize,
                        benchmark_windows, file_hash, SCALES, SCENARIOS)
from v2_temporal_engine import TemporalAutoencoder

ROOT = Path(__file__).resolve().parents[1]

def reconstruction_errors(model, windows):
    with torch.inference_mode():
        x = torch.tensor(normalize(windows).transpose(0, 2, 1), dtype=torch.float32)
        rec, _ = model(x)
        return ((rec-x)**2).mean(dim=(1,2)).numpy()

def metrics(labels, scores, threshold):
    predicted = scores > threshold
    p, r, f, _ = precision_recall_fscore_support(labels, predicted, average='binary', zero_division=0)
    tn, fp, fn, tp = confusion_matrix(labels, predicted, labels=[0,1]).ravel()
    return {'precision': float(p), 'recall': float(r), 'f1': float(f),
            'reference_false_positive_rate': float(fp/max(1,tn+fp)),
            'balanced_accuracy':float((tp/max(1,tp+fn)+tn/max(1,tn+fp))/2),
            'roc_auc': float(roc_auc_score(labels, scores)),
            'average_precision': float(average_precision_score(labels, scores)),
            'confusion_matrix': {'tn':int(tn),'fp':int(fp),'fn':int(fn),'tp':int(tp)},
            'threshold':float(threshold)}

def train_all(epochs=200, seed=42, output_dir=None):
    torch.set_num_threads(1)
    torch.manual_seed(seed)
    np.random.seed(seed)
    torch.use_deterministic_algorithms(True)
    out = Path(output_dir) if output_dir else ROOT/'models'
    out.mkdir(parents=True, exist_ok=True)
    path = ROOT/'data/telemetry_dataset.csv'
    df, times, values = load_dataset(path)
    cuts = (int(len(df)*.6), int(len(df)*.8))
    bounds = reference_bounds(values[:cuts[0]])
    splits, split_info = {}, {}
    for name, a, b in [('train',0,cuts[0]),('validation',cuts[0],cuts[1]),('test',cuts[1],len(df))]:
        splits[name], starts = contiguous_windows(values[a:b], times.iloc[a:b], bounds,
                                                stride=2 if name=='train' else 12)
        split_info[name] = {'row_start':a,'row_end_exclusive':b,'rows':b-a,
                            'start_timestamp':str(times.iloc[a]),'end_timestamp':str(times.iloc[b-1]),
                            'reference_windows':len(starts)}
        if len(starts)<5:
            raise ValueError(f'Insufficient contiguous reference windows in {name}.')
    x = torch.tensor(normalize(splits['train']).transpose(0,2,1))
    model = TemporalAutoencoder()
    optimizer = torch.optim.AdamW(model.parameters(), lr=.003, weight_decay=1e-4)
    rng = torch.Generator().manual_seed(seed)
    history, best_loss, best, stale = [], float('inf'), None, 0
    for epoch in range(epochs):
        model.train()
        total = 0.
        for indices in torch.randperm(len(x), generator=rng).split(64):
            batch = x[indices]
            optimizer.zero_grad()
            reconstructed, _ = model(batch)
            loss = ((reconstructed-batch)**2).mean()
            loss.backward()
            optimizer.step()
            total += loss.item()*len(batch)
        model.eval()
        val_loss = float(reconstruction_errors(model, splits['validation']).mean())
        history.append({'epoch':epoch+1,'train_mse':total/len(x),'validation_mse':val_loss})
        if val_loss < best_loss-1e-7:
            best_loss, best, stale = val_loss, copy.deepcopy(model.state_dict()), 0
        else:
            stale += 1
        if stale >= 25:
            break
    model.load_state_dict(best)
    model.eval()
    calibration = reconstruction_errors(model, splits['validation'])
    threshold = float(max(np.quantile(calibration,.99),1e-8))
    # Same reference training data and same window-level calibration budget.
    iso = IsolationForest(n_estimators=150, contamination=.01, random_state=seed)
    iso.fit(splits['train'].reshape(-1,4))
    def iso_scores(w):
        return (-iso.score_samples(w.reshape(-1,4))).reshape(len(w),12).max(axis=1)
    iso_threshold = float(np.quantile(iso_scores(splits['validation']),.99))
    # Static reconstruction baseline: infer every point as a constant window.
    def static_scores(w):
        flat = w.reshape(-1,4)
        repeated = np.repeat(flat[:,None,:],12,axis=1)
        return reconstruction_errors(model,repeated).reshape(len(w),12).mean(axis=1)
    static_threshold = float(np.quantile(static_scores(splits['validation']),.99))
    benchmark, labels, records = benchmark_windows(splits['test'])
    scorers = {'temporal_autoencoder':(lambda w:reconstruction_errors(model,w),threshold),
               'isolation_forest':(iso_scores,iso_threshold),
               'constant_window_ablation':(static_scores,static_threshold)}
    results, predictions = {}, {}
    for name,(score_fn,cutoff) in scorers.items():
        started = time.perf_counter()
        scores = score_fn(benchmark)
        elapsed = time.perf_counter()-started
        result = metrics(labels,scores,cutoff)
        result['per_strength_recall'] = {str(level):float(np.mean(scores[[r['strength']==level and r['scenario']!='normal' for r in records]] > cutoff)) for level in (.1,.25,.5,1.,1.5)}
        result['batch_ms_per_window'] = elapsed*1000/len(benchmark)
        result['per_scenario_recall'] = {s:float(np.mean(scores[[r['scenario']==s for r in records]] > cutoff)) for s in SCENARIOS if s!='normal'}
        # Detection delay is measured in samples, not fabricated wall-clock MTTR.
        delays, prealerts, missed = [], 0, 0
        fault_pairs = [(w,r) for w,r in zip(benchmark,records) if r['onset_index'] is not None]
        replay = []
        for window, record in fault_pairs:
            stream = np.concatenate([np.repeat(window[:1],11,axis=0),window])
            replay.extend([stream[i:i+12] for i in range(12)])
        replay_scores = score_fn(np.asarray(replay)).reshape(-1,12)
        for scores_in_time, (_,record) in zip(replay_scores,fault_pairs):
            flags = scores_in_time > cutoff
            onset = record['onset_index']
            prealerts += int(flags[:onset].any())
            detected = np.flatnonzero(flags[onset:])
            if len(detected):delays.append(int(detected[0]))
            else:missed += 1
        result['detection_delay'] = {'unit':'samples after injected onset',
                                    'median_detected_only':float(np.median(delays)) if delays else None,
                                    'missed_fault_windows':missed,'pre_onset_alert_windows':prealerts,
                                    'detected_fault_windows':len(delays),
                                    'method':'Left-padded prefix replay; finite six-sample post-onset horizon.'}
        results[name] = result
        predictions[name] = scores.tolist()
    provenance = {'seed':seed,'dataset_sha256':file_hash(path),'split':split_info,
                  'reference_selection':'Train median +/- 6 scaled MAD; reject entire windows outside bounds.',
                  'reference_bounds':{'lower':bounds[0].tolist(),'upper':bounds[1].tolist()},
                  'calibration':'99th percentile of non-overlapping validation reference-window scores',
                  'benchmark':'Controlled fault injections into held-out reference windows; source CSV is UNLABELLED.',
                  'limitations':['Reference health is assumed by a train-derived filter, not independently labelled.',
                                'Synthetic fault results do not establish real-world accuracy or MTTR.',
                                'Variants share reference windows; observations are correlated.',
                                'Static ablation reuses temporal weights with constant inputs; it is not an independently trained model.',
                                'CPU batch timings exclude network, retrieval and warmup; no production latency claim.'],
                  'versions':{'python':platform.python_version(),'numpy':np.__version__,'torch':str(torch.__version__),'sklearn':sklearn.__version__}}
    checkpoint = {'schema_version':3,'state_dict':model.state_dict(),'threshold':threshold,
                  'scales':SCALES.tolist(),'seq_len':12,'provenance':provenance}
    torch.save(checkpoint,out/'temporal_autoencoder_v2.pt')
    joblib.dump(iso,out/'telemetry_anomaly_detector.pkl')
    report = {'schema_version':3,'dataset_rows':len(df),'normal_windows_trained':len(x),
              'temporal_autoencoder':{'architecture':'Conv1d 4→16→8; ConvTranspose1d 8→16→4',
                'parameter_count':sum(p.numel() for p in model.parameters()),
                'validation_anomaly_threshold':threshold,'best_validation_mse':best_loss,
                'epochs_completed':len(history)},
              'provenance':provenance,'benchmark_windows':len(labels),'benchmark_class_counts':{'reference':int((labels==0).sum()),'injected_fault':int(labels.sum())},'evaluation':results,
              'learning_curve':history}
    (out/'model_metrics.json').write_text(json.dumps(report,indent=2))
    (out/'benchmark_predictions.json').write_text(json.dumps({'records':records,'labels':labels.tolist(),'scores':predictions},indent=2))
    print(json.dumps({k:v for k,v in report.items() if k not in ('learning_curve','provenance')},indent=2))
    return report

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--epochs',type=int,default=200)
    parser.add_argument('--seed',type=int,default=42)
    parser.add_argument('--output-dir')
    args=parser.parse_args()
    if args.epochs<1:parser.error('--epochs must be positive')
    train_all(args.epochs,args.seed,args.output_dir)
