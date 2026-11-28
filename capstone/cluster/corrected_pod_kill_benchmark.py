"""
Corrected pod-kill recovery experiment (measurement-control arm).

This replaces cluster/chaos_benchmark.sh. It fixes the validity problems found
in the independent review:

  * victim is selected as a Running, Ready, non-terminating pod of the current
    ReplicaSet, and its UID + resourceVersion are recorded;
  * DELETE uses UID/resourceVersion preconditions (409 on a race), so a stale
    or already-terminating victim cannot be silently reused;
  * all local timestamps use time.monotonic_ns(), not `date`;
  * a watch started at a known resourceVersion supplies identity-specific
    transitions (deletionTimestamp, DELETED for the victim, ADDED for a
    different UID, Ready for that replacement) with strictly increasing RV;
  * EndpointSlice readiness is checked for the replacement UID;
  * an independent load-generator pod logs client-visible status/latency;
  * every stage has an explicit timeout and failed trials stay in the output.

Assumptions:
  * k8s/app_with_probes.yaml has been applied (readiness probe + /version UID).
  * the Kubernetes Python client is importable (installed to /root/krv-pylibs
    on this machine; set PYTHONPATH accordingly when running).
  * one ReplicaSet owns the app pods; this is a single-fault control experiment.

Failure handling:
  * 409/404/transport errors -> status="request_failed", trial retained;
  * no DELETED event -> status="timeout_termination";
  * no distinct replacement Ready -> status="timeout_replacement";
  * no EndpointSlice ready for replacement -> status="timeout_endpoint";
  * no sustained client success -> service_recovery=null, status can still be
    "ok" (no client-visible outage is a valid outcome, not a failure).
"""

import json
import os
import time
import datetime
import hashlib
import platform
import sys
from pathlib import Path
from statistics import median, stdev
from importlib.metadata import version as package_version

from kubernetes import client, config, watch
from kubernetes.client.rest import ApiException

NS = "default"
APP_LABEL = "app=kuberevive-app"
LOAD_LABEL = "app=kuberevive-loadgen"
SVC_NAME = "kuberevive-app"
REPLICAS = 3
TRIALS = int(os.environ.get("TRIALS", "10"))
DELETE_GRACE = int(os.environ.get("DELETE_GRACE", "0"))
TIMEOUT_TERMINATION = 60
TIMEOUT_REPLACEMENT = 60
TIMEOUT_ENDPOINT = 60
TIMEOUT_BASELINE = 90
CLIENT_BASELINE_SECONDS = 5
OUT = os.environ.get(
    "OUT_PATH",
    "/mnt/d/MOHIT/lpu-projects/capstone/benchmark/cluster_podkill_corrected_results.json",
)

contexts, active_context = config.list_kube_config_contexts()
if active_context is None or active_context.get("name") != "k3d-kuberevive":
    raise RuntimeError(
        "Refusing to run outside the dedicated k3d-kuberevive context; "
        f"current context is {None if active_context is None else active_context.get('name')!r}"
    )
config.load_kube_config(context="k3d-kuberevive")
core = client.CoreV1Api()
discovery = client.DiscoveryV1Api()


def now_ns():
    return time.monotonic_ns()


def iso():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def rv_int(obj):
    try:
        return int(obj.metadata.resource_version or "0")
    except (TypeError, ValueError):
        return 0


def is_ready(pod):
    if pod.metadata.deletion_timestamp is not None:
        return False
    if pod.status.phase != "Running":
        return False
    return any(c.type == "Ready" and c.status == "True"
               for c in (pod.status.conditions or []))


def rs_uid(pod):
    for ref in pod.metadata.owner_references or []:
        if ref.kind == "ReplicaSet" and ref.controller:
            return ref.uid
    return None


def app_pods():
    return core.list_namespaced_pod(NS, label_selector=APP_LABEL)


def wait_baseline(rs_uid_expected=None):
    deadline = now_ns() + TIMEOUT_BASELINE * 1_000_000_000
    while now_ns() < deadline:
        pods = app_pods()
        ready_pods = [p for p in pods.items if is_ready(p)]
        uids = {rs_uid(p) for p in ready_pods} - {None}
        if len(ready_pods) == REPLICAS and len(uids) == 1:
            if rs_uid_expected is None:
                rs_uid_expected = uids.pop()
            return pods.metadata.resource_version, rs_uid_expected
        time.sleep(0.2)
    raise TimeoutError("baseline_not_ready")


def wait_loadgen():
    deadline = now_ns() + 60 * 1_000_000_000
    while now_ns() < deadline:
        pods = core.list_namespaced_pod(NS, label_selector=LOAD_LABEL)
        if pods.items and is_ready(pods.items[0]):
            return pods.items[0]
        time.sleep(0.2)
    raise TimeoutError("loadgen_not_ready")


def reset_loadgen():
    pods = core.list_namespaced_pod(NS, label_selector=LOAD_LABEL)
    for p in pods.items:
        try:
            core.delete_namespaced_pod(
                p.metadata.name, NS,
                body=client.V1DeleteOptions(grace_period_seconds=0),
            )
        except ApiException as e:
            if e.status != 404:
                raise
    return wait_loadgen()


def client_log():
    pods = core.list_namespaced_pod(NS, label_selector=LOAD_LABEL)
    if not pods.items:
        return []
    text = core.read_namespaced_pod_log(pods.items[0].metadata.name, NS)
    rows = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return rows


def endpoint_ready_for(uid):
    eps = discovery.list_namespaced_endpoint_slice(
        NS, label_selector=f"kubernetes.io/service-name={SVC_NAME}"
    )
    for ep in eps.items:
        for e in ep.endpoints or []:
            if e.target_ref and e.target_ref.uid == uid:
                c = e.conditions
                if c and c.ready is True and c.serving is True and c.terminating is False:
                    return True
    return False


def select_victim(seen_uids):
    pods = app_pods()
    candidates = [p for p in pods.items
                  if is_ready(p) and rs_uid(p)
                  and p.metadata.uid not in seen_uids]
    if not candidates:
        return None, None, None
    p = candidates[0]
    return p, p.metadata.uid, p.metadata.resource_version


def client_metrics(rows, fault_epoch, recovery_epoch):
    base = [r for r in rows if r.get("t", 0) < fault_epoch - 2]
    incident = [r for r in rows if fault_epoch <= r.get("t", 0) <= (recovery_epoch or float("inf"))]
    base_ok = sum(1 for r in base if r.get("status") == 200)
    inc_bad = sum(1 for r in incident if r.get("status") != 200)
    lat = sorted(r.get("latency_ms", 0) for r in incident)
    p95 = lat[int(0.95 * (len(lat) - 1))] if lat else None
    first_fail = next((r["t"] for r in incident if r.get("status") != 200), None)

    sustained = None
    if first_fail is not None:
        streak = 0
        for r in rows:
            if r.get("t", 0) < first_fail:
                continue
            if r.get("status") == 200:
                streak += 1
                if streak >= 20:
                    sustained = r["t"]
                    break
            else:
                streak = 0
    return {
        "baseline_requests": len(base),
        "baseline_success_pct": round(100 * base_ok / len(base), 2) if base else None,
        "incident_requests": len(incident),
        "incident_error_rate_pct": round(100 * inc_bad / len(incident), 2) if incident else None,
        "incident_p95_latency_ms": p95,
        "first_client_failure_epoch": first_fail,
        "sustained_recovery_epoch": sustained,
        "service_recovery_s": (round(sustained - fault_epoch, 3)
                               if sustained is not None else None),
    }


def run_trial(i, seen_uids):
    rec = {
        "trial": i,
        "status": "ok",
        "fault_injected_epoch": None,
        "victim_uid": None,
        "victim_name": None,
        "victim_resourceVersion": None,
        "delete_request_sent_ns": None,
        "delete_ack_received_ns": None,
        "delete_http_status": None,
        "delete_ack_latency_ms": None,
        "victim_deletion_marked_ns": None,
        "victim_terminated_ns": None,
        "replacement_uid": None,
        "replacement_created_ns": None,
        "replacement_ready_ns": None,
        "endpoint_ready_ns": None,
        "client": None,
    }
    try:
        reset_loadgen()
        rv0, rsuid = wait_baseline()
        time.sleep(CLIENT_BASELINE_SECONDS)  # accumulate a client baseline before injection
        victim, vuid, vrv = select_victim(seen_uids)
        if victim is None:
            rec["status"] = "no_fresh_victim"
            return rec
        seen_uids.add(vuid)
        rec["victim_uid"] = vuid
        rec["victim_name"] = victim.metadata.name
        rec["victim_resourceVersion"] = vrv

        w = watch.Watch()

        rec["delete_request_sent_ns"] = now_ns()
        rec["fault_injected_epoch"] = time.time()
        try:
            resp = core.delete_namespaced_pod(
                victim.metadata.name, NS,
                body=client.V1DeleteOptions(
                    grace_period_seconds=DELETE_GRACE,
                    propagation_policy="Background",
                    preconditions=client.V1Preconditions(uid=vuid, resource_version=vrv),
                ),
            )
            rec["delete_ack_received_ns"] = now_ns()
            rec["delete_http_status"] = getattr(resp, "code", 200)
        except ApiException as e:
            rec["status"] = "request_failed"
            rec["delete_http_status"] = e.status
            w.stop()
            return rec

        rec["delete_ack_latency_ms"] = round(
            (rec["delete_ack_received_ns"] - rec["delete_request_sent_ns"]) / 1e6, 3)

        last_rv = int(rv0 or "0")
        deadline_term = now_ns() + TIMEOUT_TERMINATION * 1_000_000_000
        deadline_ready = now_ns() + TIMEOUT_REPLACEMENT * 1_000_000_000
        deadline_ep = now_ns() + TIMEOUT_ENDPOINT * 1_000_000_000
        next_ep_check = 0

        while now_ns() < max(deadline_term, deadline_ready, deadline_ep):
            # Short watch slices ensure EndpointSlice readiness is polled even
            # if no further Pod event arrives after the replacement is Ready.
            stream = w.stream(
                core.list_namespaced_pod, NS, label_selector=APP_LABEL,
                resource_version=str(last_rv), timeout_seconds=1,
            )
            for event in stream:
                obj = event["object"]
                rvi = rv_int(obj)
                if rvi <= last_rv:
                    continue
                last_rv = rvi
                etype, uid = event["type"], obj.metadata.uid

                if uid == vuid:
                    if obj.metadata.deletion_timestamp is not None and rec["victim_deletion_marked_ns"] is None:
                        rec["victim_deletion_marked_ns"] = now_ns()
                    if etype == "DELETED" and rec["victim_terminated_ns"] is None:
                        rec["victim_terminated_ns"] = now_ns()

                if uid != vuid and rs_uid(obj) == rsuid and rec["replacement_uid"] is None and etype == "ADDED":
                    rec["replacement_uid"] = uid
                    rec["replacement_created_ns"] = now_ns()

                if rec["replacement_uid"] and uid == rec["replacement_uid"] and is_ready(obj):
                    if rec["replacement_ready_ns"] is None:
                        rec["replacement_ready_ns"] = now_ns()

                if rec["victim_terminated_ns"] and rec["replacement_ready_ns"]:
                    break
            w.stop()

            if now_ns() >= next_ep_check and rec["replacement_uid"]:
                if endpoint_ready_for(rec["replacement_uid"]) and rec["endpoint_ready_ns"] is None:
                    rec["endpoint_ready_ns"] = now_ns()
                next_ep_check = now_ns() + 500_000_000

            if rec["victim_terminated_ns"] and rec["replacement_ready_ns"] and rec["endpoint_ready_ns"]:
                break
            if now_ns() >= deadline_term and rec["victim_terminated_ns"] is None:
                break
            if now_ns() >= deadline_ready and rec["replacement_ready_ns"] is None:
                break
            if now_ns() >= deadline_ep and rec["endpoint_ready_ns"] is None:
                break
        w.stop()

        if rec["victim_terminated_ns"] is None:
            rec["status"] = "timeout_termination"
        elif rec["replacement_ready_ns"] is None:
            rec["status"] = "timeout_replacement"
        elif rec["endpoint_ready_ns"] is None:
            rec["status"] = "timeout_endpoint"

        time.sleep(3)
        rows = client_log()
        end_epoch = time.time()
        rec["client"] = client_metrics(rows, rec["fault_injected_epoch"], end_epoch)
        rec["client"]["request_records"] = rows

        def ms(a, b):
            return round((b - a) / 1e6, 3) if a and b else None
        rec["original_termination_latency_ms"] = ms(rec["delete_ack_received_ns"], rec["victim_terminated_ns"])
        rec["replacement_latency_ms"] = ms(rec["delete_ack_received_ns"], rec["replacement_ready_ns"])
        rec["endpoint_latency_ms"] = ms(rec["delete_ack_received_ns"], rec["endpoint_ready_ns"])
    except Exception as exc:
        rec["status"] = "exception"
        rec["error"] = repr(exc)
    return rec


def main():
    trials = []
    seen = set()
    for i in range(1, TRIALS + 1):
        print(f"[*] trial {i}/{TRIALS}")
        rec = run_trial(i, seen)
        trials.append(rec)
        print(f"    status={rec['status']} victim={rec['victim_name']} "
              f"replacement_latency_ms={rec.get('replacement_latency_ms')} "
              f"service_recovery_s={(rec.get('client') or {}).get('service_recovery_s')}")

    ok = [t for t in trials if t["status"] == "ok"]
    def col(key):
        v = [t[key] for t in ok if t.get(key) is not None]
        return v
    repl = col("replacement_latency_ms")
    term = col("original_termination_latency_ms")
    ep = col("endpoint_latency_ms")
    svc = [(t["client"] or {}).get("service_recovery_s") for t in ok]
    svc = [v for v in svc if v is not None]
    client_requests = [
        row for trial in trials for row in ((trial.get("client") or {}).get("request_records") or [])
    ]

    def stats(v):
        if not v:
            return {"n": 0}
        return {"n": len(v), "mean": round(sum(v)/len(v), 3),
                "sample_sd": round(stdev(v), 3) if len(v) > 1 else 0.0,
                "median": round(median(v), 3),
                "min": round(min(v), 3), "max": round(max(v), 3)}

    nodes = core.list_node().items
    version = client.VersionApi().get_code()
    app_pod_list = app_pods().items
    loadgen_pod_list = core.list_namespaced_pod(NS, label_selector=LOAD_LABEL).items
    manifest_path = Path(__file__).resolve().parent / "k8s" / "app_with_probes.yaml"
    script_path = Path(__file__).resolve()
    node_details = [{
        "name": n.metadata.name,
        "kubelet_version": n.status.node_info.kubelet_version,
        "container_runtime": n.status.node_info.container_runtime_version,
        "kernel": n.status.node_info.kernel_version,
        "allocatable_cpu": n.status.allocatable.get("cpu"),
        "allocatable_memory": n.status.allocatable.get("memory"),
    } for n in nodes]
    image_details = {}
    for role, pod_list in (("app", app_pod_list), ("loadgen", loadgen_pod_list)):
        if pod_list:
            statuses = pod_list[0].status.container_statuses or []
            if statuses:
                image_details[role] = {
                    "image": statuses[0].image,
                    "image_id": statuses[0].image_id,
                }
    baseline_requests = sum((t.get("client") or {}).get("baseline_requests", 0) for t in trials)
    incident_requests = sum((t.get("client") or {}).get("incident_requests", 0) for t in trials)
    result = {
        "generated_at_utc": iso(),
        "experiment": "pod_kill_uid_watch_recovery",
        "environment": "k3d Kubernetes in WSL2; workload from cluster/k8s/app_with_probes.yaml",
        "kubernetes_server_version": f"{version.major}.{version.minor}",
        "kubernetes_server_git_version": version.git_version,
        "node_names": [n.metadata.name for n in nodes],
        "provenance": {
            "python": sys.version.split()[0],
            "kubernetes_python_client": package_version("kubernetes"),
            "kube_context": active_context.get("name"),
            "host_platform": platform.platform(),
            "host_cpu_count": os.cpu_count(),
            "node_details": node_details,
            "container_images": image_details,
            "harness_sha256": hashlib.sha256(script_path.read_bytes()).hexdigest(),
            "workload_manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
            "commands": [
                "kubectl apply -f cluster/k8s/app_with_probes.yaml",
                "PYTHONPATH=/root/krv-pylibs TRIALS=10 python3 cluster/corrected_pod_kill_benchmark.py",
            ],
        },
        "grace_period_seconds": DELETE_GRACE,
        "configuration": {
            "trials_requested": TRIALS, "replicas": REPLICAS,
            "client_period_seconds": 0.2,
            "client_baseline_wait_seconds": CLIENT_BASELINE_SECONDS,
            "timeouts_s": {"termination": TIMEOUT_TERMINATION,
                           "replacement": TIMEOUT_REPLACEMENT,
                           "endpoint": TIMEOUT_ENDPOINT},
        },
        "summary": {
            "trials_completed": len(trials),
            "trials_ok": len(ok),
            "failed_by_status": {s: sum(1 for t in trials if t["status"] == s)
                                 for s in sorted({t["status"] for t in trials}) if s != "ok"},
            "unique_victim_uids": len({t["victim_uid"] for t in trials if t["victim_uid"]}),
            "duplicate_victim_uids": len([t for t in trials if t["victim_uid"]]) -
                                     len({t["victim_uid"] for t in trials if t["victim_uid"]}),
            "delete_ack_latency_ms": stats(col("delete_ack_latency_ms")),
            "original_termination_latency_ms": stats(term),
            "replacement_latency_ms": stats(repl),
            "endpoint_latency_ms": stats(ep),
            "client_service_recovery_s": stats(svc),
            "trials_with_client_visible_failure": sum(
                1 for t in ok if (t.get("client") or {}).get("first_client_failure_epoch") is not None),
            "client_baseline_requests": baseline_requests,
            "client_incident_requests": incident_requests,
            "client_requests_total": len(client_requests),
            "client_request_errors_total": sum(1 for row in client_requests if row.get("status") != 200),
            "unique_replacement_uids": len({t["replacement_uid"] for t in trials if t.get("replacement_uid")}),
            "duplicate_replacement_uids": sum(1 for t in trials if t.get("replacement_uid")) -
                len({t["replacement_uid"] for t in trials if t.get("replacement_uid")}),
        },
        "trials": trials,
        "caveat": "Measurement-control arm only. No detector or actuator is evaluated; "
                  "client recovery is measured from an independent load-generator pod.",
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    print(f"[+] Wrote {OUT}")
    print(json.dumps(result["summary"], indent=2))


if __name__ == "__main__":
    main()
