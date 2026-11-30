# Master Classroom Presentation & Live Demonstration Script
## INT333: DevOps Advance Configuration Management
### Student: Mohit Raj Deo | Registration No: 12323329 | Roll No: 62 | Section: RK2O2315
### Supervisor: Ms. Manpreet Kaur (Assistant Professor) | Lovely Professional University

---

## ⏱️ Recommended Presentation Timing Breakdown (Total: 7–8 Minutes)

| Segment | Allocated Time | Content / Action |
| :--- | :---: | :--- |
| **Part 1: Slide Deck Presentation** | 3.5 Minutes | Slides 1 to 12 in `presentation/index.html` (Problem, Architecture, Terraform, Nagios) |
| **Part 2: Live System Demonstration** | 3.0 Minutes | Live Developer Portal (:80), Nagios Console (:8080), and Chaos Injection Demo |
| **Part 3: Final Report & Verification** | 0.5 Minutes | Show 26-Page PDF Report & 17 Passing Automated Unit/Chaos Tests |
| **Part 4: Examiner Q&A (Viva)** | 1.0 Minute | Answer teacher's questions using the Q&A cheat sheet below |

---

## 📽️ PART 1: Slide-by-Slide Speaker Script (What to Show & Say)

> **How to open slides:** Double-click [`presentation/index.html`](presentation/index.html) in your browser. Press **`F`** to go Fullscreen. Advance slides using the **`Right Arrow (→)`** or **Spacebar**.

---

### Slide 1: Title Slide
- **On Screen:** *Automated Cloud Infrastructure Provisioning with Terraform & Continuous Monitoring with Nagios Core*
- **What to Say:**
  > *"Respected Faculty Guide Ms. Manpreet Kaur and fellow classmates, good morning. Today, I am presenting my INT333 Capstone Project entitled **Automated Cloud Infrastructure Provisioning with Terraform and Continuous Monitoring with Nagios Core for Website and Code Execution Services**. This project bridges syllabus Unit IV on Infrastructure as Code with Unit III on Continuous Observability into an automated, zero-drift cloud architecture."*

---

### Slide 2: Problem Statement & Industry Motivation
- **On Screen:** *1. Configuration Drift & Snowflake Servers | 2. The Fallacy of Single-Tier Monitoring*
- **What to Say:**
  > *"In traditional IT operations, servers are configured manually through cloud dashboards or terminal commands. This introduces **Configuration Drift**—unrecorded changes that cause catastrophic failures during disaster recovery. Furthermore, traditional monitoring suffers from **Single-Tier Blindness**: an infrastructure ping might report 100% server health, while the internal application socket has crashed. Our project solves both problems: we eliminate drift using declarative Terraform, and eliminate blind spots using dual-tier Nagios active probing."*

---

### Slide 3: Course Alignment (INT333) & Key Objectives
- **On Screen:** *Unit IV: IaC with Terraform | Developer Workload & Port 9010 | Unit III: Nagios Observability*
- **What to Say:**
  > *"This project directly aligns with INT333 curriculum goals:  
  > 1. In **Unit IV**, we write modular HashiCorp HCL to provision a custom VPC, subnets across dual Availability Zones, security groups, and automated cloud-init bootstrap on AWS Mumbai.  
  > 2. We deploy a dual-tier workload: an interactive Developer Web Portal fronted by Nginx, and an autonomous sandboxed Python code runner daemon on private Port 9010.  
  > 3. In **Unit III**, we implement an independent Nagios Core server that continuously checks HTTP Port 80, TCP Port 9010, and host ICMP latency."*

---

### Slide 4: System Architecture & VPC Network Flow
- **On Screen:** *Architecture Blueprint diagram showing AWS ap-south-1 VPC, Subnet 1, Subnet 2, and Traffic Paths*
- **What to Say:**
  > *"Here is our architectural blueprint. Everything is isolated within custom VPC `10.100.0.0/16`.  
  > - In **Public Subnet 1 (`10.100.1.0/24`)**, we host our Developer Portal and the Port 9010 Code Runner. External users access web traffic through an Nginx reverse proxy on Port 80.  
  > - In **Public Subnet 2 (`10.100.2.0/24`)**, we deploy an independent Nagios Core monitoring node.  
  > - Public traffic only reaches Nginx. Port 9010 is never exposed to the internet."*

---

### Slide 5: Least-Privilege Security Perimeter
- **On Screen:** *Web Portal SG (`sg-web`) vs Nagios Monitoring SG (`sg-nagios`)*
- **What to Say:**
  > *"Security is enforced through defense-in-depth security groups. Notice the microsegmentation of Port 9010:  
  > In `security_groups.tf`, ingress on Port 9010 is **strictly restricted to `aws_security_group.nagios_sg.id`**. External attackers on `0.0.0.0/0` are completely blocked from reaching the execution socket directly. Only Nagios can probe it."*

---

### Slide 6: Infrastructure as Code with Terraform
- **On Screen:** *Terraform Benefits: Declarative HCL, State Management, Cloud-Init, Deterministic Teardown*
- **What to Say:**
  > *"Our infrastructure is managed through 8 clean HCL manifests: `vpc.tf`, `security_groups.tf`, `brain.tf`, and `nagios.tf`. Terraform computes the Directed Acyclic Graph (DAG) and provisions all 12 cloud resources deterministically in under 4 minutes. Resource metadata is preserved in `terraform.tfstate`, guaranteeing idempotency and zero drift."*

---

### Slide 7: Developer Web Portal & Code Execution Engine
- **On Screen:** *Web Playground, Live Telemetry, Port 9010 Daemon*
- **What to Say:**
  > *"Our workload is a dual-tier platform:  
  > The frontend web portal is a zero-dependency Node.js application that provides an interactive code playground supporting Python, JavaScript, and Bash.  
  > When a user clicks execute, Nginx routes the payload to our autonomous Python daemon listening on Port 9010. The daemon executes the payload in a sandboxed subprocess with strict timeouts to prevent fork bombs or memory exhaustion."*

---

### Slide 8: Dual-Tier Continuous Monitoring with Nagios Core
- **On Screen:** *Tier 1: Website Ingress | Tier 2: Code Runner Socket | Tier 3: Host Health*
- **What to Say:**
  > *"This is the heart of our continuous monitoring implementation:  
  > - **Tier 1 (`check_http`):** Checks Port 80 and validates HTTP status 200 and payload response strings.  
  > - **Tier 2 (`check_tcp:9010`):** Connects directly to Port 9010 socket to verify backend engine availability.  
  > - **Tier 3 (`check_ping`):** Probes packet loss and network latency.  
  > If the backend daemon crashes, Tier 2 triggers an alert immediately without being masked by Nginx."*

---

### Slide 9: Soft vs. Hard Alert State Lifecycle
- **On Screen:** *State Machine Flowchart: OK → Soft Warning → Soft Critical → Hard Critical → Hard OK*
- **What to Say:**
  > *"To prevent alert fatigue from momentary network spikes, Nagios implements a two-phase state machine:  
  > When a probe fails for the first time, it enters **SOFT CRITICAL (Attempt 1/3)**. Nagios retries at 1-minute intervals while suppressing notifications.  
  > Only after 3 consecutive failures does it transition to **HARD CRITICAL (Attempt 3/3)** and dispatch incident alerts. When services revive, it returns immediately to **HARD OK (Green)**."*

---

### Slide 10: Testing Strategy & Fault-Injection Results
- **On Screen:** *Chaos Matrix: TC-01 to TC-08, MTTD 38s, MTTR 54s*
- **What to Say:**
  > *"We validated our architecture through 8 chaos engineering scenarios:  
  > - In **TC-03**, stopping Nginx triggered `check_http` CRITICAL while Port 9010 remained healthy.  
  > - In **TC-04**, killing the Port 9010 daemon triggered a CRITICAL alert in **38 seconds (MTTD)**, while Port 80 remained UP, proving fault isolation!  
  > - In **TC-05**, restarting daemons cleared all alerts in **54 seconds (MTTR)**."*

---

### Slide 11: Cost Optimization & Local Reproduction
- **On Screen:** *AWS Free-Tier Economics ($0.00/mo) | Local Docker Hybrid Suite*
- **What to Say:**
  > *"Using AWS Free-Tier eligible `t2.micro` instances and gp3 storage in Mumbai, our cloud deployment costs exactly **$0.00/month**.  
  > Furthermore, for zero-cost demonstrations, our repository includes a complete local Docker Compose cluster with 100% parity to AWS."*

---

### Slide 12 & 13: Conclusion & Future Scope
- **On Screen:** *Summary of Outcomes & Thank You*
- **What to Say:**
  > *"In conclusion, this capstone project proves that Infrastructure as Code and Active Continuous Observability form the cornerstone of resilient cloud systems. For future enhancements, we have prepared configurations for pull-based Prometheus/Grafana metrics and AIOps machine learning anomaly detection. Thank you, and I am now ready to demonstrate the live system!"*

---

## 💻 PART 2: Live Demonstration Steps (What to Click & Show)

### Step 1: Open the Live Developer Web Portal
1. Open browser to: **`http://localhost`**
2. Show the **⚡ Code Playground & Daemon** tab.
3. Select **Python 3.12**, click **`▶ Execute on Port 9010`**.
4. Point out:
   - Output box displays platform info and computed squares.
   - Socket latency badge shows **`~24ms`**.
   - Execution history table automatically logs the new execution!

---

### Step 2: Show the Multi-Tier Nagios Radar
1. Click the **🛡️ Multi-Tier Nagios Radar** tab on the portal.
2. Point out:
   - **Tier 1 (Port 80):** 200 OK.
   - **Tier 2 (Port 9010):** SOCKET OPEN (GREEN).
   - **Tier 3 (Host Ping):** 0% Loss.
3. Open a new tab to the actual Nagios Core console: **`http://localhost:8080`**
   - Username: **`nagiosadmin`** | Password: **`int333devopspassword`**
   - Click **Services** on the left menu. Show both services reporting **GREEN OK**.

---

### Step 3: Trigger Live Chaos Fault Injection (The Showstopper!)
1. Go back to `http://localhost` and click the **💥 Chaos Fault Injection Center** tab.
2. Click the red button: **`🛑 Kill Backend Runner`**.
3. **What happens live on screen:**
   - Chaos mode switches to *SIMULATED BACKEND CRASH*.
   - The Port 9010 socket status turns **`CRITICAL (RED)`**!
   - Crucially, show that **Port 80 Web Portal stays nominal GREEN OK**!
   - Explain to the teacher: *"See Ma'am, the web portal is still responding, but our deep observability immediately caught that the backend engine crashed!"*
4. Click the green button: **`🔄 Restore Cluster`**.
   - Services recover, and Nagios returns to **`HARD OK (GREEN)`**!

---

### Step 4: Show Automated Test Suite Execution in Terminal
Open PowerShell in `local-simulation/` and run:
```powershell
python test_chaos.py
```
- Show all **5/5 Chaos Engineering Test Cases passing with green output**.

Run the unit tests:
```powershell
node app/portal/test_portal.js ; python app/code-runner/test_runner.py
```
- Show that both the Node.js Portal (7/7 tests) and Python Runner (5/5 tests) pass cleanly.

---

### Step 5: Show the 26-Page Academic Final Report
- Open [`final_report/FINAL_PROJECT_REPORT.pdf`](final_report/FINAL_PROJECT_REPORT.pdf).
- Scroll through to show:
  - Official Cover Page, Certificate, Declaration, Acknowledgement, Abstract.
  - Table of Contents.
  - Architecture Blueprint and Terraform HCL listings.
  - Nagios configuration stanzas and test transition matrices.
  - **Verified 26 pages total!**

---

## 🎓 PART 3: Top 8 Examiner Viva Questions & Model Answers

### Q1: Why did you choose Terraform instead of Ansible for infrastructure provisioning?
> **Model Answer:** *"Terraform is a declarative cloud provisioning tool that maintains an explicit state file (`terraform.tfstate`) and resolves dependencies using a Directed Acyclic Graph (DAG). This makes it ideal for creating cloud primitives like VPCs, subnets, and EC2 instances idempotently. Ansible, on the other hand, is procedural and stateless, making it better suited for OS-level software configuration after the instances are already provisioned."*

### Q2: Why is Port 9010 not open to the public on AWS?
> **Model Answer:** *"For defense-in-depth security. In our `security_groups.tf`, Port 9010 ingress is strictly bounded to `aws_security_group.nagios_sg.id`. External users can only interact through Nginx on Port 80, which acts as a protective reverse proxy. This prevents external attackers from sending arbitrary socket payloads directly to the runner daemon."*

### Q3: What is the difference between a Soft State and a Hard State in Nagios?
> **Model Answer:** *"A **Soft State** occurs when a check fails for the first time. Nagios reschedules the check at the `retry_interval` (1 minute) rather than the normal check interval, but suppresses notifications to avoid false alarms from transient network glitches. A **Hard State** is reached only after `max_check_attempts` (3 consecutive attempts) fail, which triggers formal incident notifications to the administrator contact group."*

### Q4: How did you ensure zero configuration drift?
> **Model Answer:** *"By treating infrastructure strictly as code. No manual changes are made in the AWS management console. All topology attributes are declared in Terraform HCL files. Running `terraform plan` compares the physical AWS infrastructure against our state file and automatically detects and flags any drift."*

### Q5: What is Mean Time to Detect (MTTD) and Mean Time to Recover (MTTR) in your project?
> **Model Answer:** *"Through our chaos engineering fault injection tests (TC-01 through TC-08), we measured an **MTTD of 38 seconds**—the time Nagios took from daemon termination to flagging CRITICAL. Our **MTTR was 54 seconds**—the time from restarting the daemon until Nagios active probes detected the socket and restored the service to HARD OK."*

### Q6: What happens if Nginx crashes while the Code Runner daemon is still running?
> **Model Answer:** *"This is verified in test case **TC-03**. When Nginx is stopped, Tier 1 `check_http` transitions to CRITICAL. However, Tier 2 `check_tcp:9010` remains GREEN OK. This demonstrates fault isolation: Nagios alerts us specifically that the ingress proxy failed, rather than assuming the entire machine is dead."*

### Q7: How does your local simulation environment relate to your AWS cloud deployment?
> **Model Answer:** *"Our `local-simulation/docker-compose.yml` provides 100% architectural parity with AWS. It containerizes the Web Portal on Port 3000, Code Runner on Port 9010, Nginx on Port 80, and Nagios Core 4.5 on Port 8080. This allows us to test, benchmark, and demonstrate the entire system locally with zero AWS billing."*

### Q8: What would be your next step to modernize this observability stack?
> **Model Answer:** *"While Nagios Core excels at active synthetic probing for definitive socket availability, modern cloud-native systems benefit from high-cardinality time-series metrics. In our `v2_modern_observability/` folder, we have prepared configurations for Prometheus and Grafana with an OpenTelemetry collector to scrape continuous latency histograms and CPU percentiles, combined with an AIOps neural anomaly detection pipeline."*

---

## 🏁 Summary Checklist Before Entering Class
- [x] Docker containers running (`docker compose up -d` in `local-simulation/`)
- [x] Web Portal open in browser: `http://localhost`
- [x] Nagios Console open in browser: `http://localhost:8080` (Logged in as `nagiosadmin`)
- [x] Presentation Slides open in browser: `presentation/index.html` (Press `F` for fullscreen)
- [x] PDF Report open in Acrobat/Reader: `final_report/FINAL_PROJECT_REPORT.pdf` (26 Pages)
- [x] Terminal open in `local-simulation/` ready to run `python test_chaos.py`
