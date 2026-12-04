import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

if len(sys.argv) != 3:
    raise SystemExit(
        "Usage: python scripts/adapt_results_for_ecdysis.py "
        "<results.json> <output.json>"
    )

source = Path(sys.argv[1])
destination = Path(sys.argv[2])

rows = json.loads(source.read_text())
if not isinstance(rows, list):
    raise SystemExit("Expected travel results.json to contain a list.")

tasks_path = ROOT / "tasks" / "train.json"
tasks = json.loads(tasks_path.read_text())
task_by_id = {str(t["id"]): t for t in tasks}

simulations = []
for row in rows:
    task_id = str(row["id"])
    if task_id not in task_by_id:
        raise SystemExit(f"Unknown training task ID: {task_id}")

    scoring = row.get("scoring") or {}
    failed_checks = scoring.get("failed_checks") or []

    # These are observed evaluator outcomes, not model-generated labels.
    breakdown = {
        str(check): 0.0
        for check in failed_checks
    }

    # Preserve the evaluator's binary outcome exactly.
    reward = float(row["reward"])

    messages = []
    for event in row.get("trajectory") or []:
        messages.append({
            "role": "assistant",
            "content": (
                f"Tool call: {event.get('tool')}; "
                f"arguments={json.dumps(event.get('arguments') or {}, sort_keys=True)}"
            ),
        })
        messages.append({
            "role": "tool",
            "content": json.dumps(event.get("result"), sort_keys=True),
        })

    if row.get("final_response"):
        messages.append({
            "role": "assistant",
            "content": str(row["final_response"]),
        })

    simulations.append({
        "task_id": task_id,
        "trial": 1,
        "termination_reason": (
            "completed" if row.get("final_response") else "no_final_response"
        ),
        "reward_info": {
            "reward": reward,
            "reward_basis": "travel_evaluator_binary_reward",
            "reward_breakdown": breakdown,
            "info": {
                "failed_checks": failed_checks,
                "missing_required_tools": scoring.get("missing_required_tools", []),
                "forbidden_tools_used": scoring.get("forbidden_tools_used", []),
            },
        },
        "messages": messages,
    })

payload = {
    "tasks": [
        {
            "id": str(task["id"]),
            "description": task.get("user_input", ""),
        }
        for task in tasks
    ],
    "simulations": simulations,
    "metadata": {
        "source_results": str(source),
        "adapter": "travel_results_to_ecdysis_v1",
        "note": (
            "Termination reason is an adapter-derived proxy, not a native "
            "travel evaluator field. Failed reward components are evaluator "
            "failed-check names."
        ),
    },
}

destination.parent.mkdir(parents=True, exist_ok=True)
destination.write_text(json.dumps(payload, indent=2))
print(f"Wrote {destination}")
print(f"Tasks: {len(payload['tasks'])}; simulations: {len(simulations)}")
print(f"Failures: {sum(s['reward_info']['reward'] < 1 for s in simulations)}")
