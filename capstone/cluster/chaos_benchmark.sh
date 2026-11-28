#!/usr/bin/env bash
# Multi-trial pod-deletion recovery benchmark on the k3d testbed.
# HISTORICAL PILOT: status can be stale and a terminating pod can be selected
# again. Its output is not a validated recovery measurement; do not cite it.
# Produces benchmark/cluster_recovery_results.json with per-trial latencies.
#
# Run: wsl -e bash /mnt/d/MOHIT/lpu-projects/capstone/cluster/chaos_benchmark.sh
set -euo pipefail

DEPLOY="kuberevive-smoke"
LABEL="app=kuberevive-smoke"
TRIALS=${TRIALS:-10}
OUT="/mnt/d/MOHIT/lpu-projects/capstone/benchmark/cluster_recovery_results.json"

kubectl get deployment "$DEPLOY" >/dev/null
kubectl rollout status "deployment/$DEPLOY" --timeout=90s

TMP=$(mktemp)
echo "[]" > "$TMP"

for i in $(seq 1 "$TRIALS"); do
  VICTIM=$(kubectl get pods -l "$LABEL" -o jsonpath='{.items[0].metadata.name}')
  START=$(date +%s.%N)
  kubectl delete pod "$VICTIM" --wait=false >/dev/null
  while true; do
    READY=$(kubectl get deployment "$DEPLOY" -o jsonpath='{.status.readyReplicas}' 2>/dev/null || echo 0)
    DESIRED=$(kubectl get deployment "$DEPLOY" -o jsonpath='{.spec.replicas}')
    if [ "${READY:-0}" = "$DESIRED" ]; then
      END=$(date +%s.%N)
      break
    fi
    sleep 0.2
  done
  REC=$(python3 -c "print(round($END-$START,3))")
  echo "  trial $i: $REC s"
  python3 - "$TMP" "$i" "$VICTIM" "$REC" <<'PY'
import json, sys
p = sys.argv[1]
data = json.load(open(p))
data.append({"trial": int(sys.argv[2]), "victim": sys.argv[3],
             "recovery_seconds": float(sys.argv[4])})
json.dump(data, open(p, "w"), indent=2)
PY
done

python3 - "$TMP" "$OUT" <<'PY'
import json, sys, statistics, subprocess, datetime
trials = json.load(open(sys.argv[1]))
vals = [t["recovery_seconds"] for t in trials]
k8s = subprocess.run(["kubectl", "version", "--client", "-o", "json"],
                     capture_output=True, text=True).stdout.strip()
nodes = subprocess.run(["kubectl", "get", "nodes", "-o", "name"],
                       capture_output=True, text=True).stdout.split()
res = {
    "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "experiment": "pod_deletion_end_to_end_recovery",
    "environment": "k3d Kubernetes in WSL2 (Ubuntu 24.04, k3s v1.35.5)",
    "kubectl_client_version": "v1.37.3",
    "nodes": nodes,
    "trials": trials,
    "summary": {
        "n": len(vals),
        "mean_seconds": round(statistics.mean(vals), 3),
        "std_seconds": round(statistics.stdev(vals), 3) if len(vals) > 1 else 0.0,
        "min_seconds": round(min(vals), 3),
        "max_seconds": round(max(vals), 3),
    },
    "caveat": "Measures Kubernetes replica replacement after pod deletion; not a KubeRevive actuator or a fault-specific SLO.",
}
json.dump(res, open(sys.argv[2], "w"), indent=2)
print(json.dumps(res["summary"], indent=2))
PY
rm -f "$TMP"
echo "[+] Wrote $OUT"
