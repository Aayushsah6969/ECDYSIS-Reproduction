from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from openai import OpenAI

from ecdysis.llm_client import LLMClient
from ecdysis.training import EcdysisTrainer, TrainingConfig

from evaluate import ROOT, load_harness, run_task


API_BASE = "http://127.0.0.1:30001/v1"
MODEL = "./Qwen3-8B"


def trajectory_to_messages(trajectory: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Convert the evaluator's trajectory representation into the
    message representation expected by ECDYSIS.

    This is evidence translation only. No synthetic tool-call IDs
    or other information are invented.
    """
    messages: list[dict[str, Any]] = []

    for item in trajectory:
        item_type = item.get("type")

        if item_type == "assistant":
            message: dict[str, Any] = {
                "role": "assistant",
            }

            content = item.get("content")
            if content:
                message["content"] = content

            tool_calls = item.get("tool_calls") or []
            if tool_calls:
                message["tool_calls"] = [
                    {
                        "name": call.get("name"),
                        "arguments": call.get("arguments"),
                    }
                    for call in tool_calls
                ]

            messages.append(message)

        elif item_type == "tool_call":
            tool_name = item.get("tool")
            arguments = item.get("arguments") or {}
            result = item.get("result")

            messages.append(
                {
                    "role": "tool",
                    "content": json.dumps(
                        result,
                        ensure_ascii=False,
                    ),
                    "tool_name": tool_name,
                    "arguments": arguments,
                }
            )

    return messages


def result_to_simulation(
    task: dict[str, Any],
    result: dict[str, Any],
) -> dict[str, Any]:
    """
    Convert one evaluator result into one ECDYSIS simulation.

    The original evaluator reward and scoring remain authoritative.
    """
    scoring = result["scoring"]

    reward_breakdown = {
        "required_tools": (
            0.0 if scoring["missing_required_tools"] else 1.0
        ),
        "forbidden_tools": (
            0.0 if scoring["forbidden_tools_used"] else 1.0
        ),
        "keyword_match": (
            1.0 if scoring["keyword_match"] else 0.0
        ),
    }

    termination_reason = result.get("termination_reason")

    if termination_reason is None:
        termination_reason = (
            "success"
            if result["reward"] == 1
            else "task_failed"
        )

    return {
        "task_id": result["task_id"],
        "trial": 0,
        "reward_info": {
            "reward": float(result["reward"]),
            "reward_breakdown": reward_breakdown,
            "info": {
                "original_scoring": scoring,
            },
        },
        "termination_reason": termination_reason,
        "messages": trajectory_to_messages(
            result["trajectory"]
        ),
        "info": {
            "category": result["category"],
            "user_input": result["user_input"],
            "steps": result["steps"],
            "final_response": result["final_response"],
        },
    }


def results_to_ecdysis(
    tasks: list[dict[str, Any]],
    results: list[dict[str, Any]],
) -> dict[str, Any]:
    if len(tasks) != len(results):
        raise ValueError(
            f"Task/result length mismatch: "
            f"{len(tasks)} tasks vs {len(results)} results"
        )

    return {
        "tasks": tasks,
        "simulations": [
            result_to_simulation(task, result)
            for task, result in zip(tasks, results)
        ],
    }


def collect(harness: dict[str, Any]) -> dict[str, Any]:
    """
    Run the existing evaluator on TRAIN tasks only.

    This does not modify evaluate.py, tasks, runtime state, or scoring.
    """
    tasks_path = ROOT / "tasks" / "train.json"
    tasks = json.loads(tasks_path.read_text(encoding="utf-8"))

    if len(tasks) != 40:
        raise ValueError(
            f"Expected 40 training tasks, found {len(tasks)}"
        )

    client = OpenAI(
        base_url=API_BASE,
        api_key="dummy",
    )

    results: list[dict[str, Any]] = []

    print(
        f"[ECDYSIS] evaluating {len(tasks)} training tasks "
        f"with harness={harness['name']}"
    )

    for index, task in enumerate(tasks, start=1):
        print(
            f"[ECDYSIS] task {index}/{len(tasks)}: "
            f"{task['id']}"
        )

        result = run_task(
            client=client,
            model=MODEL,
            harness=harness,
            task=task,
        )

        results.append(result)

    return results_to_ecdysis(tasks, results)


def edit_harness(
    harness: dict[str, Any],
    specification: dict[str, Any],
    failures: list[dict[str, Any]],
    groups: dict[str, list[dict[str, Any]]],
) -> dict[str, Any]:
    """
    Apply the FDCR moderator's agreed proposed changes as
    additional harness guidance.

    Task definitions, evaluator logic, runtime tools, and rewards
    are never modified.
    """
    candidate = dict(harness)

    changes = specification.get("proposed_changes") or []

    additions: list[str] = []

    for change in changes:
        if not isinstance(change, dict):
            continue

        description = str(
            change.get("description") or ""
        ).strip()

        if description:
            additions.append(description)

    if not additions:
        return candidate

    existing = str(
        harness.get("instruction") or ""
    ).rstrip()

    candidate["instruction"] = (
        existing
        + "\n\n"
        + "Additional learned runtime guidance:\n"
        + "\n".join(
            f"- {addition}"
            for addition in additions
        )
    )

    candidate["name"] = (
        f"{harness['name']}_ecdysis"
    )

    return candidate


def main() -> None:
    initial_harness = load_harness(
        ROOT / "harnesses" / "human_v1.json"
    )

    review_client = LLMClient(
        model=MODEL,
        api_key="dummy",
        base_url=API_BASE,
        temperature=0.0,
        disable_reasoning=True,
    )

    trainer = EcdysisTrainer(
        collector=collect,
        editor=edit_harness,
        review_client=review_client,
        config=TrainingConfig(
            rounds=3,
            failure_threshold=1.0,
            refinement_passes=2,
            scope=(
                "e-commerce customer support "
                "training tasks T01-T40"
            ),
            checkpoint_dir=ROOT / "runs" / "ecdysis_z",
        ),
    )

    result = trainer.train(initial_harness)

    print("\n[ECDYSIS] training complete")
    print(f"[ECDYSIS] final score: {result.final_score}")
    print(
        f"[ECDYSIS] rounds recorded: "
        f"{len(result.rounds)}"
    )

    output = (
        ROOT
        / "runs"
        / "ecdysis_z"
        / "final_harness.json"
    )

    output.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    output.write_text(
        json.dumps(
            result.frozen_harness,
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    print(
        f"[ECDYSIS] final harness: {output}"
    )


if __name__ == "__main__":
    main()
