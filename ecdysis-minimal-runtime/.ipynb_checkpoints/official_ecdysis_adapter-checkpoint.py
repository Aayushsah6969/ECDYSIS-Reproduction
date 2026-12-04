import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ECDYSIS_SRC = ROOT.parent / "ecdysis" / "src"
sys.path.insert(0, str(ECDYSIS_SRC))

from ecdysis.training import EcdysisTrainer, TrainingConfig
from ecdysis.llm_client import LLMClient


API_BASE = os.getenv("ECDYSIS_API_BASE", "http://127.0.0.1:30001/v1")
API_KEY = os.getenv("ECDYSIS_API_KEY", "local-not-required")
MODEL = os.getenv("ECDYSIS_MODEL", "./Qwen3-8B")
RUNS = ROOT / "official_ecdysis_runs"
RUNS.mkdir(exist_ok=True)


def parse_json(text):
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1]
        if text.endswith("```"):
            text = text[:-3]
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start < 0 or end <= start:
            raise ValueError(f"Model did not return JSON:\n{text}")
        value = json.loads(text[start:end + 1])
    if not isinstance(value, dict):
        raise ValueError("Expected a JSON object")
    return value


def collector(harness):
    """Evaluate a harness and return ECDYSIS-compatible results."""
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".json", dir=RUNS, delete=False
    ) as f:
        json.dump(harness, f, indent=2)
        harness_path = Path(f.name)

    try:
        output_dir = RUNS / f"eval_{harness.get('name', 'candidate')}"
        output_dir.mkdir(parents=True, exist_ok=True)
        cmd = [
            sys.executable, str(ROOT / "evaluate.py"),
            "--split", "train",
            "--harness", str(harness_path),
            "--output-root", str(output_dir),
            "--api-base", API_BASE,
            "--api-key", API_KEY,
            "--model", MODEL,
        ]
        subprocess.run(cmd, cwd=ROOT, check=True)

        summaries = list(output_dir.glob("*/summary.json"))
        if not summaries:
            raise RuntimeError(f"No evaluator summary produced in {output_dir}")

        latest = max(summaries, key=lambda p: p.stat().st_mtime)
        results = json.loads((latest.parent / "results.json").read_text())

        simulations = []
        for result in results:
            failed = float(result.get("reward", 0)) < 1.0
           
            simulation = dict(result)
            simulation["termination_reason"] = (
                "task_failed" if failed else "completed"
            )
            reward = float(result.get("reward", 0))
            
            # ECDYSIS reads simulation["messages"], but this evaluator
            # stores the agent's evidence in simulation["trajectory"].
            trajectory = result.get("trajectory", [])
            messages = []
            
            for step in trajectory if isinstance(trajectory, list) else []:
                if not isinstance(step, dict):
                    continue
            
                item = {"role": step.get("type", "unknown")}
            
                if step.get("content"):
                    item["content"] = step["content"]
            
                if step.get("tool_calls"):
                    item["tool_calls"] = step["tool_calls"]
            
                if step.get("tool"):
                    item["content"] = (
                        f"Tool: {step['tool']}\n"
                        f"Arguments: {step.get('arguments', {})}\n"
                        f"Result: {step.get('result', {})}"
                    )
            
                messages.append(item)
            
            simulation["messages"] = messages
            simulation["reward_info"] = {
                "reward": reward,
                "info": result.get("score_detail", {}),
                "reward_breakdown": {"task_goal": reward},
            }
            simulation["reward_breakdown"] = {"task_goal": reward}

            simulations.append(simulation)

        results_path = latest.parent / "ecdysis_results.json"
        results_path.write_text(
            json.dumps({"simulations": simulations}, indent=2)
        )
        return str(results_path)
    finally:
        harness_path.unlink(missing_ok=True)


client = LLMClient(
    model=MODEL,
    api_key=API_KEY,
    base_url=API_BASE,
    temperature=0.0,
    disable_reasoning=False,
    timeout=180,
)


def editor(harness, specification, failures, groups):
    """Generate an isolated candidate from official FDCR output."""
    payload = {
        "current_harness": harness,
        "fdcr_specification": specification,
        "failed_trajectories": failures,
        "failure_groups": groups,
        "requirements": [
            "Return JSON with exactly two keys: name and instruction.",
            "name must be a new candidate name.",
            "instruction must be a complete system instruction for the agent.",
            "Use the FDCR specification and observed failures as evidence.",
            "Do not invent tools, reservation facts, or policy rules.",
            "Preserve behavior that works on other training tasks.",
            "Do not claim a task passed unless tool results establish it.",
        ],
    }

    response = client.chat([
        {
            "role": "system",
            "content": (
                "You are the candidate editor in the ECDYSIS training method. "
                "Edit the runtime harness instruction conservatively using "
                "the supplied FDCR specification and evidence. Return valid "
                "JSON only; do not execute tasks or claim evaluation results."
            ),
        },
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
    ])
    candidate = parse_json(response)

    if not isinstance(candidate.get("instruction"), str):
        raise ValueError(f"Candidate has no instruction string: {candidate}")
    candidate["name"] = str(candidate.get("name") or "ecdysis_candidate")
    return candidate


def main():
    initial_path = ROOT / "harnesses" / "initial.json"
    initial = json.loads(initial_path.read_text())

    config = TrainingConfig(
        rounds=1,
        failure_threshold=1.0,
        refinement_passes=2,
        scope="airline_minimal_runtime",
        checkpoint_dir = RUNS / "checkpoints_with_trajectory"
    )

    trainer = EcdysisTrainer(
        collector=collector,
        editor=editor,
        review_client=client,
        config=config,
    )

    result = trainer.train(initial)

    # Save the trainer result and its retained/frozen harness.
    result_path = RUNS / "training_result_with_trajectory.json"
    if hasattr(result, "to_dict"):
        data = result.to_dict()
    elif hasattr(result, "__dict__"):
        data = result.__dict__
    else:
        data = {"result": str(result)}
    result_path.write_text(json.dumps(data, indent=2, default=str))

    print("\n=== ECDYSIS TRAINING RESULT ===")
    print(json.dumps(data, indent=2, default=str))
    print(f"\nSaved result: {result_path}")

    # Show likely retained-harness attributes without assuming a specific
    # serialization format.
    for attr in ("harness", "final_harness", "retained_harness"):
        value = getattr(result, attr, None)
        if isinstance(value, dict):
            path = RUNS / "retained_harness.json"
            path.write_text(json.dumps(value, indent=2))
            print(f"Saved retained harness: {path}")
            break


if __name__ == "__main__":
    main()
