#!/usr/bin/env python3
"""ECDYSIS Z2: coding-agent edits to the travel agent execution source."""

import ast
import copy
import json
import hashlib
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
ECDYSIS_SRC = Path("/mnt/vaultb/Aayush_K_sah/ECDYSIS/ecdysis/src")
sys.path.insert(0, str(ECDYSIS_SRC))

from ecdysis.evolution import collect_failed_trajectories
from ecdysis.llm_client import LLMClient
from ecdysis.training import EcdysisTrainer, TrainingConfig

API_BASE = os.environ.get("OPENAI_BASE_URL", "http://127.0.0.1:30001/v1")
MODEL = os.environ.get("ECDYSIS_MODEL", "Qwen3-8B")
ROUNDS = 1
RUN_ID = datetime.now().strftime("%Y%m%d_%H%M%S")
OUT = PROJECT / "runs" / f"travel_z2_{RUN_ID}"
OUT.mkdir(parents=True, exist_ok=False)

# Restrict edits to the agent's decision loop. Never edit scoring, tasks, or tools.
SOURCE = PROJECT / "evaluate.py"
START_MARKER = "def run_task(client, harness, task, model, max_steps=10):"
END_MARKER = '\ndef main():'
INITIAL_SOURCE = SOURCE.read_text()
if START_MARKER not in INITIAL_SOURCE or END_MARKER not in INITIAL_SOURCE:
    raise SystemExit("Could not identify run_task source boundaries safely.")

start = INITIAL_SOURCE.index(START_MARKER)
end = INITIAL_SOURCE.index(END_MARKER, start)
ORIGINAL_LOOP = INITIAL_SOURCE[start:end]
TASKS = json.loads((PROJECT / "tasks" / "train.json").read_text())
INITIAL_HARNESS = json.loads((PROJECT / "harnesses" / "human_v1.json").read_text())

# Load the proven travel-result adapter from Z1 without executing its runner.
import importlib.util
z1_path = PROJECT / "scripts" / "run_ecdysis_z1.py"
z1_text = z1_path.read_text()
adapter_start = z1_text.index("def convert_results(")
adapter_end = z1_text.index("\ndef evaluate_training(", adapter_start)
adapter_source = z1_text[adapter_start:adapter_end]
adapter_ns = {"TASK_BY_ID": {str(t["id"]): t for t in TASKS}, "TASKS": TASKS, "json": json, "RUN_ID": RUN_ID}
exec(adapter_source, adapter_ns)
convert_results = adapter_ns["convert_results"]


def install_source(loop_source):
    """Install candidate loop while retaining a recoverable original."""
    SOURCE.write_text(INITIAL_SOURCE[:start] + loop_source + INITIAL_SOURCE[end:])


def evaluate_source(label):
    raw = OUT / f"{label}_raw"
    raw.mkdir(parents=True, exist_ok=False)
    cmd = [
        sys.executable, str(SOURCE), "--split", "train",
        "--harness", str(OUT / "current_harness.json"),
        "--api-base", API_BASE, "--model", MODEL,
        "--output-root", str(raw),
    ]
    print(f"\n[EVAL] {label}: training split", flush=True)
    subprocess.run(cmd, cwd=PROJECT, check=True)
    files = list(raw.rglob("results.json"))
    if len(files) != 1:
        raise RuntimeError(f"Expected one results.json, got {len(files)}")
    rows = json.loads(files[0].read_text())
    if len(rows) != 40:
        raise RuntimeError(f"Expected 40 train results, got {len(rows)}")
    adapted = convert_results(rows)
    (OUT / f"{label}_ecdysis_results.json").write_text(
        json.dumps(adapted, indent=2, ensure_ascii=False)
    )
    score = sum(x["reward_info"]["reward"] for x in adapted["simulations"]) / 40
    print(f"[EVAL] {label}: {score:.3f} ({score*40:.0f}/40)", flush=True)
    return adapted


RESULT_CACHE = {}

def source_cache_key(source):
    return hashlib.sha256(source.encode("utf-8")).hexdigest()


def collector(loop_source):
    key = source_cache_key(loop_source)
    if key in RESULT_CACHE:
        print("[CACHE] Reusing results for identical harness source.", flush=True)
        return RESULT_CACHE[key]

    install_source(loop_source)
    result = evaluate_source(f"eval_{datetime.now().strftime('%H%M%S_%f')}")
    RESULT_CACHE[key] = result
    return result

client = LLMClient(
    model=MODEL,
    api_key=os.environ.get("DASHSCOPE_API_KEY", "local-vllm"),
    base_url=API_BASE,
    temperature=0.0,
    disable_reasoning=True,
)


def code_editor(current_source, specification, failures, groups):
    """Ask the coding agent for a complete replacement of run_task only."""
    group_summary = [
        {"pattern": str(k), "count": len(v)}
        for k, v in sorted(groups.items(), key=lambda kv: -len(kv[1]))
    ]
    messages = [
        {
            "role": "system",
            "content": (
                "You are a cautious Python coding agent improving a travel-booking "
                "tool-use agent from FDCR findings. Return JSON only with one field "
                "'source', containing a COMPLETE replacement for the supplied "
                "run_task function. Preserve its function signature and return schema. "
                "Use only existing imports, client API, TOOLS, execute_tool, fresh_state, "
                "and score. Do not edit evaluation/scoring, task data, tool definitions, "
                "tool semantics, expected answers, or IDs. Do not hardcode benchmark "
                "answers or task-specific identifiers. Preserve tool-call protocol and "
                "state isolation. Improve general decision quality using evidence from "
                "the FDCR specification. The code must be valid Python and self-contained. "
                "Do not add imports or helper functions outside run_task."
            ),
        },
        {
            "role": "user",
            "content": json.dumps({
                "current_run_task_source": current_source,
                "fdcr_specification": specification,
                "failure_pattern_summary": group_summary,
                "failed_trajectory_count": len(failures),
                "output_contract": (
                    "Return {\"source\": \"...complete Python function...\"}; "
                    "no markdown fences."
                ),
            }, ensure_ascii=False),
        },
    ]
    response = client.chat_json(messages, temperature=0.0)
    if not isinstance(response, dict) or not isinstance(response.get("source"), str):
        raise ValueError("Coding agent did not return JSON containing source")
    candidate = response["source"].strip()
    if candidate.startswith("```"):
        raise ValueError("Rejecting fenced code; expected raw Python source")
    ast.parse(candidate)
    if not candidate.startswith(START_MARKER):
        raise ValueError("Candidate does not preserve the required function signature")
    if "def main(" in candidate or "def score(" in candidate:
        raise ValueError("Candidate attempted to replace code outside run_task")
    if "execute_tool(" not in candidate or "score(task, used, final, trace, state)" not in candidate:
        raise ValueError("Candidate omitted required execution/scoring contract")
    if "client.chat.completions.create(" not in candidate:
        raise ValueError("Candidate omitted model inference call")
    print(f"[CODING AGENT] Candidate source: {len(candidate)} characters", flush=True)
    (OUT / f"candidate_{datetime.now().strftime('%H%M%S_%f')}.py").write_text(candidate)
    return candidate


def safe_editor(current_source, specification, failures, groups):
    try:
        candidate = code_editor(current_source, specification, failures, groups)
        # Verify replacement compiles in the real evaluator before full evaluation.
        candidate_full = INITIAL_SOURCE[:start] + candidate + INITIAL_SOURCE[end:]
        compile(candidate_full, str(SOURCE), "exec")

        # Reject nested function definitions inside the editable run_task.
        # The evaluator's helper functions must remain module-level.
        import ast
        candidate_tree = ast.parse(candidate_full)
        run_task_node = next(
            (node for node in candidate_tree.body
             if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
             and node.name == "run_task"),
            None,
        )
        if run_task_node is None:
            raise ValueError("Candidate has no module-level run_task")

        nested_helpers = [
            node.name for node in ast.walk(run_task_node)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node is not run_task_node
        ]
        if nested_helpers:
            raise ValueError(
                "Nested helper definitions are forbidden inside run_task: "
                + ", ".join(nested_helpers)
            )

        # Reject calls to undefined module-level helpers before evaluation.
        # run_task is the only editable function, so new helpers cannot be
        # introduced elsewhere in the evaluator source.
        module_functions = {
            node.name for node in candidate_tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
        # Imported functions and aliases are valid module-level dependencies too.
        for node in candidate_tree.body:
            if isinstance(node, ast.Import):
                module_functions.update(
                    alias.asname or alias.name.split(".")[0]
                    for alias in node.names
                )
            elif isinstance(node, ast.ImportFrom):
                module_functions.update(
                    alias.asname or alias.name
                    for alias in node.names
                    if alias.name != "*"
                )
        builtin_names = set(dir(__builtins__))
        local_functions = {
            node.name for node in ast.walk(run_task_node)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
        undefined_calls = sorted({
            node.func.id
            for node in ast.walk(run_task_node)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id not in module_functions
            and node.func.id not in builtin_names
            and node.func.id not in local_functions
        })
        if undefined_calls:
            raise ValueError(
                "Calls to undefined functions are forbidden: "
                + ", ".join(undefined_calls)
            )

        return candidate
    except Exception as exc:
        print(f"[CODING AGENT] Candidate rejected before evaluation: {exc}", flush=True)
        return current_source


def main():
    # Resume from the previously evaluated candidate (19/40); do not rerun it.
    recovered_run = PROJECT / "runs" / "travel_z2_20261018_160833"
    recovered_candidate = recovered_run / "candidate_161845_397315.py"
    recovered_results = (
        recovered_run / "eval_161845_405547_raw"
        / "travel_human_v1_20261018_161845_train" / "results.json"
    )
    if not recovered_candidate.is_file() or not recovered_results.is_file():
        raise RuntimeError("Recovered candidate/results missing; refusing to start a fresh run.")

    current_source = recovered_candidate.read_text()
    compile(current_source, str(recovered_candidate), "exec")
    (OUT / "original_run_task.py").write_text(ORIGINAL_LOOP)
    (OUT / "resumed_run_task.py").write_text(current_source)
    harness_path = OUT / "current_harness.json"
    harness_path.write_text(json.dumps(INITIAL_HARNESS, indent=2, ensure_ascii=False))

    baseline_rows = json.loads(recovered_results.read_text())
    if len(baseline_rows) != 40 or len({r.get("id") for r in baseline_rows}) != 40:
        raise RuntimeError("Recovered results must contain 40 unique training tasks.")
    initial_results = convert_results(baseline_rows)
    RESULT_CACHE[source_cache_key(current_source)] = initial_results
    initial_score = sum(s["reward_info"]["reward"] for s in initial_results["simulations"]) / 40
    if round(initial_score * 40) != 19:
        raise RuntimeError(f"Expected recovered score 19/40, got {initial_score*40:.1f}/40")
    print(f"[RESUME] Recovered candidate: {recovered_candidate}", flush=True)
    print(f"[RESUME] Reusing saved results: {recovered_results}", flush=True)
    print(f"[BASELINE] {initial_score:.3f} ({initial_score*40:.0f}/40)", flush=True)

    trainer = EcdysisTrainer(
        collector=collector,
        editor=safe_editor,
        review_client=client,
        scorer=lambda r: sum(s["reward_info"]["reward"] for s in r["simulations"]) / len(r["simulations"]),
        config=TrainingConfig(
            rounds=ROUNDS,
            failure_threshold=1.0,
            refinement_passes=2,
            scope="Improve the general travel tool-agent execution loop; do not change evaluator, tools, tasks, or scoring.",
            checkpoint_dir=OUT / "fdcr_checkpoints",
        ),
    )

    # EcdysisTrainer calls collector and editor in sequence. The collector installs
    # the tested source; this wrapper preserves each candidate and acceptance record.
    candidates = []
    def tracking_editor(current, spec, failures, groups):
        candidate = safe_editor(current, spec, failures, groups)
        candidates.append((current, candidate))
        return candidate

    trainer.editor = tracking_editor
    try:
        result = trainer.train(current_source)
        final_source = result.frozen_harness
        # If a candidate failed to improve, the trainer retains the prior source.
        install_source(final_source)
        (OUT / "final_run_task.py").write_text(final_source)
        history = [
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
            "run_id": RUN_ID,
            "environment": "travel",
            "method": "Z2_source_code_editing",
            "model": MODEL,
            "rounds": ROUNDS,
            "initial_train_score": initial_score,
            "final_train_score": result.final_score,
            "round_records": history,
            "candidate_files": sorted(p.name for p in OUT.glob("candidate_*.py")),
            "notes": [
                "The editable surface is evaluate.py's run_task function only.",
                "Scoring, task data, runtime/tools.py and state transitions were not intentionally edited.",
                "Candidates must parse, preserve the function signature and execution/scoring contract, and strictly improve training score to be retained.",
                "The travel-to-ECDYSIS result adapter derives reward_breakdown from evaluator failed_checks; it is not native reward decomposition.",
            ],
        }
        (OUT / "z2_summary.json").write_text(json.dumps(summary, indent=2))
        print("\n[Z2 SUMMARY]", json.dumps(summary, indent=2), flush=True)
    finally:
        # Always restore the original evaluator source after Z2.
        SOURCE.write_text(INITIAL_SOURCE)
        print(f"[RESTORE] Original evaluate.py restored. Artifacts: {OUT}", flush=True)


if __name__ == "__main__":
    main()
