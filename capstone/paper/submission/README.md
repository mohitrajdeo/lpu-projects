# KubeRevive submission draft

`KubeRevive_Submission.tex` is a corrected IEEE conference-style manuscript draft. `KubeRevive_Submission.pdf` is the compiled copy. The bibliography is in `references.bib`.

## Compile

With Tectonic installed and network access for its TeX bundle:

```powershell
tectonic -X compile KubeRevive_Submission.tex
```

The current PDF was compiled successfully to three US Letter pages. Check the target conference's author kit before submission; page limits, required metadata, copyright forms, anonymity, and exact template can differ.

## Before submission

This is an evidence-aligned draft, not yet a strong validated systems paper. The project artifacts have material gaps recorded in the manuscript. To improve it for peer review, rerun and document the experiments: publish exact environment and configuration, use official NAB scoring, include ground-truth-labeled logs, measure end-to-end service recovery, add a controlled baseline, and validate real Kubernetes actions. Replace the current exploratory numbers only with results from those documented runs.
