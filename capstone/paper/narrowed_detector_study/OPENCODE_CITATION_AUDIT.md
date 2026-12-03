# Current Citation-Key Audit

**Supersedes the earlier audit in this file.** That report was based on an older snapshot and incorrectly reported two missing bibliography entries.

## Current cross-check

Files checked: `main.tex` and `references.bib` in the current working tree.

- `main.tex` contains **14 unique citation keys**.
- `references.bib` contains **14 entries**.
- **All 14 cited keys resolve** to bibliography entries; there are no unused entries.
- The current `main.tex` / `references.bib` pair compiles with BibTeX and produces a 14-entry bibliography.

The current key set is: `ahmad_nab`, `cloudwatch_anomaly`, `cornacchia_apsys25`, `gtrace_fse23`, `islam_miranskyy_2026`, `isolation_forest`, `kim_rigorous_tad`, `liu_tsb_ad`, `microservices_faults`, `microsoft_cloud_monitoring`, `page_cusum`, `roberts_ewma`, `service_anomaly`, and `si2024timeseriesbench`.

## Entry-type note

`cloudwatch_anomaly` is an AWS documentation source, not a peer-reviewed paper. Its `@misc` BibTeX type is appropriate for vendor documentation; the manuscript uses it for the CloudWatch feature description and does not present it as academic evidence.

## Limits of this audit

This is a current citation-key and compile check. It does not re-verify every bibliographic field against publisher records. The former audit's claims that `microsoft_cloud_monitoring` and `islam_miranskyy_2026` were missing, along with its older entry counts, must not be reused.
