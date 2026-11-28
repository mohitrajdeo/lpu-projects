"""Read-only access check for the explicitly named Kind research cluster."""
from pathlib import Path
from kubernetes import client, config

kubeconfig = str(Path(__file__).with_name("kubeconfig"))
contexts, active = config.list_kube_config_contexts(config_file=kubeconfig)
expected = "kind-kuberevive-research"
if active is None or active["name"] != expected:
    raise RuntimeError("Refusing to access an unexpected Kubernetes context")
config.load_kube_config(config_file=kubeconfig, context=expected)
api = client.CoreV1Api()
pods = api.list_namespaced_pod("kuberevive-research", label_selector="app=fault-workload", _request_timeout=10)
print("context", expected, "resource_version", pods.metadata.resource_version)
for pod in pods.items:
    print("pod", pod.metadata.name, "uid", pod.metadata.uid, "phase", pod.status.phase)
