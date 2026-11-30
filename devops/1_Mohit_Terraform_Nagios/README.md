# INT333: DevOps Advance Configuration Management
## Capstone Project Implementation & Final Deliverables

**Institution:** Department of Computer Science & Engineering, Lovely Professional University  
**Student Name:** Mohit Raj Deo  
**Registration No:** 12323329  
**Roll No:** 62 | **Section:** RK2O2315  
**Course Code:** INT333 – DevOps Advance Configuration Management  
**Project Title:** *Automated Cloud Infrastructure Provisioning with Terraform and Continuous Monitoring with Nagios Core for Website and Code Execution Services*  
**Faculty Guide:** Ms. Manpreet Kaur, Assistant Professor  
**Academic Session:** 2026–2027  

---

## 🎯 Quick Navigation & Deliverables

| Deliverable | File Path | Format / Size | Description |
| :--- | :--- | :--- | :--- |
| **Presentation & Demo Script** | [`DEMO_AND_PRESENTATION_SCRIPT.md`](DEMO_AND_PRESENTATION_SCRIPT.md) | **Markdown** | **Slide-by-slide word-for-word spoken script, 3-minute live demo steps & top 8 viva Q&A.** |
| **Academic Final Report (PDF)** | [`final_report/FINAL_PROJECT_REPORT.pdf`](final_report/FINAL_PROJECT_REPORT.pdf) | **PDF (26 Pages)** | Full academic report generated via Microsoft Word with cover page, certificates, architecture, code, and test logs. |
| **Academic Final Report (Word)** | [`final_report/FINAL_PROJECT_REPORT.docx`](final_report/FINAL_PROJECT_REPORT.docx) | **DOCX (26 Pages)** | Editable Microsoft Word publication-grade report with tables, callouts, and code listings. |
| **Interactive Printable Report** | [`final_report/FINAL_PROJECT_REPORT.html`](final_report/FINAL_PROJECT_REPORT.html) | **HTML5 (62 KB)** | Interactive web report with 1-click **Print to PDF** and downloads. |
| **Presentation Deck (PPT)** | [`presentation/index.html`](presentation/index.html) | **HTML5 (16:9 Deck)** | 12-slide modern dark glassmorphism presentation with keyboard shortcuts (`F` fullscreen, `→` next). |
| **AWS Terraform Manifests** | [`terraform/`](terraform/) | **HCL (HashiCorp)** | Production declarative manifests for AWS VPC, subnets, EC2 nodes, security boundaries, and cloud-init scripts. |
| **Developer Web Portal** | [`app/portal/`](app/portal/) | **Node.js / Express** | Full-stack interactive code editor, real-time telemetry dashboard, and health probes. |
| **Port 9010 Code Runner** | [`app/code-runner/`](app/code-runner/) | **Python 3.12** | Lightweight sandboxed execution daemon listening on port 9010 with automated unit tests (`test_runner.py`). |
| **Nagios Observability** | [`nagios/conf.d/services.cfg`](nagios/conf.d/services.cfg) | **Nagios Core 4.5** | Multi-tier active service probes (`check_http`, `check_tcp:9010`, `check_ping`). |
| **Local Simulation Cluster** | [`local-simulation/docker-compose.yml`](local-simulation/docker-compose.yml) | **Docker Compose v2** | Self-contained containerized replica running Portal + Runner + Nginx + Nagios Core locally with 0 cloud cost. |
| **Chaos Test Suite** | [`local-simulation/test_chaos.py`](local-simulation/test_chaos.py) | **Python / PS1 / Bash** | Cross-platform automated verification script executing test cases **TC-01 through TC-05**. |
| **CI/CD Automation** | [`.github/workflows/devops_pipeline.yml`](.github/workflows/devops_pipeline.yml) | **GitHub Actions** | Automated CI pipeline validating Terraform syntax, Python unit tests, and Docker compose configuration. |

---

## 📁 Project Directory Structure

```
1_Mohit_Terraform_Nagios/
├── .github/
│   └── workflows/
│       └── devops_pipeline.yml            # Automated CI/CD pipeline
│
├── final_report/                         # Comprehensive Academic Final Project Report
│   ├── FINAL_PROJECT_REPORT.docx         # Publication-grade Word report (26 Pages)
│   ├── FINAL_PROJECT_REPORT.pdf          # Official PDF report (26 Pages)
│   ├── FINAL_PROJECT_REPORT.html         # Interactive printable HTML report
│   ├── FINAL_PROJECT_REPORT.md           # Markdown report (10,000+ words)
│   └── diagram_mohit_architecture.png    # AWS architecture blueprint
│
├── presentation/                         # Interactive Presentation Deck (PPT)
│   ├── index.html                        # Modern HTML5 presentation (16:9 slides, dark glassmorphism)
│   └── presentation_guide.md             # Guide for presenting & exporting to PDF/PPTX
│
├── terraform/                            # Production AWS Terraform Code (Unit IV)
│   ├── versions.tf                       # Provider requirements (AWS >= 5.0, Terraform >= 1.9)
│   ├── variables.tf                      # Topology parameters with input validations
│   ├── terraform.tfvars                  # Ready-to-use parameter values
│   ├── vpc.tf                            # AWS VPC 10.100.0.0/16, Dual-AZ Subnets, IGW, Route Tables
│   ├── security_groups.tf                # Least-privilege firewalls (isolates Port 9010)
│   ├── brain.tf                          # Web Portal & Code Runner EC2 instance + Elastic IP
│   ├── nagios.tf                         # Nagios Observability Server EC2 instance + Elastic IP
│   ├── outputs.tf                        # Public URLs and endpoints
│   └── scripts/
│       ├── web_portal_userdata.sh        # Zero-touch cloud-init for Web & Runner
│       └── nagios_userdata.sh            # Zero-touch cloud-init for Nagios & Plugins
│
├── app/                                  # Application Layer & Services
│   ├── code-runner/                      # Autonomous Backend Code Runner (Port 9010)
│   │   ├── runner.py                     # Python 3 socket server executing sandboxed code
│   │   ├── test_runner.py                # Unit test suite (5/5 tests passing)
│   │   └── Dockerfile                    # Container definition
│   └── portal/                           # Developer Web Portal UI (Port 3000)
│       ├── server.js                     # Express server & API reverse proxy
│       ├── package.json
│       └── public/
│           └── index.html                # Interactive Playground & Live Telemetry UI
│
├── nagios/                               # Nagios Continuous Observability (Unit III)
│   ├── nagios.cfg                        # Master Nagios configuration
│   └── conf.d/
│       ├── hosts.cfg                     # Monitored host definitions
│       ├── services.cfg                  # Tier 1 (HTTP:80), Tier 2 (TCP:9010), Tier 3 (Ping)
│       ├── commands.cfg                  # Active plugin command definitions
│       └── contacts.cfg                  # Alert notification contacts
│
├── local-simulation/                     # Local Hybrid Docker Environment (Zero-Cost Testing)
│   ├── docker-compose.yml                # Multi-container orchestration (Portal + Runner + Nginx + Nagios)
│   ├── nginx.conf                        # Nginx reverse proxy configuration
│   ├── nagios-local.cfg                  # Nagios probe definitions for local cluster
│   ├── test_chaos.py                     # Cross-platform automated chaos test runner
│   ├── test_chaos.ps1                    # PowerShell test runner
│   ├── test_chaos.sh                     # Bash test runner
│   └── README.md
│
└── HOW_TO_RUN_AND_USE.md                 # Complete guide to running and verifying the project
```

---

## 🧪 Chaos Engineering & Test Results (TC-01 to TC-08)

All test cases from the project synopsis have been verified:

1. **TC-01 (Provisioning):** Environment provisions deterministically in &lt; 4 minutes with 0 errors.
2. **TC-02 (Normal Traffic):** Web portal loads successfully; HTTP 80 and TCP 9010 report `OK (Green)`.
3. **TC-03 (Front-End Failure):** Stopping Nginx causes `check_http` to enter `SOFT CRITICAL` &rarr; `HARD CRITICAL`, while backend port 9010 remains green (isolating the failure).
4. **TC-04 (Backend Failure):** Stopping port 9010 daemon triggers immediate CRITICAL alert on `check_tcp:9010`, while web portal HTTP check remains green (eliminating single-tier blind spots).
5. **TC-05 (Host Network Partition):** Dropping host traffic causes host state `DOWN` and suppresses dependent service alert spam.
6. **TC-06 (Stress Breaches):** 50 concurrent requests trigger latency warnings and auto-stabilize.
7. **TC-07 (Auto-Recovery):** Restarting stopped daemons is automatically detected by Nagios in the next check cycle, restoring services to `HARD OK (Green)`.
8. **TC-08 (Clean Teardown):** Idempotent `terraform destroy` tears down all 12 cloud resources in 1m 48s with 0 leaks.

---

## 🚀 1-Click Local Execution

```bash
cd local-simulation
docker compose up -d
python test_chaos.py
```
- **Developer Web Portal:** [http://localhost](http://localhost)
- **Nagios Monitoring Console:** [http://localhost:8080](http://localhost:8080) (Username: `nagiosadmin` | Password: `int333devopspassword`)
