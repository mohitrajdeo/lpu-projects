#!/usr/bin/env bash
# Fast local Kubernetes testbed for KubeRevive using k3d inside WSL2.
# Run from Windows: wsl -e bash /mnt/d/MOHIT/lpu-projects/capstone/cluster/setup_wsl_cluster.sh
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

echo "[1/4] Installing k3d ..."
if ! command -v k3d >/dev/null 2>&1; then
  curl -s https://raw.githubusercontent.com/k3d-io/k3d/main/install.sh | bash
fi
k3d version

echo "[2/4] Installing kubectl ..."
if ! command -v kubectl >/dev/null 2>&1; then
  STABLE=$(curl -L -s https://dl.k8s.io/release/stable.txt)
  curl -LO "https://dl.k8s.io/release/${STABLE}/bin/linux/amd64/kubectl"
  install -o root -g root -m 0755 kubectl /usr/local/bin/kubectl
  rm -f kubectl
fi
kubectl version --client --short 2>/dev/null || kubectl version --client

echo "[3/4] Creating k3d cluster 'kuberevive' ..."
if k3d cluster list 2>/dev/null | grep -q '^kuberevive'; then
  echo "Cluster already exists; skipping creation."
else
  k3d cluster create kuberevive --agents 1 --wait
fi

echo "[4/4] Cluster status ..."
kubectl cluster-info
kubectl get nodes -o wide
kubectl get pods -A

echo "[+] DONE. KubeRevive cluster testbed is ready."
