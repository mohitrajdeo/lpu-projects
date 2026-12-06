"""Build the offline animated university deck from measured project artifacts.

No model is trained here. Example forecasts, reconstruction, gradients and replay
scores are computed from saved checkpoints and labelled as saved outputs.
"""
from pathlib import Path
import html
import json
import math
import hashlib
import base64
import numpy as np
import torch
from experiment import load_dataset,inject_fault,API_FEATURES
from v2_temporal_engine import AIOpsTemporalEngineV2
from model_arena import arena_window,compare_models
from advanced_lab import bootstrap,analyze
from research_inference import predict_window

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'presentation'
E=lambda value:html.escape(str(value))
COLORS=['#356be3','#aa5a22','#65932b','#7e54ab','#293c50']

def graph(series,labels,title='',log=False,onset=None,width=690,height=330):
    """Inline SVG with real numeric coordinates; no remote chart dependencies."""
    vals=[float(x) for s in series for x in s['values']]
    transform=(lambda x:math.log10(max(x,1e-12))) if log else float
    low=min(map(transform,vals));high=max(map(transform,vals));pad=max((high-low)*.12,1e-6)
    low=low-pad if log or low<0 else max(0,low-pad);high+=pad
    left,right,top,bottom=73,17,25,49
    xx=lambda i:left+i*(width-left-right)/max(1,len(labels)-1)
    yy=lambda value:height-bottom-(transform(float(value))-low)*(height-top-bottom)/(high-low)
    pieces=[f'<svg class="figure" viewBox="0 0 {width} {height}" role="img" aria-label="{E(title)}"><title>{E(title)}</title>']
    for part in (0,.25,.5,.75,1):
        tick=low+part*(high-low);value=10**tick if log else tick;y=height-bottom-part*(height-top-bottom)
        label=f'{value:.0e}' if log or abs(value)<.01 else f'{value:.1f}'
        pieces.append(f'<line class="gridline" x1="{left}" x2="{width-right}" y1="{y}" y2="{y}"/><text class="axis" x="{left-10}" y="{y+5}" text-anchor="end">{label}</text>')
    stride=max(1,len(labels)//6)
    for i,label in enumerate(labels):
        if i==0 or i==len(labels)-1 or i%stride==0:pieces.append(f'<text class="axis" x="{xx(i)}" y="{height-18}" text-anchor="middle">{E(label)}</text>')
    if onset is not None:
        pieces.append(f'<line x1="{xx(onset)}" x2="{xx(onset)}" y1="{top}" y2="{height-bottom}" stroke="#aa5a22" stroke-dasharray="4 5"/><text class="axis" x="{xx(onset)+5}" y="20">Input edit begins</text>')
    for i,s in enumerate(series):
        points=' '.join(f'{xx(j):.2f},{yy(value):.2f}' for j,value in enumerate(s['values']))
        dashed=s.get('dashed',False)
        dash=' stroke-dasharray="7 5"' if dashed else ' pathLength="1"'
        pieces.append(f'<polyline class="chart-line {"" if dashed else "draw"}" fill="none" stroke="{s.get("color",COLORS[i%len(COLORS)])}" points="{points}"{dash}/>')
    pieces.append('</svg><div class="legend">')
    pieces.extend(f'<span><i style="background:{s.get("color",COLORS[i%len(COLORS)])}"></i>{E(s["label"])}{" (dashed)" if s.get("dashed") else ""}</span>' for i,s in enumerate(series))
    pieces.append('</div>')
    return ''.join(pieces)

def svg_wrap(body,title,width=1100,height=340):
    marker='arrow-'+hashlib.sha256(title.encode()).hexdigest()[:8]
    body=body.replace('url(#arrow)',f'url(#{marker})')
    return f'<svg xmlns="http://www.w3.org/2000/svg" class="figure" viewBox="0 0 {width} {height}" role="img" aria-label="{E(title)}"><title>{E(title)}</title><defs><marker id="{marker}" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto"><path d="M0 0 L6 3 L0 6" fill="#748697"/></marker></defs>{body}</svg>'


def architecture():
    nodes=[('Readings','4 features × 12 steps'),('Normalize','Training-only scales'),('Learned model','Reconstruct / predict'),('Error + threshold','Calibration reference'),('Explain','Features + runbooks')]
    body=[]
    for i,(title,caption) in enumerate(nodes):
        x=12+i*221
        if i<4:body.append(f'<path d="M{x+199} 135 H{x+220}" stroke="#748697" stroke-width="2" marker-end="url(#arrow)"/>')
        body.append(f'<rect class="node" x="{x}" y="85" width="199" height="100" rx="12"/><text x="{x+99}" y="123" text-anchor="middle" font-size="20" font-weight="600">{title}</text><text x="{x+99}" y="154" text-anchor="middle" font-size="14" fill="#586677">{caption}</text>')
    body.append('<circle class="packet" cx="116" cy="210" r="6"/><text x="550" y="265" font-size="18" text-anchor="middle" fill="#586677">Telemetry goes in. Evidence and a dry-run recommendation come out.</text>')
    return svg_wrap(''.join(body),'Project inference architecture',1110,300)

def cnn_diagram():
    dims=[(4,12,'Input'),(16,12,'Conv1d + ReLU'),(8,6,'Pool + Conv1d'),(16,12,'Transpose conv'),(4,12,'Reconstruction')]
    body=[]
    for i,(channels,length,title) in enumerate(dims):
        x=35+i*217;y=65
        if i<4:body.append(f'<path d="M{x+169} 155 H{x+210}" stroke="#748697" stroke-width="2" marker-end="url(#arrow)"/>')
        for k in range(min(channels,8)):
            body.append(f'<rect x="{x+k*5}" y="{y+k*5}" width="125" height="155" rx="5" fill="{("#dce7fa" if i%2==0 else "#dce8bd")}" stroke="#8296ae"/>')
        body.append(f'<text x="{x+80}" y="265" text-anchor="middle" font-size="19" font-weight="600">{title}</text><text x="{x+80}" y="294" text-anchor="middle" font-size="19">{channels} × {length}</text>')
    return svg_wrap(''.join(body),'Temporal CNN autoencoder dimensions',1130,340)

def tcn_diagram():
    body=[];rows=[(270,'Inputs'),(200,'Dilation 1'),(130,'Dilation 2'),(60,'Dilation 4')]
    for row,(y,label) in enumerate(rows):
        body.append(f'<text x="8" y="{y+6}" font-size="17">{label}</text>')
        for index in range(11):
            x=190+index*72
            if row:
                d=(1,2,4)[row-1]
                for offset in (0,d,2*d):
                    parent=index-offset
                    if parent>=0:body.append(f'<line x1="{190+parent*72}" y1="{rows[row-1][0]-9}" x2="{x}" y2="{y+9}" stroke="#a8b6c5" stroke-width="1"/>')
            body.append(f'<circle class="pulse-node" cx="{x}" cy="{y}" r="10" fill="{("#356be3" if row%2==0 else "#78a72d")}" style="animation-delay:{index*.09}s"/>')
    body.append('<text x="550" y="325" text-anchor="middle" font-size="17" fill="#586677">Connections point from earlier inputs toward later predictions. No future context.</text>')
    return svg_wrap(''.join(body),'Causal TCN dependency pattern',1060,350)

def classic_diagram():
    rng=np.random.default_rng(8);pts=rng.normal([230,180],[65,35],(42,2));body=[]
    body.append('<rect x="45" y="45" width="430" height="265" fill="#fff" stroke="#d8dedc" rx="12"/>')
    body.append('<ellipse cx="230" cy="180" rx="150" ry="91" fill="#e7efdb" stroke="#7e9b4b" stroke-width="2"/>')
    for x,y in pts:body.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="#356be3"/>')
    for x,y in [(420,80),(425,265),(95,72)]:body.append(f'<circle cx="{x}" cy="{y}" r="7" fill="#b5632a"/>')
    for x in (115,305,370):body.append(f'<line x1="{x}" x2="{x}" y1="65" y2="290" stroke="#718195" stroke-dasharray="5 5"/>')
    body.append('<text x="260" y="342" font-size="17" text-anchor="middle">A 2D schematic. Actual models use four features.</text>')
    body.append('<text x="540" y="104" font-size="24" font-weight="600">Isolation Forest</text><text x="540" y="140" font-size="20">Unusual points are easier to isolate.</text><text x="540" y="214" font-size="24" font-weight="600">One-Class SVM</text><text x="540" y="250" font-size="20">An RBF kernel learns reference support.</text>')
    return svg_wrap(''.join(body),'Illustrative point anomaly detector concepts',1050,370)

def bars(dataset,research):
    pieces=['<div class="bars">']
    for i,(key,name) in enumerate(research['methods'].items()):
        value=dataset['summary'][key]['balanced_accuracy']
        pieces.append(f'<div class="bar-row {"fusion" if key=="score_fusion" else ""}"><span>{E(name)}</span><div class="bar-track"><i style="--value:{value["mean"]*100:.3f}%;--delay:{i*.08}s"></i></div><strong><span data-count="{value["mean"]*100:.3f}" data-digits="1">{value["mean"]*100:.1f}</span>%</strong></div>')
    pieces.append('</div>')
    return ''.join(pieces)

def table(headers,rows):
    return '<table class="compact-table"><thead><tr>'+''.join(f'<th>{E(x)}</th>' for x in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{E(x)}</td>' for x in row)+'</tr>' for row in rows)+'</tbody></table>'

def build_presentation():
    torch.set_num_threads(1)
    OUT.mkdir(exist_ok=True);(OUT/'assets').mkdir(exist_ok=True)
    original=json.loads((ROOT/'models/model_metrics.json').read_text());research=json.loads((ROOT/'research/results.json').read_text())
    _,_,csv=load_dataset(ROOT/'data/telemetry_dataset.csv');base=csv[1200:1212]
    engine=AIOpsTemporalEngineV2()
    to_points=lambda a:[dict(zip(API_FEATURES,map(float,row))) for row in a]
    cnn_normal=engine.evaluate_temporal_window(to_points(base));fault,_=inject_fault(base,'memory_leak',1)
    cnn_fault=engine.evaluate_temporal_window(to_points(fault))
    arena={}
    for scenario in ('reference','memory_drift','temporal_reorder'):
        source=arena_window('controlled_dynamics',scenario,7)
        arena[scenario]={'source':source,'result':compare_models(source['window'],'controlled_dynamics',7)}
    source=bootstrap();points=source['points'];original_window=[{k:p[k] for k in API_FEATURES} for p in points[:12]]
    edited=[p.copy() for p in original_window]
    for p in edited[6:]:p['memory']=min(100,p['memory']+20)
    before=predict_window(original_window,'controlled_dynamics',7);after=analyze(edited,original_window,'controlled_dynamics',7,True)
    recent=[{k:p[k] for k in API_FEATURES} for p in points[:40]]
    for p in recent[20:]:p['memory']=min(100,p['memory']+25)
    drift=analyze(recent[-12:],recent,'controlled_dynamics',7,False)['drift']
    replay=[];history=[];active=False;high=0;low=0;events=[]
    for i,p in enumerate(points[:54]):
        row={k:p[k] for k in API_FEATURES}
        if 16<=i<27:row['memory']=min(100,row['memory']+25)
        history.append(row)
        if len(history)<12:continue
        response=predict_window(history[-12:],'controlled_dynamics',7);ratio=response['threshold_ratio']
        high=high+1 if ratio>1 else 0;low=low+1 if ratio<.8 else 0
        if not active and high>=2:active=True;events.append({'event':'ALERT OPENED','reading':i+1})
        elif active and low>=3:active=False;events.append({'event':'ALERT CLEARED','reading':i+1})
        replay.append({'reading':i+1,'ratio':ratio,'active':active,'injected':16<=i<27})
    slides=[]
    def add(title,body,notes,section='METHOD',dark=False,extra=''):
        slides.append({'title':title,'body':body,'notes':notes,'section':section,'dark':dark,'extra':extra})
    add('Cloud Telemetry Lab', '<img class="cover-photo" src="assets/server-room-cover.png" alt="Illustrative server-room aisle with black equipment racks and green status lights"><div class="cover-shade"></div><div class="wordmark reveal">Cloud Telemetry Lab</div><h1 class="reveal" style="--delay:.1s">Learning the<br>shape of<br>an incident.</h1><p class="lead reveal" style="--delay:.2s">Deep learning, machine learning, and explainable cloud telemetry.</p><div class="byline reveal" style="--delay:.3s"><strong>Mohit Raj Deo</strong><span>INT422 · Registration 12323329 · Roll 62</span></div><span class="image-caption">AI-generated illustration · not the project’s hardware</span>',
        'Introduce the project as an undergraduate deep learning system for telemetry anomaly detection. The neural models and inference are real. The cover is an illustrative generated image, not a deployment photograph. The presentation combines a reconstruction model, causal predictors, traditional ML controls and an interactive teaching application. State that the benchmark includes controlled synthetic faults, rather than claiming verified production incident accuracy.',section='INTRODUCTION',dark=True,extra='cover')
    add('When does unusual behavior become an incident?', '<div class="two-col"><div><p class="lead reveal">A rising memory value is useful. A changing sequence can tell a richer story.</p><ul><li class="reveal" style="--delay:.1s">Observe resource behavior.</li><li class="reveal" style="--delay:.2s">Detect a departure from learned reference patterns.</li><li class="reveal" style="--delay:.3s">Explain the evidence before suggesting an action.</li></ul></div><div class="panel reveal" style="--delay:.15s"><h3>A controlled classroom example</h3>'+graph([{'label':'Memory usage','values':fault[:,1].tolist()}],list(range(1,13)),'Controlled memory increase',onset=6)+'<p class="note">Edited input data. No memory leak is created on the host.</p></div></div>',
        'Use the memory plot to motivate the problem. The input change begins at reading seven. It is a controlled edit to held-out data; the computer is not being stressed. The practical question is whether a model recognizes a pattern unlike its reference examples, and whether an operator can inspect the evidence. A detector alert is not itself proof of a particular root cause.',section='PROBLEM')
    grid=['<div class="window-grid"><span></span>']+[f'<span class="col-label">{i+1}</span>' for i in range(12)]
    for j,key in enumerate(('CPU','RAM','Latency','Sockets')):
        grid.append(f'<span class="row-label">{key}</span>')
        for i in range(12):
            v=float(base[i,j]);scale=(100,100,1000,2000)[j];intensity=min(.85,.12+v/scale*.7)
            grid.append(f'<span class="cell" style="--intensity:{intensity};--delay:{(i+j)*.025}s">{v:.0f}</span>')
    grid.append('</div>')
    add('Four signals. Twelve consecutive readings.', '<p class="lead reveal">Each neural input window contains 48 measurement values.</p>'+''.join(grid)+'<div class="four-col"><div><h3>CPU</h3><p>Processor utilization (%)</p></div><div><h3>Memory</h3><p>RAM utilization (%)</p></div><div><h3>Latency</h3><p>Response delay (ms)</p></div><div><h3>Sockets</h3><p>Active connections</p></div></div><p class="note">Source readings are five minutes apart. Twelve readings span 55 minutes from first to last.</p>',
        'Explain the input shape: batch × time × features for forecasting and batch × features × time for the convolutional autoencoder. The table contains actual held-out educational CSV values rounded for display. The normalized model still receives numerical values at full precision. Five-minute cadence matters: a 12-step window is not a millisecond stream.',section='DATA')
    add('Three data sources, with different meanings.', '<div class="three-col"><div class="panel reveal"><span class="tag blue">EDUCATIONAL CSV</span><div class="statline"><strong data-count="1500" data-digits="0">1,500</strong></div><h3>Unlabelled observations</h3><p>Original collection provenance is not supplied. Reference health is assumed by a train-derived filter.</p></div><div class="panel reveal" style="--delay:.1s"><span class="tag">GENERATED DYNAMICS</span><div class="statline"><strong data-count="6000" data-digits="0">6,000</strong></div><h3>Known synthetic context</h3><p>A coupled autoregressive process makes temporal dependence explicit and reproducible.</p></div><div class="panel reveal" style="--delay:.2s"><span class="tag orange">HOST SAMPLING</span><div class="statline"><strong>psutil</strong></div><h3>Local measurements</h3><p>CPU and RAM are measured. Latency is estimated. Socket access can use a labelled fallback.</p></div></div><p class="note">None of these sources establishes production incident accuracy on its own.</p>',
        'Keep the data-source distinctions precise. The original CSV is educational and unlabelled, so no claim about real production collection is justified. The generated dataset uses a known coupled autoregressive process and a fixed seed, allowing controlled contextual experiments. Local sampling is useful for the application demo, but its estimated latency should not be described as a network probe.',section='DATA')
    add('A pipeline from readings to inspectable evidence.', '<p class="lead reveal">Detection is the start of an investigation, not an automatic repair.</p><div class="reveal" style="--delay:.1s">'+architecture()+'</div><div class="three-col"><div><h3>Neural inference</h3><p>Reconstruct a window or predict its next readings.</p></div><div><h3>Reference calibration</h3><p>Compare error with a saved threshold.</p></div><div><h3>Operator evidence</h3><p>Show feature errors, drift and a dry-run runbook.</p></div></div>',
        'Walk through each stage of the architecture. The animated dot is a visual teaching aid, not a live packet capture. Scaling and reference selection are learned from training only. The runbook feature supports interpretation; recommendations are dry-run and diagnostic text is rule-based. No LLM, eBPF deployment or autonomous shell execution is implied.',section='SYSTEM')
    add('What belongs to deep learning—and what does not?', table(['Approach','What it learns','How it uses time'],[['CNN autoencoder','A learned reconstruction of telemetry','Convolutions over a 12-reading window'],['GRU / causal TCN','Next-reading prediction','Earlier readings predict the next'],['Static autoencoder','A learned reconstruction of one point','No sequence context'],['Isolation Forest / One-Class SVM','Unusual-point isolation or reference support','Window averages of point scores'],['Persistence / fixed fusion','No learned forecasting weights / fixed score combination','A control / combined evidence']])+'<p class="note">Deep learning is a branch of machine learning. Here “traditional ML” distinguishes the non-neural models.</p>',
        'Use this slide to answer a likely viva question. The project is genuinely deep learning because PyTorch neural weights are trained with backpropagation. Isolation Forest and One-Class SVM are traditional ML, while retrieval, alert rules and explanatory templates are supporting software. More models do not automatically make a project more advanced; the independent controls and careful evaluation are what strengthen the evidence.',section='METHOD')
    add('The original neural model reconstructs its input.', '<div class="reveal">'+cnn_diagram()+'</div><div class="two-col"><div><p><strong>Objective:</strong> minimize normalized mean squared reconstruction error.</p><p><strong>Learned parameters:</strong> 1,148.</p></div><div><p><strong>Decision:</strong> error above the validation-calibrated threshold triggers a window alert.</p><p class="note">The 8 × 6 latent tensor has the same element count as the 4 × 12 input. Pooling does not create a strictly smaller bottleneck here.</p></div></div>',
        'Describe the convolutional encoder, temporal pooling and transposed-convolution decoder. Batch normalization and ReLU appear in the implemented architecture; the output uses sigmoid after fixed feature scaling. The shape changes are exact. Be transparent that the latent tensor contains 48 elements, equal to the input count, so do not claim strict dimensional compression by element count.',section='DEEP LEARNING')
    cnn_views={}
    for key,result in [('baseline',cnn_normal),('memory',cnn_fault)]:
        cnn_views[key]={'chart':graph([{'label':'Actual memory','values':[r[1] for r in result['input_series']]},{'label':'Reconstructed memory','values':[r[1] for r in result['reconstructed_series']],'dashed':True}],list(range(1,13)),'Actual versus reconstructed memory',onset=None if key=='baseline' else 6),'score':result['reconstruction_loss_mse'],'ratio':result['threshold_ratio'],'verdict':'ANOMALY' if result['is_anomaly'] else 'WITHIN BASELINE'}
    add('Watch reconstruction error respond to an input edit.', '<div class="two-col wide"><div><p class="lead">A normal-looking reconstruction can become a mismatch.</p><div class="button-row"><button class="demo-button active" data-cnn="baseline">Reference</button><button class="demo-button" data-cnn="memory">Memory increase</button></div><div class="evidence-row"><span>Window MSE</span><strong id="cnn-score">'+f'{cnn_normal["reconstruction_loss_mse"]:.6f}'+'</strong></div><div class="evidence-row"><span>Error / threshold</span><strong id="cnn-ratio">'+f'{cnn_normal["threshold_ratio"]:.2f}×'+'</strong></div><span class="tag" id="cnn-verdict">'+cnn_views['baseline']['verdict']+'</span><p class="note">Saved PyTorch outputs. This slide does not run inference in the browser.</p></div><div id="cnn-chart" class="panel">'+cnn_views['baseline']['chart']+'</div></div>',
        'Click Reference and Memory increase to compare saved outputs from the same trained checkpoint. The chart is not a fabricated UI screenshot: it is an authored plot of actual model outputs generated for the deck. The threshold belongs to this model, not a universal resource limit. Error divided by threshold is a decision ratio rather than a probability.',section='DEEP LEARNING')
    curve=original['learning_curve']
    add('Training loss is evidence of fitting—not generalization.', '<div class="two-col wide"><div><p class="lead">Train on reference windows. Select weights on validation.</p><ul><li>AdamW optimization and backpropagation.</li><li>Early stopping with a saved best checkpoint.</li><li>Held-out evaluation is still required.</li></ul><p class="note">Original CNN study: separate three-part protocol. Research predictors use four disjoint partitions.</p></div><div class="panel">'+graph([{'label':'Training MSE','values':[r['train_mse'] for r in curve]},{'label':'Validation MSE','values':[r['validation_mse'] for r in curve],'dashed':True}], [r['epoch'] for r in curve],'CNN learning curve: MSE on logarithmic scale',log=True)+'<p class="note">MSE on a logarithmic vertical scale · saved learning curve</p></div></div>',
        'Explain why a decreasing training curve is not a detection-accuracy result. Validation selects the best checkpoint and supports early stopping. In the original CNN study, validation also calibrates the threshold; the later research study improves this by using a fourth, separate calibration period. The log scale makes early and late loss values visible without changing their meaning.',section='TRAINING')
    reference=arena['reference']['result'];actual=reference['actual'];gru=reference['forecasts']['gru_forecaster'];tcn=reference['forecasts']['tcn_forecaster']
    add('The GRU predicts what comes next.', '<div class="two-col"><div><div class="equation">read x₁ … xₜ<br><strong>hidden state hₜ</strong><br>predict xₜ₊₁</div><p>16 recurrent units. 1,124 learned parameters.</p><p class="note">The prediction for reading t cannot use t or later readings as an input.</p></div><div class="panel">'+graph([{'label':'Actual memory','values':[p[1] for p in actual[1:]]},{'label':'GRU next-step forecast','values':[p[1] for p in gru],'dashed':True}],list(range(2,13)),'Saved GRU causal forecast')+'</div></div><p class="note">A new hidden state summarizes preceding readings; it is not proof of a physical root cause.</p>',
        'Describe recurrent state and the reset/update gating idea in simple terms. The GRU receives earlier readings and predicts the next reading; targets are not input features for their own predictions. The graph uses saved forecasts for a held-out synthetic reference window. State that the model is deliberately small for this dataset and CPU demo.',section='DEEP LEARNING')
    add('The TCN learns context with causal convolutions.', '<p class="lead">A second temporal architecture provides an independent comparison.</p>'+tcn_diagram()+'<div class="three-col"><div><h3>Left padding</h3><p>No right-side future readings.</p></div><div><h3>Dilations 1, 2, 4</h3><p>A receptive field of 15 input positions.</p></div><div><h3>2,500 parameters</h3><p>Different capacity from the GRU.</p></div></div>',
        'The authored diagram shows causal dependency geometry rather than a trained activation map. Dilated convolutions expand the receptive field without accessing future readings. The implementation has no normalization across future time positions. It is independently trained under the same partition/early-stopping rules as the GRU, but the parameter counts differ, so performance differences are not a capacity-matched architecture conclusion.',section='DEEP LEARNING')
    add('Traditional ML supplies different controls.', classic_diagram()+'<div class="two-col"><p><strong>Isolation Forest:</strong> 150 trees; point scores averaged over the research window.</p><p><strong>One-Class SVM:</strong> RBF kernel; at most 2,000 deterministic training points; nu = 0.05.</p></div><p class="note">SVM nu is not the calibrated alert rate. Raw anomaly scores can be negative.</p>',
        'Explain the two traditional ML approaches using the explicitly schematic 2D image. The actual models use all four telemetry features. Their research window scores average point anomaly scores, unlike the original CNN study’s max aggregation for its IF baseline. Each method has its own separately calibrated threshold. The SVM training-point budget keeps kernel fitting practical on CPU.',section='MACHINE LEARNING')
    add('Seven methods answer the same benchmark question.', table(['Method','Role','Learns temporal context?'],[[name, {'gru_forecaster':'Recurrent next-step model','tcn_forecaster':'Dilated convolution next-step model','static_autoencoder':'Point reconstruction control','isolation_forest':'Tree-based isolation','one_class_svm':'Kernel reference support','persistence':'Previous-reading prediction rule','score_fusion':'Fixed median evidence combination'}[key], 'Yes' if key in ('gru_forecaster','tcn_forecaster') else 'Order-sensitive rule' if key=='persistence' else 'Combines temporal + static' if key=='score_fusion' else 'No'] for key,name in research['methods'].items()]),
        'Position the model set as independent task controls, not a model zoo that guarantees quality. Persistence is particularly important: a simple rule can detect temporal changes too. The static neural autoencoder checks whether neural reconstruction alone is sufficient. Fixed fusion can combine evidence but is neither a learned fault classifier nor a calibrated probability.',section='EXPERIMENT')
    add('Keep fitting, selection, calibration and testing apart.', '<p class="lead">The research protocol uses four disjoint chronological periods.</p><div class="split-bar"><div class="split-train" style="width:60%">Training · 60%<span>Fit weights and scales</span></div><div class="split-valid" style="width:15%">15%<span>Validation</span></div><div class="split-cal" style="width:10%">10%<span>Calibration</span></div><div class="split-test" style="width:15%">15%<span>Test</span></div></div>'+table(['Period','Generated rows','Purpose'],[['Training','0–3599','Fit neural/ML models and normalization'],['Validation','3600–4499','Choose neural checkpoint; scale fusion evidence'],['Calibration','4500–5099','Choose each method’s decision threshold'],['Test','5100–5999','Final controlled benchmark only']])+'<p class="note">Windows never cross partition boundaries. Reject unsuitable windows; never delete rows and stitch across time gaps.</p>',
        'Walk through the four periods. Splits happen before window construction, so no sequence spans train and test. Reference selection and normalization use training only. Validation selects weights and sets component scaling for fixed fusion. Calibration independently sets decision thresholds using a finite-sample rank at a nominal 10% budget. Temporal dependence prevents a distribution-free future false-alert guarantee.',section='EXPERIMENT')
    add('Controlled faults have known edits—not production labels.', '<div class="three-col"><div class="panel reveal"><h3>CPU spike</h3><div class="equation">xCPU + 4σ × s</div><p>Half and full strengths applied from reading seven.</p></div><div class="panel reveal" style="--delay:.1s"><h3>Memory drift</h3><div class="equation">xRAM + 4σ × ramp</div><p>A gradual change across the final six readings.</p></div><div class="panel reveal" style="--delay:.2s"><h3>Temporal reorder</h3><div class="equation">same points<br>new order</div><p>A contextual perturbation in known generated dynamics.</p></div></div><p class="note">σ comes from training normalization. On the original unlabelled CSV, reorder is only a sensitivity probe and is excluded from labelled accuracy.</p>',
        'Describe the actual research fault definitions. Sigma is the training standard deviation, and percentages are clipped to valid bounds. The transformations are fixed by the protocol; labels describe controlled edits, not independently verified incidents. Whole-point reorder is only given an incident label in the explicitly synthetic dynamics benchmark. Do not relabel unknown CSV ordering as ground-truth failure.',section='EXPERIMENT')
    ordered=arena['temporal_reorder']['source']['window'];normal=arena['reference']['source']['window']
    token=lambda rows,change=False:'<div class="token-row">'+''.join(f'<span class="sample-token {"changed" if change else ""}">{r["cpu"]:.1f}</span>' for r in rows[6:])+'</div>'
    delta_rows=[[research['methods'][key],f'{arena["reference"]["result"]["decisions"][key]["score"]:.5f}',f'{arena["temporal_reorder"]["result"]["decisions"][key]["score"]:.5f}'] for key in ('gru_forecaster','tcn_forecaster','static_autoencoder','one_class_svm')]
    add('Same multivariate points. A different sequence.', '<div class="two-col"><div><h3>Final six CPU readings · original</h3>'+token(normal)+'<h3>Final six readings · reordered</h3>'+token(ordered,True)+'<p>Each whole four-feature point moves together.</p><p class="note">Only CPU is printed on these tokens. All four values are preserved.</p></div><div>'+table(['Method','Original score','Reordered score'],delta_rows)+'<p class="note">These are real saved scores for the first fixed example. A reorder can lower error or produce no alert. Temporal sensitivity is not guaranteed correct detection.</p></div></div>',
        'Use the token illustration to explain a temporal-only intervention. The static point models are mathematically invariant apart from floating-point rounding. Temporal models may change their scores, but a changed order need not increase error or trigger an alert. This particular first example is deliberately not selected for a dramatic outcome. Use the full benchmark to discuss recall rather than cherry-picking a demonstration.',section='EXPERIMENT')
    fusion=arena['memory_drift']['result'];evidence=[]
    for key,parameters in fusion['fusion']['validation_scaling'].items():
        rawscore=fusion['decisions'][key]['score'];excess=max(0,(rawscore-parameters['center'])/parameters['width']);evidence.append((research['methods'][key],rawscore,excess))
    add('Fusion combines evidence, then calibrates again.', '<div class="two-col"><div><div class="equation">eᵢ = max(0, (sᵢ − medianᵥ)/widthᵥ)<br><strong>fusion = median(e₁ … e₄)</strong></div><p>Scaling uses validation. The decision threshold uses the separate calibration period.</p><p class="note">The rule is fixed. No test labels train fusion weights, and fusion can underperform a component.</p></div><div>'+table(['Component','Raw score','Scaled excess'],[[name,f'{score:.4f}',f'{excess:.4f}'] for name,score,excess in evidence])+f'<div class="evidence-row"><span>Fused score</span><strong>{fusion["decisions"]["score_fusion"]["score"]:.4f}</strong></div><div class="evidence-row"><span>Own threshold</span><strong>{fusion["decisions"]["score_fusion"]["threshold"]:.4f}</strong></div></div></div>',
        'Explain why different raw score scales cannot simply be added. Each component is centered at its validation median and scaled by its validation 90th-percentile width, floored for numerical stability. Negative excess is clipped to zero, and the median is computed. The displayed example uses actual live-helper outputs saved for this deck. There is no probability interpretation or majority-vote guarantee.',section='ENSEMBLE')
    synthetic=research['datasets'][1];csv_result=research['datasets'][0];m=synthetic['runs'][0]['evaluation']['gru_forecaster'];c=m['confusion_matrix']
    add('A single accuracy number hides important behavior.', '<div class="two-col"><div><div class="matrix">'+''.join(f'<div>{name}<strong>{c[key]}</strong></div>' for name,key in [('True normal','tn'),('False alert','fp'),('Missed fault','fn'),('Detected fault','tp')])+'</div><p class="note">GRU · seed 7 · generated contextual benchmark</p></div><div class="equation">Precision = TP / (TP + FP)<br>Recall = TP / (TP + FN)<br>F1 = 2PR / (P + R)<br><strong>Balanced accuracy = (TPR + TNR) / 2</strong></div></div>'+f'<p class="note">This benchmark has {synthetic["class_counts"]["reference"]} reference windows and {synthetic["class_counts"]["fault"]} fault variants. Class prevalence affects precision and F1.</p>',
        'Use the measured confusion counts to distinguish precision, recall, false alerts and missed faults. Balanced accuracy gives equal weight to true-positive and true-negative rates, which helps interpret an imbalanced synthetic benchmark. Do not call the positive prevalence a production base rate. The counts belong to one seed; the next slides summarize all three.',section='EVALUATION')
    for dataset,title in [(csv_result,'Results on the original educational CSV.'),(synthetic,'Results on generated temporal dynamics.')]:
        add(title,'<p class="lead">Mean balanced accuracy across seeds 7, 42 and 2026.</p>'+bars(dataset,research)+f'<p class="note">{dataset["reference_groups"]} source reference families · {dataset["class_counts"]["reference"]} reference windows · {dataset["class_counts"]["fault"]} controlled fault variants. Related variants are correlated. Small mean differences are not proof of statistical superiority.</p>',
            'Read the bar lengths as measured mean balanced accuracy, not a universal score. Each method has its own calibration threshold and all see the same test windows. Seed variation measures training stability on the same data, not independent dataset replications. For this dataset, discuss per-scenario recall and false alerts alongside the aggregate. Cluster-bootstrap intervals are available in the app and raw JSON, with dependence limitations.',section='MEASURED RESULTS')
    curve_options=''.join(f'<option value="{key}">{E(name)}</option>' for key,name in research['methods'].items())
    add('Inspect detection and false-alert tradeoffs.', '<div class="two-col wide"><div><p class="lead">ROC and precision–recall describe different tradeoffs.</p><div class="button-row"><button class="demo-button active" data-curve="roc">ROC</button><button class="demo-button" data-curve="pr">Precision–recall</button></div><label for="curve-method">Method · generated data · seed 7</label><select class="demo-button" id="curve-method">'+curve_options+'</select><p class="note">These are saved test curves. They do not select the deployed threshold. Choosing a point after viewing test outcomes requires fresh evaluation.</p></div><div class="panel"><div id="evaluation-curve"></div><p class="note" id="curve-caption"></p></div></div>',
        'Switch the curve and model to explain false-positive rate, true-positive rate, precision and recall. The coordinates come from saved per-window test scores. ROC AUC is a ranking summary; average precision differs from the geometric area under a connected PR line. The operating threshold was fixed using calibration, not chosen from this plot. The deck does not make a deployment-optimization claim.',section='EVALUATION')
    shares=after['sensitivity']['feature_share'];sensitivity_bars='<div class="bars">'+''.join(f'<div class="bar-row"><span>{key}</span><div class="bar-track"><i style="--value:{value*100:.3f}%"></i></div><strong>{value*100:.1f}%</strong></div>' for key,value in shares.items())+'</div>'
    add('What if one input feature changes?', '<div class="two-col"><div><p class="lead">Add 20 memory percentage points to the final six readings of a copy.</p>'+table(['Window','GRU MSE','Error / threshold'],[['Original',f'{before["prediction_mse"]:.5f}',f'{before["threshold_ratio"]:.2f}×'],['Edited',f'{after["prediction_mse"]:.5f}',f'{after["threshold_ratio"]:.2f}×']])+'<p class="note">Real saved inference and autograd. The replay buffer and source file are unchanged.</p></div><div><h3>Share of local gradient sensitivity</h3>'+sensitivity_bars+'<p class="note">Gradient of normalized error with respect to standardized inputs, including targets. Local sensitivity is not causal attribution or confidence.</p></div></div>',
        'Explain the distinction between changing data for a model experiment and repairing a real system. These two scores and gradients are computed from saved GRU weights. Autograd differentiates prediction error with respect to standardized telemetry, including the targets used in the error. An earlier point can influence subsequent predictions through recurrent state. Gradient shares are local derivatives, not calibrated feature importance or a diagnosis.',section='EXPLAINABILITY')
    add('Data drift and a window anomaly are different questions.', '<div class="two-col"><div><p class="lead">Compare recent distributions with training-reference distributions.</p><ul><li>Wait for at least 30 recent readings.</li><li>Use training-quantile histograms.</li><li>Report PSI and standardized mean shift.</li></ul><p class="note">PSI ≥ 0.2 is an illustrative warning rule, not a calibrated significance test.</p></div><div>'+table(['Feature','PSI','Mean shift (σ)'],[[key,f'{v["psi"]:.3f}',f'{v["standardized_mean_shift"]:.2f}'] for key,v in drift['features'].items()])+'<p class="note">Saved 40-reading controlled example with memory pressure in its second half. A drift flag does not establish accuracy loss.</p></div></div>',
        'Define Population Stability Index as a comparison of histogram distributions. Bins come from training quantiles and counts use half-count smoothing. This batch diagnostic is separate from a 12-reading prediction error. Small dependent samples can give noisy estimates, and no labelled accuracy is observed here. The system does not automatically retrain or adapt thresholds after a warning.',section='MONITORING')
    replay_chart=graph([{'label':'Window error / threshold','values':[r['ratio'] for r in replay]},{'label':'Single-window threshold','values':[1]*len(replay),'dashed':True}], [r['reading'] for r in replay],'Saved moving-window replay',width=770,height=330)
    add('A moving window becomes an incident timeline.', '<div class="two-col wide"><div><p class="lead">Two high windows open an alert. Three low windows can clear it.</p><div class="button-row"><button class="demo-button" id="replay-example">Animate saved replay</button><button class="demo-button" id="stop-replay">Show complete trace</button></div><div class="evidence-row"><span>Replay reading</span><strong id="replay-reading">54</strong></div><div class="evidence-row"><span>Error ratio</span><strong id="replay-ratio">'+f'{replay[-1]["ratio"]:.2f}×'+'</strong></div><p class="note">Memory is edited in readings 17–27. Previous edits remain in the window until they age out.</p></div><div class="panel" id="replay-chart">'+replay_chart+'</div></div><p class="note">Saved model outputs replayed visually, not new browser inference. Clearance is a policy event, not service recovery or measured MTTR.</p>',
        'Animate the saved trace, then pause or show the complete trace. Each point was computed by the GRU on a moving 12-reading window. The presentation animation does not run the neural model in the browser; the app’s Advanced demo lab runs inference on the backend. Distinguish the single-window threshold from the consecutive-window alert policy and explain why removing an injection does not instantly empty the context window.',section='DEMONSTRATION')
    add('A clear demonstration follows the evidence.', '<div class="two-col"><ol class="step-list"><li>Reference → shared input across seven methods.</li><li>Memory drift → inspect model disagreements.</li><li>Reorder → preserve point values, change time order.</li><li>Seed range → discuss fit variability honestly.</li><li>Replay → what-if → gradient → drift.</li><li>Export evidence and state the limitations.</li></ol><div class="panel"><h3>Open the working local application</h3><p>The comparison tour and advanced lab are separate views in the same app.</p><a class="demo-button" href="http://127.0.0.1:5001" target="_blank" rel="noreferrer">Open local app ↗</a><div class="code">./Restart_Demo.command</div><p class="note">Start the backend before the live demo. The deck itself works offline.</p></div></div>',
        'Use the actual application for live inference and this deck for conceptual explanation. The local app link opens a new tab and assumes the backend is running. A restart is needed after new API routes are installed. The presenter tour keeps controls visible while scrolling, and evidence exports record actual inputs, scores and source interpretations. Avoid claiming a screenshot or diagram is a live application instance.',section='DEMONSTRATION')
    add('Reproducible artifacts make the claims inspectable.', '<div class="two-col"><div><ul><li>Causality tests for GRU and TCN.</li><li>No windows crossing time gaps or partitions.</li><li>Live scores match saved benchmark outputs.</li><li>Finite-difference check of gradients.</li><li>API validation, alert-policy and edit tests.</li></ul></div><div class="code">python src/research_suite.py\n  --seeds 7 42 2026 --epochs 100\n\npython src/generate_report.py\npython -m pytest -q\nnode --test ui/tests/*.test.mjs</div></div><p class="note">Checkpoints, per-window scores, generated data, hashes, versions and protocols are included with the project. Load only trusted serialized model files.</p>',
        'Discuss what each category of test verifies. Passing tests does not prove real-world accuracy. Model checkpoint files, per-window scores and dataset hashes let a reviewer inspect the results. Training seeds are explicit and CPU deterministic operations are used, but cross-machine numerical details can still vary with libraries and hardware. The report generator regenerates this measured deck without retraining.',section='VERIFICATION')
    add('The limits are part of the result.', '<div class="three-col"><div class="panel"><h3>Data</h3><p>Original source unlabelled. Contextual dataset generated. Few independent test references.</p></div><div class="panel"><h3>Inference</h3><p>Different model capacities. Related seeds and fault variants. Small mean gains are not significance.</p></div><div class="panel"><h3>Operations</h3><p>Dry-run recommendations. Simulated kernel events. Rule-based summaries. No recovery measurement.</p></div></div><div class="callout"><p class="big-quote">A stronger experiment is more valuable than a stronger claim.</p></div>',
        'State the limitations directly. Three seeds on one split do not establish generalization to new datasets. The generated process was designed to have temporal dependence, so success there is a controlled finding rather than production validation. Persistence can match or exceed a neural model on contextual recall. The next research step is independently sourced labelled telemetry and larger repeated time-based evaluations.',section='DISCUSSION',dark=True)
    add('Learn. Compare. Explain.', '<div class="three-col"><div><h3>Learn</h3><p>Real neural reconstruction and causal forecasting.</p></div><div><h3>Compare</h3><p>Independent traditional ML, neural and simple-rule controls.</p></div><div><h3>Explain</h3><p>Inspectable errors, gradients, drift and source-labelled evidence.</p></div></div><div class="callout"><p class="big-quote">Questions?</p><p class="lead">Cloud Telemetry Lab · Mohit Raj Deo · INT422</p><div class="button-row"><a class="demo-button" href="../final_report/FINAL_PROJECT_REPORT.html" target="_blank">Read the measured report</a><a class="demo-button" href="http://127.0.0.1:5001" target="_blank" rel="noreferrer">Open live application</a></div></div>',
        'Close with the concrete contribution: an implemented and explainable undergraduate telemetry anomaly-detection platform with reproducible controls. Invite questions about the architecture, data sources, calibration, comparison fairness and limitations. If asked whether it is production-ready or a novel architecture, say no; its value is the implemented experiment, application and transparent evidence.',section='CONCLUSION',dark=True)
    assert len(slides)==28,len(slides)
    # Persist deterministic diagrams as image assets as well as inline figures.
    for filename,markup in [('architecture.svg',architecture()),('cnn-autoencoder.svg',cnn_diagram()),('causal-tcn.svg',tcn_diagram()),('traditional-ml.svg',classic_diagram())]:
        (OUT/'assets'/filename).write_text(markup)
    payload={'cnn_views':cnn_views,'replay':replay,'replay_events':events,
             'curves':{key:synthetic['runs'][0]['evaluation'][key] for key in research['methods']},
             'method_names':research['methods'],'notes':[s['notes'] for s in slides],
             'titles':[s['title'] for s in slides]}
    payload_json=json.dumps(payload).replace('<','\u003c')
    sections=[]
    for i,s in enumerate(slides):
        cover=s['extra']=='cover';classes='slide '+('active ' if i==0 else '')+('dark ' if s['dark'] else '')+s['extra']
        heading='' if cover else f'<h2 class="reveal">{E(s["title"])}</h2>'
        sections.append(f'<section class="{classes}" id="slide-{i+1}" aria-label="Slide {i+1}: {E(s["title"])}" aria-hidden="{str(i!=0).lower()}">{heading}{s["body"]}<footer class="slide-footer"><span>Cloud Telemetry Lab · {E(s["section"])}</span><span>{i+1:02d} / {len(slides):02d}</span></footer></section>')
    options=''.join(f'<option value="{i}">{i+1:02d} · {E(s["title"])}</option>' for i,s in enumerate(slides))
    document='''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="description" content="An animated, offline academic presentation of measured neural and ML telemetry experiments."><title>Cloud Telemetry Lab · Animated Presentation</title><link rel="stylesheet" href="deck.css"></head><body><div class="viewport"><main class="deck" id="deck">'''+''.join(sections)+'''</main></div><div class="progress" aria-hidden="true"></div><nav class="slide-controls" aria-label="Presentation controls"><button id="previous" aria-label="Previous slide">← Previous</button><output id="counter" aria-live="polite">1 / 28</output><button id="next" aria-label="Next slide">Next →</button><label class="sr-only" for="jump">Jump to slide</label><select id="jump">'''+options+'''</select><span class="spacer"></span><button id="auto-play" aria-pressed="false">Auto play</button><button id="notes-toggle" aria-expanded="false" aria-controls="notes">Notes</button><button id="reading-toggle" class="secondary-control" aria-pressed="false">Read mode</button><button id="fullscreen" class="secondary-control">Full screen</button><button id="print">Print / PDF</button></nav><aside id="notes" class="notes" hidden><h2 id="note-title"></h2><p id="note-body"></p><button id="close-notes">Close notes</button></aside><script id="deck-data" type="application/json">'''+payload_json+'''</script><script src="deck.js" defer></script><noscript><style>body{overflow:auto}.viewport,.deck{position:static;transform:none;width:100%;height:auto}.slide{position:relative;visibility:visible;opacity:1;transform:none;height:auto;min-height:810px}.slide-controls{display:none}</style><p>Enable JavaScript for navigation, animations and interactive examples. All slide content remains available below.</p></noscript></body></html>'''
    (OUT/'index.html').write_text(document)
    # One-file version can be shared without losing its photograph, style or runtime.
    css=(OUT/'deck.css').read_text();runtime=(OUT/'deck.js').read_text()
    standalone=document.replace('<link rel="stylesheet" href="deck.css">','<style>'+css+'</style>')
    standalone=standalone.replace('<script src="deck.js" defer></script>','<script>'+runtime+'</script>')
    photo=base64.b64encode((OUT/'assets/server-room-cover.png').read_bytes()).decode()
    standalone=standalone.replace('src="assets/server-room-cover.png"','src="data:image/png;base64,'+photo+'"')
    (OUT/'Cloud_Telemetry_Lab_Animated.html').write_text(standalone)

    notes_body=''.join(f'<section><h2>{i+1:02d}. {E(s["title"])}</h2><p>{E(s["notes"])}</p></section>' for i,s in enumerate(slides))
    (OUT/'speaker_notes.html').write_text('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Speaker notes · Cloud Telemetry Lab</title><style>body{font:18px/1.65 system-ui,sans-serif;color:#09182a;max-width:900px;margin:40px auto;padding:24px}h1{font-size:36px}h2{font-size:25px;line-height:1.2;margin-top:35px}p{max-width:75ch}section{break-inside:avoid}@media print{body{font-size:11pt;margin:0}}</style><h1>Speaker notes · 28 slides</h1><p>Suggested structure: 12–15 minutes of core explanation plus a live app demonstration. Use keyboard arrows, N for notes, F for full screen, A for auto-play and R for reading mode. Examples in the deck are saved outputs, not browser inference.</p>'+notes_body+'</html>')
    manifest={'slide_count':len(slides),'titles':[s['title'] for s in slides],
              'source_files':['models/model_metrics.json','research/results.json','research/checkpoints','data/telemetry_dataset.csv'],
              'examples':'Generated from saved PyTorch checkpoints; no training performed by this builder.',
              'illustration':'assets/server-room-cover.png is AI-generated; SVG diagrams are authored technical illustrations.',
              'features':['slide transitions','staggered entrances','animated measured bars','drawn plot paths','interactive reconstruction example','interactive ROC/PR curves','saved replay animation','speaker notes','keyboard navigation','auto-play','reading mode','reduced-motion support','print layout']}
    (OUT/'manifest.json').write_text(json.dumps(manifest,indent=2))
    print('Built 28-slide animated deck, speaker notes and measured examples.')
    return manifest

if __name__=='__main__':build_presentation()
