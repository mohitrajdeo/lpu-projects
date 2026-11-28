# External review: assessment and next experiments

The review supplied by the author states that the PDF was inaccessible. Its descriptions of the paper are therefore assumptions, not an independent assessment of the current manuscript. Use its recommendations as candidates, and verify each source and claim before citing it.

## Useful directions

- Evaluate against real Kubernetes workloads with fault injection, service-level recovery checks, healthy periods, and measurements of unnecessary actions.
- Compare no intervention, Kubernetes-native recovery, threshold-based detection with the same actuators, and the proposed detector. Keep the action-selection question distinct from detection.
- Record workload, fault timing, configuration, resource usage, seeds and full per-trial outcomes. Use repetitions and uncertainty appropriate to the experimental unit; do not infer significance from correlated telemetry samples.
- Clearly identify implemented, evaluated and proposed stages. Compare the contribution to prior closed-loop recovery systems before claiming novelty.

## Claims requiring correction or verification

- The review's statement that there is no public Kubernetes telemetry anomaly benchmark is too broad. [AIOpsLab](https://github.com/microsoft/AIOpsLab) provides a Kubernetes-based fault-injection evaluation framework, and [AIOpsArena](https://nkcs.iops.ai/wp-content/uploads/2026/01/AIOpsArena_Scenario-Oriented_Evaluation_and_Leaderboard_for_AIOps_Algorithms_in_Microservices.pdf) describes collected datasets and a microservice benchmark. Check access, labels and suitability before adoption.
- [MicroRAS](https://openreview.net/forum?id=MJ6H1H53Gx) is directly relevant prior work on recovery selection and Kubernetes fault injection. A simple integration of detection and action is not an established research gap.
- The review's PAAR and AI Self-Healing DevOps descriptions need primary-source verification before citation or comparison.
- OPA can make policy decisions, whereas Gatekeeper chiefly enforces admission policies for Kubernetes resources. An admission controller alone does not monitor telemetry or initiate remediation. A proposed controller must explicitly request policy decisions and execute permitted actions; evaluate this implementation before claiming it exists.
- The suggested node count, sampling intervals and baselines are design options, not evidence of results. Feasibility and target conference requirements remain to be checked.

## Current evidence to preserve

The existing experiment uses a mock service and scenario-known actions, not a Kubernetes cluster. A healthy-operation analysis found 1,991 hybrid alerts over 2,400 simulated healthy ticks; the Isolation Forest accounted for 1,920 flagged ticks, overlapping with z-score alerts. These results motivate calibration and action-safety evaluation, and cannot be extrapolated to production.
