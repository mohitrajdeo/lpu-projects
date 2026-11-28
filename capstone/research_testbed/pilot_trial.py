"""Pilot an explicitly targeted restart; this is not a detector comparison.

Run inside WSL. Results are exploratory and must not be presented as a
controlled experiment until the full protocol has been implemented.
"""
import datetime
import json
import subprocess
import time
import uuid
from pathlib import Path

NODE = "kuberevive-research-control-plane"
NAMESPACE = "kuberevive-research"
KUBECTL = ["docker", "exec", NODE, "kubectl", "--kubeconfig", "/etc/kubernetes/admin.conf", "-n", NAMESPACE]


def command(args):
    start = time.monotonic()
    p = subprocess.run(args, capture_output=True, text=True, timeout=20)
    return {"elapsed_s": time.monotonic() - start, "returncode": p.returncode,
            "stdout": p.stdout.strip(), "stderr": p.stderr.strip()}


def record(event, result):
    events.append({"event": event, "utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                   "monotonic_s": time.monotonic(), **result})


events = []
trial_id = uuid.uuid4().hex
curl = ["docker", "exec", NODE, "curl", "--silent", "--show-error", "--max-time", "3", "-o", "/dev/null", "-w", "%{http_code}"]
try:
    svc = command(KUBECTL + ["get", "svc", "fault-workload", "-o", "jsonpath={.spec.clusterIP}"])
    record("service_lookup", svc)
    if svc["returncode"] != 0 or not svc["stdout"]:
        raise RuntimeError("Cannot resolve dedicated research service")
    address = svc["stdout"]
    record("pods_before", command(KUBECTL + ["get", "pods", "-l", "app=fault-workload", "-o", "json"]))
    before = json.loads(events[-1]["stdout"])
    active = [p for p in before["items"] if not p["metadata"].get("deletionTimestamp")]
    old_uids = {p["metadata"]["uid"] for p in active}
    if len(old_uids) != 1:
        raise RuntimeError("Expected exactly one active workload pod")
    if not any(c.get("type") == "Ready" and c.get("status") == "True"
               for c in active[0].get("status", {}).get("conditions", [])):
        raise RuntimeError("Initial workload pod is not ready")
    record("baseline_probe", command(curl + [f"http://{address}:8080/service"]))
    if events[-1]["stdout"] != "200":
        raise RuntimeError("Baseline probe failed")
    record("inject", command(curl + ["-X", "POST", f"http://{address}:8080/inject"]))
    if events[-1]["returncode"] != 0 or events[-1]["stdout"] != "204":
        raise RuntimeError("Fault injection request failed")
    record("fault_probe", command(curl + [f"http://{address}:8080/service"]))
    if events[-1]["stdout"] != "503":
        raise RuntimeError("Fault not observed")
    record("manual_restart", command(KUBECTL + ["rollout", "restart", "deployment/fault-workload"]))
    if events[-1]["returncode"] != 0:
        raise RuntimeError("Restart request failed")
    deadline = time.monotonic() + 90
    streak = 0
    replacement_seen = False
    while time.monotonic() < deadline and (streak < 3 or not replacement_seen):
        record("post_action_probe", command(curl + [f"http://{address}:8080/service"]))
        streak = streak + 1 if events[-1]["stdout"] == "200" else 0
        if not replacement_seen:
            snapshot = command(KUBECTL + ["get", "pods", "-l", "app=fault-workload", "-o", "json"])
            record("replacement_poll", snapshot)
            if snapshot["returncode"] == 0:
                pods = json.loads(snapshot["stdout"])
                replacement_seen = any(
                    p["metadata"]["uid"] not in old_uids and not p["metadata"].get("deletionTimestamp")
                    and any(c.get("type") == "Ready" and c.get("status") == "True"
                            for c in p.get("status", {}).get("conditions", []))
                    for p in pods["items"])
                if replacement_seen:
                    record("replacement_ready_observed", {"observation": "first successful readiness poll"})
        time.sleep(1)
    record("pods_after", command(KUBECTL + ["get", "pods", "-l", "app=fault-workload", "-o", "json"]))
    replacement_ready = False
    if events[-1]["returncode"] == 0:
        after = json.loads(events[-1]["stdout"])
        replacement_ready = any(
            p["metadata"]["uid"] not in old_uids and not p["metadata"].get("deletionTimestamp")
            and any(c.get("type") == "Ready" and c.get("status") == "True"
                    for c in p.get("status", {}).get("conditions", []))
            for p in after["items"])
    record("completion", {"healthy_streak": streak, "replacement_ready": replacement_ready,
                          "recovered": streak >= 3 and replacement_ready})
except Exception as exc:
    # Preserve failure details even if a subprocess times out or a precondition
    # is not met; failures are outcomes, not discarded trials.
    record("trial_error", {"error_type": type(exc).__name__, "message": str(exc)})
    raise
finally:
    out_dir = Path(__file__).with_name("pilot_runs")
    out_dir.mkdir(exist_ok=True)
    out = out_dir / f"{trial_id}.json"
    with out.open("x", encoding="utf-8") as f:
        json.dump({"trial_id": trial_id, "scope": "manual restart pilot; no detector evaluated", "events": events}, f, indent=2)
        f.write("\n")
    print("Wrote", out)
