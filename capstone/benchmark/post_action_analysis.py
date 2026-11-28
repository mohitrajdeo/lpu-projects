"""Run the corrected simulated recovery experiment without replacing prior results."""
import json
from pathlib import Path
from run_benchmark import run_closed_loop_trials, summarise_trials, provenance

trials = run_closed_loop_trials()
run_provenance = provenance()
run_provenance["commands"] = ["python benchmark/post_action_analysis.py"]
run_provenance["note"] = "Matched seeds; simulated trajectories may diverge after action."
result = {
    "description": "Simulated recovery using three observations collected after action execution.",
    "limitations": "Scenario-known action; matched random seeds; no healthy-only trials or Kubernetes testbed.",
    "provenance": run_provenance,
    "summary": summarise_trials(trials),
    "trials": trials,
}
path = Path(__file__).with_name("post_action_analysis_results.json")
path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print(json.dumps(result["summary"]["overall"], indent=2))
