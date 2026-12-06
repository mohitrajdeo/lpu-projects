# IEEE-style research-paper draft

**Title:** Causal Forecasting and Score Fusion for Cloud Telemetry Anomaly Detection:
A Controlled Comparative Study

**Length:** Five PDF pages in total, including figures, tables and references.
This is within the requested maximum of six pages. There is no separate cover page.

## Files

- `IEEE_Research_Paper.pdf`: visually reviewed, selectable-text, two-column paper.
- `IEEE_Research_Paper.docx`: editable Word source with Times New Roman and two columns.
- `paper.tex`: editable `IEEEtran` conference-mode source; bibliography is included.
- `figures/`: original vector PDF and high-resolution PNG diagrams/charts.
- `manuscript.json`: structured content and numerical tables.
- `experiment_snapshot.json`: frozen measured study used by the paper.
- `layout_validation.json`: verified page count, font size and column geometry.
- `pdf_extracted_text.txt`: extracted text used for content inspection.

## Formatting and status

The PDF uses US Letter, two 3.5-inch columns, a 0.25-inch gap, 10-point Times New Roman
body text, numbered citations, Roman-numbered sections and a full-width title/author
block. References and captions are smaller. Figures are original technical artwork;
the research paper does not use the presentation's generated server-room photograph.

This is an academic draft in IEEE conference style, not an accepted or published
IEEE article. No publication DOI, conference acceptance, copyright notice or IEEE
logo is fabricated. It has not been certified by IEEE PDF eXpress.

The local PDF was rendered using native CoreText/CoreGraphics because a TeX engine
is unavailable and headless LibreOffice PDF conversion did not succeed in the sandbox.
The separate `IEEEtran` source is supplied for official-template typesetting in
Overleaf or an IEEEtran-enabled LaTeX installation. It was not compiled locally;
its pagination can differ. DOCX pagination can also change between office applications.
The delivered PDF is the verified five-page version.

Official formatting guidance:
https://conferences.ieeeauthorcenter.ieee.org/write-your-paper/authoring-tools-and-templates/

## Scientific scope

The paper focuses on the seven-method, four-part chronological study. It does not mix
its metrics with the original CNN reconstruction experiment's separate protocol.
The CSV is unlabelled; the second dataset and fault edits are explicitly synthetic.
Small gains are not presented as statistical superiority or production reliability.
Model agreement, seed ranges, drift flags and input gradients are not probabilities
or causal proof. No cloud remediation or measured recovery is claimed.

Verify the author name and affiliation before external submission. No email or
co-author has been invented. Add a genuine contact address if the target venue requires it.
Follow the specific venue's instructions and page limit before submitting anywhere.

## Rebuild within the full project on macOS

```sh
.venv/bin/python src/build_research_paper.py
xcrun swift -module-cache-path /private/tmp/aiops-swift-cache src/paper_figures.swift "$PWD"
.venv/bin/python src/build_research_paper.py
xcrun swift -module-cache-path /private/tmp/aiops-swift-cache src/render_ieee_paper.swift "$PWD"
```

The snapshot guard stops a rebuild when measured experiment data change. Review the
numerical prose before intentionally updating the frozen snapshot. Rebuilding this
paper never trains or alters the application's models. The PDF renderer fails if
pagination exceeds six pages.

For LaTeX, upload `paper.tex` and `figures/` to an IEEEtran-enabled project and compile
with pdfLaTeX. The manual bibliography avoids a separate BibTeX dependency. Recheck
pagination and venue-specific requirements after edits.

## Reference verification

Nine numbered references cover anomaly detection, rigorous evaluation, Isolation
Forest, One-Class SVM, GRU, TCN, calibration concepts, precision–recall analysis and
bootstrap resampling. Their titles, publication details and identifiers were checked
against publisher/institutional records and arXiv on 6 December 2026. Source links
are recorded in `manuscript.json`. The text is a new synthesis, not copied source prose.
