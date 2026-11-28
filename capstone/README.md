# KubeRevive: Simulation-Based Anomaly Detection and Fault-Response Prototype

[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.14-blue)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-teal)](https://fastapi.tiangolo.com)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED)](https://docker.com)
[![Team Size](https://img.shields.io/badge/Team-6%20Members%20(RACI)-purple)](team_division/WORK_BREAKDOWN_STRUCTURE.md)

> **Capstone engineering project and exploratory systems study**
>
> KubeRevive is a prototype combining rolling statistical checks, Isolation Forest, log parsing, incident retrieval, and simulated fault-response actuators. The current evaluation measures a subset of the detector and a mock-service response loop; it does not evaluate autonomous diagnosis, production Kubernetes recovery, or production readiness.
---

## Reproducible Research Results

The paper evaluates a mock microservice. The strongest detector comparison is a preregistered calibration: settings were selected on generator seeds 42--61 and the selected policy was evaluated once on fresh seeds 102--121. Each trace uses its first 250 normal samples for warm-up/training and scores the remaining 1,250.

| Policy on fresh seeds 102--121 | Recall | Precision | FPR | False-positive ticks per holdout | F1 |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Static-threshold baseline | 57.06 ± 0.64% | 100.00 ± 0.00% | 0.00 ± 0.00% | 0.00 ± 0.00 | 72.66 ± 0.52% |
| Uncalibrated hybrid | 95.06 ± 0.89% | 31.98 ± 1.10% | 53.19 ± 2.63% | 526.55 ± 26.06 | 47.85 ± 1.22% |
| Calibrated hybrid (`z=4.0`, IF contamination `0.01`) | 93.21 ± 1.06% | 40.87 ± 4.37% | 36.04 ± 6.08% | 356.80 ± 60.22 | 56.68 ± 3.98% |

Values are mean ± sample SD over 20 seeds from one synthetic generator with fixed fault shapes and locations. Calibration lowered false-positive ticks by 32.24% while retaining the preregistered 90% recall target; the 36.04% FPR remains high. This establishes noise robustness only, not generalization across workloads. The earlier 40-seed sweep (42--81) is exploratory and is not the calibration test set. Full provenance and the split are in `benchmark/validation_only_calibration_results.json` and `benchmark/validation_only_calibration_PREREGISTRATION.md`.

In a separate 40-trial closed-loop simulation using the uncalibrated detector, time to first alert was 1.000 ± 0.000 s versus 6.075 ± 4.428 s for static thresholds; stabilisation was 4.000 ± 0.000 s versus 9.075 ± 4.428 s. Both policies detected and stabilised 40/40 simulated trials. The action was assigned from the injected fault type, and the simulator does not model real container convergence. In 40 healthy-only mock trials, the uncalibrated hybrid produced 1,991 alert-positive ticks across 2,400 scored ticks, with at least one alert in every trial.

The paper also reports exploratory, retrospective per-series NAB scores and a labelled Loghub BGL parser evaluation. No live AWS, production workload, or detector-driven Kubernetes experiment is reported. See [the data-integrity record](DATA_INTEGRITY.md) and [the current manuscript](paper/IEEE_Research_Paper_KubeRevive.pdf) for scope and limitations.

---

## Quickstart Guide

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Launch the project dashboard
```bash
python -m uvicorn kuberevive.dashboard.app:app --host 0.0.0.0 --port 8000 --reload
```
Open your browser at: **[http://localhost:8000](http://localhost:8000)**  
You will see the dark-themed real-time dashboard featuring live metric gauges, dynamic Chart.js time-series plots, active incident timelines, and the Chaos Engineering injection station.

### 3. Run the Automated Test Suite
```bash
python -m pytest tests/
```

### 4. Run the local stress tool
```bash
python benchmark/live_stress_tester.py
```
This utility applies local CPU, memory, and HTTP stress to the project test service. Its output is not part of the research-paper evaluation.

### 5. Run the Empirical Benchmarking & Chart Generation
```bash
python benchmark/run_benchmark.py
python benchmark/generate_charts.py
```
This executes the mock-service 40-trial comparison and generates its charts. The separately preregistered calibration is reproduced with `python benchmark/validation_only_calibration.py`.

### 6. Generate the Native PowerPoint Presentation (.pptx)
```bash
python presentation/generate_presentation.py
```
Outputs: `presentation/KubeRevive_Capstone_Presentation.pptx`.

---

## 👥 6-Person Work Breakdown Structure (RACI)

Our project is strictly partitioned across 6 members with distinct technical ownership and deliverables:

| Member & Role | Primary Technical Ownership | Core Deliverables & Code |
| :--- | :--- | :--- |
| **Member 1: Lead Architect** | Central Orchestrator, Async Concurrency, REST API | `kuberevive/dashboard/app.py`, `kuberevive/telemetry/collector.py` |
| **Member 2: AI/ML Engineer** | Anomaly Detection, Isolation Forest, NLP Log Parser | `kuberevive/anomaly_detection/metrics_detector.py`, `log_anomaly_parser.py` |
| **Member 3: Agentic LLM Lead** | Triage Agent, Postmortem RAG Engine, Plan Generator | `kuberevive/agents/triage_agent.py`, `rca_agent.py`, `patch_generator.py` |
| **Member 4: DevOps Specialist** | Infrastructure Actuators, Prometheus, Docker | `kuberevive/actuators/remediation_engine.py`, `docker-compose.yml`, `prometheus.yml` |
| **Member 5: Chaos/QA Lead** | Chaos Injector, Pytest Testbed, GitHub Actions CI | `kuberevive/simulation/chaos_injector.py`, `tests/`, `.github/workflows/ci.yml` |
| **Member 6: Research/Defense Lead** | Simulated detection/stabilisation metrics, IEEE paper, presentation | `benchmark/run_benchmark.py`, `paper/`, `presentation/` |

Full details, task matrices, and sprint schedules are in [team_division/WORK_BREAKDOWN_STRUCTURE.md](team_division/WORK_BREAKDOWN_STRUCTURE.md).  
Complete 35+ viva questions and model answers are in [team_division/VIVA_DEFENSE_GUIDE.md](team_division/VIVA_DEFENSE_GUIDE.md).

---

## Conference Submission Status

The current manuscript is an IEEEtran conference-format draft, not a venue-ready or accepted paper. It is six pages on US Letter and contains author identities plus an AI-use acknowledgment. No target venue has been selected, so page size, length, anonymisation, template, AI disclosure, and supplementary-file requirements still need to be matched to the venue CFP and coauthor approval. Do not upload the older files in `paper/submission/`.

To compile the current source, upload `paper/IEEE_Research_Paper_KubeRevive.tex`, `paper/references.bib`, and the `paper/figures/` directory to the selected venue template or Overleaf. Locally, from `paper/`, run `pdflatex`, `bibtex`, then `pdflatex` twice. The bibliography style may need to be changed to the venue-required IEEE style.

---

## 🏛️ Repository Architecture & File Tree

```
D:\MOHIT\lpu-projects\capstone\
├── README.md                          <-- Comprehensive documentation and quickstart
├── requirements.txt                   <-- Python package dependencies
├── Dockerfile                         <-- Multi-stage production container build
├── docker-compose.yml                 <-- Orchestrator + Prometheus services
├── pytest.ini                         <-- Pytest test runner configuration
├── .github/
│   └── workflows/
│       └── ci.yml                     <-- Automated CI/CD, lint, test, benchmark & build
├── config/
│   ├── config.yaml                    <-- System configuration, thresholds & LLM settings
│   └── prometheus.yml                 <-- Prometheus scraping configuration
├── data/
│   ├── incident_knowledge_base.json   <-- Historical postmortems for RAG RCA
│   └── sample_telemetry.csv           <-- 1500-sample multi-variate telemetry benchmark
├── kuberevive/                         <-- Core Python package
│   ├── __init__.py
│   ├── anomaly_detection/             <-- Module 1 (Member 2): Rolling Z-Score, iForest & Logs
│   ├── agents/                        <-- Module 2 (Member 3): Triage Debouncer, RCA RAG & Planner
│   ├── actuators/                     <-- Module 3 (Member 4): Auto-Rollback, Scale, Restart, Probe
│   ├── telemetry/                     <-- Module 4 (Member 4 & 1): Ingestion buffer & Prometheus
│   ├── simulation/                    <-- Module 5 (Member 5): Chaos Injector & Mock Service
│   └── dashboard/                     <-- Module 6 (Member 1 & 6): FastAPI Orchestrator & UI
├── tests/                             <-- Automated Pytest Test Suite (100% pass)
├── benchmark/                         <-- Empirical Evaluation Scripts (MTTD/MTTR, Charts)
├── paper/                             <-- Academic Research Paper Suite
│   ├── IEEE_Research_Paper_KubeRevive.tex <-- Current 2-column IEEEtran conference-format draft
│   ├── IEEE_Research_Paper_KubeRevive.md  <-- Superseded historical draft; do not submit
│   ├── references.bib                 <-- BibTeX academic citations
│   └── figures/                       <-- High-resolution PNG publication figures
├── presentation/                      <-- Presentation Suite
│   ├── KubeRevive_Capstone_Presentation.pptx <-- 12-Slide Native PowerPoint Deck
│   ├── generate_presentation.py       <-- PPTX Generator script
│   └── Slide_Deck_Script_and_Notes.md <-- Speaker notes & defense talking points
└── team_division/                     <-- 6-Member Work Division & Viva Guide
    ├── WORK_BREAKDOWN_STRUCTURE.md    <-- RACI matrix, modules, sprint schedule
    └── VIVA_DEFENSE_GUIDE.md          <-- 35+ Viva questions & model answers
```

