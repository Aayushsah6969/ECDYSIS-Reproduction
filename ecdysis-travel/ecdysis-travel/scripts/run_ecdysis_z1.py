#!/usr/bin/env python3
"""ECDYSIS-driven instruction evolution for the travel-booking environment."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
ECDYSIS_ROOT = Path("/mnt/vaultb/Aayush_K_sah/ECDYSIS/ecdysis")
ECDYSIS_SRC = ECDYSIS_ROOT / "src"

sys.path.insert(0, str(ECDYSIS_SRC))

from ecdysis.evolution import (  # noqa: E402
    collect_failed_trajectories,
    group_failures_by_pattern,
)
from ecdysis.llm_client import LLMClient  # noqa: E402
from ecdysis.training import (  # noqa: E402
    EcdysisTrainer,
    TrainingConfig,
)

API_BASE = os.environ.get("OPENAI_BASE_URL", "http://127.0.0.1:30001/v1")
MODEL = os.environ.get("ECDYSIS_MODEL", "Qwen3-8B")
ROUNDS = 3

RUN_ID = datetime.now().strftime("%Y%m%d_%H%M%S")
OUT = PROJECT / "runs" / f"travel_z1_{RUN_ID}"
OUT.mkdir(parents=True, exist_ok=False)

TASKS_PATH = PROJECT / "tasks" / "train.json"
EVALUATOR = PROJECT / "evaluate.py"
INITIAL_HARNESS_PATH = PROJECT / "harnesses" / "human_v1.json"

if not INITIAL_HARNESS_PATH.exists():
    raise SystemExit(f"Missing initial harness: {INITIAL_HARNESS_PATH}")

if not TASKS_PATH.exists() or not EVALUATOR.exists():
    raise SystemExit("Missing training tasks or evaluate.py")

if not (ECDYSIS_SRC / "ecdysis" / "training.py").exists():
    raise SystemExit(f"ECDYSIS source not found: {ECDYSIS_SRC}")

TASKS = json.loads(TASKS_PATH.read_text())
TASK_BY_ID = {str(t["id"]): t for t in TASKS}


def convert_results(rows: list[dict]) -> dict:
    """Adapt travel evaluator rows to ECDYSIS's expected result schema."""
    simulations = []

    for row in rows:
        task_id = str(row["id"])
        task = TASK_BY_ID.get(task_id)
        if task is None:
            raise ValueError(f"Unexpected task ID in training results: {task_id}")

        scoring = row.get("scoring") or {}
        failed_checks = scoring.get("failed_checks") or []

        # This breakdown is an adapter representation of travel evaluator
        # checks, not a native ECDYSIS reward decomposition.
        breakdown = {
            str(check): 0.0
            for check in failed_checks
        }

        messages = []
        for item in row.get("trajectory") or []:
            tool_name = item.get("tool")
            arguments = item.get("arguments") or {}
            result = item.get("result")

            messages.append({
                "role": "assistant",
                "content": (
                    f"Tool call: {tool_name}; "
                    f"arguments={json.dumps(arguments, ensure_ascii=False)}"
                ),
            })
            messages.append({
                "role": "tool",
                "content": json.dumps(result, ensure_ascii=False, default=str),
            })

        final_response = row.get("final_response")
        if final_response:
            messages.append({
                "role": "assistant",
                "content": str(final_response),
            })

        reward = float(row.get("reward", 0.0))
        info = {
            "failed_checks": failed_checks,
            "missing_required_tools": scoring.get("missing_required_tools", []),
            "forbidden_tools_used": scoring.get("forbidden_tools_used", []),
            "adapter_note": (
                "Travel evaluator checks mapped into ECDYSIS-compatible "
                "reward_breakdown; not native reward components."
            ),
        }

        simulations.append({
            "task_id": task_id,
            "trial": 1,
            "termination_reason": (
                "completed" if final_response else "no_final_response"
            ),
            "reward_info": {
                "reward": reward,
                "reward_basis": "travel_evaluator_binary_reward",
                "reward_breakdown": breakdown,
                "info": info,
            },
            "messages": messages,
            "info": {
                "category": row.get("category"),
                "steps": row.get("steps"),
                "used_tools": row.get("used_tools", []),
            },
        })

    return {
        "tasks": [
            {
                "id": str(task["id"]),
                "description": task.get("user_input", task.get("description", "")),
            }
            for task in TASKS
        ],
        "simulations": simulations,
        "metadata": {
            "environment": "travel",
            "split": "train",
            "adapter": "travel_to_ecdysis",
            "run_id": RUN_ID,
        },
    }


def evaluate_training(harness: dict, label: str) -> dict:
    """Run the existing evaluator exclusively on the training split."""
    harness_path = OUT / f"{label}_harness.json"
    harness_path.write_text(json.dumps(harness, indent=2, ensure_ascii=False))

    raw_output = OUT / f"{label}_raw"
    raw_output.mkdir(parents=True, exist_ok=False)

    cmd = [
        sys.executable,
        str(EVALUATOR),
        "--split", "train",
        "--harness", str(harness_path),
        "--api-base", API_BASE,
        "--model", MODEL,
        "--output-root", str(raw_output),
    ]

    print(f"\n[EVAL] {label}: running 40 training tasks", flush=True)
    print("[EVAL] Command:", " ".join(cmd), flush=True)

    subprocess.run(cmd, cwd=PROJECT, check=True)

    result_files = list(raw_output.rglob("results.json"))
    if len(result_files) != 1:
        raise RuntimeError(
            f"Expected one results.json under {raw_output}, "
            f"found {len(result_files)}"
        )

    rows = json.loads(result_files[0].read_text())
    if not isinstance(rows, list) or len(rows) != len(TASKS):
        raise RuntimeError(
            f"Expected {len(TASKS)} training rows; got "
            f"{len(rows) if isinstance(rows, list) else type(rows).__name__}"
        )

    adapted = convert_results(rows)
    adapted_path = OUT / f"{label}_ecdysis_results.json"
    adapted_path.write_text(json.dumps(adapted, indent=2, ensure_ascii=False))

    score = sum(s["reward_info"]["reward"] for s in adapted["simulations"]) / len(
        adapted["simulations"]
    )

    print(f"[EVAL] {label}: {score:.3f} ({score * 40:.0f}/40)", flush=True)
    return adapted


def edit_instruction(
    current: dict,
    specification: dict,
    failures: list[dict],
    groups: dict,
) -> dict:
    """Translate the FDCR specification into a general instruction revision."""
    current_instruction = str(current.get("instruction", ""))

    group_summary = []
    for key, members in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        group_summary.append({
            "pattern": key,
            "count": len(members),
        })

    messages = [
        {
            "role": "system",
            "content": (
                "You edit the system instruction for a travel-booking tool agent. "
                "Return only a JSON object with one string field named "
                "'instruction'. Improve general tool-use behavior using the "
                "provided FDCR specification and recurring failure patterns. "
                "Keep the existing useful instructions. Require checking the "
                "relevant record before mutations, verifying eligibility from "
                "tool results, resolving identifiers through the appropriate "
                "lookup tools, and accurately reporting operation outcomes "
                "where supported by the evidence. Do not invent tool names or "
                "capabilities. Do not hard-code task IDs, traveler names, "
                "booking IDs, flight IDs, dates, prices, expected answers, or "
                "benchmark-specific rules. Do not change the evaluator, tools, "
                "task data, or scoring. Keep the instruction concise and "
                "generalizable."
            ),
        },
        {
            "role": "user",
            "content": json.dumps({
                "current_instruction": current_instruction,
                "fdcr_specification": specification,
                "failure_group_summary": group_summary,
                "failed_trajectory_count": len(failures),
                "requirements": [
                    "Return JSON only: {\"instruction\": \"...\"}.",
                    "The revised instruction must remain general-purpose.",
                    "Do not include task-specific answers or identifiers.",
                    "Do not claim that any experiment or candidate succeeded.",
                ],
            }, ensure_ascii=False),
        },
    ]

    response = client.chat_json(messages, temperature=0.0)
    if not isinstance(response, dict):
        raise ValueError("Instruction editor did not return a JSON object")

    instruction = response.get("instruction")
    if not isinstance(instruction, str) or len(instruction.strip()) < 30:
        raise ValueError("Editor returned a missing or implausibly short instruction")

    candidate = dict(current)
    candidate["name"] = f"travel_z1_candidate_{datetime.now().strftime('%H%M%S')}"
    candidate["instruction"] = instruction.strip()

    # Keep the edit surface narrow: only name and instruction may differ.
    for key in current:
        if key not in ("name", "instruction"):
            if candidate.get(key) != current[key]:
                raise ValueError(f"Unexpected harness field modification: {key}")

    print("[EDITOR] Candidate instruction generated.", flush=True)
    print("[EDITOR] Instruction length:", len(instruction), "characters", flush=True)
    return candidate


client = LLMClient(
    model=MODEL,
    api_key=os.environ.get("DASHSCOPE_API_KEY", "local-vllm"),
    base_url=API_BASE,
    temperature=0.0,
    disable_reasoning=True,
)

initial_harness = json.loads(INITIAL_HARNESS_PATH.read_text())

config = TrainingConfig(
    rounds=ROUNDS,
    failure_threshold=1.0,
    refinement_passes=2,
    scope=(
        "Travel booking tool-agent system instruction only. "
        "Do not modify task data, evaluator, runtime tools, or scoring. "
        "Generalize from training failures without hard-coding task answers."
    ),
    checkpoint_dir=OUT / "fdcr_checkpoints",
)

trainer = EcdysisTrainer(
    collector=lambda harness: evaluate_training(
        harness,
        f"round_input_{datetime.now().strftime('%H%M%S_%f')}",
    ),
    editor=edit_instruction,
    review_client=client,
    config=config,
)

print("=" * 72)
print("ECDYSIS Z1 — TRAVEL INSTRUCTION EVOLUTION")
print("Training tasks:", len(TASKS))
print("Maximum rounds:", ROUNDS)
print("Model:", MODEL)
print("API:", API_BASE)
print("Output:", OUT)
print("=" * 72)

result = trainer.train(initial_harness)

final_harness_path = OUT / "final_harness.json"
final_harness_path.write_text(
    json.dumps(result.frozen_harness, indent=2, ensure_ascii=False)
)

rounds = [
    {
        "round": r.round,
        "baseline_score": r.baseline_score,
        "candidate_score": r.candidate_score,
        "retained_score": r.retained_score,
        "failure_count": r.failure_count,
        "group_count": r.group_count,
        "accepted": r.accepted,
        "status": r.status,
    }
    for r in result.rounds
]

summary = {
    "experiment": "travel_z1_ecdysis_instruction_adaptation",
    "run_id": RUN_ID,
    "model": MODEL,
    "api_base": API_BASE,
    "training_task_count": len(TASKS),
    "final_training_score": result.final_score,
    "final_training_correct": round(result.final_score * len(TASKS)),
    "rounds": rounds,
    "final_harness": str(final_harness_path),
    "notes": [
        "Only the harness instruction is evolved.",
        "Candidate acceptance requires strict training-score improvement.",
        "Test tasks are not used during evolution.",
        "Travel results are adapted to the ECDYSIS result schema.",
        "This is an instruction-editing adaptation, not executable source editing.",
    ],
}

summary_path = OUT / "z1_summary.json"
summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False))

print("\n" + "=" * 72)
print("Z1 TRAINING COMPLETE")
print("Final training score:", f"{result.final_score:.3f}")
print("Final harness:", final_harness_path)
print("Summary:", summary_path)
for r in rounds:
    print(
        f"Round {r['round']}: baseline={r['baseline_score']:.3f}, "
        f"candidate={r['candidate_score']}, "
        f"retained={r['retained_score']:.3f}, "
        f"accepted={r['accepted']}, status={r['status']}"
    )
print("=" * 72)
