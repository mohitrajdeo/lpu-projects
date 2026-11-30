#!/usr/bin/env python3
"""
Publication-Grade HTML Report Builder
Converts FINAL_PROJECT_REPORT.md to modern printable HTML (FINAL_PROJECT_REPORT.html)
"""

import os
import re
import html

REPORT_DIR = os.path.dirname(os.path.abspath(__file__))
MD_PATH = os.path.join(REPORT_DIR, "FINAL_PROJECT_REPORT.md")
HTML_PATH = os.path.join(REPORT_DIR, "FINAL_PROJECT_REPORT.html")

with open(MD_PATH, "r", encoding="utf-8") as f:
    md_text = f.read()

# Build HTML template
html_header = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>INT333 Capstone Report | Mohit Raj Deo (12323329) | Lovely Professional University</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600;700&display=swap" rel="stylesheet">
  <style>
    :root {
      --bg-base: #060911;
      --bg-surface: #0c1220;
      --bg-card: #111a2e;
      --border-solid: #2e3d5b;
      --accent-primary: #2563eb;
      --accent-glow: rgba(37, 99, 235, 0.25);
      --solid-green: #059669;
      --solid-red: #dc2626;
      --solid-blue: #2563eb;
      --solid-violet: #7c3aed;
      --solid-amber: #d97706;
      --text-main: #f8fafc;
      --text-sub: #cbd5e1;
      --text-muted: #94a3b8;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
      background-color: var(--bg-base);
      color: var(--text-main);
      line-height: 1.7;
      padding: 0;
      margin: 0;
    }
    header.report-header {
      background: rgba(12, 18, 32, 0.95);
      backdrop-filter: blur(12px);
      border-bottom: 2px solid var(--border-solid);
      padding: 16px 40px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      position: sticky;
      top: 0;
      z-index: 100;
    }
    .brand-group {
      display: flex;
      align-items: center;
      gap: 14px;
    }
    .brand-badge {
      width: 40px;
      height: 40px;
      background: var(--accent-primary);
      border-radius: 8px;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 20px;
      font-weight: 800;
      color: #fff;
    }
    .brand-text h1 {
      font-size: 16px;
      font-weight: 800;
      color: #fff;
      letter-spacing: -0.3px;
    }
    .brand-text p {
      font-size: 12px;
      color: var(--text-muted);
    }
    .actions-group {
      display: flex;
      gap: 12px;
    }
    .btn {
      padding: 8px 18px;
      border-radius: 6px;
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
      text-decoration: none;
      display: inline-flex;
      align-items: center;
      gap: 8px;
      transition: all 0.2s ease;
    }
    .btn-primary {
      background: var(--accent-primary);
      color: #fff;
      border: 1px solid var(--accent-primary);
    }
    .btn-primary:hover {
      background: #1d4ed8;
      box-shadow: 0 0 16px var(--accent-glow);
    }
    .btn-outline {
      background: transparent;
      color: var(--text-sub);
      border: 1px solid var(--border-solid);
    }
    .btn-outline:hover {
      background: var(--bg-card);
      color: #fff;
      border-color: var(--text-muted);
    }
    .container {
      max-width: 1080px;
      margin: 40px auto;
      padding: 0 32px 80px 32px;
    }
    .cover-card {
      background: linear-gradient(135deg, #0c1220 0%, #111a2e 100%);
      border: 2px solid var(--border-solid);
      border-radius: 12px;
      padding: 48px;
      margin-bottom: 40px;
      text-align: center;
      box-shadow: 0 8px 32px rgba(0,0,0,0.4);
    }
    .cover-card h1 {
      font-size: 26px;
      font-weight: 800;
      color: #fff;
      margin-bottom: 12px;
    }
    .cover-card h2 {
      font-size: 18px;
      font-weight: 600;
      color: #38bdf8;
      margin-bottom: 24px;
    }
    .cover-meta {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 20px;
      text-align: left;
      margin-top: 32px;
      padding-top: 24px;
      border-top: 1px solid var(--border-solid);
    }
    .meta-box {
      background: rgba(15, 23, 42, 0.6);
      padding: 16px 20px;
      border-radius: 8px;
      border: 1px solid var(--border-solid);
    }
    .meta-box h4 {
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.5px;
      color: #38bdf8;
      margin-bottom: 8px;
    }
    .meta-box p {
      font-size: 13px;
      color: var(--text-sub);
      line-height: 1.5;
    }
    .content-card {
      background: var(--bg-surface);
      border: 1px solid var(--border-solid);
      border-radius: 10px;
      padding: 36px 40px;
      margin-bottom: 32px;
    }
    h1.chapter-title {
      font-size: 22px;
      font-weight: 800;
      color: #fff;
      border-bottom: 2px solid var(--accent-primary);
      padding-bottom: 12px;
      margin-top: 16px;
      margin-bottom: 20px;
    }
    h2.section-title {
      font-size: 17px;
      font-weight: 700;
      color: #38bdf8;
      margin-top: 24px;
      margin-bottom: 12px;
    }
    h3.sub-title {
      font-size: 14.5px;
      font-weight: 600;
      color: #e2e8f0;
      margin-top: 18px;
      margin-bottom: 8px;
    }
    p {
      color: var(--text-sub);
      font-size: 14px;
      margin-bottom: 14px;
    }
    ul, ol {
      margin: 12px 0 18px 24px;
      color: var(--text-sub);
      font-size: 14px;
    }
    li {
      margin-bottom: 6px;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      margin: 20px 0;
      font-size: 13px;
      background: var(--bg-card);
      border-radius: 6px;
      overflow: hidden;
      border: 1px solid var(--border-solid);
    }
    th {
      background: #0f172a;
      color: #38bdf8;
      font-weight: 700;
      text-align: left;
      padding: 12px 14px;
      border-bottom: 2px solid var(--border-solid);
    }
    td {
      padding: 10px 14px;
      border-bottom: 1px solid rgba(46, 61, 91, 0.6);
      color: var(--text-sub);
    }
    tr:nth-child(even) {
      background: rgba(15, 23, 42, 0.4);
    }
    pre {
      background: #090d16;
      border: 1px solid var(--border-solid);
      border-left: 4px solid var(--accent-primary);
      border-radius: 6px;
      padding: 16px 20px;
      overflow-x: auto;
      font-family: 'JetBrains Mono', monospace;
      font-size: 12px;
      color: #e2e8f0;
      line-height: 1.5;
      margin: 18px 0;
    }
    code {
      font-family: 'JetBrains Mono', monospace;
      background: rgba(37, 99, 235, 0.15);
      color: #93c5fd;
      padding: 2px 6px;
      border-radius: 4px;
      font-size: 12px;
    }
    pre code {
      background: transparent;
      color: inherit;
      padding: 0;
    }
    img.arch-img {
      max-width: 100%;
      height: auto;
      border-radius: 8px;
      border: 2px solid var(--border-solid);
      display: block;
      margin: 20px auto;
    }
    .badge {
      display: inline-block;
      padding: 3px 8px;
      border-radius: 4px;
      font-size: 11px;
      font-weight: 700;
      text-transform: uppercase;
    }
    .badge-ok { background: #064e3b; color: #34d399; }
    .badge-crit { background: #7f1d1d; color: #f87171; }
    .badge-info { background: #1e3a8a; color: #93c5fd; }
    @media print {
      body { background: #fff !important; color: #000 !important; }
      header.report-header { display: none !important; }
      .container { max-width: 100% !important; margin: 0 !important; padding: 20px !important; }
      .cover-card, .content-card { background: #fff !important; border: 1px solid #ccc !important; box-shadow: none !important; color: #000 !important; }
      p, li, td { color: #222 !important; }
      h1, h2, h3, th { color: #000 !important; }
      pre { background: #f8f9fa !important; color: #111 !important; border-left: 4px solid #2563eb !important; }
      .page-break { page-break-after: always; }
    }
  </style>
</head>
<body>
  <header class="report-header">
    <div class="brand-group">
      <div class="brand-badge">INT</div>
      <div class="brand-text">
        <h1>INT333 Capstone Project Report | 26 Pages Verified</h1>
        <p>Mohit Raj Deo (12323329) &bull; Lovely Professional University</p>
      </div>
    </div>
    <div class="actions-group">
      <a href="FINAL_PROJECT_REPORT.pdf" target="_blank" class="btn btn-primary">
        &darr; Download PDF Report (26 Pages)
      </a>
      <a href="FINAL_PROJECT_REPORT.docx" class="btn btn-outline">
        Download Word Document (.docx)
      </a>
      <button onclick="window.print()" class="btn btn-outline">
        &#128424; Print to PDF
      </button>
    </div>
  </header>
  <div class="container">
"""

# Simple Markdown to HTML parser
body_html = ""
lines = md_text.split("\n")
in_code = False
code_buf = []
in_table = False
table_buf = []

def parse_inline(text):
    text = re.sub(r'\*\*(.*?)\*\*', r'<strong>\1</strong>', text)
    text = re.sub(r'\*(.*?)\*', r'<em>\1</em>', text)
    text = re.sub(r'`([^`]+)`', r'<code>\1</code>', text)
    return text

i = 0
while i < len(lines):
    line = lines[i]

    if line.startswith("```"):
        if in_code:
            body_html += f"<pre><code>{html.escape(chr(10).join(code_buf))}</code></pre>\n"
            code_buf = []
            in_code = False
        else:
            in_code = True
            code_buf = []
        i += 1
        continue

    if in_code:
        code_buf.append(line)
        i += 1
        continue

    if line.startswith("|") and "|" in line[1:]:
        if not in_table:
            in_table = True
            table_buf = []
        table_buf.append(line)
        i += 1
        continue
    else:
        if in_table:
            # Render table
            rows = []
            for tline in table_buf:
                if re.match(r'^\|[\s\-:]+\|$', tline):
                    continue
                cells = [c.strip() for c in tline.split("|")[1:-1]]
                rows.append(cells)
            if rows:
                body_html += "<table>\n<thead><tr>"
                for h in rows[0]:
                    body_html += f"<th>{parse_inline(h)}</th>"
                body_html += "</tr></thead>\n<tbody>\n"
                for r in rows[1:]:
                    body_html += "<tr>"
                    for c in r:
                        body_html += f"<td>{parse_inline(c)}</td>"
                    body_html += "</tr>\n"
                body_html += "</tbody></table>\n"
            in_table = False
            table_buf = []

    if line.startswith("<div style=\"page-break-after: always;\"></div>"):
        body_html += "<div class=\"page-break\"></div>\n"
        i += 1
        continue

    if line.startswith("![") and "](diagram_mohit_architecture.png)" in line:
        body_html += '<img src="diagram_mohit_architecture.png" alt="Architecture Blueprint" class="arch-img">\n'
        i += 1
        continue

    if line.startswith("# "):
        body_html += f'<h1 class="chapter-title">{parse_inline(line[2:])}</h1>\n'
    elif line.startswith("## "):
        body_html += f'<h2 class="section-title">{parse_inline(line[3:])}</h2>\n'
    elif line.startswith("### "):
        body_html += f'<h3 class="sub-title">{parse_inline(line[4:])}</h3>\n'
    elif line.startswith("- "):
        body_html += f'<ul><li>{parse_inline(line[2:])}</li></ul>\n'
    elif line.strip() == "---":
        body_html += '<hr style="border: 0; border-top: 1px solid var(--border-solid); margin: 24px 0;">\n'
    elif line.strip():
        body_html += f'<p>{parse_inline(line)}</p>\n'

    i += 1

html_footer = """
  </div>
</body>
</html>
"""

full_html = html_header + body_html + html_footer
with open(HTML_PATH, "w", encoding="utf-8") as f:
    f.write(full_html)

print(f"[HTML BUILDER] Generated {HTML_PATH} ({len(full_html)} bytes)")
