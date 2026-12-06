"""Generate the capstone presentation PPTX."""
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR

OUT = r"D:\MOHIT\lpu-projects\capstone\real-paper\capstone_presentation.pptx"

NAVY = RGBColor(0x0F, 0x2A, 0x43)
BLUE = RGBColor(0x1F, 0x6F, 0xB2)
TEAL = RGBColor(0x0E, 0x8E, 0x8E)
GREY = RGBColor(0x55, 0x5F, 0x6B)
LIGHT = RGBColor(0xF2, 0xF6, 0xFA)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]


def rect(slide, x, y, w, h, color):
    from pptx.enum.shapes import MSO_SHAPE
    shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.fill.solid()
    shp.fill.fore_color.rgb = color
    shp.line.fill.background()
    shp.shadow.inherit = False
    return shp


def textbox(slide, x, y, w, h, text, size=18, color=NAVY, bold=False, align=PP_ALIGN.LEFT,
            font="Calibri", spacing=None):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    lines = text.split("\n")
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = line
        p.font.size = Pt(size)
        p.font.bold = bold
        p.font.color.rgb = color
        p.font.name = font
        p.alignment = align
        if spacing is not None:
            p.space_after = Pt(spacing)
    return tb


def header(slide, title, sub=None):
    rect(slide, 0, 0, 13.333, 1.15, NAVY)
    textbox(slide, 0.55, 0.20, 11.8, 0.55, title, size=28, color=WHITE, bold=True)
    rect(slide, 0.55, 0.92, 1.3, 0.06, TEAL)
    if sub:
        textbox(slide, 0.55, 1.25, 12.2, 0.45, sub, size=15, color=GREY)


def bullets(slide, items, x=0.7, y=1.6, w=11.9, size=18, gap=9):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(7.5 - y - 0.4))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        level = 0
        txt = item
        if item.startswith("  - "):
            level, txt = 1, item[4:]
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = "• " + txt if level == 0 else "– " + txt
        p.level = level
        p.font.size = Pt(size if level == 0 else size - 2)
        p.font.color.rgb = NAVY if level == 0 else GREY
        p.font.name = "Calibri"
        p.space_after = Pt(gap)
    return tb


def table(slide, headers, rows, x=0.6, y=1.7, w=12.1, col_widths=None, font_size=13):
    nrows, ncols = len(rows) + 1, len(headers)
    shape = slide.shapes.add_table(nrows, ncols, Inches(x), Inches(y), Inches(w), Inches(0.5 * nrows))
    tbl = shape.table
    if col_widths:
        for i, cw in enumerate(col_widths):
            tbl.columns[i].width = Inches(cw)
    for j, h in enumerate(headers):
        cell = tbl.cell(0, j)
        cell.text = h
        cell.fill.solid()
        cell.fill.fore_color.rgb = BLUE
        for p in cell.text_frame.paragraphs:
            p.font.size = Pt(font_size)
            p.font.bold = True
            p.font.color.rgb = WHITE
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            cell = tbl.cell(i + 1, j)
            cell.text = str(val)
            cell.fill.solid()
            cell.fill.fore_color.rgb = LIGHT if i % 2 == 0 else WHITE
            for p in cell.text_frame.paragraphs:
                p.font.size = Pt(font_size)
                p.font.color.rgb = NAVY
    return tbl


# ---- Slide 1: Title ----
s = prs.slides.add_slide(BLANK)
rect(s, 0, 0, 13.333, 7.5, NAVY)
rect(s, 0.9, 1.5, 0.12, 4.4, TEAL)
textbox(s, 1.3, 1.7, 11.0, 2.2, "Pooled Versus Per-Stream\nFalse-Positive Changes", size=40,
        color=WHITE, bold=True)
textbox(s, 1.3, 3.9, 11.0, 0.8, "Under Threshold Calibration on Public Telemetry", size=24,
        color=RGBColor(0x8F, 0xD6, 0xD6))
textbox(s, 1.3, 5.1, 11.0, 0.9,
        "Capstone Project Presentation  |  School of Computer Science and Engineering\n"
        "Lovely Professional University, Punjab, India", size=16, color=RGBColor(0xC9, 0xD8, 0xE6))
textbox(s, 1.3, 6.6, 11.0, 0.5,
        "Akash Choudhary  •  Mohit Raj Deo  •  Priyanshu Srivastava  •  Saif Siddique  •  Shyam Baranwal  •  Ujjwal Kumar",
        size=13, color=WHITE)

# ---- Slide 2: Overview ----
s = prs.slides.add_slide(BLANK)
header(s, "What We Did — In One Slide")
bullets(s, [
    "Question: does a threshold change that improves the fleet-wide false-positive rate also help a typical stream?",
    "Built a paired-count diagnostic that decomposes pooled change into per-stream contributions.",
    "Case study: 59 Microsoft cloud telemetry series; pooled FPR −1.54 pp but mean +7.74 pp; 39 of 59 streams worse.",
    "Three ingress streams supply 83.49% of gross FP removals while holding 21.18% of exposure.",
    "431 true positives lost; stream-level bootstrap interval for pooled change [−10.8, +9.3] includes zero.",
    "Validated on NAB AWS (17 streams) and SMD (28 machines); released code and counts on GitHub.",
], size=17, gap=14)

# ---- Slide 3: Motivation ----
s = prs.slides.add_slide(BLANK)
header(s, "Problem & Motivation", "Two questions, two answers on the same data")
bullets(s, [
    "Fleet question: will fewer normal samples trigger an alert across the whole fleet?",
    "Stream question: will a typical monitored stream see fewer false positives?",
    "Long streams dominate the pooled estimate, so a fleet-only decision can hide deterioration on many short streams.",
    "Scoring conventions are known to change detector rankings — here we hold observations and labels fixed and change only the unit of averaging.",
    "Goal: determine when the two decisions disagree, and name the streams and threshold changes responsible.",
], size=18, gap=15)

# ---- Slide 4: Objectives ----
s = prs.slides.add_slide(BLANK)
header(s, "Objectives")
bullets(s, [
    "Decompose pooled change into signed stream contributions with an exact identity.",
    "Derive a sign-reversal condition and a concentration measure for gross reductions.",
    "Run a case study on Microsoft telemetry where pooled FPR falls while most streams worsen.",
    "Quantify recall loss, exposure concentration and stream-level bootstrap intervals.",
    "Check generality on NAB AWS and SMD, and release reproducible artifacts.",
], size=18, gap=15)

# ---- Slide 5: Methodology ----
s = prs.slides.add_slide(BLANK)
header(s, "Methodology — Paired-Count Diagnostic")
bullets(s, [
    "For stream i: nᵢ eligible samples, baseline alerts aᵢ, candidate alerts bᵢ, N = Σnᵢ, n̄ = N/S.",
    "Paired change: dᵢ = 100 (bᵢ − aᵢ) / nᵢ  (percentage points).",
    "Pooled change: Δ_pool = Σ nᵢdᵢ / N, contribution cᵢ = 100 (bᵢ − aᵢ) / N.",
    "Equal-stream mean: Δ_mean = (1/S) Σ dᵢ. Median is a third, non-additive summary.",
    "Exact identity: Δ_pool − Δ_mean = Cov(n, d) / n̄ — disagreement occurs when exposure and change covary.",
    "Proposition: with D = Σ(bᵢ−aᵢ) < 0, omitting stream j flips the sign iff bⱼ−aⱼ < D.",
], size=17, gap=12)

# ---- Slide 6: Data & Detectors ----
s = prs.slides.add_slide(BLANK)
header(s, "Data & Experimental Setup")
table(s,
      ["Dataset", "Series", "Split / setup", "Endpoint"],
      [
          ["Microsoft Cloud Monitoring", "59 of 60 series", "first 20% prefix; 80% fit / 20% calibration", "FPR: 176,400 neg, 3,796 pos"],
          ["NAB AWS", "17 streams", "same chronological split", "Alert activity"],
          ["SMD", "28 machines", "IF vs PCA (95% var, p99)", "Detector-family contrast"],
      ], x=0.6, y=1.7, w=12.1, col_widths=[3.0, 1.7, 4.4, 3.0], font_size=13)
bullets(s, [
    "Fixed union: |z-score vs previous 30 samples| > 4 OR Isolation Forest score negative.",
    "Calibrated union: each component cutoff replaced by its empirical 99th percentile in that stream's calibration tail.",
    "Isolation Forest: 100 trees, contamination 0.01, random state 42; strict exceedance on identical scores.",
], y=4.1, size=15, gap=9)

# ---- Slide 7: Results summary ----
s = prs.slides.add_slide(BLANK)
header(s, "Results — Pooled Versus Per-Stream")
table(s,
      ["Comparison", "Pooled (pp)", "Mean (pp)", "Median (pp)", "Rise/Fall/Tie"],
      [
          ["Microsoft: fixed → p99", "−1.54", "+7.74", "+1.12", "39 / 18 / 2"],
          ["NAB AWS: fixed → p99", "+0.68", "+0.86", "−0.09", "6 / 10 / 1"],
          ["SMD: IF → PCA", "+17.58", "+16.93", "+12.73", "20 / 8 / 0"],
      ], x=0.6, y=1.7, w=12.1, col_widths=[4.2, 2.0, 2.0, 2.0, 1.9], font_size=14)
bullets(s, [
    "Pooled FPR: 16.76% → 15.22% (29,570 → 26,855 false positives).",
    "Equal-stream mean: 7.47% → 15.22% — the two 15.22% values are a coincidence.",
    "True positives: 2,665 → 2,234 (recall 70.21% → 58.85%); 431 true positives lost.",
    "Sign test excluding ties: p = 0.0075 (sensitivity calculation; streams are correlated).",
], y=3.5, size=16, gap=11)

# ---- Slide 8: Concentration ----
s = prs.slides.add_slide(BLANK)
header(s, "Results — Concentration & Exposure")
bullets(s, [
    "Ingress-03, -04, -05 remove 4,730 + 3,826 + 2,956 = 11,512 of 13,788 gross removals (83.49%).",
    "They hold only 37,362 of 176,400 scored negatives (21.18% of exposure) — about 4× the removals share.",
    "By Proposition 1, omitting ingress-03 alone flips net count change from −2,715 to +2,015.",
    "Ingress-02 adds 5,727 false positives (largest single increase).",
    "Remove all five ingress streams → pooled +1.98 pp; remove 23 latency streams (17 worsen, median +18.40 pp) → −3.03 pp.",
    "Correlations of change with length / prevalence / tail length / tail anomaly fraction are all weak.",
], size=17, gap=13)

# ---- Slide 9: Bootstrap & cutoff ----
s = prs.slides.add_slide(BLANK)
header(s, "Results — Uncertainty & Cutoff Direction")
table(s,
      ["Summary", "95% bootstrap interval (10,000 resamples)"],
      [
          ["Pooled change", "[−10.8, +9.3] pp — includes zero"],
          ["Equal-stream mean", "[+1.9, +13.9] pp"],
          ["Median", "[+0.2, +3.6] pp"],
      ], x=0.6, y=1.7, w=6.0, col_widths=[2.4, 3.6], font_size=13)
table(s,
      ["Cutoff movement", "Streams", "R/F/T", "Net FP"],
      [
          ["Both no higher", "30", "29/0/1", "+10,900"],
          ["Both no lower", "14", "0/13/1", "−5,872"],
          ["Opposite", "15", "10/5/0", "−7,743"],
      ], x=6.9, y=1.7, w=5.8, col_widths=[2.2, 1.0, 1.3, 1.3], font_size=13)
bullets(s, [
    "Equal weighting of pooled and mean already gives a positive verdict (λ* = 16.6%).",
    "Strict exceedance on identical scores makes 'both no higher' a superset of old alerts: an identity, not an explanation.",
    "The reversal is already present in a single component: rolling z +4.05 pp pooled; forest −5.36 pp pooled but +5.16 pp mean.",
], y=4.0, size=15, gap=10)

# ---- Slide 10: Contributions ----
s = prs.slides.add_slide(BLANK)
header(s, "Our Contributions")
bullets(s, [
    "A paired-count diagnostic: exact identity, stream contributions, sign-reversal condition, top-k concentration measure.",
    "A case study where fleet-wide FPR falls while 39/59 streams worsen, with recall cost and bootstrap intervals.",
    "Two further comparisons showing reversal is an outcome to check, not a given: NAB majority/mean disagreement, SMD agreement.",
    "Released paired-count code, three input artifacts, per-stream/domain outputs and an offline reproduction command.",
    "Practical rule: always report pooled, mean and median changes with contributors before a rollout decision.",
], size=18, gap=15)

# ---- Slide 11: Expertise ----
s = prs.slides.add_slide(BLANK)
header(s, "Six Fields of Expertise We Developed")
table(s,
      ["#", "Expertise area", "Applied in this project"],
      [
          ["1", "Time-series anomaly detection", "Rolling z-score + Isolation Forest on streaming telemetry"],
          ["2", "Threshold calibration & EVT", "Empirical p99 calibration tails; fixed vs calibrated cutoffs"],
          ["3", "Unsupervised machine learning", "100-tree Isolation Forest; PCA reconstruction on SMD"],
          ["4", "Evaluation metrics & aggregation", "FPR/recall, micro vs macro averaging, reversal identity"],
          ["5", "Statistical inference", "Bootstrap, exact sign test, Spearman correlations"],
          ["6", "Data engineering & reproducibility", "59+17+28 series preprocessing, archived counts, GitHub release"],
      ], x=0.6, y=1.7, w=12.1, col_widths=[0.6, 4.0, 7.5], font_size=14)

# ---- Slide 12: Work division ----
s = prs.slides.add_slide(BLANK)
header(s, "Work Division — 6 Members, 2 Months", "360 person-hours across 8 weeks")
table(s,
      ["Member", "Hrs", "Share", "Main responsibility"],
      [
          ["Mohit Raj Deo", "74", "20.6%", "Design, diagnostic, statistics, repository"],
          ["Akash Choudhary", "54", "15.0%", "Data acquisition, preprocessing, splits"],
          ["Saif Siddique", "66", "18.3%", "Results, figures, tables, bootstrap"],
          ["Ujjwal Kumar", "62", "17.2%", "Writing, formatting, submission"],
          ["Shyam Baranwal", "44", "12.2%", "Literature review, references"],
          ["Priyanshu Srivastava", "60", "16.7%", "Detectors, calibration experiments"],
      ], x=0.6, y=1.7, w=9.0, col_widths=[2.7, 0.8, 1.0, 4.5], font_size=13)
textbox(s, 10.0, 1.7, 3.0, 0.4, "Week-wise focus", size=15, color=BLUE, bold=True)
textbox(s, 10.0, 2.2, 3.0, 4.5,
        "W1  Literature survey\nW2  Data preprocessing\nW3  Detector code\nW4  Calibration runs\n"
        "W5  Diagnostic & stats\nW6  NAB/SMD validation\nW7  Draft & figures\nW8  Revision & submission",
        size=13, color=NAVY, spacing=8)

# ---- Slide 13: Limitations & Conclusion ----
s = prs.slides.add_slide(BLANK)
header(s, "Limitations & Conclusion")
bullets(s, [
    "Reversal appeared only on Microsoft — NAB shows majority/mean disagreement, SMD agreement; no frequency estimate possible.",
    "99th percentile of a ~150-row tail is set by one or two values; 15–17% FPR far exceeds nominal 1% (prefix-to-suffix shift, not tested).",
    "Series are correlated, labels incomplete; secondary datasets differ in endpoints and policy contrasts.",
    "Tick counts are not operator notifications; a count audit cannot measure alert duration or delay.",
    "Conclusion: 2,715 fewer FP samples coincided with higher FPR on 39/59 streams, a pooled interval spanning zero, and 431 lost TPs.",
    "Reporting pooled, mean and median changes with contributors exposes such outcomes before rollout.",
], size=16, gap=12)

# ---- Slide 14: Closing ----
s = prs.slides.add_slide(BLANK)
rect(s, 0, 0, 13.333, 7.5, NAVY)
textbox(s, 1.0, 2.6, 11.3, 1.2, "Thank You  |  Questions?", size=38, color=WHITE, bold=True,
        align=PP_ALIGN.CENTER)
textbox(s, 1.0, 4.2, 11.3, 1.4,
        "Artifacts: github.com/mohitrajdeo/lpu-projects/tree/d57356b12bb8c989f14bb8a80d0aa0edb5a151bb/capstone\n"
        "Paper: IEEE_Pooled_vs_PerStream_FPR_Telemetry.pdf",
        size=16, color=RGBColor(0xC9, 0xD8, 0xE6), align=PP_ALIGN.CENTER)

prs.save(OUT)
print("Saved:", OUT, "slides:", len(prs.slides._sldIdLst))
