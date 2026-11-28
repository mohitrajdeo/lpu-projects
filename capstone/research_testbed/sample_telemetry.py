"""Collect exploratory cgroup and client-probe measurements in the Kind testbed.

One probe per interval is not representative application traffic. Run in WSL;
the output is raw evidence, not a detector evaluation or independent test.
"""
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

NODE = "kuberevive-research-control-plane"
K = ["docker", "exec", NODE, "kubectl", "--kubeconfig", "/etc/kubernetes/admin.conf", "-n", "kuberevive-research"]


def run(args):
    return subprocess.run(args, text=True, capture_output=True, timeout=15, check=True).stdout.strip()


def counters():
    pods = json.loads(run(K + ["get", "pods", "-l", "app=fault-workload", "-o", "json"]))
    eligible = [p for p in pods["items"] if not p["metadata"].get("deletionTimestamp")
                and p.get("status", {}).get("phase") == "Running"]
    if len(eligible) != 1:
        raise RuntimeError("Expected exactly one running, non-terminating research pod")
    pod = eligible[0]
    statuses = pod.get("status", {}).get("containerStatuses", [])
    if len(statuses) != 1 or not statuses[0].get("containerID"):
        raise RuntimeError("Container identity is unavailable")
    identity = (pod["metadata"]["uid"], statuses[0]["containerID"])
    raw = run(K + ["exec", pod["metadata"]["name"], "--", "sh", "-c",
                   "awk '/^usage_usec /{print $2}' /sys/fs/cgroup/cpu.stat; cat /sys/fs/cgroup/cpu.max /sys/fs/cgroup/memory.current /sys/fs/cgroup/memory.max"])
    after = json.loads(run(K + ["get", "pod", pod["metadata"]["name"], "-o", "json"]))
    after_status = after.get("status", {}).get("containerStatuses", [])
    if (after["metadata"]["uid"] != identity[0] or len(after_status) != 1
            or after_status[0].get("containerID") != identity[1]
            or after["metadata"].get("deletionTimestamp")):
        raise RuntimeError("Pod or container changed during counter collection")
    rows = raw.splitlines()
    quota, period = rows[1].split()
    if quota == "max" or rows[3] == "max":
        raise ValueError("Explicit CPU and memory limits are required")
    return identity, int(rows[0]), int(quota) / int(period), int(rows[2]), int(rows[3])


address = run(K + ["get", "svc", "fault-workload", "-o", "jsonpath={.spec.clusterIP}"])
samples = []
prev = None
for index in range(10):
    try:
        counter_started = time.monotonic()
        identity, cpu, quota, mem, limit = counters()
        now = time.monotonic()
        counter_utc = datetime.now(timezone.utc).isoformat()
        probe_started = time.monotonic()
        probe = run(["docker", "exec", NODE, "curl", "--silent", "--show-error", "--max-time", "3", "-o", "/dev/null", "-w", "%{http_code} %{time_total}", f"http://{address}:8080/service"])
        probe_finished = time.monotonic()
        code, latency = probe.split()
        samples.append({"counter_completed_utc": counter_utc, "counter_read_elapsed_s": now-counter_started,
                        "probe_completed_utc": datetime.now(timezone.utc).isoformat(),
                        "probe_command_elapsed_s": probe_finished-probe_started, "pod_uid": identity[0],
                        "container_id": identity[1], "cpu_usage_usec": cpu,
                        # A counter decrease can indicate a replaced container. Do not
                        # report an invalid negative utilization for that interval.
                        "cpu_pct_of_limit": None if prev is None or identity != prev[2] or cpu < prev[0] else 100 * (cpu-prev[0]) / 1e6 / (now-prev[1]) / quota,
                        "memory_pct_of_limit": 100 * mem / limit, "http_status": int(code),
                        "client_latency_ms": float(latency) * 1000, "probe_count": 1})
        prev = (cpu, now, identity)
    except (subprocess.SubprocessError, RuntimeError, ValueError, IndexError) as exc:
        samples.append({"utc": datetime.now(timezone.utc).isoformat(), "error": str(exc), "sample_index": index})
        prev = None
    time.sleep(1)
out = Path(__file__).with_name("telemetry_pilot.json")
out.write_text(json.dumps({"scope": "exploratory ten-sample telemetry pilot; no fault or detector evaluation", "samples": samples}, indent=2) + "\n")
print("Wrote", out)
