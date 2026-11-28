# Kubernetes evaluation protocol (planned)

This protocol is a plan. No Kubernetes results are claimed until the workload, fault injection, detector and observation pipeline have been run and their raw records retained.

## Scope and isolation

Use the dedicated `kuberevive-research` Kind cluster and its project-local kubeconfig. Record Kubernetes, node image, container image and tool versions, host resources, workload configuration and all commands. Do not target existing services or other contexts.

## Comparisons

Compare (1) no intervention, (2) Kubernetes-native recovery where applicable, (3) static detector plus a fixed action, and (4) KubeRevive detector plus the same fixed action. Keep policy selection and detector comparisons separate; a fault-aware action mapping is an oracle and must be labelled as such.

## Trial outline

1. Establish workload and record a healthy baseline. Reserve separate runs for parameter selection and evaluation.
2. Include healthy-only trials to measure alerts and unnecessary actions. Inject faults at recorded times in isolated runs, including abrupt and gradual cases with varied magnitudes.
3. Record each observation and decision with timestamps, fault state, detector parameters, action and API result. Independently probe service availability, error rate and latency.
4. Define recovery before running: consecutive successful probes satisfying a prespecified service-level threshold after the action. Record timeouts and failures, not only successful runs.
5. Repeat paired scenarios with matched conditions and distinct seeds. Report trial-level outcomes, per-scenario results and uncertainty; do not treat correlated samples as independent trials.

The current mock-service experiments do not establish these Kubernetes results. Document deviations and failures rather than silently discarding them.

## Current pilot limitations

`pilot_trial.py` is a manual restart smoke check. It records command completion times and sequential service probes, and polls for a different ready pod. The first successful readiness poll is an upper bound on when readiness was observed, not the exact transition time. Probes are interleaved with Kubernetes polling rather than generated continuously by an independent client. It does not evaluate a KubeRevive detector, hold a representative workload, or measure a controlled baseline. Pilot durations must not be presented as comparative recovery results.
