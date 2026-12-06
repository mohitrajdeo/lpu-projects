"""Build 21-slide Capstone Presentation matching HTML deck, 12-week tracker, and presenter order."""
import os
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE

NAVY = RGBColor(0x1B, 0x36, 0x5D)
BLUE = RGBColor(0x2B, 0x57, 0x9A)
TEAL = RGBColor(0x00, 0x80, 0x80)
LIGHT = RGBColor(0xF4, 0xF7, 0xFA)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
DARK = RGBColor(0x22, 0x22, 0x22)
GREY = RGBColor(0x55, 0x55, 0x55)

FIG_DIR = r"D:\MOHIT\lpu-projects\capstone\real-paper\figures"

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]


def rect(slide, x, y, w, h, color):
    shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = color
    shp.line.fill.background()
    return shp


def textbox(slide, x, y, w, h, text, size=18, color=NAVY, bold=False, align=PP_ALIGN.LEFT, spacing=6):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(spacing)
        run = p.add_run()
        run.text = line
        run.font.name = "Calibri"
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = color
    return tb


def header(slide, title, sub=None, presenter=None):
    rect(slide, 0, 0, 13.333, 1.15, NAVY)
    textbox(slide, 0.55, 0.20, 9.2, 0.55, title, size=25, color=WHITE, bold=True)
    rect(slide, 0.55, 0.92, 1.3, 0.06, TEAL)
    if presenter:
        rect(slide, 9.75, 0.28, 3.1, 0.48, TEAL)
        textbox(slide, 9.8, 0.34, 3.0, 0.36, f"Presenter: {presenter}", size=13, color=WHITE, bold=True, align=PP_ALIGN.CENTER)
    if sub:
        textbox(slide, 0.55, 1.24, 12.2, 0.42, sub, size=15, color=GREY)


def notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def bullets(slide, items, x=0.7, y=1.65, w=11.9, size=17, gap=10):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(7.5 - y - 0.4))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(gap)
        if isinstance(item, tuple):
            head, body = item
            r1 = p.add_run()
            r1.text = "▸ " + head + " "
            r1.font.name = "Calibri"
            r1.font.size = Pt(size)
            r1.font.bold = True
            r1.font.color.rgb = NAVY
            r2 = p.add_run()
            r2.text = body
            r2.font.name = "Calibri"
            r2.font.size = Pt(size)
            r2.font.color.rgb = DARK
        else:
            r = p.add_run()
            r.text = "▸ " + item
            r.font.name = "Calibri"
            r.font.size = Pt(size)
            r.font.color.rgb = DARK


def table(slide, headers, rows, x=0.6, y=1.75, w=12.1, col_widths=None, font_size=13):
    nrows, ncols = len(rows) + 1, len(headers)
    shape = slide.shapes.add_table(nrows, ncols, Inches(x), Inches(y), Inches(w), Inches(0.45 * nrows))
    tbl = shape.table
    if col_widths:
        for i, cw in enumerate(col_widths):
            tbl.columns[i].width = Inches(cw)
    for j, h in enumerate(headers):
        c = tbl.cell(0, j)
        c.fill.solid()
        c.fill.fore_color.rgb = NAVY
        p = c.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER
        r = p.add_run()
        r.text = h
        r.font.name = "Calibri"
        r.font.size = Pt(font_size)
        r.font.bold = True
        r.font.color.rgb = WHITE
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            c = tbl.cell(i + 1, j)
            c.fill.solid()
            c.fill.fore_color.rgb = LIGHT if i % 2 == 0 else WHITE
            p = c.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER
            r = p.add_run()
            r.text = str(val)
            r.font.name = "Calibri"
            r.font.size = Pt(font_size)
            r.font.color.rgb = DARK


# ---- Slide 1: Title ----
s = prs.slides.add_slide(BLANK)
rect(s, 0, 0, 13.333, 7.5, NAVY)
rect(s, 0, 5.95, 13.333, 1.55, BLUE)
rect(s, 0.85, 1.25, 1.8, 0.08, TEAL)
textbox(s, 0.85, 1.5, 11.6, 2.0,
        "Pooled Versus Per-Stream False-Positive Changes\nUnder Threshold Calibration on Public Telemetry",
        size=34, color=WHITE, bold=True, spacing=10)
textbox(s, 0.85, 3.7, 11.6, 0.8,
        "12-Week Capstone Project Defense  |  School of Computer Science and Engineering  |  Lovely Professional University",
        size=18, color=RGBColor(0xD0, 0xDF, 0xF0))
textbox(s, 0.85, 6.2, 11.6, 1.0,
        "Mohit Raj Deo  •  Akash Choudhary  •  Saif Siddique  •  Ujjwal Kumar  •  Shyam Baranwal  •  Priyanshu Srivastava",
        size=16, color=WHITE, bold=True)
notes(s, "Welcome the panel. Speaking order: Mohit (2-5) -> Akash (6-8) -> Saif (9-12) -> Ujjwal (13-15) -> Shyam (16-17) -> Priyanshu (18-20).")

# ---- Slide 2 (Mohit 1) ----
s = prs.slides.add_slide(BLANK)
header(s, "What We Did — Executive Summary", presenter="Mohit Raj Deo")
bullets(s, [
    ("Core Question:", "When a threshold change lowers fleet-wide (pooled) FPR, does a typical individual stream actually improve?"),
    ("Diagnostic:", "Built a paired-count diagnostic decomposing pooled change into signed stream contributions and proved Δ_pool − Δ_mean = Cov(n, d) / n̄."),
    ("Primary Finding (Microsoft, 59 streams):", "Pooled FPR falls −1.54 pp (2,715 FPs removed), yet 39 of 59 streams worsen (mean +7.74 pp) and 431 true positives are lost."),
    ("Root Cause:", "Just 3 streams (ingress-03, -04, -05) provide 83.49% of gross FP removals while holding only 21.18% of exposure."),
    ("12-Week Validation:", "Audited across 104 public telemetry series (Microsoft 59, NAB AWS 17, SMD 28)."),
], size=17, gap=12)
notes(s, "Mohit: 30-second executive summary. Observations and scores stay fixed — only the averaging unit changes.")

# ---- Slide 3 (Mohit 2) ----
s = prs.slides.add_slide(BLANK)
header(s, "Motivation: Fleet Question vs. Stream Question", presenter="Mohit Raj Deo")
bullets(s, [
    ("Fleet Question (Pooled / Micro):", "Will fewer normal samples trigger an alert across the whole fleet? Long streams dominate this metric."),
    ("Stream Question (Equal-Weight / Macro):", "Will a typical monitored stream see fewer false positives? Every stream has equal weight (1/S)."),
    ("The Hidden Risk:", "A threshold change that looks good in fleet-wide averages can silently degrade alert quality on most shorter streams."),
    ("Controlled Audit:", "We hold observations, anomaly scores, and labels 100% fixed — only the unit of averaging changes."),
], size=18, gap=14)
notes(s, "Mohit: Explain Simpson's-paradox-style reversal in monitoring.")

# ---- Slide 4 (Mohit 3) ----
s = prs.slides.add_slide(BLANK)
header(s, "Methodology: Paired-Count Diagnostic & Exact Identity", presenter="Mohit Raj Deo")
bullets(s, [
    ("Paired Change:", "d_i = 100 · (b_i − a_i) / n_i  (percentage points per stream i of S, total exposure N = Σn_i, mean n̄ = N/S)."),
    ("Stream Contribution:", "c_i = 100 · (b_i − a_i) / N = (n_i / N) d_i."),
    ("Pooled vs. Equal-Stream Mean:", "Δ_pool = Σ c_i = Σ (n_i / N) d_i   vs.   Δ_mean = (1/S) Σ d_i."),
    ("Exact Covariance Identity:", "Δ_pool − Δ_mean = Cov(n, d) / n̄.  The two summaries disagree whenever exposure n and change d covary."),
], size=17.5, gap=14)
notes(s, "Mohit: Walk through the exact algebraic identity.")

# ---- Slide 5 (Mohit 4) ----
s = prs.slides.add_slide(BLANK)
header(s, "Diagnostic Propositions & Concentration Theory", presenter="Mohit Raj Deo")
bullets(s, [
    ("Proposition 1 (Sign Reversal):", "Let net change D = Σ(b_i − a_i) < 0. Omitting stream j flips pooled change positive iff b_j − a_j < D."),
    ("Top-k Removal Share:", "With gross removals R = Σ_{b<a}(a_i − b_i), compare the top-k reducers' share of R against their exposure share n_i / N."),
    ("Weighted Verdict λ*:", "Convex blend Δ_λ = (1−λ)Δ_pool + λΔ_mean flips sign at λ* = −Δ_pool / (Δ_mean − Δ_pool) = 16.6% on Microsoft."),
    ("Median Summary:", "The median of {d_i} provides a third, outlier-resistant summary without an additive decomposition."),
], size=17, gap=13)
notes(s, "Mohit: Explain Proposition 1 and λ* = 16.6%.")

# ---- Slide 6 (Akash 1) ----
s = prs.slides.add_slide(BLANK)
header(s, "Data Acquisition & Chronological Splits", presenter="Akash Choudhary")
table(s,
      ["Dataset", "Series", "Chronological Split", "Evaluation Purpose"],
      [
          ["Microsoft Cloud Monitoring", "59 of 60", "First 20% prefix (80% fit / 20% cal.); suffix scored", "Primary FPR & recall: 176,400 neg, 3,796 pos"],
          ["NAB AWS", "17 streams", "Same chronological prefix/suffix split", "Alert activity validation"],
          ["Server Machine Dataset (SMD)", "28 machines", "Last 20% of training for threshold calibration", "Multivariate: Isolation Forest vs. PCA (95% var.)"],
      ], col_widths=[2.9, 1.8, 4.1, 3.3], font_size=13)
bullets(s, [
    ("Why Chronological Splitting?", "Fitting and calibrating on the first 20% prefix and scoring the suffix mirrors real production deployment."),
], y=4.7, size=16.5, gap=10)
notes(s, "Akash: Introduce the 3 public datasets (104 series total) and chronological splits.")

# ---- Slide 7 (Akash 2) ----
s = prs.slides.add_slide(BLANK)
header(s, "Data Hygiene, Filtering & Eligibility Counts", presenter="Akash Choudhary")
bullets(s, [
    ("Nonfinite Filtering:", "Removed NaN and Inf entries prior to rolling-window and Isolation Forest scoring."),
    ("Minimum Prefix Gate:", "Excluded 1 of 60 Microsoft streams that had fewer than 50 finite prefix points."),
    ("Timestamp Hygiene:", "Handled duplicate timestamps consistently across all 104 series."),
    ("Archived Count Artifacts:", "Exported exact per-stream tuples (n_i, a_i, b_i) for Microsoft (176,400 neg / 3,796 pos), NAB AWS, and SMD."),
], size=17.5, gap=13)
notes(s, "Akash: Cover Weeks 3-4 data cleaning work.")

# ---- Slide 8 (Akash 3) ----
s = prs.slides.add_slide(BLANK)
header(s, "System Pipeline Architecture", presenter="Akash Choudhary")
steps = [
    ("1. Data Ingestion", "Load Microsoft (59), NAB (17), SMD (28); filter nonfinite values; split prefix/suffix."),
    ("2. Scoring Engine", "Compute rolling z-score (30-sample), 100-tree Isolation Forest, and PCA (95% var.)."),
    ("3. Thresholding", "Apply Fixed Union (|z|>4 or IF<0) vs. Calibrated Union (prefix-tail 99th pct)."),
    ("4. Diagnostic", "Compute d_i, c_i, Δ_pool, Δ_mean, Cov(n,d)/n̄, and top-k removal concentration."),
    ("5. Inference", "Run 10,000-resample bootstrap CIs, exact sign test, and Spearman correlations."),
]
for idx, (st, desc) in enumerate(steps):
    y = 1.65 + idx * 1.05
    rect(s, 0.7, y, 2.8, 0.78, NAVY if idx % 2 == 0 else BLUE)
    textbox(s, 0.75, y + 0.18, 2.7, 0.45, st, size=16, color=WHITE, bold=True, align=PP_ALIGN.CENTER)
    rect(s, 3.65, y, 8.95, 0.78, LIGHT)
    textbox(s, 3.85, y + 0.18, 8.6, 0.5, desc, size=15, color=DARK)
notes(s, "Akash: Walk through the 5 pipeline stages.")

# ---- Slide 9 (Saif 1) ----
s = prs.slides.add_slide(BLANK)
header(s, "Results 1: Microsoft Sign Reversal & Recall Cost", presenter="Saif Siddique")
s.shapes.add_picture(os.path.join(FIG_DIR, "fig1_pooled_vs_stream.png"), Inches(0.55), Inches(1.55), width=Inches(7.3))
bullets(s, [
    ("Pooled FPR Drops:", "16.76% → 15.22% (−1.54 pp; 29,570 → 26,855 FPs)."),
    ("Per-Stream Worsens:", "39 / 59 streams rise (mean 7.47% → 15.22%, +7.74 pp; median +1.12 pp)."),
    ("431 True Positives Lost:", "TPs fall 2,665 → 2,234 (recall 70.21% → 58.85%)."),
    ("Sign Test:", "Exact two-sided p = 0.0075 (sensitivity check)."),
], x=8.05, y=1.65, w=4.8, size=15.5, gap=12)
notes(s, "Saif: Point to the red vs navy bar on Microsoft (-1.54 vs +7.74 pp) and 431 lost TPs.")

# ---- Slide 10 (Saif 2) ----
s = prs.slides.add_slide(BLANK)
header(s, "Results 2: Exposure & Removal Concentration", presenter="Saif Siddique")
s.shapes.add_picture(os.path.join(FIG_DIR, "fig2_concentration.png"), Inches(0.55), Inches(1.65), width=Inches(7.0))
bullets(s, [
    ("83.49% from 3 Streams:", "ingress-03 (4,730), ingress-04 (3,826), and ingress-05 (2,956) remove 11,512 of 13,788 gross FPs."),
    ("~4× Concentration:", "Those 3 streams hold only 21.18% of normal exposure (37,362 / 176,400)."),
    ("Proposition 1 Flip:", "Omitting ingress-03 alone flips net fleet change from −2,715 to +2,015 FPs."),
    ("Largest Increase:", "ingress-02 adds +5,727 false positives."),
], x=7.75, y=1.7, w=5.1, size=15.5, gap=12)
notes(s, "Saif: Explain how 3 ingress streams dominate the fleet-wide reduction.")

# ---- Slide 11 (Saif 3) ----
s = prs.slides.add_slide(BLANK)
header(s, "Results 3: 95% Bootstrap Intervals (10,000 Resamples)", presenter="Saif Siddique")
s.shapes.add_picture(os.path.join(FIG_DIR, "fig3_bootstrap_ci.png"), Inches(0.55), Inches(1.7), width=Inches(7.3))
bullets(s, [
    ("Pooled CI Includes Zero:", "[−10.8, +9.3] pp — fleet reduction is not distinguishable from zero."),
    ("Mean & Median Exclude Zero:", "Mean [+1.9, +13.9] pp and Median [+0.2, +3.6] pp are strictly positive."),
    ("Domain Sensitivity:", "Removing 5 ingress streams gives +1.98 pp; removing 23 middle-tier latency streams gives −3.03 pp."),
    ("Weak Covariates:", "Spearman correlations with length, prevalence, tail length, tail anomaly are −0.06 to −0.29."),
], x=8.05, y=1.75, w=4.8, size=15, gap=12)
notes(s, "Saif: Show that the pooled CI crosses zero while both stream-level CIs lie strictly above zero.")

# ---- Slide 12 (Saif 4) ----
s = prs.slides.add_slide(BLANK)
header(s, "Results 4: Cross-Dataset Validation (NAB AWS & SMD)", presenter="Saif Siddique")
table(s,
      ["Dataset & Policy", "Pooled (pp)", "Mean (pp)", "Median (pp)", "Rise / Fall / Tie", "Outcome"],
      [
          ["Microsoft (fixed → tail-99)", "−1.54", "+7.74", "+1.12", "39 / 18 / 2", "Full sign reversal"],
          ["NAB AWS (fixed → tail-99)", "+0.68", "+0.86", "−0.09", "6 / 10 / 1", "Majority/mean disagreement"],
          ["SMD (IF → PCA 95% var.)", "+17.58", "+16.93", "+12.73", "20 / 8 / 0", "Full agreement"],
      ], col_widths=[3.2, 1.4, 1.4, 1.4, 2.0, 2.7], font_size=13)
bullets(s, [
    ("Key Lesson:", "Reversal is not guaranteed on every dataset — which is why paired-count auditing is essential before any rollout."),
], y=4.6, size=16.5, gap=10)
notes(s, "Saif: Compare Microsoft vs NAB AWS vs SMD.")

# ---- Slide 13 (Priyanshu 1) ----
s = prs.slides.add_slide(BLANK)
header(s, "Key Contributions & Pre-Rollout Audit Protocol", presenter="Priyanshu Srivastava")
bullets(s, [
    ("1. Paired-Count Diagnostic:", "Exact identity linking pooled & mean summaries, Proposition 1 sign-reversal condition, and top-k removal share."),
    ("2. Empirical Reversal Case Study:", "Demonstrated −1.54 pp pooled drop vs. +7.74 pp per-stream rise and 431 lost TPs on Microsoft telemetry."),
    ("3. Cross-Dataset Nuance:", "NAB AWS and SMD confirm that reversal is an outcome to audit, not a universal law."),
    ("4. Rollout Audit Checklist:", "Always report pooled + mean + median CIs, rise/fall/tie counts, recall cost, and top-3 contributors."),
    ("5. Reproducible Artifacts:", "Code, 3 dataset count inputs, and offline reproduction command released on GitHub."),
], size=16.5, gap=11)
notes(s, "Ujjwal: Summarize contributions and the pre-rollout audit checklist.")

# ---- Slide 14 (Priyanshu 2) ----
s = prs.slides.add_slide(BLANK)
header(s, "Six Areas of Expertise Developed", presenter="Priyanshu Srivastava")
table(s,
      ["#", "Field of Expertise", "Applied in This Project"],
      [
          ["1", "Time-series anomaly detection", "Rolling z-score & Isolation Forest on streaming telemetry (30-sample windows)"],
          ["2", "Threshold calibration & EVT", "Empirical 99th-percentile tails, prefix/suffix design, strict exceedance"],
          ["3", "Unsupervised ML (IF, PCA)", "100-tree Isolation Forest (contam. 0.01); 95%-variance PCA on SMD"],
          ["4", "Evaluation metrics & aggregation", "FPR/recall, micro vs. macro averaging, Simpson's-paradox reversal identity"],
          ["5", "Statistical inference", "10,000-resample bootstrap CIs, exact two-sided sign test, Spearman correlations"],
          ["6", "Data engineering & reproducibility", "104 streams preprocessed, archived counts, pinned GitHub reproduction command"],
      ], col_widths=[0.6, 4.0, 7.5], font_size=13.5)
notes(s, "Ujjwal: Connect the project to the 6 core competencies.")

# ---- Slide 15 (Priyanshu 3) ----
s = prs.slides.add_slide(BLANK)
header(s, "12-Week Project Roadmap & Team Topics", presenter="Priyanshu Srivastava")
table(s,
      ["Team Member", "Primary Role & Topics Owned"],
      [
          ["Mohit Raj Deo", "Study design, paired-count diagnostic & propositions, sign test, GitHub repository"],
          ["Akash Choudhary", "Data acquisition (Microsoft, NAB, SMD), cleaning, chronological prefix/suffix splits"],
          ["Saif Siddique", "Results analysis, pgfplots/matplotlib figures, tables, 10,000-resample bootstrap"],
          ["Ujjwal Kumar", "Rolling z-score, 100-tree Isolation Forest, PCA (95% var.), tail-99 calibration, cutoffs"],
          ["Shyam Baranwal", "Literature survey (15 papers), related work, limitations, bibliography"],
          ["Priyanshu Srivastava", "Abstract, manuscript drafting, IEEEtran formatting, proofreading, submission"],
      ], x=0.6, y=1.75, w=8.3, col_widths=[2.7, 5.6], font_size=13)
textbox(s, 9.2, 1.75, 3.6, 0.4, "12-Week Milestones", size=15, color=BLUE, bold=True)
textbox(s, 9.2, 2.2, 3.6, 4.5,
        "W1–W2  Literature & split plan\nW3–W4  Microsoft, NAB, SMD prep\nW5–W6  Detectors & tail-99 runs\n"
        "W7–W8  Diagnostic, bootstrap & sign\nW9–W10 NAB/SMD & first draft\nW11–W12 IEEE PDF, PPTX & LPU report",
        size=13.5, color=NAVY, spacing=10)
notes(s, "Ujjwal: Walk through the 12-week roadmap and each member's topics (no hours/percentages).")

# ---- Slide 16 (Shyam 1) ----
s = prs.slides.add_slide(BLANK)
header(s, "Literature Review & Related Work (15 Papers)", presenter="Shyam Baranwal")
bullets(s, [
    ("1. Scoring Critiques:", "Kim et al. (AAAI 2022), Tatbul et al. (NeurIPS 2018), Liu & Paparrizos (NeurIPS 2024), Wu & Keogh (TKDE 2023)."),
    ("2. Micro/Macro & Simpson's Paradox:", "Manning et al. (2008), Sokolova & Lapalme (2009), Simpson (1951), Bickel et al. (Science 1975)."),
    ("3. EVT & Conformal Calibration:", "Siffer et al. (KDD 2017) & Laxhammar & Falkman (2015) — prefix-to-suffix shift causes 15–17% realized FPR."),
    ("4. Detectors & Benchmarks:", "Liu et al. (ICDM 2008) Isolation Forest, Microsoft Cloud Monitoring, Ahmad et al. (NAB 2017), Su et al. (SMD 2019)."),
], size=16.5, gap=13)
notes(s, "Shyam: Present the 4 literature themes.")

# ---- Slide 17 (Shyam 2) ----
s = prs.slides.add_slide(BLANK)
header(s, "Study Limitations & Future Scope", presenter="Shyam Baranwal")
bullets(s, [
    ("Limitation 1 (Dataset Scope):", "Full sign reversal occurred only on Microsoft; NAB shows majority/mean disagreement and SMD full agreement."),
    ("Limitation 2 (Tail Sample Size):", "99th percentile of a ~150-row tail is set by 1–2 extreme points; 15–17% FPR exceeds nominal 1%."),
    ("Limitation 3 (Tick Counts):", "Streams are correlated, labels incomplete, and tick counts cannot measure alert duration or delay."),
    ("Future Scope:", "Adaptive EVT (SPOT) / conformal calibration for non-stationary drift, event-based precision/recall, and CI/CD rollout gates."),
], size=16.5, gap=13)
notes(s, "Shyam: Cover the honest limitations and future directions.")

# ---- Slide 18 (Ujjwal 1) ----
s = prs.slides.add_slide(BLANK)
header(s, "ML Detectors & Threshold Calibration Mechanics", presenter="Ujjwal Kumar")
bullets(s, [
    ("Fixed Union (Baseline):", "Alert when |z-score| > 4 (preceding 30 samples) OR Isolation Forest decision score < 0."),
    ("Isolation Forest Config:", "100 trees, contamination 0.01, random_state = 42, trained on the 80% fit portion of the prefix."),
    ("Calibrated Union (Candidate):", "Each cutoff replaced by its own empirical 99th percentile in the 20% prefix calibration tail."),
    ("SMD Multivariate Check:", "Compared full-vector Isolation Forest against PCA reconstruction detector (95% variance)."),
], size=17, gap=13)
notes(s, "Priyanshu: Explain the detector hyperparameters and calibration rules.")

# ---- Slide 19 (Ujjwal 2) ----
s = prs.slides.add_slide(BLANK)
header(s, "Cutoff-Direction Grouping & Component Breakdown", presenter="Ujjwal Kumar")
s.shapes.add_picture(os.path.join(FIG_DIR, "fig4_cutoff_direction.png"), Inches(0.55), Inches(1.65), width=Inches(6.9))
bullets(s, [
    ("Both No Higher (30 streams):", "29 rise, 0 fall, 1 tie; +10,900 net FPs. Lowering both cutoffs can only gain alerts."),
    ("Both No Lower (14 streams):", "0 rise, 13 fall, 1 tie; −5,872 net FPs."),
    ("Opposite (15 streams):", "10 rise / 5 fall; −7,743 net FPs."),
    ("Single Component:", "z-score alone raises pooled +4.05 pp; IF alone lowers pooled −5.36 pp but raises mean +5.16 pp."),
], x=7.65, y=1.7, w=5.2, size=15, gap=11)
notes(s, "Priyanshu: Explain the cutoff-direction chart and single-component reversal.")

# ---- Slide 20 (Ujjwal 3) ----
s = prs.slides.add_slide(BLANK)
header(s, "Verification Suite & Reproducibility", presenter="Ujjwal Kumar")
table(s,
      ["Verification Check", "Scope & Condition", "Outcome"],
      [
          ["Algebraic Identity Check", "Verify Δ_pool − Δ_mean = Cov(n,d)/n̄ across all 3 datasets", "Passed (exact)"],
          ["Determinism Check", "Isolation Forest (random_state=42) offline re-execution", "Passed (identical)"],
          ["Proposition 1 Flip Check", "Omit ingress-03 and verify net count flip (−2,715 → +2,015)", "Passed (verified)"],
          ["Bootstrap & Sign Check", "10,000 stream resamples and exact two-sided sign test (p=0.0075)", "Passed (verified)"],
      ], col_widths=[3.2, 6.4, 2.5], font_size=13.5)
bullets(s, [
    ("Pinned GitHub Release:", "All code, 3 count inputs, and offline reproduction command archived at github.com/mohitrajdeo/lpu-projects/tree/d57356b/capstone."),
], y=4.9, size=16, gap=10)
notes(s, "Priyanshu: Present the 4 verification checks and offline reproduction.")

# ---- Slide 21: Closing ----
s = prs.slides.add_slide(BLANK)
rect(s, 0, 0, 13.333, 7.5, NAVY)
textbox(s, 1.0, 2.4, 11.3, 1.2, "Thank You  |  Questions?", size=40, color=WHITE, bold=True, align=PP_ALIGN.CENTER)
textbox(s, 1.0, 3.8, 11.3, 0.8,
        "Team: Mohit  •  Akash  •  Saif  •  Ujjwal  •  Shyam  •  Priyanshu",
        size=18, color=WHITE, bold=True, align=PP_ALIGN.CENTER)
textbox(s, 1.0, 4.6, 11.3, 0.8,
        "Artifacts: github.com/mohitrajdeo/lpu-projects/tree/d57356b/capstone",
        size=16, color=RGBColor(0xD0, 0xDF, 0xF0), align=PP_ALIGN.CENTER)
notes(s, "Thank the panel and invite questions.")

out_path = r"D:\MOHIT\lpu-projects\capstone\real-paper\capstone_presentation.pptx"
prs.save(out_path)
print("Saved:", out_path, "slides:", len(prs.slides))
