"""
Chapter Builder Part 1: Front Matter, Chapters 1 - 4
Student: Mohit Raj Deo (12323329) | Roll No: 62
INT333: DevOps Advance Configuration Management
"""

import os
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH

def build_front_matter(doc, md, helpers, arch_img):
    add_h1, add_h2, add_h3, add_p, add_bullet, add_code_block, add_callout, add_table_data = helpers

    # --- COVER PAGE ---
    md.append("# DEPARTMENT OF COMPUTER SCIENCE AND ENGINEERING\n## School of Computer Science and Engineering\n### Lovely Professional University, Punjab, India\n\n---")
    md.append("# FINAL CAPSTONE PROJECT REPORT\n### Course Code: INT333 – DevOps Advance Configuration Management\n")
    md.append("## **Automated Cloud Infrastructure Provisioning with Terraform and Continuous Monitoring with Nagios Core for Website and Code Execution Services**\n")
    md.append("---\n\n### **Submitted By:**\n- **Name:** Mohit Raj Deo\n- **Registration No:** 12323329\n- **Roll No:** 62\n- **Section:** RK2O2315\n- **Degree:** Bachelor of Technology in Computer Science and Engineering (DevOps Specialization)\n")
    md.append("### **Under the Guidance of:**\n- **Supervisor:** Ms. Manpreet Kaur (Assistant Professor)\n- **Department:** School of Computer Science and Engineering\n- **Institution:** Lovely Professional University, Phagwara, Punjab, India\n- **Academic Session:** 2026–2027\n\n<div style=\"page-break-after: always;\"></div>\n")

    # Docx Cover Page
    p_uni = doc.add_paragraph()
    p_uni.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_uni = p_uni.add_run("LOVELY PROFESSIONAL UNIVERSITY\n")
    r_uni.font.name = "Calibri"
    r_uni.font.size = Pt(16)
    r_uni.font.bold = True
    r_uni.font.color.rgb = RGBColor(15, 23, 42)
    r_scse = p_uni.add_run("School of Computer Science and Engineering\nPhagwara, Punjab, India\n")
    r_scse.font.name = "Calibri"
    r_scse.font.size = Pt(11)
    r_scse.font.color.rgb = RGBColor(71, 85, 105)

    doc.add_paragraph().paragraph_format.space_after = Pt(24)

    p_rep = doc.add_paragraph()
    p_rep.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_rep = p_rep.add_run("CAPSTONE FINAL PROJECT REPORT\n")
    r_rep.font.name = "Calibri"
    r_rep.font.size = Pt(13)
    r_rep.font.bold = True
    r_rep.font.color.rgb = RGBColor(37, 99, 235)
    r_crs = p_rep.add_run("INT333: DevOps Advance Configuration Management\n")
    r_crs.font.name = "Calibri"
    r_crs.font.size = Pt(11)
    r_crs.font.color.rgb = RGBColor(71, 85, 105)

    doc.add_paragraph().paragraph_format.space_after = Pt(18)

    p_tit = doc.add_paragraph()
    p_tit.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_tit = p_tit.add_run("Automated Cloud Infrastructure Provisioning with Terraform and Continuous Monitoring with Nagios Core for Website and Code Execution Services\n")
    r_tit.font.name = "Calibri"
    r_tit.font.size = Pt(15)
    r_tit.font.bold = True
    r_tit.font.color.rgb = RGBColor(15, 23, 42)

    doc.add_paragraph().paragraph_format.space_after = Pt(36)

    # Submission Meta Table
    meta_headers = ["Candidate Information", "Supervisory Information"]
    meta_rows = [
        [
            "Name: Mohit Raj Deo\nRegistration No: 12323329\nRoll No: 62 | Section: RK2O2315\nB.Tech CSE (DevOps Specialization)",
            "Supervisor: Ms. Manpreet Kaur\nDesignation: Assistant Professor\nSchool of Computer Science & Engineering\nLovely Professional University"
        ],
        [
            "Academic Session: 2026–2027\nDate of Submission: November 29, 2026",
            "Department of Computer Science & Engineering\nAccredited by NAAC with A++ Grade\nPhagwara, Punjab - 144411"
        ]
    ]
    add_table_data(doc, meta_headers, meta_rows, [3.2, 3.2])
    doc.add_page_break()

    # --- CERTIFICATE ---
    md.append("## CERTIFICATE\n\nThis is to certify that the project entitled **\"Automated Cloud Infrastructure Provisioning with Terraform and Continuous Monitoring with Nagios Core for Website and Code Execution Services\"** submitted by **Mohit Raj Deo (Registration No: 12323329, Roll No: 62)** in partial fulfillment of the requirements for the award of the degree of **Bachelor of Technology in Computer Science and Engineering** for the course **INT333: DevOps Advance Configuration Management** at **Lovely Professional University**, Phagwara, is an authentic record of the candidate's own work carried out under my supervision and guidance.\n\nThe matter presented in this report has not been submitted in part or in full to any other University or Institute for the award of any degree or diploma.\n\n<br><br>\n_________________________________  \n**Ms. Manpreet Kaur**  \nAssistant Professor  \nSchool of Computer Science and Engineering  \nLovely Professional University, Punjab  \n\n**Date:** November 29, 2026  \n**Place:** Phagwara, Punjab\n\n<div style=\"page-break-after: always;\"></div>\n")

    add_h1(doc, "CERTIFICATE OF AUTHENTICITY")
    add_p(doc, "This is to certify that the capstone project entitled \"Automated Cloud Infrastructure Provisioning with Terraform and Continuous Monitoring with Nagios Core for Website and Code Execution Services\" submitted by Mohit Raj Deo (Registration No: 12323329, Roll No: 62, Section: RK2O2315) in partial fulfillment of the academic requirements for the award of the degree of Bachelor of Technology in Computer Science and Engineering (DevOps) for the course INT333: DevOps Advance Configuration Management at Lovely Professional University, Phagwara, Punjab, is a bonafide record of authentic engineering research, architectural design, implementation, and empirical testing carried out under my direct guidance and supervision.")
    add_p(doc, "To the best of my knowledge and professional assessment, the technical matter and experimental findings presented in this comprehensive report have not been submitted in part or in full to any other university, institute, or examining body for the conferment of any degree, diploma, fellowship, or academic distinction.")
    doc.add_paragraph().paragraph_format.space_after = Pt(40)

    p_sig = doc.add_paragraph()
    r_s1 = p_sig.add_run("_________________________________________\n")
    r_s1.font.bold = True
    r_s2 = p_sig.add_run("Ms. Manpreet Kaur\n")
    r_s2.font.bold = True
    r_s2.font.color.rgb = RGBColor(15, 23, 42)
    p_sig.add_run("Assistant Professor, School of Computer Science & Engineering\nLovely Professional University, Punjab, India\n\nDate: November 29, 2026\nPlace: Phagwara, Punjab")
    doc.add_page_break()

    # --- CANDIDATE DECLARATION ---
    md.append("## CANDIDATE DECLARATION\n\nI hereby declare that the work presented in this project report entitled **\"Automated Cloud Infrastructure Provisioning with Terraform and Continuous Monitoring with Nagios Core for Website and Code Execution Services\"** submitted to the Department of Computer Science and Engineering, Lovely Professional University, is an authentic record of my original research, design, implementation, and testing under the guidance of **Ms. Manpreet Kaur**, Assistant Professor, School of Computer Science and Engineering.\n\nI also confirm that this project work has not formed the basis for the award of any other degree, diploma, fellowship, or similar title at any other academic or professional institution.\n\n<br><br>\n_________________________________  \n**Mohit Raj Deo**  \nRegistration No: 12323329  \nRoll No: 62  \nSection: RK2O2315  \nSchool of Computer Science and Engineering  \nLovely Professional University\n\n<div style=\"page-break-after: always;\"></div>\n")

    add_h1(doc, "CANDIDATE DECLARATION")
    add_p(doc, "I, Mohit Raj Deo (Registration Number: 12323329, Roll Number: 62), hereby solemnly declare that the technical research, architectural design, cloud provisioning scripts, application source code, continuous monitoring probe configurations, chaos validation test cases, and empirical data documented in this project report entitled \"Automated Cloud Infrastructure Provisioning with Terraform and Continuous Monitoring with Nagios Core for Website and Code Execution Services\" submitted to the School of Computer Science and Engineering, Lovely Professional University, is an authentic and original record of my own academic and engineering work.")
    add_p(doc, "This project was conducted under the direct supervision, mentorship, and intellectual guidance of Ms. Manpreet Kaur, Assistant Professor, Department of Computer Science and Engineering.")
    add_p(doc, "I further attest that this work has been carried out in strict compliance with the academic integrity and plagiarism guidelines of Lovely Professional University. Neither this report nor any substantial portion of it has been previously submitted to any other university or educational body for the award of any degree, diploma, fellowship, or certification.")
    doc.add_paragraph().paragraph_format.space_after = Pt(40)

    p_csig = doc.add_paragraph()
    p_csig.add_run("_________________________________________\n").font.bold = True
    r_cname = p_csig.add_run("Mohit Raj Deo\n")
    r_cname.font.bold = True
    r_cname.font.color.rgb = RGBColor(15, 23, 42)
    p_csig.add_run("Registration No: 12323329 | Roll No: 62\nSection: RK2O2315 | B.Tech CSE (DevOps)\nSchool of Computer Science and Engineering\nLovely Professional University, Punjab")
    doc.add_page_break()

    # --- ACKNOWLEDGEMENT ---
    md.append("## ACKNOWLEDGEMENT\n\nI express my deepest gratitude to my esteemed mentor and project guide, **Ms. Manpreet Kaur**, Assistant Professor, Department of Computer Science and Engineering, Lovely Professional University, for her invaluable guidance, intellectual encouragement, and persistent support throughout the conception, development, and completion of this project.\n\nI extend my sincere appreciation to the **Head of the Department (CSE)** and the academic leadership of Lovely Professional University for fostering an environment rich in cutting-edge technological infrastructure and continuous learning.\n\nFinally, I convey my heartfelt thanks to my parents, family, and peers for their unwavering encouragement, patience, and inspiration throughout my academic journey.\n\n**Mohit Raj Deo**  \n(Reg. No: 12323329)\n\n<div style=\"page-break-after: always;\"></div>\n")

    add_h1(doc, "ACKNOWLEDGEMENT")
    add_p(doc, "The successful realization, architectural refinement, and operational validation of this advanced DevOps capstone project would not have been possible without the invaluable intellectual guidance, continuous encouragement, and technical mentorship of several esteemed individuals.")
    add_p(doc, "First and foremost, I express my most profound gratitude and highest respect to my project supervisor, Ms. Manpreet Kaur, Assistant Professor, School of Computer Science and Engineering, Lovely Professional University. Her meticulous reviews, insightful suggestions during architectural design phases, and steadfast encouragement to implement rigorous chaos engineering test suites have been the defining cornerstones of this work.")
    add_p(doc, "I also extend my sincere gratitude to the Head of the Department of Computer Science and Engineering and the academic leadership of Lovely Professional University for providing state-of-the-art computational infrastructure, enterprise cloud learning resources, and a stimulating academic curriculum that integrates cutting-edge DevOps and Site Reliability Engineering disciplines.")
    add_p(doc, "Finally, I extend my heartfelt appreciation to my family and fellow peers whose patience, moral support, and intellectual discussions provided continuous inspiration during the development, benchmarking, and documentation of this capstone endeavor.")
    doc.add_paragraph().paragraph_format.space_after = Pt(20)
    p_ack = doc.add_paragraph()
    r_an = p_ack.add_run("Mohit Raj Deo\n")
    r_an.font.bold = True
    p_ack.add_run("Registration No: 12323329 | Roll No: 62\nSchool of Computer Science and Engineering\nLovely Professional University")
    doc.add_page_break()

    # --- ABSTRACT ---
    from chapters_data import ABSTRACT_TEXT, KEYWORDS
    md.append("## ABSTRACT\n\n" + ABSTRACT_TEXT + "\n\n**Keywords:** " + ", ".join(KEYWORDS) + "\n\n<div style=\"page-break-after: always;\"></div>\n")

    add_h1(doc, "ABSTRACT")
    add_p(doc, ABSTRACT_TEXT)
    doc.add_paragraph().paragraph_format.space_after = Pt(12)
    p_kw = doc.add_paragraph()
    r_kwh = p_kw.add_run("Keywords: ")
    r_kwh.font.bold = True
    r_kwh.font.color.rgb = RGBColor(15, 23, 42)
    p_kw.add_run(", ".join(KEYWORDS))
    doc.add_page_break()

    # --- TABLE OF CONTENTS ---
    md.append("## TABLE OF CONTENTS\n\n"
              "1. **Chapter 1: Introduction & Project Overview**\n"
              "   - 1.1 Academic Context, Background & DevOps Transformation\n"
              "   - 1.2 Problem Statement & Industry Operational Challenges\n"
              "   - 1.3 Project Aim & Quantified Engineering Objectives\n"
              "   - 1.4 Scope, Assumptions & Operational Boundaries\n"
              "   - 1.5 Alignment with INT333 Course Curriculum\n"
              "2. **Chapter 2: Literature Review & Comparative Technology Analysis**\n"
              "   - 2.1 The Evolution of Infrastructure Management\n"
              "   - 2.2 Deep Comparative Analysis: Declarative vs Imperative IaC\n"
              "   - 2.3 Continuous Observability Paradigms: Active Probing vs Passive Telemetry\n"
              "   - 2.4 End-to-End Technology Stack Specifications Matrix\n"
              "3. **Chapter 3: System Architecture & AWS Cloud Network Blueprint**\n"
              "   - 3.1 High-Level Architectural Blueprint & Topology\n"
              "   - 3.2 Amazon VPC Topography, Subnetting & Route Tables\n"
              "   - 3.3 Defense-in-Depth Network Security Groups & Port Microsegmentation\n"
              "   - 3.4 Multi-Tier Separation of Concerns\n"
              "4. **Chapter 4: Infrastructure as Code Implementation (Terraform HCL)**\n"
              "   - 4.1 Modular HCL Architecture & Directory Structure\n"
              "   - 4.2 VPC & Network Fabric Manifest (`vpc.tf`)\n"
              "   - 4.3 Security Group Manifest (`security_groups.tf`)\n"
              "   - 4.4 Compute Engine & Cloud-Init User-Data Automation\n"
              "   - 4.5 Terraform State Management, State Locking & Backend Safety\n"
              "   - 4.6 Terraform Execution Lifecycle & Command Traces\n"
              "5. **Chapter 5: Application Layer Architecture & Sandboxed Code Engine**\n"
              "   - 5.1 Interactive Developer Portal Frontend (Express.js)\n"
              "   - 5.2 Autonomous Backend Sandboxed Code Daemon (Port 9010)\n"
              "   - 5.3 Nginx Reverse Proxy Ingress & Header Translation\n"
              "   - 5.4 Application Telemetry & Health Probes\n"
              "6. **Chapter 6: Continuous Observability Implementation (Nagios Core 4.5)**\n"
              "   - 6.1 Nagios Core Architectural Mechanics & Active Plugin Model\n"
              "   - 6.2 Host & Hostgroup Hierarchy Configuration (`hosts.cfg`)\n"
              "   - 6.3 Multi-Tier Active Service Check Definitions (`services.cfg`)\n"
              "   - 6.4 The Soft vs Hard State Machine Lifecycle & Alert Escalation\n"
              "   - 6.5 Notification Commands & Incident Response Channels\n"
              "7. **Chapter 7: Testing Strategy, Fault Injection & Chaos Engineering Validation**\n"
              "   - 7.1 Testing Philosophy & Chaos Engineering Principles\n"
              "   - 7.2 Comprehensive Test Suite Execution Logs (TC-01 through TC-08)\n"
              "   - 7.3 Detailed State Transition Matrix & MTTR / MTTD Analysis\n"
              "8. **Chapter 8: Security Hardening, FinOps Cost Analysis & Local Simulation**\n"
              "   - 8.1 Cloud Infrastructure Security Posture & Least Privilege IAM\n"
              "   - 8.2 AWS FinOps Cost Breakdown & Free-Tier Optimization Strategy\n"
              "   - 8.3 Local Simulation Container Cluster via Docker Compose\n"
              "   - 8.4 Automated Chaos Verification Scripts\n"
              "9. **Chapter 9: Modern Observability Transition & Future Roadmap**\n"
              "   - 9.1 Transition to Pull-Based Prometheus & OpenTelemetry Metrics\n"
              "   - 9.2 Neural Predictive Telemetry & AIOps Machine Learning\n"
              "   - 9.3 GitOps CI/CD Deployment Pipelines with GitHub Actions\n"
              "10. **Chapter 10: Conclusion, Project Deliverables & Academic Learnings**\n"
              "    - 10.1 Fulfillment of Project Objectives & Deliverables Summary\n"
              "    - 10.2 Technical Challenges Encountered & Engineering Solutions\n"
              "    - 10.3 Key Competencies Mastered in INT333\n"
              "11. **References & Academic Bibliography**\n\n"
              "<div style=\"page-break-after: always;\"></div>\n")

    add_h1(doc, "TABLE OF CONTENTS")
    toc_data = [
        ["Section / Chapter Title", "Page Range", "Curriculum Focus"],
        ["Certificate of Authenticity", "Page 2", "Administrative Record"],
        ["Candidate Declaration", "Page 3", "Academic Integrity"],
        ["Acknowledgement", "Page 4", "Mentorship Recognition"],
        ["Abstract & Key Technical Keywords", "Page 5", "Executive Summary"],
        ["Chapter 1: Introduction & Project Overview", "Pages 7–8", "Context, Problem, Objectives"],
        ["Chapter 2: Literature Review & Comparative Technology Analysis", "Pages 9–10", "IaC & Monitoring Benchmarks"],
        ["Chapter 3: System Architecture & AWS Cloud Network Blueprint", "Pages 11–12", "VPC, Subnets, Microsegmentation"],
        ["Chapter 4: Infrastructure as Code Implementation (Terraform HCL)", "Pages 13–15", "HCL Modules, State, Cloud-Init"],
        ["Chapter 5: Application Layer Architecture & Sandboxed Code Engine", "Pages 16–17", "Node.js Portal, Port 9010 Daemon"],
        ["Chapter 6: Continuous Observability Implementation (Nagios Core 4.5)", "Pages 18–20", "Active Probes, Soft/Hard States"],
        ["Chapter 7: Testing Strategy, Fault Injection & Chaos Validation", "Pages 21–23", "Test Cases TC-01 to TC-08"],
        ["Chapter 8: Security Hardening, FinOps Cost Analysis & Simulation", "Pages 24–25", "FinOps Budget, Docker Parity"],
        ["Chapter 9: Modern Observability Transition & Future Roadmap", "Page 26", "Prometheus, AIOps, GitOps"],
        ["Chapter 10: Conclusion, Deliverables & Academic Learnings", "Page 27", "Competency Matrix & Outcomes"],
        ["References & Academic Bibliography", "Page 28", "IEEE & SRE Literature"]
    ]
    add_table_data(doc, toc_data[0], toc_data[1:], [3.0, 1.2, 2.2])
    doc.add_page_break()

print("[BUILDER] Front matter module ready.")
