"""
Bounded experiment: does the real RootCauseAnalysisAgent choose the correct
remediation action from incident retrieval, rather than from a scenario-known
action mapping?

WHAT IS NEW HERE
----------------
The existing benchmark (`benchmark/run_benchmark.py`, lines 86-91) assigns the
action directly from the injected scenario label:

    SCENARIO_ACTION = {
        "cpu_spike": "scale_replicas",
        "memory_leak": "restart_service",
        "http_500_storm": "rollback_deployment",
        "latency_burst": "circuit_breaker_trip",
    }

Consequently E2 measures detection latency, *not* diagnosis or action
selection (see the paper's Limitations section). This script asks a different,
narrower question: if we give the real `RootCauseAnalysisAgent` only the
observable symptom signature of a fault (and, in a clearly separated sensitivity
condition, the fault mechanism text published in the injector's own module
docstring), does retrieval return a postmortem whose remediation maps to the
action the benchmark expects?

NO-LEAKAGE DESIGN (what is and is not an input to retrieval)
------------------------------------------------------------
Inputs to retrieval, in both conditions:
  1. Numeric telemetry fields emitted by the project's own `MockMicroservice`
     under the project's own `ChaosInjector`, sampled at a seeded tick. Only
     metrics that cross the project's own `CRITICAL_THRESHOLDS` (parsed from
     `run_benchmark.py`, not hand-picked) are emitted. The metric names and the
     "> value" / "> value%" formatting follow the vocabulary used in
     `data/incident_knowledge_base.json` (`cpu_usage_pct`, `memory_usage_pct`,
     `latency_ms`, `error_rate_pct`). There is deliberately NO scenario label,
     NO scenario-to-action mapping, and NO incident ID in the query.
  2. Sensitivity condition ONLY: one mechanism phrase per fault taken verbatim
     from `ChaosInjector`'s module docstring ("CPU saturation (infinite loop
     simulation)", "Memory leak (unbounded heap allocation)", "HTTP 500 error
     storm (faulty commit / null pointer)", "Latency injection (network jitter
     / slow dependency)"). This is the injector's own description of what it
     injects - it is NOT read from the knowledge base and NOT derived from the
     action mapping. It is reported separately because it is scenario-specific
     side information, not telemetry; it must not be read as evidence that the
     agent diagnosed from telemetry alone.

Why these fields: `MockMicroservice.step_tick()` implements the fault signature
purely through four numeric state variables (cpu_usage_pct, memory_usage_pct,
latency_ms, error_rate_pct). `run_benchmark.py` defines the critical bounds that
make a value actionable. The KB's `symptoms` arrays are strings in the same
"metric > value" notation. Using those two sources is the closest reproducible
approximation of "what an on-call dashboard would show" that does not consult
the answer key.

RETRIEVAL BACKEND
-----------------
`sentence_transformers` is absent in this environment. We explicitly force the
deterministic Jaccard path (`rca_agent._EMBED_AVAILABLE = False`) *before*
constructing the agent, so results are reproducible even if the dependency is
later installed. `diagnose()` itself uses `agent.compute_similarity()` (token
Jaccard, lowercased, with > < % = : / replaced by spaces) over
`incident["symptoms"]`, i.e. the real agent retrieval code, not a reimplementation.
A top-3 ranking is computed with that same `compute_similarity()` method for
audit purposes; ties keep KB order, matching `diagnose()`'s strict `>` loop.

ACTION MAPPING RULE (transparent, fixed a priori)
-------------------------------------------------
The RCA agent returns `recommended_action`, copied from the retrieved incident's
`remediation` field. Mapping to the four benchmark actuators is:
  1. Exact (case-insensitive) match to one of {scale_replicas, restart_service,
     rollback_deployment, circuit_breaker_trip} -> that action.
  2. Otherwise, an ordered substring scan of the remediation string only:
     "scale"/"replica"/"autoscal" -> scale_replicas;
     "restart"                   -> restart_service;
     "rollback"/"revert"         -> rollback_deployment;
     "circuit"/"breaker"         -> circuit_breaker_trip.
  3. Anything else (e.g. the KB's "flush_cache") -> "UNMAPPED", counted as a
     failure. We never coerce an out-of-vocabulary remediation into one of the
     four actions, because that would manufacture accuracy.

FAILURE HANDLING
----------------
If `diagnose()` finds no postmortem (matched_postmortem is None / root cause
starts with "No matching postmortem found"), the agent silently substitutes a
rule-based heuristic. That path is labelled "NO_RETRIEVAL" and counted as a
failure for the retrieval-in-the-loop question, although the heuristic action
is still recorded separately in `agent_raw_action`. Any mismatch between the
audited top-1 ranking and the agent's matched_postmortem is flagged.

OUTPUT
------
`benchmark/rca_action_selection_results.json` only. No existing file is edited.
"""

from __future__ import annotations

import sys

# Avoid creating __pycache__: the task permits creating only two new files.
sys.dont_write_bytecode = True

import ast
import hashlib
import importlib
import json
import os
import platform
import random
from datetime import datetime, timezone

import numpy as np

CAPSTONE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, CAPSTONE_ROOT)

# --------------------------------------------------------------------------- #
# Force the documented Jaccard fallback BEFORE the agent precomputes anything.
# --------------------------------------------------------------------------- #
from kuberevive.agents import rca_agent as rca_module  # noqa: E402

_INSTALL_FLAG_BEFORE = bool(rca_module._EMBED_AVAILABLE)
rca_module._EMBED_AVAILABLE = False
rca_module._EMBED_MODEL = None

from kuberevive.agents.rca_agent import RootCauseAnalysisAgent  # noqa: E402
from kuberevive.simulation.mock_microservice import MockMicroservice  # noqa: E402
from kuberevive.simulation.chaos_injector import ChaosInjector  # noqa: E402
from kuberevive.simulation import chaos_injector as chaos_module  # noqa: E402

# --------------------------------------------------------------------------- #
# Configuration
# --------------------------------------------------------------------------- #
SEED = 42
N_PARAPHRASES = 12               # per scenario per symptom condition
SNAP_TICKS = 20                  # simulator ticks sampled after injection
SNAP_RANGE = (12, 20)            # seeded snapshot tick (inclusive) - fault developed
METRICS = [
    "cpu_usage_pct",
    "memory_usage_pct",
    "latency_ms",
    "error_rate_pct",
]
PCT_METRICS = {"cpu_usage_pct", "memory_usage_pct", "error_rate_pct"}

EXPECTED_ACTION = {
    "cpu_spike": "scale_replicas",
    "memory_leak": "restart_service",
    "http_500_storm": "rollback_deployment",
    "latency_burst": "circuit_breaker_trip",
}
ACTIONS = list(EXPECTED_ACTION.values())
UNMAPPED = "UNMAPPED"
NO_RETRIEVAL = "NO_RETRIEVAL"

RUN_BENCHMARK_PY = os.path.join(CAPSTONE_ROOT, "benchmark", "run_benchmark.py")
KB_PATH = os.path.join(CAPSTONE_ROOT, "data", "incident_knowledge_base.json")
RESULTS_PATH = os.path.join(CAPSTONE_ROOT, "benchmark", "rca_action_selection_results.json")

# Fixed phrasing templates, applied uniformly to every scenario and metric.
TEMPLATES = [
    "{metric} > {value}{unit}",
    "{metric} high at {value}{unit}",
    "observed {metric} = {value}{unit}",
    "threshold breach on {metric}: {value}{unit}",
]

# Ordered keyword rule (see docstring). Deliberately excludes corrective_actions
# and root_cause so a wrong retrieval cannot be rescued by incidental wording.
ACTION_KEYWORDS = [
    ("scale_replicas", ("scale", "replica", "autoscal")),
    ("restart_service", ("restart",)),
    ("rollback_deployment", ("rollback", "revert")),
    ("circuit_breaker_trip", ("circuit", "breaker")),
]


# --------------------------------------------------------------------------- #
# Static provenance helpers
# --------------------------------------------------------------------------- #
def _literal_from_source(path: str, variable: str):
    """Read a module-level literal from a Python file WITHOUT executing it."""
    with open(path, "r", encoding="utf-8") as fh:
        tree = ast.parse(fh.read(), filename=path)
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == variable:
                    return ast.literal_eval(node.value)
    raise ValueError(f"{variable} not found as a module-level literal in {path}")


def _mechanism_phrases():
    """Extract the injector's own fault-mechanism descriptions from its docstring."""
    doc = chaos_module.__doc__ or ""
    markers = {
        "cpu_spike": "cpu saturation",
        "memory_leak": "memory leak",
        "http_500_storm": "http 500 error storm",
        "latency_burst": "latency injection",
    }
    found = {}
    for raw in doc.splitlines():
        line = raw.strip()
        if not line.startswith("-"):
            continue
        text = line.lstrip("- ").strip()
        low = text.lower()
        for scenario, marker in markers.items():
            if marker in low:
                found[scenario] = text
    missing = set(markers) - set(found)
    if missing:
        raise RuntimeError(f"Could not parse injector mechanism phrases for {sorted(missing)}")
    return found


def map_action(remediation) -> str:
    """Transparent remediation-string -> actuator-action rule (see docstring)."""
    if not isinstance(remediation, str) or not remediation.strip():
        return UNMAPPED
    text = remediation.strip().lower()
    if text in ACTIONS:
        return text
    for action, keywords in ACTION_KEYWORDS:
        if any(kw in text for kw in keywords):
            return action
    return UNMAPPED


def wilson_interval(successes: int, n: int):
    """95% Wilson score interval for a binomial proportion."""
    if n == 0:
        return [None, None]
    z = 1.959963984540054
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / denom
    return [round(max(0.0, centre - half) * 100, 2), round(min(1.0, centre + half) * 100, 2)]


# --------------------------------------------------------------------------- #
# Symptom construction (no scenario label / action mapping in the query)
# --------------------------------------------------------------------------- #
def build_symptoms(scenario: str, paraphrase: int, family: str, mechanism: str):
    """
    Construct symptom strings from an ACTUAL simulated fault trajectory.

    Returns the exact symptom list plus the raw state snapshot and the settings
    used, so the result JSON can reproduce every query verbatim.
    """
    scenario_index = list(EXPECTED_ACTION).index(scenario)
    trial_seed = SEED + scenario_index * 1000 + paraphrase
    rng = random.Random(trial_seed)
    random.seed(trial_seed)
    np.random.seed(trial_seed)

    service = MockMicroservice()
    injector = ChaosInjector(service)
    injector.inject_fault(scenario)
    states = [service.step_tick() for _ in range(SNAP_TICKS)]

    snap_tick = rng.randint(SNAP_RANGE[0], SNAP_RANGE[1])
    state = states[snap_tick - 1]

    fields = []
    for metric in METRICS:
        value = float(state[metric])
        if value > CRITICAL_THRESHOLDS[metric]:
            fields.append((metric, value))

    template_idx = rng.randrange(len(TEMPLATES))
    use_decimal = rng.random() < 0.35
    template = TEMPLATES[template_idx]

    symptom_fields = []
    for metric, value in fields:
        shown = f"{value:.1f}" if use_decimal else str(int(round(value)))
        unit = "%" if metric in PCT_METRICS else ""
        symptom_fields.append(
            template.format(metric=metric, value=shown, unit=unit)
        )

    if family == "telemetry_plus_mechanism":
        symptom_fields.append(mechanism)

    return symptom_fields, {
        "trial_seed": trial_seed,
        "snapshot_tick": snap_tick,
        "template_index": template_idx,
        "template": template,
        "one_decimal_values": use_decimal,
        "raw_snapshot_metrics": {m: round(float(state[m]), 2) for m in METRICS},
        "critical_thresholds_applied": CRITICAL_THRESHOLDS,
        "mechanism_phrase_appended": mechanism if family == "telemetry_plus_mechanism" else None,
    }


# --------------------------------------------------------------------------- #
# Experiment
# --------------------------------------------------------------------------- #
def run_family(agent, family: str, mechanisms: dict) -> dict:
    trials = []
    for scenario in EXPECTED_ACTION:
        expected = EXPECTED_ACTION[scenario]
        for paraphrase in range(N_PARAPHRASES):
            symptoms, generation = build_symptoms(
                scenario, paraphrase, family, mechanisms[scenario]
            )
            if not symptoms:
                raise RuntimeError(f"Empty symptom query for {scenario}/{paraphrase}")

            ticket = {
                "incident_id": f"SYN-{scenario}-{family}-{paraphrase:02d}",
                "service": "checkout-service",
                "offending_metrics": symptoms,
                "critical_violations": [],
            }
            result = agent.diagnose(ticket, recent_logs=None)

            # Audit top-3 with the agent's own similarity function.
            scored = [
                (i, agent.compute_similarity(symptoms, inc.get("symptoms", [])))
                for i, inc in enumerate(agent.knowledge_base)
            ]
            ranked = sorted(scored, key=lambda pair: pair[1], reverse=True)[:3]
            top = [
                {
                    "rank": rank,
                    "incident_id": agent.knowledge_base[i].get("incident_id"),
                    "title": agent.knowledge_base[i].get("title"),
                    "remediation": agent.knowledge_base[i].get("remediation"),
                    "jaccard_score": round(float(score), 4),
                }
                for rank, (i, score) in enumerate(ranked, start=1)
            ]

            matched_id = result.get("matched_postmortem")
            heuristic_path = (
                matched_id is None
                or str(result.get("root_cause", "")).startswith("No matching postmortem found")
            )
            if heuristic_path:
                source = NO_RETRIEVAL
                selected = NO_RETRIEVAL
            else:
                source = "retrieval"
                selected = map_action(result.get("recommended_action"))

            raw_action = result.get("recommended_action")
            correct = selected == expected
            raw_correct = raw_action == expected
            consistent = (
                heuristic_path
                or (top and top[0]["incident_id"] == matched_id)
            )

            trials.append({
                "scenario": scenario,
                "paraphrase": paraphrase,
                "expected_action": expected,
                "symptom_inputs": symptoms,
                "symptom_generation": generation,
                "retrieval_method_reported": result.get("retrieval_method"),
                "similarity_score": result.get("similarity_score"),
                "agent_confidence": result.get("confidence"),
                "agent_root_cause": result.get("root_cause"),
                "agent_raw_recommended_action": raw_action,
                "matched_postmortem_id": matched_id,
                "top3_retrieved": top,
                "ranking_consistent_with_agent": consistent,
                "action_source": source,
                "selected_action": selected,
                "correct": correct,
                "agent_raw_action_correct": raw_correct,
            })

    # Summaries ---------------------------------------------------------------
    per_scenario = {}
    for scenario in EXPECTED_ACTION:
        subset = [t for t in trials if t["scenario"] == scenario]
        n = len(subset)
        hits = sum(t["correct"] for t in subset)
        per_scenario[scenario] = {
            "expected_action": EXPECTED_ACTION[scenario],
            "n": n,
            "correct": hits,
            "accuracy_pct": round(100 * hits / n, 2) if n else None,
            "top1_mapped_actions": {
                action: sum(t["selected_action"] == action for t in subset)
                for action in ACTIONS + [UNMAPPED, NO_RETRIEVAL]
            },
        }

    labels = ACTIONS + [UNMAPPED, NO_RETRIEVAL]
    confusion = {
        expected_action: {
            col: sum(
                t["expected_action"] == expected_action and t["selected_action"] == col
                for t in trials
            )
            for col in labels
        }
        for expected_action in ACTIONS
    }

    total = len(trials)
    correct = sum(t["correct"] for t in trials)
    failure_cases = [
        {
            "scenario": t["scenario"],
            "paraphrase": t["paraphrase"],
            "symptom_inputs": t["symptom_inputs"],
            "expected_action": t["expected_action"],
            "selected_action": t["selected_action"],
            "agent_raw_recommended_action": t["agent_raw_recommended_action"],
            "top1_incident_id": t["top3_retrieved"][0]["incident_id"] if t["top3_retrieved"] else None,
            "top1_title": t["top3_retrieved"][0]["title"] if t["top3_retrieved"] else None,
            "top1_score": t["top3_retrieved"][0]["jaccard_score"] if t["top3_retrieved"] else None,
        }
        for t in trials if not t["correct"]
    ]

    return {
        "n_trials": total,
        "overall_correct": correct,
        "overall_accuracy_pct": round(100 * correct / total, 2),
        "wilson_95_ci_pct": wilson_interval(correct, total),
        "agent_raw_action_accuracy_pct": round(
            100 * sum(t["agent_raw_action_correct"] for t in trials) / total, 2
        ),
        "retrieval_path_trials": sum(t["action_source"] == "retrieval" for t in trials),
        "no_retrieval_heuristic_trials": sum(t["action_source"] == NO_RETRIEVAL for t in trials),
        "ranking_inconsistencies": sum(not t["ranking_consistent_with_agent"] for t in trials),
        "per_scenario": per_scenario,
        "confusion_matrix": {
            "rows": "expected action",
            "columns": labels,
            "counts": confusion,
        },
        "failure_cases": failure_cases,
        "trials": trials,
    }


def main():
    random.seed(SEED)
    np.random.seed(SEED)

    scenario_action_from_source = _literal_from_source(RUN_BENCHMARK_PY, "SCENARIO_ACTION")
    verification = {
        "source_file": os.path.relpath(RUN_BENCHMARK_PY, CAPSTONE_ROOT),
        "source_mapping": scenario_action_from_source,
        "hardcoded_mapping": EXPECTED_ACTION,
        "matches": scenario_action_from_source == EXPECTED_ACTION,
    }
    if not verification["matches"]:
        raise RuntimeError("Ground-truth mapping disagrees with run_benchmark.py")

    global CRITICAL_THRESHOLDS
    CRITICAL_THRESHOLDS = _literal_from_source(RUN_BENCHMARK_PY, "CRITICAL_THRESHOLDS")

    mechanisms = _mechanism_phrases()

    with open(KB_PATH, "rb") as fh:
        kb_sha = hashlib.sha256(fh.read()).hexdigest()
    agent = RootCauseAnalysisAgent(knowledge_base_path=KB_PATH)
    if _INSTALL_FLAG_BEFORE:
        print("[!] sentence-transformers was importable; forced Jaccard for reproducibility")

    families = {}
    for family in ("telemetry_only", "telemetry_plus_mechanism"):
        print(f"[*] Running {family} ...")
        families[family] = run_family(agent, family, mechanisms)

    observed_methods = sorted({
        t["retrieval_method_reported"]
        for fam in families.values() for t in fam["trials"]
    })

    results = {
        "experiment": "rca_action_selection_from_retrieval",
        "schema_version": 1,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "research_question": (
            "Can the real RootCauseAnalysisAgent select the benchmark-correct actuator "
            "action using incident retrieval instead of the scenario-known action mapping?"
        ),
        "provenance": {
            "seed": SEED,
            "n_paraphrases_per_scenario_per_family": N_PARAPHRASES,
            "families": ["telemetry_only", "telemetry_plus_mechanism"],
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "packages": {
                name: getattr(importlib.import_module(name), "__version__", "unknown")
                for name in ("numpy", "sklearn")
            },
            "files_read": [
                os.path.relpath(KB_PATH, CAPSTONE_ROOT),
                os.path.relpath(RUN_BENCHMARK_PY, CAPSTONE_ROOT),
                "kuberevive/simulation/chaos_injector.py (module docstring via import)",
            ],
            "kb_path": os.path.relpath(KB_PATH, CAPSTONE_ROOT),
            "kb_size": len(agent.knowledge_base),
            "kb_sha256": kb_sha,
            "retrieval_backend": {
                "sentence_transformers_importable_before_override": _INSTALL_FLAG_BEFORE,
                "forced_backend": "jaccard (rca_agent._EMBED_AVAILABLE=False set before init)",
                "backend_reported_by_diagnose": observed_methods,
                "similarity_method": "RootCauseAnalysisAgent.compute_similarity (token Jaccard)",
            },
        },
        "ground_truth": {
            "verification": verification,
            "note": (
                "These actions are the benchmark's scenario-assigned actions. They are used "
                "ONLY as the answer key for scoring, never as an input to retrieval."
            ),
        },
        "method": {
            "symptom_fields": {
                "telemetry_only": (
                    "For each of N seeded simulation snapshots, emit one KB-style string "
                    "('metric > value%', plus three fixed paraphrase templates) for every "
                    "observed metric strictly above run_benchmark.CRITICAL_THRESHOLDS. "
                    "Metrics: cpu_usage_pct, memory_usage_pct, latency_ms, error_rate_pct. "
                    "No scenario label, incident ID or action mapping is included."
                ),
                "telemetry_plus_mechanism": (
                    "Identical telemetry fields plus one verbatim fault-mechanism phrase "
                    "parsed from ChaosInjector.__doc__ (e.g. 'HTTP 500 error storm "
                    "(faulty commit / null pointer)'). This is injector documentation, "
                    "not KB text and not an action mapping; reported separately because "
                    "it is scenario-specific side information."
                ),
            },
            "critical_thresholds_applied": CRITICAL_THRESHOLDS,
            "injector_mechanism_phrases": mechanisms,
            "action_mapping_rule": (
                "Exact lowercase remediation name in the four actuator actions; else ordered "
                "substring scan of the remediation string only "
                "(scale|replica|autoscal; restart; rollback|revert; circuit|breaker); "
                "else UNMAPPED. No retrieval rescue from root_cause or corrective_actions."
            ),
            "failure_handling": (
                "Agent heuristic path (matched_postmortem is None or root cause begins "
                "'No matching postmortem found') -> NO_RETRIEVAL, counted as an incorrect "
                "answer for the retrieval question; raw agent action preserved for audit."
            ),
        },
        "families": families,
        "limitations": [
            "Jaccard fallback only; dense all-MiniLM-L6-v2 path is not evaluated.",
            "The knowledge base contains 15 hand-curated records with author-chosen thresholds and remediations; no independent clinical validation of which action truly fixes each fault.",
            "The ground truth is the benchmark's scenario-to-action convention, not a measured optimal remediation.",
            "Telemetry comes from a mock simulator, not a Kubernetes cluster or real production logs.",
            "The telemetry_plus_mechanism condition injects scenario-specific documentary context; its accuracy is not evidence of telemetry-only diagnosis.",
            "Paraphrases vary wording and values from one seeded trajectory but never vary which metric fields are present; missing/noisy/adversarial telemetry is untested.",
            "Jaccard ties are resolved by knowledge-base order; no calibrated confidence or abstention rule is learned.",
            "KB remediations outside the four actuator actions (e.g. flush_cache) become UNMAPPED failures by design.",
            "Only action recommendation is scored; no actuator is executed and no stabilisation is measured here.",
            "48 queries per family is a small, non-independent sample; Wilson intervals describe binomial uncertainty only, not distribution shift.",
        ],
    }

    with open(RESULTS_PATH, "w", encoding="utf-8") as fh:
        json.dump(results, fh, indent=2)

    print(f"[+] Wrote {os.path.relpath(RESULTS_PATH, CAPSTONE_ROOT)}")
    print(f"    KB size: {len(agent.knowledge_base)} | backend: {', '.join(observed_methods)}")
    for family_name, fam in families.items():
        print(f"    {family_name}: {fam['overall_correct']}/{fam['n_trials']} "
              f"({fam['overall_accuracy_pct']}%, 95% CI {fam['wilson_95_ci_pct']})")
        for scenario, row in fam["per_scenario"].items():
            print(f"        {scenario:16s} {row['correct']:2d}/{row['n']} "
                  f"({row['accuracy_pct']}%) expected={row['expected_action']}")
        if fam["failure_cases"]:
            examples = ", ".join(
                f"{f['scenario']}#{f['paraphrase']}->{f['selected_action']}"
                f"[{f['top1_incident_id']}]" for f in fam["failure_cases"][:6]
            )
            print(f"        failures ({len(fam['failure_cases'])}): {examples}")
    return results


if __name__ == "__main__":
    main()
