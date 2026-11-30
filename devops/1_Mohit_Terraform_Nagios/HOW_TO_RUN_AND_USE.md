# Project Execution & Demonstration Guide
## Mohit Raj Deo (Registration No: 12323329 | Roll No: 62)
### Course: INT333 – DevOps Advance Configuration Management

---

## 🎯 Quick Links
- **Master Presentation & Viva Script:** [`DEMO_AND_PRESENTATION_SCRIPT.md`](DEMO_AND_PRESENTATION_SCRIPT.md) *(Read this before presenting in class!)*
- **Word Final Report (19+ Pages):** [`final_report/FINAL_PROJECT_REPORT.docx`](final_report/FINAL_PROJECT_REPORT.docx)
- **PDF Final Report (19+ Pages):** [`final_report/FINAL_PROJECT_REPORT.pdf`](final_report/FINAL_PROJECT_REPORT.pdf)
- **Interactive Slides (PPT):** [`presentation/index.html`](presentation/index.html)
- **AWS Terraform Code:** [`terraform/`](terraform/)
- **Local Test Environment:** [`local-simulation/`](local-simulation/)
- **GitHub Actions CI/CD:** [`.github/workflows/devops_pipeline.yml`](.github/workflows/devops_pipeline.yml)

---

## 🚀 How to Run the Project Locally (1-Click Demo)

### 1. Launch the Cluster
Open PowerShell or Terminal in `local-simulation/`:
```bash
cd local-simulation
docker compose up -d
```

### 2. Access the Live Services in Browser
- **Developer Web Portal:** Open [http://localhost](http://localhost)
  - Write and test code in Python, JavaScript, or Bash.
  - Click **Execute on Daemon** to send payloads to the Port 9010 execution engine.
  - View real-time CPU, memory, socket status, and latency telemetry gauges.
- **Nagios Monitoring Console:** Open [http://localhost:8080](http://localhost:8080)
  - **Username:** `nagiosadmin`
  - **Password:** `int333devopspassword`
  - Click **Services** in the left menu to view:
    - `HTTP_Web_Portal_Uptime` (Port 80) -> **GREEN OK**
    - `TCP_Code_Execution_Engine` (Port 9010) -> **GREEN OK**

### 3. Run the Automated Chaos Validation Suite
You can run the chaos test suite using any of the available runners:
- **Python (Cross-Platform Windows/Linux/macOS):**
  ```bash
  python test_chaos.py
  ```
- **PowerShell (Windows):**
  ```powershell
  .\test_chaos.ps1
  ```
- **Bash (Linux / WSL / macOS):**
  ```bash
  ./test_chaos.sh
  ```

This executes test cases **TC-01 through TC-05**:
- **TC-01:** Verifies cluster provisioning and container status.
- **TC-02:** Sends normal web requests and code execution payloads.
- **TC-03:** Injects front-end failure (stops Nginx) -> Nagios escalates to CRITICAL on port 80 while port 9010 remains healthy.
- **TC-04:** Injects backend failure (kills port 9010 runner) -> Nagios triggers CRITICAL on port 9010 while port 80 remains healthy (isolating the failure).
- **TC-05:** Restarts daemons -> Nagios detects recovery and returns to GREEN OK.

### 4. Run Code Runner Unit Tests
```bash
python app/code-runner/test_runner.py
```
Validates the backend HTTP daemon, health checks, Python execution, math computations, timeout enforcement, and runtime error reporting.

---

## ☁️ How to Deploy on AWS with Terraform

1. Navigate to `terraform/`:
   ```bash
   cd terraform
   ```
2. Initialize Terraform and download AWS provider:
   ```bash
   terraform init
   ```
3. Validate and Plan:
   ```bash
   terraform validate
   terraform plan -out=tfplan
   ```
4. Apply the Plan:
   ```bash
   terraform apply tfplan
   ```
5. View Endpoints:
   Outputs will display the public Elastic IP of the Developer Web Portal and Nagios Web Console.
6. Clean Teardown:
   ```bash
   terraform destroy -auto-approve
   ```

---

## 📽️ How to Present the Slides (PPT)
1. Open `presentation/index.html` in Chrome or Edge.
2. Press **`F`** to enter fullscreen presentation mode.
3. Use **`→`** or **Space** to advance slides, **`←`** to go back.
4. Press **`Ctrl + P`** with *Landscape* orientation to export every slide to PDF.
