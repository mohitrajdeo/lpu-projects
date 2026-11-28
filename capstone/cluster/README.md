# KubeRevive Kubernetes testbed (WSL2 + k3d)

This folder contains a fast, local Kubernetes cluster for moving KubeRevive's
evaluation beyond the localhost mock service described in the paper.

## What is installed

- WSL2 with Ubuntu 24.04 (already present on this machine)
- Docker daemon inside WSL2
- `k3d` v5.9.0 (lightweight Kubernetes in Docker, k3s v1.35.5)
- `kubectl` v1.37.3

Cluster name: **kuberevive** (1 control-plane + 1 agent node).

## Setup

From Windows PowerShell:

```powershell
wsl -e bash /mnt/d/MOHIT/lpu-projects/capstone/cluster/setup_wsl_cluster.sh
```

The script is idempotent: it skips tools and cluster creation if they already exist.

## Everyday commands

```powershell
# cluster state
wsl -e bash -lc "kubectl get nodes -o wide"
wsl -e bash -lc "kubectl get pods -A"

# deploy / remove the smoke workload
wsl -e bash -lc "kubectl apply -f /mnt/d/MOHIT/lpu-projects/capstone/cluster/smoke-test.yaml"
wsl -e bash -lc "kubectl delete -f /mnt/d/MOHIT/lpu-projects/capstone/cluster/smoke-test.yaml"

# pod-level recovery experiment (single trial)
wsl -e bash /mnt/d/MOHIT/lpu-projects/capstone/cluster/chaos_test.sh

# Historical pilot only: output is not a validated recovery measurement.
# The script can observe stale replica status and select a terminating pod.
wsl -e bash /mnt/d/MOHIT/lpu-projects/capstone/cluster/chaos_benchmark.sh

# stop / start / delete the cluster
wsl -e bash -lc "k3d cluster stop kuberevive"
wsl -e bash -lc "k3d cluster start kuberevive"
wsl -e bash -lc "k3d cluster delete kuberevive"
```

## Corrected pod-kill measurement (replaces chaos_benchmark.sh)

`chaos_benchmark.sh` and `cluster_recovery_results.json` are a quarantined
pilot: they poll an aggregate ready-replica count and are not defensible as
recovery measurements. Use this instead:

```powershell
# deploy probe-enabled app + independent load generator
wsl -e bash -lc "kubectl apply -f /mnt/d/MOHIT/lpu-projects/capstone/cluster/k8s/app_with_probes.yaml"

# run 10 UID-tracked trials (writes benchmark/cluster_podkill_corrected_results.json)
wsl -e bash -lc "PYTHONPATH=/root/krv-pylibs python3 /mnt/d/MOHIT/lpu-projects/capstone/cluster/corrected_pod_kill_benchmark.py"
```

The harness selects a Ready, non-terminating pod of the current ReplicaSet,
deletes it with UID/resourceVersion preconditions (409 on a race), watches for
the victim's `DELETED` event and a **distinct** replacement UID becoming Ready,
checks EndpointSlice readiness for that UID, and records client-visible
availability/error rate/latency from a separate load-generator pod. All local
timestamps are monotonic; every stage has a timeout and failed trials are kept.

This is the **measurement-control arm** only — no detector or actuator is
evaluated. It establishes whether the measurement pipeline is trustworthy
before adding the S/R/K/N comparison arms from the independent review.

## Why this matters for the paper

The current paper reports detection latency on a mock microservice and states
that actuator calls are software operations, not container convergence. This
testbed enables the future work named in the conclusion: measuring **real
pod-level recovery** after a fault, on an actual Kubernetes control loop.

See `benchmark/chaos_test.sh` output format for the recovery-time record that
can be turned into a versioned JSON artifact for the paper.
