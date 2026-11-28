# Telemetry collection design

The cluster currently has no `metrics.k8s.io` API. Do not substitute synthetic CPU, memory or traffic values when evaluating the detector.

For each independently timestamped sampling interval, collect container cgroup CPU usage counter deltas and memory usage from the target pod; record the container's CPU quota and memory limit so percentages have an explicit denominator. Measure request count, failures and latency from a separate client generating a specified workload. Record missing values and observation timestamps. Use a distinct client or independently scheduled probes to determine recovery.

Train the forest only on an earlier healthy interval. Record workload, sampling interval, timeouts, data loss and the exact detector implementation; the production hybrid and benchmark wrapper have different z-score aggregation rules. Freeze choices before the held-out test. Collect healthy-only intervals and multiple fault types before comparing thresholds or actions.

This is a proposed measurement design, not a result. The single-pod pilot does not model a distributed microservice application or demonstrate independent service health.
