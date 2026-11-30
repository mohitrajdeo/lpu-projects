# Master Content Data for INT333 Capstone Academic Report
# Student: Mohit Raj Deo (12323329) | Roll No: 62

FRONT_MATTER = {
    "university": "LOVELY PROFESSIONAL UNIVERSITY",
    "school": "School of Computer Science and Engineering",
    "location": "Phagwara, Punjab, India",
    "course": "INT333: DevOps Advance Configuration Management",
    "degree": "Bachelor of Technology in Computer Science and Engineering (DevOps Specialization)",
    "title": "Automated Cloud Infrastructure Provisioning with Terraform and Continuous Monitoring with Nagios Core for Website and Code Execution Services",
    "student_name": "Mohit Raj Deo",
    "reg_no": "12323329",
    "roll_no": "62",
    "section": "RK2O2315",
    "guide_name": "Ms. Manpreet Kaur",
    "guide_title": "Assistant Professor, School of Computer Science and Engineering",
    "academic_session": "2026–2027",
    "date": "November 29, 2026"
}

ABSTRACT_TEXT = (
    "In contemporary cloud-native software engineering and enterprise site reliability engineering (SRE), "
    "achieving rapid, reproducible, and deterministic cloud infrastructure provisioning alongside uncompromising, "
    "uninterrupted observability is a paramount operational objective. Traditional manual configuration workflows "
    "invariably introduce 'configuration drift', unrecorded mutations, fragile security configurations, prolonged "
    "downtime, and catastrophic human error during disaster recovery invocations. Furthermore, modern microservice "
    "applications frequently experience 'silent failures'—scenarios where high-level hypervisor pings or external "
    "network gateways report nominal connectivity while underlying execution sockets, reverse proxy workers, or "
    "backend daemon threads have crashed or entered hung states.\n\n"
    "This capstone project designs, architects, provisions, and empirically validates an enterprise-grade, "
    "production-hardened cloud architecture that unifies Infrastructure as Code (IaC) using HashiCorp Terraform v1.9 "
    "with active Continuous Observability using Nagios Core v4.5. Deployed within an isolated Amazon Web Services (AWS) "
    "Virtual Private Cloud (VPC 10.100.0.0/16) in the ap-south-1 (Mumbai) region, the system establishes a resilient "
    "dual-tier workload: (1) a public-facing Developer Web Portal served via an Nginx reverse proxy with sub-millisecond "
    "static asset delivery, and (2) an autonomous backend sandboxed code execution engine listening on private socket "
    "port 9010 that securely compiles and evaluates multi-language payloads (Python, JavaScript, Bash).\n\n"
    "To eliminate observability blind spots, an independent Nagios Core monitoring node executes a multi-tier active probing "
    "matrix: Tier 1 executes active HTTP status and payload content validation (check_http) against web ingress; Tier 2 "
    "executes direct TCP socket availability probing (check_tcp) against the private code execution engine; Tier 3 conducts "
    "network-level ICMP latency and packet loss profiling (check_ping); and Tier 4 inspects system resource utilization. "
    "The system's operational resilience is rigorously verified across an extensive 8-stage chaos engineering and fault-injection "
    "test suite (TC-01 through TC-08). Experimental results demonstrate deterministic cloud provisioning in 3 minutes 42 seconds, "
    "sub-40-second microservice failure detection (MTTD = 38 seconds), fault isolation between decoupled tiers, and automated "
    "state recovery to Green OK (MTTR = 54 seconds) upon daemon revival. This comprehensive work bridges syllabus Unit IV (IaC) "
    "and Unit III (Continuous Monitoring) into a fully automated, production-ready DevOps template."
)

KEYWORDS = [
    "Infrastructure as Code (IaC)",
    "HashiCorp Terraform",
    "Nagios Core Observability",
    "Active Health Probing",
    "Chaos Engineering",
    "AWS VPC Microsegmentation",
    "Soft/Hard State Machine",
    "Site Reliability Engineering (SRE)"
]

print("[DATA] Front matter loaded.")
