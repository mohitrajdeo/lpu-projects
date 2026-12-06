"""Isolated extended-training experiment; never replaces the paper's frozen study.

Selection reads reference validation MSE only. Calibration is separate. Original
benchmark reuse is exploratory; fresh generated streams are synthetic replication.
"""
import argparse
import copy
import json
import time
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
import torch
from torch import nn
from experiment import load_dataset, file_hash, contiguous_windows
from research_suite import GRUForecaster, generate_dynamics, partition, neural_scores, rank_threshold, benchmark
from temporal_models import TCNForecaster
from train_models import metrics

ROOT = Path(__file__).resolve().parents[1]
FRESH_SEEDS = (137, 2718, 9001)
CANDIDATES = {
    'gru_scheduled': 'GRU · extended training',
    'tcn_scheduled': 'TCN · extended training',
    'stacked_gru': 'Two-layer GRU · extended training',
}
BASELINES = {'gru_original': 'GRU · original checkpoint', 'tcn_original': 'TCN · original checkpoint'}

class StackedGRU(nn.Module):
    def __init__(self):
        super().__init__()
        self.recurrent = nn.GRU(4, 24, num_layers=2, dropout=.1, batch_first=True)
        self.output = nn.Linear(24, 4)
    def forward(self, x):
        hidden, _ = self.recurrent(x)
        return self.output(hidden)

def build_model(key):
    if key in ('gru_original', 'gru_scheduled'): return GRUForecaster()
    if key in ('tcn_original', 'tcn_scheduled'): return TCNForecaster()
    if key == 'stacked_gru': return StackedGRU()
    raise ValueError('Unknown training-study architecture.')

def select_candidate(candidates):
    """No test metrics or labels participate in checkpoint selection."""
    return min(candidates, key=lambda key: (candidates[key]['validation_mse'], key))

def fit_extended(model, train, validation, seed, epochs=300, patience=40):
    torch.manual_seed(seed)
    generator = torch.Generator().manual_seed(seed)
    x = torch.as_tensor(train, dtype=torch.float32)
    optimizer = torch.optim.AdamW(model.parameters(), lr=.001, weight_decay=.001)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, patience=10, factor=.5, min_lr=1e-5)
    best_loss, stale, best_epoch, best = float('inf'), 0, 0, None
    history = []
    for epoch in range(1, epochs + 1):
        model.train(); total = 0.
        for indices in torch.randperm(len(x), generator=generator).split(128):
            batch = x[indices]; optimizer.zero_grad()
            loss = ((model(batch[:, :-1]) - batch[:, 1:]) ** 2).mean()
            loss.backward(); torch.nn.utils.clip_grad_norm_(model.parameters(), 1.)
            optimizer.step(); total += float(loss.detach()) * len(batch)
        model.eval(); val = float(neural_scores(model, validation, True).mean())
        history.append({'epoch':epoch, 'train_mse':total / len(x), 'validation_mse':val, 'learning_rate':optimizer.param_groups[0]['lr']})
        scheduler.step(val)
        if val < best_loss - 1e-7:
            best_loss, stale, best_epoch, best = val, 0, epoch, copy.deepcopy(model.state_dict())
        else: stale += 1
        if stale >= patience: break
    model.load_state_dict(best); model.eval()
    return history, best_epoch

def evaluate(model, normalized):
    scores = neural_scores(model, normalized, True)
    return scores

def summary(runs, key, evaluation='evaluation'):
    fields = ('balanced_accuracy', 'f1', 'precision', 'recall', 'reference_false_positive_rate', 'roc_auc')
    result = {}
    for field in fields:
        vals = [r['candidates'][r['selected'] if key == 'selected' else key][evaluation][field] for r in runs]
        result[field] = {'mean':float(np.mean(vals)), 'std':float(np.std(vals, ddof=1)) if len(vals)>1 else 0.}
    return result

def run_dataset(name, values, times, filtered, seeds, epochs, output):
    parts, split, mean, scale = partition(values, times, filtered)
    normalized = {k:(v-mean)/scale for k,v in parts.items()}
    # Define all evaluation material before fitting; labels never select candidates.
    raw, labels, records = benchmark(parts['test'], scale, include_order=not filtered)
    fresh_raw, fresh_labels, fresh_records = [], [], []
    if not filtered:
        for fresh_seed in FRESH_SEEDS:
            stream = generate_dynamics(2400, fresh_seed)
            stamps = pd.Series(pd.date_range('2026-02-01', periods=len(stream), freq='5min'))
            reference, _ = contiguous_windows(stream, stamps, None, stride=12)
            windows, ys, recs = benchmark(reference, scale, include_order=True)
            fresh_raw.extend(windows); fresh_labels.extend(ys)
            fresh_records.extend([{**r,'stream_seed':fresh_seed} for r in recs])
        fresh_raw = np.asarray(fresh_raw); fresh_labels = np.asarray(fresh_labels)
    runs = []
    for seed in seeds:
        print(f'{name}, seed {seed}: extended fits', flush=True)
        models, entries = {}, {}
        original = torch.load(ROOT/'research/checkpoints'/f'{name}-seed-{seed}.pt', map_location='cpu', weights_only=True)
        for key in BASELINES:
            model = build_model(key)
            model.load_state_dict(original['gru_state_dict' if key.startswith('gru') else 'tcn_state_dict'])
            model.eval(); models[key] = model
            entries[key] = {'validation_mse':float(neural_scores(model, normalized['validation'], True).mean()), 'history':[], 'best_epoch':None}
        for index, key in enumerate(CANDIDATES):
            torch.manual_seed(seed + index * 101)
            model = build_model(key)
            history, best_epoch = fit_extended(model, normalized['train'], normalized['validation'], seed + index * 101, epochs)
            models[key] = model
            entries[key] = {'validation_mse':float(neural_scores(model, normalized['validation'], True).mean()), 'history':history, 'best_epoch':best_epoch}
            print(f'  {key}: {len(history)} epochs, best={best_epoch}, val={entries[key]["validation_mse"]:.6f}', flush=True)
        selected = select_candidate(entries)  # Frozen before calibration or test scoring.
        prediction_export = {'labels':labels.tolist(), 'records':records, 'scores':{}, 'fresh_labels':list(map(int,fresh_labels)), 'fresh_records':fresh_records, 'fresh_scores':{}}
        for key, model in models.items():
            threshold = rank_threshold(neural_scores(model, normalized['calibration'], True))
            scores = evaluate(model, (raw-mean)/scale)
            entry = entries[key]
            entry.update({'threshold':threshold, 'parameters':sum(p.numel() for p in model.parameters()), 'evaluation':metrics(labels, scores, threshold), 'epochs_run':len(entry['history'])})
            prediction_export['scores'][key] = scores.tolist()
            if not filtered:
                fresh_scores = evaluate(model, (fresh_raw-mean)/scale)
                entry['fresh_evaluation'] = metrics(fresh_labels, fresh_scores, threshold)
                prediction_export['fresh_scores'][key] = fresh_scores.tolist()
        model = models[selected]
        examples = []
        for scenario in ('reference','cpu_spike','memory_drift'):
            idx = next(i for i,r in enumerate(records) if r['scenario']==scenario and r['strength']==1.)
            inp = raw[idx]; x = torch.tensor((inp-mean)/scale).unsqueeze(0)
            with torch.inference_mode(): forecast = model(x[:,:-1]).squeeze(0).numpy()*scale+mean
            score = prediction_export['scores'][selected][idx]
            examples.append({'scenario':scenario, 'actual':inp.tolist(), 'forecast':forecast.tolist(), 'score':score, 'threshold':entries[selected]['threshold'], 'is_anomaly':score>entries[selected]['threshold']})
        torch.save({'model_key':selected, 'state_dict':model.state_dict(), 'mean':mean.tolist(), 'scale':scale.tolist(), 'threshold':entries[selected]['threshold'], 'seed':seed, 'dataset':name}, output/'checkpoints'/f'{name}-seed-{seed}.pt')
        prediction_path = output/f'{name}-seed-{seed}-scores.json'
        prediction_path.write_text(json.dumps(prediction_export, indent=2, allow_nan=False))
        runs.append({'seed':seed, 'selected':selected, 'candidates':entries, 'examples':examples, 'score_file':prediction_path.name, 'score_sha256':file_hash(prediction_path)})
        print(f'  selected by validation only: {selected}', flush=True)
    result = {'name':name, 'rows':len(values), 'split':split, 'runs':runs, 'benchmark_windows':len(labels), 'summary':{k:summary(runs,k) for k in (*BASELINES,*CANDIDATES,'selected')}}
    if not filtered:
        result['fresh_reference_streams'] = {'seeds':list(FRESH_SEEDS), 'rows_per_stream':2400, 'benchmark_windows':len(fresh_labels), 'note':'Independent realizations of the SAME synthetic generator; not new real-world domains.'}
        result['fresh_summary'] = {k:summary(runs,k,'fresh_evaluation') for k in (*BASELINES,*CANDIDATES,'selected')}
    return result

def main(epochs=300, seeds=(7,42,2026)):
    started = time.time()
    torch.set_num_threads(1); torch.use_deterministic_algorithms(True)
    out = ROOT/'research/extended_training'; (out/'checkpoints').mkdir(parents=True, exist_ok=True)
    frozen_hash = file_hash(ROOT/'research/results.json')
    _, times, values = load_dataset(ROOT/'data/telemetry_dataset.csv')
    synthetic = generate_dynamics()
    generated_times = pd.Series(pd.date_range('2026-01-01', periods=len(synthetic), freq='5min'))
    datasets = [run_dataset('csv_reference', values, times, True, seeds, epochs, out), run_dataset('controlled_dynamics', synthetic, generated_times, False, seeds, epochs, out)]
    report = {'schema_version':1, 'created_at':datetime.now(timezone.utc).isoformat(), 'epoch_budget':epochs, 'seeds':list(seeds), 'elapsed_seconds':time.time()-started, 'methods':{**BASELINES,**CANDIDATES,'selected':'Validation-selected checkpoint'}, 'baseline_report_sha256':frozen_hash,
      'protocol':{'selection':'Lowest reference-validation prediction MSE among two original and three extended candidates, independently per seed. No fault or test labels select the model.', 'optimizer':'AdamW lr=0.001, weight_decay=0.001; ReduceLROnPlateau factor=0.5, patience=10, minimum lr=0.00001; early stop patience=40, gradient clip=1.', 'split':'60% train / 15% validation / 10% threshold calibration / 15% retrospective test', 'calibration':'Separate reference-calibration rank ceil((n+1)*0.9), nominal alpha 0.1; not a guarantee under dependence.', 'training_data':'Same original training partitions as the frozen study; extra epochs and an additional recurrent architecture, not additional real-world observations.'},
      'datasets':datasets, 'limitations':['Original test benchmark has been inspected before: reused comparisons are exploratory, not a fresh confirmatory test.', 'Validation is small on the CSV; repeated tuning can overfit it.', 'Fresh streams use the same synthetic mechanism and fault templates; they do not establish production generalization.', 'Model seeds reuse the same split and evaluation data; standard deviations describe fit variation.', 'Lower normal-validation loss need not improve anomaly detection. All regressions and false alerts are reported.', 'The original paper and seven-model live ensemble retain their frozen checkpoints. This extension is separately versioned.'],
      'sources':[{'title':'PyTorch ReduceLROnPlateau','url':'https://docs.pytorch.org/docs/stable/generated/torch.optim.lr_scheduler.ReduceLROnPlateau.html'}, {'title':'scikit-learn: model selection and evaluation','url':'https://scikit-learn.org/stable/modules/cross_validation.html'}, {'title':'TSB-AD: reliable anomaly-detection benchmarking','url':'https://proceedings.neurips.cc/paper_files/paper/2024/file/c3f3c690b7a99fba16d0efd35cb83b2c-Paper-Datasets_and_Benchmarks_Track.pdf'}]}
    assert file_hash(ROOT/'research/results.json') == frozen_hash
    content = json.dumps(report, indent=2, allow_nan=False)
    (out/'results.json').write_text(content)
    public = ROOT/'ui/public/assets/training-study.json'; public.parent.mkdir(parents=True,exist_ok=True); public.write_text(content)
    print(f'Extended study finished in {report["elapsed_seconds"]:.1f}s; report: {out/"results.json"}', flush=True)

if __name__ == '__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--epochs',type=int,default=300)
    args=parser.parse_args()
    if not 1<=args.epochs<=1000: parser.error('Epoch budget must be between 1 and 1000.')
    main(args.epochs)
