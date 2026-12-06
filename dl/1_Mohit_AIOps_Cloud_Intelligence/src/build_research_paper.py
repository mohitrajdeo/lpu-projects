"""Generate a factual IEEE conference-style manuscript and editable sources.

The two-column DOCX is rendered with LibreOffice for the local PDF. IEEEtran LaTeX
is included for official-template typesetting; no IEEE publication is implied.
"""
from pathlib import Path
import json,re,zipfile,html,hashlib
from xml.sax.saxutils import escape
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'research_paper'
TITLE='Causal Forecasting and Score Fusion for Cloud Telemetry Anomaly Detection: A Controlled Comparative Study'
AUTHOR='Mohit Raj Deo'
AFFILIATION=['School of Computer Science and Engineering','Lovely Professional University','Phagwara, Punjab, India']
REFERENCES=[
 ('chandola2009','V. Chandola, A. Banerjee, and V. Kumar, “Anomaly detection: A survey,” ACM Computing Surveys, vol. 41, no. 3, Art. no. 15, pp. 1–58, 2009, doi: 10.1145/1541880.1541882.','https://doi.org/10.1145/1541880.1541882'),
 ('kim2022','S. Kim, K. Choi, H.-S. Choi, B. Lee, and S. Yoon, “Towards a rigorous evaluation of time-series anomaly detection,” in Proc. AAAI Conf. Artificial Intelligence, vol. 36, no. 7, pp. 7194–7201, 2022, doi: 10.1609/aaai.v36i7.20680.','https://doi.org/10.1609/aaai.v36i7.20680'),
 ('liu2008','F. T. Liu, K. M. Ting, and Z.-H. Zhou, “Isolation forest,” in Proc. 8th IEEE Int. Conf. Data Mining, 2008, pp. 413–422, doi: 10.1109/ICDM.2008.17.','https://doi.org/10.1109/ICDM.2008.17'),
 ('scholkopf2001','B. Schölkopf, J. C. Platt, J. Shawe-Taylor, A. J. Smola, and R. C. Williamson, “Estimating the support of a high-dimensional distribution,” Neural Computation, vol. 13, no. 7, pp. 1443–1471, 2001, doi: 10.1162/089976601750264965.','https://doi.org/10.1162/089976601750264965'),
 ('cho2014','K. Cho et al., “Learning phrase representations using RNN encoder–decoder for statistical machine translation,” in Proc. EMNLP, 2014, pp. 1724–1734, doi: 10.3115/v1/D14-1179.','https://aclanthology.org/D14-1179/'),
 ('bai2018','S. Bai, J. Z. Kolter, and V. Koltun, “An empirical evaluation of generic convolutional and recurrent networks for sequence modeling,” arXiv:1803.01271, 2018.','https://arxiv.org/abs/1803.01271'),
 ('angelopoulos2021','A. N. Angelopoulos and S. Bates, “A gentle introduction to conformal prediction and distribution-free uncertainty quantification,” arXiv:2107.07511, 2021, revised 2022.','https://arxiv.org/abs/2107.07511'),
 ('saito2015','T. Saito and M. Rehmsmeier, “The precision-recall plot is more informative than the ROC plot when evaluating binary classifiers on imbalanced datasets,” PLoS ONE, vol. 10, no. 3, Art. no. e0118432, 2015, doi: 10.1371/journal.pone.0118432.','https://doi.org/10.1371/journal.pone.0118432'),
 ('efron1979','B. Efron, “Bootstrap methods: Another look at the jackknife,” Annals of Statistics, vol. 7, no. 1, pp. 1–26, 1979, doi: 10.1214/aos/1176344552.','https://doi.org/10.1214/aos/1176344552')]
SHORT={'gru_forecaster':'GRU','tcn_forecaster':'TCN','static_autoencoder':'Static AE','isolation_forest':'IF','one_class_svm':'OCSVM','persistence':'Persistence','score_fusion':'Fusion'}
ORDER=list(SHORT)

def manuscript(r):
    csv,syn=r['datasets'];blocks=[]
    def p(text):blocks.append({'kind':'p','text':text})
    def h(text):blocks.append({'kind':'h1','text':text})
    def sub(text):blocks.append({'kind':'h2','text':text})
    def eq(text,latex):blocks.append({'kind':'equation','text':text,'latex':latex})
    def tab(caption,headers,rows):blocks.append({'kind':'table','caption':caption,'headers':headers,'rows':rows})
    def fig(name,caption):blocks.append({'kind':'figure','name':name,'caption':caption})
    abstract=("Cloud telemetry anomaly detection requires separating deviations in individual readings from changes in temporal context. "
      "This paper presents a controlled comparison of gated recurrent unit (GRU) and causal temporal convolutional network (TCN) forecasters, "
      "a static autoencoder, Isolation Forest, One-Class SVM, persistence, and fixed score fusion. Four-feature, twelve-reading windows are "
      "partitioned chronologically into training, model-validation, threshold-calibration, and test periods. Evaluation uses an unlabelled "
      "1,500-row educational CSV and a reproducible 6,000-row generated dynamics dataset, with controlled amplitude faults and a point-set-preserving "
      "temporal perturbation. Across three training seeds, fusion achieves mean balanced accuracy of 85.54% and 80.04%, compared with "
      "84.80% and 78.49% for GRU. These modest differences do not establish statistical superiority. On generated temporal reorder faults, "
      "persistence recall is 58.67%, exceeding GRU recall of 56.89%, showing that order sensitivity is not uniquely neural. "
      "The implementation provides inspectable forecasts, score calibration, input-sensitivity diagnostics, and reproducible artifacts. "
      "Findings are limited to the controlled benchmarks and do not establish production accuracy or autonomous recovery.")
    h('Introduction')
    p('Operational telemetry combines resource levels and temporal behavior. A high reading may be unusual on its own, whereas a sequence can violate normal dynamics even when every constituent point remains plausible. Anomaly detection therefore depends on what reference behavior a model represents and how its operating threshold is selected [1]. An application dashboard alone cannot establish either a temporal-learning advantage or reliable incident detection.')
    p('Evaluation is especially difficult when source data lack verified incident labels. Synthetic interventions make particular changes observable, but they do not convert an educational dataset into production ground truth. Time-series evaluation protocols can also create misleadingly strong results; prior work identifies problems with point-adjusted scoring [2]. Here, every tested window receives its own decision without expanding a detection to an entire incident segment.')
    p('We study whether causal forecasting provides useful evidence beyond static point models and a simple previous-reading predictor. The contribution is an implemented comparative protocol and an inspectable inference system, not a novel neural architecture. The study makes three contributions: (i) separate chronological model-selection and threshold-calibration periods; (ii) comparisons among seven approaches using identical test windows; and (iii) an order-only control that preserves the multivariate point set, exposing which score functions use temporal order.')
    p('The system also supports replay, what-if edits, gradient sensitivity, and distribution-drift inspection. These are operational teaching tools around the evaluated models; they are not additional evidence of detection accuracy. The paper concentrates on the seven-method study and does not combine its scores with the separate convolutional reconstruction demonstration bundled with the application.')
    h('Related Work')
    p('Isolation Forest isolates observations through random partitioning rather than learning a sequence representation [3]. One-Class SVM estimates a reference support boundary through a kernel expansion [4]. Both provide useful non-neural controls for telemetry, but a mean of their independent point scores is invariant to a permutation of whole readings within a window. A static autoencoder provides a separate neural point-based control, distinguishing neural reconstruction from temporal conditioning.')
    p('GRUs use gated recurrent state to model sequential dependence [5]. Causal dilated convolutions offer a different route to sequence modeling, with expanding receptive fields and no recurrent transition [6]. These established architectures motivate the two forecasting models; the current study does not claim to reproduce the broad task comparisons of those works. Persistence is included because the existence of temporal dependence does not imply that a learned neural predictor is necessary.')
    p('Calibration ranks are motivated by finite-sample uncertainty methods [7], while precision–recall analysis helps interpret prevalence-sensitive results [8]. Bootstrap resampling offers descriptive sampling summaries [9]. However, chronological dependence, few reference windows, and shared fault variants limit the guarantees available here. We therefore report ranks, source-family intervals, and seed variation as distinct pieces of evidence rather than a single confidence claim.')
    h('Data and Experimental Protocol')
    sub('Telemetry and Window Construction')
    p('Each observation contains CPU utilization (%), memory utilization (%), latency (ms), and active sockets. A window X contains twelve consecutive four-feature readings. Source cadence is five minutes; the interval between its first and last reading is 55 minutes. Training windows use stride four, whereas validation, calibration, and test windows use stride twelve. No window crosses a partition boundary or a timestamp gap.')
    p('The educational CSV contains 1,500 rows, but its collection provenance and incident labels are not supplied. Training-period median plus or minus six scaled median absolute deviations defines an assumed-reference envelope. A complete window is rejected if any point is outside that envelope; rows are never deleted and joined across missing times. This filtering is an explicit health assumption that can remove difficult behavior and restrict the evaluated distribution.')
    sub('Generated Contextual Dataset')
    p('A separate 6,000-reading dataset is generated from z(t) = A z(t−1) + ε(t), with independent Gaussian innovations of standard deviation 0.23 per component. The fixed transition matrix is shown below. After 200 warmup readings, states are mapped to physical units using center (40, 50, 35, 150) and scales (7, 6, 9, 20). Generator seed 31415 is fixed. This dataset deliberately contains temporal dependence and must not be described as collected cloud traffic.')
    eq('A = [(0.88,0.07,0,0); (0.14,0.72,0.04,0);\n       (0,0.15,0.68,0.04); (0.07,0,0.12,0.72)]',r'A=\begin{bmatrix}.88&.07&0&0\\.14&.72&.04&0\\0&.15&.68&.04\\.07&0&.12&.72\end{bmatrix}')
    sub('Four Disjoint Chronological Partitions')
    p('Rows are divided into 60% training, 15% validation, 10% calibration, and 15% test. Training reference points determine feature means and standard deviations, with a minimum scale of 0.001. These same normalized observations are used by every method. Validation selects neural checkpoints and fusion scaling; calibration sets score thresholds. Test labels select neither weights nor thresholds. Table I reports accepted window counts, which are smaller than row counts because of window length, stride, and filtering.')
    tab('Accepted reference windows by chronological partition.',['Partition','CSV rows / win.','Generated rows / win.'],[[key.title(),f"{csv['split'][key]['row_end_exclusive']-csv['split'][key]['row_start']} / {csv['split'][key]['reference_windows']}",f"{syn['split'][key]['row_end_exclusive']-syn['split'][key]['row_start']} / {syn['split'][key]['reference_windows']}"] for key in ('train','validation','calibration','test')])
    sub('Controlled Faults and Order Probe')
    p('CPU spikes and memory drifts begin at reading seven. For strengths s in {0.5, 1.0}, CPU receives an additive 4σCPU s across the final six readings. Memory receives 4σRAM times a ramp from 0.1s to s. The σ values come from training normalization; percentages are clipped to the closed interval from 0 to 100. Each unchanged reference window and its four amplitude variants are retained as one source family.')
    p('The generated-data benchmark adds one contextual variant per family: the final six whole multivariate points are reordered into alternating low/high CPU order. Values and within-point feature relationships remain identical. Static mean point scores must therefore remain unchanged apart from numerical rounding. A reordered sequence is not necessarily statistically implausible, so this controlled label does not imply that every temporal detector should alert. In the unlabelled CSV, the same transformation is only a sensitivity probe and is excluded from labelled accuracy.')
    p('The resulting CSV benchmark has 85 windows: 17 assumed-reference windows and 68 amplitude variants. The generated benchmark has 450 windows: 75 references and 375 fault variants, including 75 reorders. Variants sharing a reference window are correlated. Positive-class prevalence is consequently artificial and much higher than many operational incident rates.')
    h('Models, Scores, and Calibration')
    fig('architecture','Shared inference structure. Every method uses its own separately calibrated threshold; explanatory outputs do not execute remediation.')
    sub('Causal Neural Forecasting')
    p('The GRU receives four normalized features, maintains sixteen hidden units, and maps each state to four next-reading predictions. It has 1,124 trainable parameters. The TCN projects four inputs to sixteen channels, then applies residual causal convolutions with kernel size three and dilations 1, 2, and 4 before a four-output projection. Left-only padding gives a receptive field of fifteen input positions. It has 2,500 parameters and no future-dependent normalization.')
    p('Both predictors process the first eleven readings to predict readings two through twelve. Their window score is the mean squared error over 44 predicted feature values. A target reading is never supplied as an input for its own forecast. Causality tests perturb future inputs and verify that earlier outputs do not change. Different parameter counts prevent a capacity-matched architecture conclusion.')
    eq('S_pred(X) = (1/44) Σt=1…11 ‖x̂t+1 − xt+1‖² .   (1)',r'S_{\mathrm{pred}}(X)=\frac{1}{44}\sum_{t=1}^{11}\left\|\widehat{x}_{t+1}-x_{t+1}\right\|_2^2.')
    sub('Independent Static and Traditional Controls')
    p('The static autoencoder is an independently initialized 4–16–2–16–4 multilayer perceptron with ReLU hidden layers and a linear output. Its 230 parameters reconstruct individual normalized points; the score averages squared errors over all twelve readings. It never receives temporal context. Persistence predicts that the next reading equals the previous reading and uses the same prediction-MSE aggregation as the learned forecasters, without fitted weights.')
    p('Isolation Forest uses 150 trees. One-Class SVM uses an RBF kernel, gamma=scale and ν=0.05, with a deterministic maximum of 2,000 training points to bound fitting cost. Each classical window score averages negative point support scores; larger values are more unusual. SVM scores may be negative, and ν is not the threshold-calibrated alert rate. The SVM budget and unequal neural capacities are explicit comparison limitations.')
    sub('Fixed Validation-Scaled Fusion')
    p('Fusion combines GRU, TCN, Isolation Forest, and One-Class SVM. For component i, validation scores define median mi and width wi equal to the 90th percentile minus mi, floored at 10⁻⁸. Nonnegative standardized excess scores are combined by their median. This is fixed score fusion, not a supervised fault classifier or learned voting probability.')
    eq('ei = max(0, (Si − mi)/wi);  Sfusion = mediani ei .   (2)',r'e_i(X)=\max\left(0,\frac{S_i(X)-m_i}{w_i}\right),\quad S_F(X)=\operatorname{median}_i e_i(X).')
    p('The fusion receives its own calibration threshold. It can underperform a component when complementary evidence is weak or validation scaling is unstable. Raw scores across methods have different scales and signs; only comparison with a method’s own threshold defines its decision. A count of alerting models is descriptive agreement among correlated methods, not an anomaly probability.')
    sub('Training and Threshold Selection')
    p('Neural models use AdamW with learning rate 0.003, weight decay 0.0001, batch size 128, and gradient-norm clipping at 1. A maximum of 100 epochs and patience fifteen are used; minimum validation MSE selects the checkpoint. Seeds 7, 42, and 2026 vary initialization, minibatch order, and forest randomness on fixed data and partitions. Static-AE and TCN initialization offsets are 101 and 202 relative to the run seed.')
    p('For n calibration reference scores sorted increasingly, threshold τ is the value at rank k = ceil((n+1)(1−α)), with α=0.1. A window alerts only when its score exceeds τ. With twelve CSV calibration windows the selected rank is twelve; with fifty generated calibration windows it is forty-six. The code rejects an unrealizable rank rather than silently promising an unsupported operating point.')
    eq('k = ⌈(n + 1)(1 − α)⌉;  alert ⇔ S(X) > τ = S(k) .  (3)',r'k=\left\lceil(n+1)(1-\alpha)\right\rceil,\quad \widehat{y}=\mathbb{1}\{S(X)>S_{(k)}\}.')
    p('The rank resembles finite-sample calibration constructions [7], but exchangeability is not established for these time series. Consequently, the nominal ten-percent alert budget is not a distribution-free bound on future false alarms. This distinction is material when the calibration sample is small or the data distribution changes.')
    h('Results and Analysis')
    sub('Metrics and Uncertainty Summaries')
    p('Precision, recall, F1, balanced accuracy (BA), ROC AUC and average precision are computed from unadjusted window predictions. BA averages sensitivity and specificity. The reference alert rate (RA) is FP/(TN+FP), where negative labels designate experimental reference windows; on the CSV, this is conditional on assumed health rather than verified real-world normality. Precision and F1 depend on the constructed prevalence [8].')
    eq('BA = ½(TP/(TP+FN) + TN/(TN+FP)) .                (4)',r'\mathrm{BA}=\frac12\left(\frac{TP}{TP+FN}+\frac{TN}{TN+FP}\right).')
    p('Tables II and III give means over the three seeds; BA includes sample standard deviation in percentage points. Persistence and the deterministic SVM can have zero seed variance, which does not imply no uncertainty. Within each fitted run, 400 bootstrap resamples draw entire source families so injected variants stay grouped. The 2.5th–97.5th percentiles describe conditional F1 and BA variation [9]. Adjacent families can remain dependent, so these are descriptive intervals rather than guaranteed coverage or formal significance tests.')
    for dataset,label in ((csv,'Educational CSV'),(syn,'Generated temporal dynamics')):
        rows=[]
        for key in ORDER:
            m=dataset['summary'][key]
            rows.append([SHORT[key],f"{100*m['balanced_accuracy']['mean']:.2f} ± {100*m['balanced_accuracy']['std_across_seeds']:.2f}",f"{m['f1']['mean']:.3f}",f"{100*m['reference_false_positive_rate']['mean']:.2f}"])
        tab(f'{label}: three-seed means. BA ± SD is in percent; RA is reference alert rate.', ['Method','BA ± SD (%)','F1','RA (%)'],rows)
    fig('balanced_accuracy','Balanced accuracy across the fixed three-seed runs. Error bars are sample standard deviations over training seeds, not confidence intervals or independent-dataset uncertainty.')
    sub('Aggregate Detection and Alert Tradeoffs')
    p('On the CSV, fusion reaches 85.54% mean BA, compared with 84.80% for GRU and 83.82% for both TCN and SVM. The gain over GRU is 0.74 percentage points. Fusion RA is 11.76%, whereas GRU RA is 19.61%. GRU nevertheless has higher positive-class recall (89.22% versus 82.84%) and higher F1 (0.919 versus 0.892). Thus the preferred model depends on the cost of missed faults and reference alerts; the highest BA is not the highest F1.')
    p('On generated dynamics, fusion obtains 80.04% BA, GRU 78.49%, and TCN 77.78%. The improvement over GRU is 1.56 percentage points and is not established as statistically significant. The static AE obtains 74.40%, SVM 73.87%, persistence 69.60%, and Isolation Forest 57.96%. These rankings are properties of the chosen generator, score aggregation and controlled faults, not general rankings of the algorithms.')
    p('Observed reference alerts can exceed the nominal calibration budget. The CSV has only seventeen test references, so one changed decision shifts RA by 5.88 percentage points; the corresponding increment is 1.33 points with seventy-five generated references. GRU and TCN CSV RA values of 19.61% and 21.57% are therefore reported explicitly rather than hidden behind high positive-class F1.')
    sub('Temporal Order Is Useful but Not Uniquely Neural')
    order_rows=[]
    for key in ORDER:
        mean=sum(run['evaluation'][key]['per_scenario_recall']['temporal_reorder'] for run in syn['runs'])/3
        order_rows.append([SHORT[key],f'{100*mean:.2f}'])
    tab('Generated-data temporal-reorder recall, averaged over seeds. Static order invariance does not imply zero reference alerts.', ['Method','Reorder recall (%)'],order_rows)
    p('Persistence detects 58.67% of generated reorder variants, compared with 56.89% for GRU, 55.11% for TCN and fusion, 13.33% for both classical point models, and 4.44% for static AE. Static detections match their corresponding reference alert behavior because permuting whole points does not change their mean score. Persistence’s competitive contextual recall demonstrates that temporal sensitivity is not a uniquely neural capability.')
    p('A single reordered example may reduce a temporal model’s score or cause no alert. The application intentionally uses a fixed first example rather than selecting a visually impressive test window. The stronger evidence is the complete scenario breakdown and static-invariance control, not a chosen animation. The unlabelled CSV order probe is reported only as score sensitivity and never enters the tables of labelled detection performance.')
    h('Implementation and Reproducibility')
    p('PyTorch checkpoints contain neural weights, training normalization and saved thresholds; fitted classical bundles are stored separately. FastAPI validates exactly twelve finite, nonnegative input readings and bounded percentages. Live comparison reuses the evaluated artifacts, with tests matching live scores to recorded benchmark outputs. Clients remain responsible for chronological order and cadence because the prediction request has no timestamps.')
    p('The React interface shows forecasts, model disagreement, ROC/precision–recall curves and seed forecast ranges. Accelerated replay runs fresh backend inference per moving window. An illustrative alert opens after two consecutive threshold exceedances and clears after three scores below 0.8 times threshold. These rules are not separately calibrated incident policies. Removing an injection affects future readings while past edits remain in the window.')
    p('What-if comparisons edit a copy of the final six readings and use autograd to differentiate normalized prediction MSE with respect to standardized telemetry, including target values. These local derivatives do not establish causality or root cause. A Population Stability Index monitor requires thirty recent readings and uses an illustrative 0.2 cutoff; it measures distribution change, not labelled accuracy loss. No automatic retraining, shell execution, or recovery verification occurs.')
    p('The reproducibility package includes source code, data hashes, the generated CSV, six dataset/seed neural bundles, fitted classical bundles, complete per-window scores, learning curves and protocols. Python 3.9.6, NumPy 1.26.4, PyTorch 2.2.2 and scikit-learn 1.6.1 are recorded for the study. CPU deterministic operations are enabled. Reproduction uses research_suite.py with seeds 7, 42 and 2026; the source report is research/results.json. No runtime or recovery-time performance claim is inferred from the dashboard.')
    h('Threats to Validity and Future Work')
    p('First, the CSV has unknown collection provenance and unverified normality. Its train-derived envelope narrows the reference population and can remove challenging behavior. Synthetic injections establish knowledge of an edit, not of a real incident. The generated process was intentionally chosen to possess temporal dependence and may favor forecasting. Additional independently sourced, labelled telemetry is required before deployment or external-generalization claims.')
    p('Second, three seeds share the same datasets and split. They measure fitting variability rather than independent experimental replications. Training windows overlap, variants share source families, and serial correlation may persist between non-overlapping windows. Cluster resampling addresses the shared-family structure but does not eliminate all dependence. Small calibration/reference counts prevent precise false-alarm estimates. Repeated time-based splits, additional regimes and dependence-aware uncertainty analysis are needed.')
    p('Third, neural capacities differ and SVM has a restricted fitting budget. The controls support task-level comparison, not a causal claim that one architecture is intrinsically better. Fusion scaling is a fixed heuristic whose behavior can change under drift. No calibrated forecast intervals, probability of anomaly, formal significance test, real cloud remediation experiment or measured MTTR is supplied. Future work should include capacity-matched baselines, external labels, cost-sensitive evaluation and independent calibration under distribution shift.')
    h('Conclusion')
    p('This controlled study compares causal forecasting, static anomaly detection and fixed score fusion for four-feature telemetry. Separate model-validation and threshold-calibration periods make the decision protocol inspectable. Fusion yields the highest mean BA on the two included benchmarks, with modest gains that do not establish statistical superiority. Persistence’s reorder recall and static-invariance controls show why temporal sensitivity must be separated from neural-model novelty. The implemented system provides reproducible artifacts and explainable demonstrations while retaining explicit limits on data provenance, uncertainty and operational claims.')
    return abstract,blocks

def word_paragraph(text,style='Normal',center=False,section=None):
    props=f'<w:pStyle w:val="{style}"/>'
    if center:props+='<w:jc w:val="center"/>'
    if section:props+=section
    parts=text.split('\n')
    runs=''.join(('<w:r><w:br/></w:r>' if i else '')+f'<w:r><w:t xml:space="preserve">{escape(part)}</w:t></w:r>' for i,part in enumerate(parts))
    return f'<w:p><w:pPr>{props}</w:pPr>{runs}</w:p>'

def docx(abstract,blocks):
    margins='<w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1080" w:right="900" w:bottom="1440" w:left="900" w:header="0" w:footer="0"/>'
    elements=[word_paragraph(TITLE,'Title',True),word_paragraph(AUTHOR,'Author',True)]
    first_section='<w:sectPr><w:type w:val="continuous"/>'+margins+'<w:cols w:num="1"/></w:sectPr>'
    elements.append(word_paragraph('\n'.join(AFFILIATION),'Affiliation',True,first_section))
    elements.append(word_paragraph('Abstract—'+abstract,'Abstract'))
    elements.append(word_paragraph('Index Terms—time-series anomaly detection, causal forecasting, cloud telemetry, score fusion, threshold calibration.','Keywords'))
    sections=0;subsections=0;tables=0;figures=0;relations=[];images=[]
    for b in blocks:
        kind=b['kind']
        if kind=='h1':
            sections+=1;subsections=0;roman=('I','II','III','IV','V','VI','VII','VIII')[sections-1]
            elements.append(word_paragraph(f'{roman}. {b["text"].upper()}','Heading1',True))
        elif kind=='h2':
            subsections+=1;elements.append(word_paragraph(chr(64+subsections)+'. '+b['text'],'Heading2'))
        elif kind=='p':elements.append(word_paragraph(b['text']))
        elif kind=='equation':elements.append(word_paragraph(b['text'],'Equation',True))
        elif kind=='table':
            tables+=1;elements.append(word_paragraph(f'TABLE {("I","II","III","IV")[tables-1]}\n'+b['caption'].upper(),'Caption',True))
            rows=[b['headers']]+b['rows'];n=len(b['headers']);widths=[5040//n]*n
            if n==4:widths=[1040,1760,900,1340]
            if n==3:widths=[1300,1740,2000]
            xml='<w:tbl><w:tblPr><w:tblW w:w="5040" w:type="dxa"/><w:tblLayout w:type="fixed"/><w:tblBorders><w:top w:val="single" w:sz="6"/><w:bottom w:val="single" w:sz="6"/><w:insideH w:val="single" w:sz="2" w:color="C0C0C0"/></w:tblBorders><w:tblCellMar><w:top w:w="40" w:type="dxa"/><w:bottom w:w="40" w:type="dxa"/><w:left w:w="50" w:type="dxa"/><w:right w:w="50" w:type="dxa"/></w:tblCellMar></w:tblPr><w:tblGrid>'+''.join(f'<w:gridCol w:w="{w}"/>' for w in widths)+'</w:tblGrid>'
            for index,row in enumerate(rows):
                xml+='<w:tr><w:trPr><w:cantSplit/>'+('<w:tblHeader/>' if index==0 else '')+'</w:trPr>'
                for width,value in zip(widths,row):xml+=f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/></w:tcPr>'+word_paragraph(value,'TableHeader' if index==0 else 'TableText')+'</w:tc>'
                xml+='</w:tr>'
            elements.append(xml+'</w:tbl>')
        elif kind=='figure':
            figures+=1;filename=b['name']+'.png';rid=f'rImg{figures}';height=127 if b['name']=='architecture' else 183
            cx=252*12700;cy=height*12700
            drawing=f'<w:p><w:pPr><w:jc w:val="center"/><w:keepNext/></w:pPr><w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/><wp:docPr id="{figures}" name="{filename}" descr="{escape(b["caption"])}"/><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic><pic:nvPicPr><pic:cNvPr id="0" name="{filename}"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>'
            elements.extend([drawing,word_paragraph(f'Fig. {figures}. '+b['caption'],'Caption')]);relations.append(f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/{filename}"/>');images.append(filename)
    elements.append(word_paragraph('REFERENCES','Heading1',True))
    for i,(_,text,_) in enumerate(REFERENCES,1):elements.append(word_paragraph(f'[{i}] '+text,'Reference'))
    elements.append('<w:sectPr><w:type w:val="continuous"/>'+margins+'<w:cols w:num="2" w:space="360" w:equalWidth="1"/></w:sectPr>')
    document='<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"><w:body>'+''.join(elements)+'</w:body></w:document>'
    styles=['<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="Times New Roman"/><w:sz w:val="20"/></w:rPr></w:rPrDefault></w:docDefaults>']
    specs={'Normal':(20,'both',40,0,False,False),'Title':(48,'center',180,0,False,False),'Author':(22,'center',40,0,False,False),'Affiliation':(20,'center',180,0,False,False),'Abstract':(18,'both',100,0,True,False),'Keywords':(18,'both',80,0,True,False),'Heading1':(20,'center',70,130,False,False),'Heading2':(20,'left',40,80,False,True),'Equation':(18,'center',90,60,False,True),'Caption':(16,'left',70,50,False,False),'TableText':(16,'left',0,0,False,False),'TableHeader':(16,'left',0,0,True,False),'Reference':(16,'both',55,0,False,False)}
    for name,(size,align,after,before,bold,italic) in specs.items():
        keep='<w:keepNext/>' if name.startswith('Heading') else ''
        styles.append(f'<w:style w:type="paragraph" w:styleId="{name}"'+(' w:default="1"' if name=='Normal' else '')+f'><w:name w:val="{name}"/><w:pPr><w:jc w:val="{align}"/><w:spacing w:before="{before}" w:after="{after}" w:line="240" w:lineRule="auto"/>{keep}<w:widowControl/></w:pPr><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/><w:sz w:val="{size}"/>'+('<w:b/>' if bold else '')+('<w:i/>' if italic else '')+'</w:rPr></w:style>')
    styles.append('</w:styles>')
    with zipfile.ZipFile(OUT/'IEEE_Research_Paper.docx','w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/></Types>')
        z.writestr('_rels/.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr('word/document.xml',document);z.writestr('word/styles.xml',''.join(styles))
        z.writestr('word/_rels/document.xml.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="styles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'+''.join(relations)+'</Relationships>')
        for name in images:z.write(OUT/'figures'/name,'word/media/'+name)

def tex_escape(text):
    mapping={'\\':r'\textbackslash{}','&':r'\&','%':r'\%','$':r'\$','#':r'\#','_':r'\_','{':r'\{','}':r'\}','~':r'\textasciitilde{}','^':r'\textasciicircum{}'}
    text=''.join(mapping.get(c,c) for c in text)
    for a,b in [('—','---'),('–','--'),('−','-'),('×',r'$\times$'),('±',r'$\pm$'),('σ',r'$\sigma$'),('θ',r'$\theta$'),('ν',r'$\nu$'),('α',r'$\alpha$'),('τ',r'$\tau$'),('⁻⁸',r'$^{-8}$'),('ε',r'$\varepsilon$'),('“','``'),('”',"''"),('’',"'")]:text=text.replace(a,b)
    return re.sub(r'\[(\d+)\]',lambda m:r'\cite{r'+m.group(1)+'}',text)

def tex(abstract,blocks):
    chunks=[r'\documentclass[conference,letterpaper]{IEEEtran}',r'\usepackage[utf8]{inputenc}',r'\usepackage[T1]{fontenc}',r'\usepackage{graphicx,amsmath,amssymb,booktabs,cite,url}',r'\title{'+tex_escape(TITLE)+'}',r'\author{\IEEEauthorblockN{'+AUTHOR+r'}\IEEEauthorblockA{'+r'\\'.join(AFFILIATION)+'}}',r'\begin{document}',r'\maketitle',r'\begin{abstract}',tex_escape(abstract),r'\end{abstract}',r'\begin{IEEEkeywords}time-series anomaly detection, causal forecasting, cloud telemetry, score fusion, threshold calibration\end{IEEEkeywords}']
    for b in blocks:
        kind=b['kind']
        if kind=='h1':chunks.append(r'\section{'+tex_escape(b['text'])+'}')
        elif kind=='h2':chunks.append(r'\subsection{'+tex_escape(b['text'])+'}')
        elif kind=='p':chunks.append(tex_escape(b['text'])+'\n')
        elif kind=='equation':
            environment='equation*' if b['text'].startswith('A =') else 'equation'
            chunks.append(r'\begin{'+environment+'}'+b['latex']+r'\end{'+environment+'}')
        elif kind=='figure':chunks.append(r'\begin{figure}[t]\centering\includegraphics[width=\columnwidth]{figures/'+b['name']+r'.pdf}\caption{'+tex_escape(b['caption'])+r'}\end{figure}')
        elif kind=='table':
            n=len(b['headers']);spec='l'+'r'*(n-1)
            chunks.extend([r'\begin{table}[t]\caption{'+tex_escape(b['caption'])+r'}\centering\footnotesize',r'\begin{tabular}{'+spec+r'}\toprule',' & '.join(tex_escape(x) for x in b['headers'])+r'\\\midrule'])
            chunks.extend(' & '.join(tex_escape(x) for x in row)+r'\\' for row in b['rows'])
            chunks.extend([r'\bottomrule\end{tabular}',r'\end{table}'])
    chunks.append(r'\begin{thebibliography}{9}')
    for i,(_,text,_) in enumerate(REFERENCES,1):chunks.append(r'\bibitem{r'+str(i)+'}'+tex_escape(text))
    chunks.extend([r'\end{thebibliography}',r'\end{document}'])
    (OUT/'paper.tex').write_text('\n'.join(chunks))

def main():
    OUT.mkdir(exist_ok=True)
    current=(ROOT/'research/results.json').read_bytes()
    snapshot=OUT/'experiment_snapshot.json'
    if snapshot.exists() and snapshot.read_bytes()!=current:
        raise RuntimeError('Research results changed. Review numerical prose before updating the frozen paper snapshot.')
    if not snapshot.exists():snapshot.write_bytes(current)
    r=json.loads(current);abstract,blocks=manuscript(r)
    docx(abstract,blocks);tex(abstract,blocks)
    data={'title':TITLE,'author':AUTHOR,'affiliation':AFFILIATION,'abstract':abstract,'blocks':blocks,
          'references':[{'number':i,'key':key,'text':text,'url':url} for i,(key,text,url) in enumerate(REFERENCES,1)],
          'source_sha256':hashlib.sha256((ROOT/'research/results.json').read_bytes()).hexdigest()}
    (OUT/'manuscript.json').write_text(json.dumps(data,indent=2,ensure_ascii=False))
    prose='\n\n'.join(b.get('text','') for b in blocks if b['kind'] in ('p','h1','h2'))
    (OUT/'manuscript.txt').write_text(TITLE+'\n'+AUTHOR+'\n\nAbstract—'+abstract+'\n\n'+prose+'\n\nREFERENCES\n'+'\n'.join(f'[{i}] {text}' for i,(_,text,_) in enumerate(REFERENCES,1)))
    print('Generated IEEE-style DOCX, IEEEtran LaTeX and manuscript data. Prose words:',len((abstract+' '+prose).split()))

if __name__=='__main__':main()
