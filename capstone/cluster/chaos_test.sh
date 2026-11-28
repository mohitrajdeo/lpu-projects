#!/usr/bin/env bash
# Pod-level recovery experiment for KubeRevive's real-cluster future work.
# Deletes one pod of the smoke deployment and measures how long the deployment
# takes to return to its full ready replica count.
#
# Run: wsl -e bash /mnt/d/MOHIT/lpu-projects/capstone/cluster/chaos_test.sh
set -euo pipefail

DEPLOY="kuberevive-smoke"
LABEL="app=kuberevive-smoke"
SLEEP=0.5

echo "[*] Checking deployment ..."
kubectl get deployment "$DEPLOY" >/dev/null

echo "[*] Waiting for baseline readiness ..."
kubectl rollout status "deployment/$DEPLOY" --timeout=90s

VICTIM=$(kubectl get pods -l "$LABEL" -o jsonpath='{.items[0].metadata.name}')
echo "[*] Deleting pod: $VICTIM"
START=$(date +%s.%N)
kubectl delete pod "$VICTIM" --wait=false >/dev/null

while true; do
  READY=$(kubectl get deployment "$DEPLOY" -o jsonpath='{.status.readyReplicas}' 2>/dev/null || echo 0)
  DESIRED=$(kubectl get deployment "$DEPLOY" -o jsonpath='{.spec.replicas}')
  if [ "${READY:-0}" = "$DESIRED" ]; then
    END=$(date +%s.%N)
    break
  fi
  sleep "$SLEEP"
done

python3 - "$START" "$END" "$VICTIM" <<'PY'
import json, sys
start, end, victim = float(sys.argv[1]), float(sys.argv[2]), sys.argv[3]
d = {"experiment": "pod_deletion_recovery", "victim_pod": victim,
     "recovery_seconds": round(end - start, 3)}
print(json.dumps(d, indent=2))
PY

echo "[+] Cluster recovered."
