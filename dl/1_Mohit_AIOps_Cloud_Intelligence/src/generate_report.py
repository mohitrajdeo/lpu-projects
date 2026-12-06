"""Generate matching HTML, DOCX, PDF and slides from actual experiment JSON.

Uses only the standard library. PDF is selectable text, DOCX is Office Open XML.
Archived submission claims are never used as measured results.
"""
from pathlib import Path
import html
import json
import textwrap
import zipfile
from xml.sax.saxutils import escape

ROOT=Path(__file__).resolve().parents[1]
NAMES={'temporal_autoencoder':'Temporal CNN autoencoder','isolation_forest':'Isolation Forest',
       'constant_window_ablation':'Constant-window ablation'}


def content(r):
    p=r['provenance']; ev=r['evaluation']; t=r['temporal_autoencoder']
    sections=[]
    def add(title,*paragraphs):sections.append((title,list(paragraphs)))
    add('Abstract',
        'This academic prototype detects anomalies in cloud telemetry using a PyTorch temporal convolutional autoencoder. It learns reference behavior, reconstructs 12 consecutive readings of CPU, memory, latency and socket count, and flags windows whose mean squared error exceeds a validation-calibrated threshold.',
        f"The source contains {r['dataset_rows']} unlabelled rows. Evaluation uses {r['benchmark_windows']} controlled benchmark windows derived from held-out reference data. Results quantify synthetic fault detection; they do not establish real-world incident accuracy or autonomous recovery.",
        'The dashboard exposes input and reconstruction plots, feature errors, training curves, measured comparisons and methodological limitations. Supporting features include Isolation Forest, six searchable runbooks, simulated kernel events and dry-run recommendations.')
    add('Research question and scope',
        'Can a compact neural reconstruction model identify controlled departures from an assumed-normal telemetry reference, and how does it compare with Isolation Forest and a constant-window ablation?',
        'The project demonstrates real neural training and inference. It does not execute remediation commands, deploy kernel probes, invoke an LLM, measure recovery time, or establish production readiness. The source CSV collection provenance is not supplied.')
    add('Data and chronological protocol',
        *[f"{name.title()}: rows [{s['row_start']}, {s['row_end_exclusive']}), {s['rows']} rows, {s['reference_windows']} accepted reference windows; {s['start_timestamp']} to {s['end_timestamp']}." for name,s in p['split'].items()],
        'The original readings occur five minutes apart. A 12-sample window spans 55 minutes between its first and last reading. The sequence length is a sample count, not a millisecond detection interval.',
        p['reference_selection'],
        'Reference selection bounds are learned only on the training period. Whole windows containing out-of-bound points or time gaps are rejected. Row deletion and stitching are prohibited. Validation and test windows do not overlap, and no window crosses a partition boundary.',
        'The reference selection is an explicit health assumption. Because the CSV has no verified incident labels, it cannot establish the true false-positive rate of an unfiltered production stream.')
    add('Neural architecture and objective',
        'Input tensor: batch x 4 features x 12 time steps. Encoder: Conv1d(4,16,kernel=3,padding=1), BatchNorm, ReLU, MaxPool1d(2), Conv1d(16,8,kernel=3,padding=1), BatchNorm, ReLU. Decoder: ConvTranspose1d(8,16,kernel=2,stride=2), BatchNorm, ReLU, Conv1d(16,4,kernel=3,padding=1), Sigmoid.',
        f"Trainable parameters: {t['parameter_count']}. Latent shape: 8 x 6. Its element count equals the 4 x 12 input; temporal pooling and feature transformation create a representation, but this is not a strictly lower-dimensional bottleneck by element count.",
        'Features are divided by fixed scales [100, 100, 1000, 2000]. Inputs are not clipped to those scales during inference, preserving evidence from unusually large readings. Sigmoid constrains reconstruction, not the raw input.',
        'Training minimizes mean squared reconstruction error with AdamW, learning rate 0.003, weight decay 0.0001, batch size 64, seed 42 and deterministic CPU operations. The default epoch budget is 200. Early stopping patience is 25 epochs; weights are chosen by lowest validation loss.',
        f"Epochs completed: {t['epochs_completed']}. Best validation MSE: {t['best_validation_mse']:.9f}. Calibrated window anomaly threshold: {t['validation_anomaly_threshold']:.9f}.",
        'The anomaly score is the mean squared normalized error over all features and time steps. Error divided by threshold is a decision ratio, not a probability. Per-feature errors explain reconstruction mismatch rather than prove a cause.')
    add('Benchmark and comparators',
        'For every held-out reference window, four fault types are injected: gradual memory growth, sudden CPU increase, coupled network latency/socket growth and combined resource pressure. Each fault begins at sample 7 and is evaluated at strengths 0.1, 0.25, 0.5, 1.0 and 1.5. The unchanged reference is also evaluated.',
        f"Class counts: {r['benchmark_class_counts']['reference']} reference windows and {r['benchmark_class_counts']['injected_fault']} injected variants. Fault variants share base windows; they are correlated observations. This prevalence affects precision and F1.",
        'Isolation Forest uses 150 trees and training reference points. Its window score is the maximum point anomaly score. The CNN uses average reconstruction error. Both thresholds are calibrated at the 99th percentile of validation window scores, allowing comparison at a common calibration quantile rather than the same numerical threshold.',
        'The constant-window ablation repeats each individual point across 12 positions, evaluates it using the same CNN weights, and averages point errors. It removes input temporal variation but is not an independently trained static neural network.',
        'The test partition is not used to choose checkpoint weights, reference bounds, training hyperparameters or thresholds. Synthetic strengths are fixed by the benchmark protocol. No benchmark score is used to tune the model.')
    rows=[]
    for key,m in ev.items():
        c=m['confusion_matrix']
        rows.extend([NAMES[key],
            f"Precision {m['precision']:.4f}; recall {m['recall']:.4f}; F1 {m['f1']:.4f}; balanced accuracy {m['balanced_accuracy']:.4f}; ROC AUC {m['roc_auc']:.4f}.",
            f"Confusion counts: TN={c['tn']}, FP={c['fp']}, FN={c['fn']}, TP={c['tp']}. Reference false alerts: {m['reference_false_positive_rate']:.2%}.",
            'Recall by strength: '+', '.join(f"{s}x={v:.2%}" for s,v in m['per_strength_recall'].items())+'.',
            'Recall by fault: '+', '.join(f"{s}={v:.2%}" for s,v in m['per_scenario_recall'].items())+'.',
            f"CPU batch inference time/window: {m['batch_ms_per_window']:.4f} ms. This excludes end-to-end transport, model loading and runbook retrieval."])
    add('Measured results',*rows,
        'Only 24 independent reference windows are available. A single false alert changes the estimated reference false-positive rate by about 4.17 percentage points. These estimates have considerable sampling uncertainty; the study does not claim a tightly estimated production false-alarm rate.')
    delays=[]
    for key,m in ev.items():
        d=m['detection_delay'];delays.append(f"{NAMES[key]}: median delay among detected faults {d['median_detected_only']} samples; missed fault windows {d['missed_fault_windows']}; pre-onset alert windows {d['pre_onset_alert_windows']}; detected windows {d['detected_fault_windows']}.")
    add('Detection delay and interpretation',*delays,
        'Delay uses prefix replay with the earliest available reading repeated to fill a 12-sample window. It is measured from injected onset within a six-sample post-onset horizon. Padding itself may change scores, so pre-onset alerts are reported. This is a diagnostic experiment, not a production streaming validation.',
        'One source sample represents five minutes. A zero-sample delay means detection on the first sampled fault point; it does not imply zero elapsed detection latency. Recovery is not performed and MTTR is not measured.',
        'Compare the ablation alongside the CNN. If it matches or exceeds the CNN, the benchmark does not establish a temporal-context advantage. Large amplitude faults can be detected without learning order. This is a research finding, not a result to omit.')
    add('System and demonstration',
        'FastAPI exposes learned inference and measured experiment results. Requests require exactly 12 samples, finite nonnegative values, and CPU/memory within 0 to 100. Clients are responsible for chronological order and five-minute cadence; request samples have no timestamps.',
        'React provides feature selection, actual/reconstructed curves, score/threshold ratios, attribution, learning curves, fault strengths, comparison tables and downloadable JSON. Host CPU and memory are measured; latency is a load-derived estimate and socket access can fall back to an explicitly labelled synthetic estimate.',
        'The runbook assistant uses offline TF-IDF by default; optional dense embeddings require an additional dependency and model download. Cosine similarity is not calibrated confidence. No shell or SQL command is executed.',
        'Run the project with the virtual environment and python src/service.py, then open http://127.0.0.1:5001. Reproduce training with python src/train_models.py; regenerate artifacts with python src/generate_report.py; validate behavior with python -m pytest -q.')
    add('Limitations and future work',*p['limitations'],
        'Additional limitations: no independent dataset provenance, a small reference sample, one deterministic training seed, validation reused for model selection and threshold calibration, and no independently trained static neural baseline.',
        'Future studies should use an independently sourced labelled dataset, multiple runs, a separate calibration partition, larger reference samples, confidence intervals grouped by source window, separately trained static models and temporal-only anomalies that preserve marginal feature values.',
        'The appropriate conclusion is that this implementation supports explainable neural anomaly detection on an educational controlled-fault benchmark. It does not establish autonomous operations or a universal advantage of temporal deep learning.')
    add('Reproducibility and source evidence',
        f"Dataset SHA-256: {p['dataset_sha256']}",
        'Runtime versions: '+', '.join(f'{k} {v}' for k,v in p['versions'].items())+'.',
        'Primary artifacts: src/experiment.py (partition/window/fault protocol); src/train_models.py (training and evaluation); src/v2_temporal_engine.py (neural model and inference); models/model_metrics.json (measured results); models/benchmark_predictions.json (per-window scores and labels).',
        'The original pre-review models and reports are archived in legacy subdirectories for traceability. Their unsupported accuracy and autonomous-recovery claims are not part of this report.')
    return sections



def research_sections(r):
    sections=[('Research extension: independent baselines and temporal context',[
        'This extension preserves the original CNN experiment and adds a separate protocol. Its scores should not be compared directly with scores from the earlier three-part split.',
        'Four chronological partitions: 60% training, 15% model validation, 10% threshold calibration, and 15% test. Mean and standard deviation are learned only on training references. Validation selects neural checkpoints; calibration selects thresholds; neither uses test labels.',
        'A causal GRU with 16 recurrent units predicts the next reading from preceding readings. An independently trained static 4-16-2-16-4 autoencoder reconstructs individual points. Isolation Forest and a previous-reading persistence predictor provide additional controls. Models have different parameter counts, so this is not a capacity-matched architecture experiment.',
        'Every method receives the same normalized observations and test windows. Its window score is mean prediction/reconstruction error, or mean point outlier score for Isolation Forest. Thresholds use the same finite-sample calibration rank at a nominal 10% alert budget.',
        'The nominal budget is not a guarantee under dependent telemetry or distribution shift. The original CSV is small and unlabelled; reference health remains an assumption.',
        'Training seeds: '+', '.join(map(str,r['seeds']))+'. These vary initialization and minibatch order on fixed datasets and splits, not independent datasets.',
        'The contextual dataset contains 6,000 generated observations from a stable coupled autoregressive process with Gaussian innovations. Generator seed is 31415. It is synthetic, not production cloud telemetry.',
        'The order test rearranges the final six whole multivariate points while preserving their exact values and within-point feature relationships. Static window-mean methods should be invariant. On the original CSV this is an unlabelled sensitivity probe excluded from labelled accuracy; on generated dependent dynamics it is an explicitly controlled contextual fault.'
    ])]
    for dataset in r['datasets']:
        paragraphs=[dataset['data_kind'],
            f"{dataset['reference_groups']} source reference families; {dataset['class_counts']['reference']} reference windows and {dataset['class_counts']['fault']} fault variants."]
        for key,result in dataset['summary'].items():
            paragraphs.append(f"{r['methods'][key]}: mean F1 {result['f1']['mean']:.3f} (seed SD {result['f1']['std_across_seeds']:.3f}); mean balanced accuracy {result['balanced_accuracy']['mean']:.3f} (seed SD {result['balanced_accuracy']['std_across_seeds']:.3f}); mean reference false alerts {result['reference_false_positive_rate']['mean']:.2%}.")
        paragraphs.extend(['Per-run confusion counts, scenario recalls, score changes and learning curves are available in research/results.json and the Research study dashboard tab.',
                           'Per-run descriptive intervals resample whole source families 400 times, preserving fault-variant clusters. Adjacent families can remain dependent. These intervals are conditional summaries, not guaranteed population confidence bounds. Differences in averages do not by themselves establish statistical significance.'])
        if dataset['name']=='controlled_dynamics':
            contextual={key:sum(run['evaluation'][key]['per_scenario_recall']['temporal_reorder'] for run in dataset['runs'])/len(dataset['runs']) for key in r['methods']}
            paragraphs.append('Temporal-reorder mean recall: '+', '.join(r['methods'][key]+' '+format(value,'.1%') for key,value in contextual.items())+'. The simple persistence predictor is also order-sensitive; these results do not establish that deep learning is uniquely necessary for contextual fault detection.')
        sections.append(('Research results: '+dataset['name'],paragraphs))
    sections.append(('Live forecasting and research limitations',[
        'POST /api/research/predict runs the selected saved GRU checkpoint on exactly 12 telemetry readings. Predictions for readings 2 through 12 use only preceding inputs. It returns normalized prediction error, calibrated threshold, error attribution and actual-versus-forecast values. No training occurs during requests.',
        'The research tab shows saved experiment outputs and offers a separate live backend inference button. Saved plots are identified as saved outputs, not presented as fresh inference.',
        *r['limitations'],
        'Reproduce with python src/research_suite.py --seeds 7 42 2026 --epochs 100. Checkpoints and per-window scores are in research/. The synthetic dataset CSV and its SHA-256 are included. Regenerate this report after experiments with python src/generate_report.py.'
    ]))
    return sections


def advanced_sections():
    return [('Advanced interactive demonstrations',[
        'The Advanced demo lab replays 96 held-out source rows with a moving 12-reading context. Each step runs new GRU inference on the backend. Source rows are five minutes apart; browser playback is accelerated and is not live production monitoring.',
        'Controlled CPU, memory and network pressure injections edit subsequent input readings only. Source files and host workloads remain unchanged. Pause, single-step and reset controls support classroom explanation.',
        'An illustrative hysteresis policy opens an alert after two consecutive error ratios above 1 and clears it after three below 0.8. Policy transitions appear on an incident timeline. Existing injected readings remain in the window until they age out. False alerts and failure to clear are possible; no recovery or MTTR claim is made.',
        'What-if analysis compares a replay-window copy with an edited copy. One selected feature is adjusted in the final six readings, bounded to physical/API limits. Both scores and forecasts are computed with real backend inference. Replay history is unchanged.',
        'Optional autograd analysis differentiates normalized prediction MSE with respect to standardized telemetry, including target readings. Absolute local gradients are aggregated into feature shares. This is score sensitivity, not calibrated confidence, causal attribution, or proof of a root cause.',
        'A drift monitor compares at least 30 recent replay readings with training-reference rows. It uses training-quantile histogram Population Stability Index with half-count smoothing, alongside standardized mean shifts. PSI 0.2 is an illustrative heuristic rather than a calibrated statistical decision threshold. Serial dependence and small batches can create noisy flags.',
        'A drift flag does not establish loss of labelled model accuracy or an incident. What-if edits do not alter the drift-analysis history. The system performs no automatic retraining, threshold adaptation, shell action or cloud operation.',
        'Investigation JSON exports contain source metadata, input edits, per-frame scores, alert transitions, drift diagnostics and any what-if comparison. This is evidence of a controlled replay experiment, not an audited production recovery.',
        'Endpoints: GET /api/lab/bootstrap and POST /api/lab/analyze. Replay state and incident buffers belong to each browser session. The backend shares immutable inference models, not a global incident history. See ADVANCED_DEMO_GUIDE.md for a classroom walkthrough.'
    ])]


def expanded_model_sections(r):
    if 'tcn_forecaster' not in r['methods']:return []
    return [('Expanded neural and machine-learning comparisons',[
        'The research extension now evaluates seven approaches: GRU next-step prediction, causal dilated TCN prediction, an independently trained static autoencoder, Isolation Forest, RBF One-Class SVM, persistence, and fixed validation-scaled score fusion.',
        'The TCN projects four features to 16 channels, applies three left-padded causal residual convolutions with kernel size three and dilations 1, 2 and 4, and maps back to four next-reading predictions. Its receptive field is 15 input positions. No future-dependent normalization or right-context padding is used. Inputs are eleven previous readings; targets are the next eleven readings.',
        'GRU, TCN and static AE are trained independently with the same validation/early-stopping protocol, but have different parameter counts. The study does not establish a capacity-matched architecture comparison.',
        'One-Class SVM uses an RBF kernel, nu=0.05 and gamma=scale. A deterministic maximum of 2,000 training points bounds kernel-fit cost. Its scores average negative support scores over the window; they can be negative. Nu is not the calibrated alert rate. Isolation Forest remains a distinct traditional ML control.',
        'Fixed score fusion combines GRU, TCN, Isolation Forest and One-Class SVM. Each component score is centered at its validation median and divided by its validation 90th-percentile-minus-median width, floored at 1e-8. Negative excess evidence is clipped to zero, then the median component evidence is used as the fused score. A separate calibration partition sets its own threshold. No class labels or test outcomes train the fusion weights.',
        'The fusion is a heuristic and can lose to an individual model. Every method is judged against its own saved threshold. Raw scores have different signs and scales and must not be interpreted as a common confidence scale.',
        'ROC and precision-recall curves describe the saved held-out benchmark scores. Curves are not used to select deployed thresholds, model weights or fusion settings. Selecting an operating point after inspecting test outcomes would require fresh evaluation.',
        'Live model comparison uses the same saved neural and classical artifacts as evaluation. Export-consistency tests check live scores against recorded per-window benchmark scores. The classroom tour runs a reference, a controlled memory drift and an order-only sensitivity example, then explains disagreement, seed variation and evaluation.',
        'The seed-range plot uses minimum, maximum and mean GRU forecasts across recorded initializations on the same dataset. It is fit variability rather than a calibrated prediction interval; narrow agreement can still be wrong. Votes from related models likewise do not establish a probability or accuracy guarantee.',
        'The presenter toolbar keeps navigation available while scrolling. Comparison exports include shared input, all model decisions, calibration thresholds, forecasts, seed ranges, reference scores and explicit source interpretations. No actual cloud workload or remediation action is performed.'
    ])]


def write_docx(path,sections):
    paragraphs=[]
    for title,paras in sections:
        paragraphs.append(f'<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>{escape(title)}</w:t></w:r></w:p>')
        for text in paras:
            paragraphs.append(f'<w:p><w:r><w:t xml:space="preserve">{escape(text)}</w:t></w:r></w:p>')
    document='<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'+''.join(paragraphs)+'<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1080" w:right="1080" w:bottom="1080" w:left="1080"/></w:sectPr></w:body></w:document>'
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/></Types>')
        z.writestr('_rels/.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr('word/document.xml',document)
        z.writestr('word/_rels/document.xml.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>')
        z.writestr('word/styles.xml','<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:pPr><w:spacing w:after="160"/></w:pPr><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:sz w:val="22"/></w:rPr></w:style><w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="Heading 1"/><w:basedOn w:val="Normal"/><w:pPr><w:keepNext/><w:spacing w:before="300" w:after="160"/></w:pPr><w:rPr><w:b/><w:sz w:val="30"/></w:rPr></w:style></w:styles>')


def write_pdf(path,sections):
    # A dependency-free, selectable-text PDF. Detailed charts are in the dashboard.
    lines=[]
    for title,paras in sections:
        lines.extend(['',title.upper(),''])
        for para in paras:
            ascii_text=para.replace('→',' -> ').encode('ascii','replace').decode()
            lines.extend(textwrap.wrap(ascii_text,92,break_long_words=False));lines.append('')
    pages=[lines[i:i+52] for i in range(0,len(lines),52)]
    objects=[b'',b'',b'<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>']
    page_ids=[]
    for page_no,page in enumerate(pages,1):
        page_id=len(objects)+1;content_id=page_id+1;page_ids.append(page_id)
        commands=['BT /F1 9 Tf 45 790 Td 13 TL']
        for line in page:
            line=line.replace('\\','\\\\').replace('(','\\(').replace(')','\\)')
            commands.append(f'({line}) Tj T*')
        commands.extend(['ET',f'BT /F1 8 Tf 45 30 Td (Cloud Telemetry Lab v3 - {page_no}/{len(pages)}) Tj ET'])
        stream='\n'.join(commands).encode('ascii')
        objects.append(f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>'.encode())
        objects.append(f'<< /Length {len(stream)} >>\nstream\n'.encode()+stream+b'\nendstream')
    objects[0]=b'<< /Type /Catalog /Pages 2 0 R >>'
    objects[1]=f'<< /Type /Pages /Count {len(pages)} /Kids [{" ".join(f"{i} 0 R" for i in page_ids)}] >>'.encode()
    output=bytearray(b'%PDF-1.4\n');offsets=[0]
    for i,obj in enumerate(objects,1):
        offsets.append(len(output));output.extend(f'{i} 0 obj\n'.encode()+obj+b'\nendobj\n')
    xref=len(output);output.extend(f'xref\n0 {len(objects)+1}\n0000000000 65535 f \n'.encode())
    for offset in offsets[1:]:output.extend(f'{offset:010d} 00000 n \n'.encode())
    output.extend(f'trailer\n<< /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode())
    path.write_bytes(output)


def main():
    r=json.loads((ROOT/'models/model_metrics.json').read_text())
    if r.get('schema_version')!=3:raise ValueError('Train the v3 experiment first.')
    title='Temporal Deep Learning for Cloud Telemetry Anomaly Detection'
    sections=[(title,['University deep learning project | Mohit Raj Deo | v3',
                         'Measured results, reproducible methods and explicit limitations.'])]+content(r)
    research_path=ROOT/'research/results.json'
    research=json.loads(research_path.read_text()) if research_path.exists() else None
    if research:
        sections.extend(research_sections(research))
        sections.extend(expanded_model_sections(research))
    if (ROOT/'src/advanced_lab.py').exists():sections.extend(advanced_sections())
    out=ROOT/'final_report';out.mkdir(exist_ok=True)
    body=''.join('<section><h2>'+html.escape(t)+'</h2>'+''.join('<p>'+html.escape(p)+'</p>' for p in paras)+'</section>' for t,paras in sections)
    css='body{font:16px/1.65 system-ui,sans-serif;color:#18181b;max-width:850px;margin:50px auto;padding:24px}h1,h2{line-height:1.2}h2{margin-top:36px;font-size:24px}p{overflow-wrap:anywhere}@media print{body{font-size:11pt;margin:0}h2{break-after:avoid}p{orphans:3;widows:3}}'
    (out/'FINAL_PROJECT_REPORT.html').write_text(f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title><style>{css}</style><main>{body}</main></html>')
    write_docx(out/'FINAL_PROJECT_REPORT.docx',sections)
    write_pdf(out/'FINAL_PROJECT_REPORT.pdf',sections)
    from build_presentation import build_presentation
    manifest=build_presentation()
    print(f'Generated matching HTML, DOCX, PDF and {manifest["slide_count"]} animated slides from measured experiment artifacts.')

if __name__=='__main__':main()
