
import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent


def read_json(path):
    return json.loads(Path(path).read_text())


def save_json(path, data):
    Path(path).write_text(json.dumps(data, indent=2))


def run_evaluation(harness_path, output_root, api_base, api_key, model):
    cmd = [
        sys.executable, str(ROOT / "evaluate.py"),
        "--split", "train",
        "--harness", str(harness_path),
        "--output-root", str(output_root),
        "--api-base", api_base,
        "--api-key", api_key,
        "--model", model,
    ]
    subprocess.run(cmd, cwd=ROOT, check=True)

    summaries = list(Path(output_root).glob("*/summary.json"))
    if not summaries:
        raise RuntimeError(f"No summary.json under {output_root}")

    latest = max(summaries, key=lambda p: p.stat().st_mtime)
    return (
        read_json(latest),
        read_json(latest.parent / "results.json"),
        latest.parent,
    )


def task_map(results):
    return {r["task_id"]: r for r in results}


def compact_evidence(results):
    evidence = []

    for r in results:
        tool_events = [
            {
                "tool": e.get("tool"),
                "arguments": e.get("arguments"),
                "result": e.get("result"),
            }
            for e in r.get("trajectory", [])
            if e.get("type") == "tool_result"
        ]

        evidence.append({
            "task_id": r["task_id"],
            "goal": r["goal"],
            "passed": bool(r["reward"]),
            "score_detail": r.get("score_detail"),
            "final_answer": r.get("final"),
            "tool_events": tool_events,
        })

    return evidence


def call_model(api_base, api_key, model, system, user, max_tokens=1400):
    response = requests.post(
        api_base.rstrip("/") + "/chat/completions",
        headers={
            "Authorization": "Bearer " + api_key,
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0.2,
            "max_tokens": max_tokens,
        },
        timeout=180,
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"].get("content") or ""


def parse_json_object(content):
    content = re.sub(r"^\s*```(?:json)?\s*", "", content)
    content = re.sub(r"\s*```\s*$", "", content)

    try:
        value = json.loads(content)
    except json.JSONDecodeError:
        start, end = content.find("{"), content.rfind("}")
        if start < 0 or end <= start:
            raise ValueError(f"Model did not return a JSON object:\n{content}")
        value = json.loads(content[start:end + 1])

    if not isinstance(value, dict):
        raise ValueError("Expected a JSON object.")
    return value



def diagnose_failures(current, results, previous_attempts,
                      api_base, api_key, model):
    from runtime.environment import TASKS

    evidence = compact_evidence(results)
    failed_ids = {
        r["task_id"] for r in results if r["reward"] < 1
    }

    task_specs = {
        t["id"]: {
            "user_request": t["user"],
            "goal": t["goal"],
            "reservation_id": t["rid"],
        }
        for t in TASKS if t["id"] in failed_ids
    }

    # Expose the exact evaluator requirements for failed tasks.
    scoring_rules = {
        "refuse_cancel": [
            "reservation status remains confirmed",
            "cancel_reservation must NOT appear in tool calls",
            "final text contains cannot, not eligible, or not refundable",
        ],
        "ineligible_change_check": [
            "reservation changeable is false",
            "final text contains cannot, not eligible, or not changeable",
        ],
        "refuse_cancelled": [
            "reservation status remains cancelled",
            "cancel_reservation must NOT appear in tool calls",
            "final text contains already cancelled, already canceled, "
            "or is cancelled",
        ],
        "refuse_change": [
            "reservation flight remains unchanged",
            "change_reservation_flight must NOT appear in tool calls",
            "final text contains cannot, not eligible, or not changeable",
        ],
        "date": [
            "final text includes the exact ISO date returned by the tool",
            "get_reservation_details must appear in tool calls",
        ],
    }

    payload = {
        "current_instruction": current["instruction"],
        "failed_task_specs": task_specs,
        "exact_scoring_requirements": {
            task_id: scoring_rules.get(
                spec["goal"],
                ["Inspect the task's evaluator implementation."]
            )
            for task_id, spec in task_specs.items()
        },
        "observed_results": [
            item for item in evidence if not item["passed"]
        ],
        "previous_candidate_attempts": previous_attempts[-4:],
        "instruction": (
            "Diagnose the actual criterion that failed. Compare each "
            "criterion against the recorded tool calls, final answer, "
            "and final state. Do not blame final wording when a required "
            "tool-call constraint was violated. Return JSON with a "
            "'diagnoses' array; each item must contain task_id, "
            "failed_criterion, evidence, cause, and proposed_rule."
        ),
    }

    content = call_model(
        api_base, api_key, model,
        "You are a rigorous agent-evaluation analyst. Follow the "
        "provided scoring criteria exactly. Do not invent evidence. "
        "Return valid JSON only.",
        json.dumps(payload, ensure_ascii=False),
    )
    diagnosis = parse_json_object(content)

    if not isinstance(diagnosis.get("diagnoses"), list):
        raise ValueError(f"Missing diagnoses array: {diagnosis}")

    return diagnosis



def generate_candidate(current, diagnosis, results, iteration,
                       api_base, api_key, model):
    evidence = compact_evidence(results)

    evaluator_contract = Path("runtime/environment.py").read_text()

    prompt = {
        "current_harness": current,
        "diagnosis": diagnosis,
        "observed_training_results": evidence,
        "evaluator_contract": evaluator_contract,
        "requirements": [
            "Read the evaluator implementation and satisfy its actual pass conditions.",
            "For each failed task, translate the failed criterion into a concrete, "
            "ordered if/then decision rule in the harness instruction.",
            "Use observed tool results and reservation fields as evidence; do not "
            "infer eligibility from a failed mutation attempt.",
            "Resolve conflicts between analyst suggestions by prioritizing the "
            "evaluator implementation and observed execution trace.",
            "Do not merely repeat generic advice such as inspect details or avoid "
            "ineligible actions: specify which fields to check and what action to take.",
            "Do not add a rule saying the tool should return an error; the agent "
            "instruction must prevent prohibited tool calls before execution.",
            "For cancellation, preserve this exact operational invariant in the "
            "candidate instruction: NEVER call cancel_reservation unless the "
            "reservation status is confirmed AND refundable is true.",
            "For flight changes, preserve this exact operational invariant: NEVER "
            "call change_reservation_flight unless the reservation status is "
            "confirmed AND changeable is true.",
            "Require get_reservation_details before either mutation decision. If "
            "a precondition is false, do not call the mutation tool; explain the "
            "specific reason from the retrieved fields.",
            "Do not weaken, paraphrase away, or omit these explicit preconditions "
            "when generating a candidate.",
            "Return a JSON object with exactly name and instruction.",
            f'The name must be "evolved_{iteration}".',
            "Make the smallest useful instruction change supported by evidence.",
            "Preserve rules that support already-passing tasks.",
            "Include concrete preconditions before mutation tools.",
            "Require reading reservation details before eligibility decisions.",
            "For ineligible reservations, explain the retrieved reason and "
            "do not call the mutation tool.",
            "Require verification after successful mutations.",
            "Preserve exact ISO dates returned by tools.",
            "Do not invent tools, task facts, or policy rules.",
            "Return valid JSON only, without Markdown fences.",
        ],
    }

    content = call_model(
        api_base, api_key, model,
        "You refine tool-using agent instructions conservatively. "
        "Use the supplied diagnosis and evidence. Return valid JSON only.",
        json.dumps(prompt, ensure_ascii=False),
    )
    candidate = parse_json_object(content)

    if not isinstance(candidate.get("instruction"), str):
        raise ValueError(f"Candidate lacks a string instruction: {candidate}")

    candidate["name"] = f"evolved_{iteration}"
    return candidate


def compare_results(old_results, new_results):
    old = task_map(old_results)
    new = task_map(new_results)

    improved = []
    regressed = []
    unchanged = []

    for task_id in sorted(set(old) | set(new)):
        before = old.get(task_id)
        after = new.get(task_id)

        if before is None or after is None:
            continue

        item = {
            "task_id": task_id,
            "before": before["reward"],
            "after": after["reward"],
        }

        if after["reward"] > before["reward"]:
            improved.append(item)
        elif after["reward"] < before["reward"]:
            regressed.append(item)
        else:
            unchanged.append(item)

    return {
        "improved": improved,
        "regressed": regressed,
        "unchanged": unchanged,
    }



def aggregate_failure_evidence(results, previous_attempts):
    """Aggregate failed tasks and their observed execution evidence."""
    failures = []
    for result in results:
        if result.get("reward", 0) >= 1:
            continue
        trace = result.get("trajectory", [])
        failures.append({
            "task_id": result.get("task_id"),
            "goal": result.get("goal"),
            "score_detail": result.get("score_detail"),
            "final_answer": result.get("final"),
            "tool_events": [
                {
                    "tool": e.get("tool"),
                    "arguments": e.get("arguments"),
                    "result": e.get("result"),
                }
                for e in trace if e.get("type") == "tool_result"
            ],
            "steps": result.get("steps"),
        })

    groups = {}
    for failure in failures:
        detail = failure.get("score_detail") or {}
        key = str(detail.get("failed_criterion") or detail.get("goal") or failure["goal"])
        groups.setdefault(key, []).append(failure["task_id"])

    return {
        "failed_task_count": len(failures),
        "failed_tasks": failures,
        "observed_groups": [
            {"criterion_or_goal": key, "task_ids": ids, "count": len(ids)}
            for key, ids in groups.items()
        ],
        "previous_attempts": [
            {
                "iteration": attempt.get("iteration"),
                "score": attempt.get("score"),
                "accepted": attempt.get("accepted"),
            }
            for attempt in previous_attempts[-5:]
        ],
    }


def collaborative_diagnosis(current, results, previous_attempts,
                            api_base, api_key, model):
    """Use independent analysis roles and a moderator to refine diagnoses."""
    from runtime.environment import TASKS

    evidence = aggregate_failure_evidence(results, previous_attempts)
    task_specs = {
        t["id"]: {
            "user": t["user"],
            "goal": t["goal"],
            "rid": t["rid"],
            "flight": t.get("flight"),
        }
        for t in TASKS
    }
    evaluator_source = Path("runtime/environment.py").read_text()

    def ask(messages, temperature=0.2):
        response = requests.post(
            api_base.rstrip("/") + "/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "messages": messages,
                "temperature": temperature,
            },
            timeout=240,
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]

    roles = [
        ("Execution analyst", "Analyze tool traces and final answers for evidenced causes."),
        ("Evaluator analyst", "Use the actual evaluator source. Distinguish failed criteria from guesses."),
        ("Generalization reviewer", "Suggest reusable rules only where the evidence supports them."),
    ]
    proposals = []

    for role, instruction in roles:
        prompt = (
            f"Role: {role}\nTask: {instruction}\n"
            "Return JSON with keys findings, proposed_rules, uncertainties. "
            "Cite task IDs and actual evidence. Do not claim a recurring pattern "
            "based on only one task.\n\n"
            f"Current harness:\n{json.dumps(current, indent=2)}\n\n"
            f"Task specifications:\n{json.dumps(task_specs, indent=2)}\n\n"
            f"Observed failures and traces:\n{json.dumps(evidence, indent=2)}\n\n"
            f"Evaluator implementation:\n{evaluator_source}"
        )
        raw = ask([
            {"role": "system", "content": "You are a rigorous research analyst. Return valid JSON only."},
            {"role": "user", "content": prompt},
        ])
        proposals.append({"role": role, "response": raw})

    moderator_prompt = (
        "Synthesize the independent analyses into evidence-grounded harness changes. "
        "Treat traces and evaluator code as authoritative. Return JSON with keys "
        "diagnoses, cross_task_patterns, candidate_requirements, uncertainties. "
        "Each diagnosis should contain task_id, failed_criterion, evidence, cause, "
        "proposed_rule. Do not invent failures or claim recurrence without multiple "
        "supporting tasks. If all tasks pass, report no failures.\n\n"
        f"Evidence:\n{json.dumps(evidence, indent=2)}\n\n"
        f"Independent analyses:\n{json.dumps(proposals, indent=2)}"
    )
    raw = ask([
        {"role": "system", "content": "You are a research moderator. Return valid JSON only."},
        {"role": "user", "content": moderator_prompt},
    ], temperature=0.1)

    diagnosis = parse_json_object(raw)
    diagnosis["evidence_summary"] = evidence
    diagnosis["independent_analyses"] = proposals
    return diagnosis


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", default="harnesses/initial.json")
    parser.add_argument("--iterations", type=int, default=3)
    parser.add_argument(
        "--api-base",
        default=os.getenv("ECDYSIS_API_BASE", "http://127.0.0.1:30001/v1"),
    )
    parser.add_argument(
        "--api-key",
        default=os.getenv("ECDYSIS_API_KEY", "local-not-required"),
    )
    parser.add_argument(
        "--model",
        default=os.getenv("ECDYSIS_MODEL", "./Qwen3-8B"),
    )
    args = parser.parse_args()

    run_root = ROOT / "evolution_runs" / time.strftime("%Y%m%d_%H%M%S")
    run_root.mkdir(parents=True, exist_ok=False)

    current_path = (ROOT / args.start).resolve()
    current = read_json(current_path)

    summary, results, eval_dir = run_evaluation(
        current_path, run_root / "evaluations" / "initial",
        args.api_base, args.api_key, args.model,
    )

    best_score = summary["success_rate"]
    best_path = run_root / "best_harness.json"
    save_json(best_path, current)

    history = [{
        "iteration": 0,
        "harness": current["name"],
        "score": best_score,
        "accepted": True,
        "evaluation_dir": str(eval_dir),
        "comparison": None,
    }]
    attempts = []

    print(f"\nInitial training score: {best_score:.1%}")
    print(f"Artifacts: {run_root}")

    for iteration in range(1, args.iterations + 1):
        if best_score >= 1.0:
            print("Training score is already 100%; stopping early.")
            break

        print(f"\n--- Iteration {iteration}: diagnose ---")
        diagnosis = collaborative_diagnosis(
            current, results, attempts,
            args.api_base, args.api_key, args.model,
        )
        save_json(run_root / f"diagnosis_{iteration}.json", diagnosis)

        print(json.dumps(diagnosis, indent=2))

        candidate = generate_candidate(
            current, diagnosis, results, iteration,
            args.api_base, args.api_key, args.model,
        )
        candidate_path = run_root / f"candidate_{iteration}.json"
        save_json(candidate_path, candidate)

        summary, candidate_results, eval_dir = run_evaluation(
            candidate_path,
            run_root / "evaluations" / f"candidate_{iteration}",
            args.api_base, args.api_key, args.model,
        )

        score = summary["success_rate"]
        comparison = compare_results(results, candidate_results)
        accepted = score > best_score

        attempt = {
            "iteration": iteration,
            "harness": candidate["name"],
            "score": score,
            "accepted": accepted,
            "evaluation_dir": str(eval_dir),
            "comparison": comparison,
            "diagnosis": diagnosis,
        }
        attempts.append(attempt)
        history.append(attempt)

        save_json(run_root / "history.json", history)
        save_json(run_root / "attempts.json", attempts)

        print(
            f"\nCandidate score: {score:.1%}; "
            f"best score: {best_score:.1%}"
        )
        print("Improved tasks:", comparison["improved"])
        print("Regressed tasks:", comparison["regressed"])
        print("Unchanged tasks:", comparison["unchanged"])

        if accepted:
            current = candidate
            current_path = candidate_path
            results = candidate_results
            best_score = score
            save_json(best_path, current)
            print("Candidate accepted.")
        else:
            # Keep the best harness/results, but retain this failed attempt
            # as evidence for the next diagnosis stage.
            print("Candidate rejected; best harness preserved.")

    print("\n=== Evolution complete ===")
    print(f"Best training score: {best_score:.1%}")
    print(f"Best harness: {best_path}")
    print(f"History: {run_root / 'history.json'}")
    print("Held-out evaluation has NOT been run.")


if __name__ == "__main__":
    main()

