from __future__ import annotations

import copy
import importlib.util
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

from openai import OpenAI

# ---- local project ----
ROOT = Path('/mnt/vaultb/Aayush_K_sah/ECDYSIS/ecdysis-ecommerce')
ECDYSIS_SRC = ROOT.parent / 'ecdysis' / 'src'
API_BASE = 'http://127.0.0.1:30001/v1'
MODEL = './Qwen3-8B'
ROUNDS = 3

if not ROOT.exists():
    raise SystemExit(f'Project root not found: {ROOT}')
if not (ROOT / 'evaluate.py').exists():
    raise SystemExit('evaluate.py not found')
if not ECDYSIS_SRC.exists():
    raise SystemExit(f'ECDYSIS source not found: {ECDYSIS_SRC}')

sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ECDYSIS_SRC))

import evaluate as base_eval
from ecdysis.evolution import collect_failed_trajectories, group_failures_by_pattern
from ecdysis.fdcr.review import run_harness_fdcr
from ecdysis.llm_client import LLMClient


BASE_HARNESS = ROOT / 'harnesses' / 'human_v1_source'
RUN_ROOT = ROOT / 'runs' / 'ecdysis_z_coding_agent'


# ---------------------------------------------------------------------------
# Source harness loading
# ---------------------------------------------------------------------------
def load_source_harness(harness_dir: Path):
    harness_dir = harness_dir.resolve()
    module_path = harness_dir / 'harness.py'
    if not module_path.exists():
        raise FileNotFoundError(module_path)

    module_name = f'_ecom_harness_{abs(hash(str(module_path)))}'
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f'Cannot load {module_path}')
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def evaluate_one_task(client: OpenAI, harness_dir: Path, task: dict, max_steps: int = 12):
    """Same evaluator/scoring contract as evaluate.py, plus source-harness hooks.

    The evaluator, task files, runtime tools, and reward calculation are imported from
    the existing evaluator. Only the harness source is new.
    """
    module = load_source_harness(harness_dir)
    base_eval.initialize_state()

    system_instruction = module.get_system_instruction()
    messages = [
        {'role': 'system', 'content': system_instruction},
        {'role': 'user', 'content': task['user_input']},
    ]
    trajectory = []
    tool_history = []

    for step in range(max_steps):
        extra = module.before_model_step(task, copy.deepcopy(messages), copy.deepcopy(tool_history))
        if extra:
            for msg in extra:
                if not isinstance(msg, dict) or 'role' not in msg or 'content' not in msg:
                    raise ValueError('before_model_step must return chat-message dicts')
                messages.append(msg)

        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=base_eval.TOOL_SCHEMAS,
            tool_choice='auto',
            temperature=0,
        )
        msg = response.choices[0].message

        assistant_record = {
            'type': 'assistant',
            'content': msg.content,
            'tool_calls': [],
        }
        assistant_api = {
            'role': 'assistant',
            'content': msg.content,
        }

        if msg.tool_calls:
            for tc in msg.tool_calls:
                assistant_record['tool_calls'].append({
                    'id': tc.id,
                    'name': tc.function.name,
                    'arguments': tc.function.arguments,
                })
            assistant_api['tool_calls'] = [
                {
                    'id': tc.id,
                    'type': 'function',
                    'function': {
                        'name': tc.function.name,
                        'arguments': tc.function.arguments,
                    },
                }
                for tc in msg.tool_calls
            ]
        trajectory.append(assistant_record)
        messages.append(assistant_api)

        if not msg.tool_calls:
            scoring = base_eval.score_task(task, trajectory, msg.content or '')
            return {
                'task_id': task['id'],
                'category': task['category'],
                'user_input': task['user_input'],
                'reward': scoring['reward'],
                'steps': step + 1,
                'final_response': msg.content or '',
                'trajectory': trajectory,
                'scoring': scoring,
            }

        for tc in msg.tool_calls:
            try:
                arguments = json.loads(tc.function.arguments or '{}')
            except json.JSONDecodeError:
                arguments = {}

            tool_name = tc.function.name
            if tool_name not in base_eval.TOOLS:
                result = {'error': 'unknown_tool', 'tool': tool_name}
            else:
                result = base_eval.TOOLS[tool_name](**arguments)

            record = {
                'type': 'tool_call',
                'tool': tool_name,
                'arguments': arguments,
                'result': result,
            }
            trajectory.append(record)
            tool_history.append(copy.deepcopy(record))

            messages.append({
                'role': 'tool',
                'tool_call_id': tc.id,
                'content': json.dumps(result, ensure_ascii=False),
            })

            extra = module.after_tool_result(
                task,
                tool_name,
                arguments,
                result,
                copy.deepcopy(tool_history),
            )
            if extra:
                for m in extra:
                    if not isinstance(m, dict) or 'role' not in m or 'content' not in m:
                        raise ValueError('after_tool_result must return chat-message dicts')
                    messages.append(m)

    scoring = base_eval.score_task(task, trajectory, '')
    return {
        'task_id': task['id'],
        'category': task['category'],
        'user_input': task['user_input'],
        'reward': 0,
        'steps': max_steps,
        'final_response': '',
        'trajectory': trajectory,
        'scoring': scoring,
        'termination_reason': 'max_steps',
    }


def evaluate_harness(
    harness_dir: Path,
    split: str = 'train',
    *,
    candidate: bool = False,
):
    tasks = json.loads((ROOT / 'tasks' / f'{split}.json').read_text())
    client = OpenAI(base_url=API_BASE, api_key='dummy')
    results = []

    for i, task in enumerate(tasks, 1):
        try:
            result = evaluate_one_task(client, harness_dir, task)
        except Exception as exc:
            if not candidate:
                raise

            error = {
                'task_id': task.get('id'),
                'error_type': type(exc).__name__,
                'error_message': str(exc),
            }

            print(
                f'[{i}/{len(tasks)}] {task["id"]}: '
                f'CANDIDATE INVALID — {type(exc).__name__}: {exc}',
                flush=True,
            )

            return {
                'split': split,
                'tasks': len(tasks),
                'successes': 0,
                'success_rate': 0.0,
                'mean_steps': None,
                'results': results,
                'candidate_invalid': True,
                'candidate_error': error,
            }

        results.append(result)

        print(
            f'[{i}/{len(tasks)}] {task["id"]}: '
            f'reward={result["reward"]} steps={result["steps"]}',
            flush=True,
        )

    successes = sum(r['reward'] for r in results)
    mean_steps = sum(r['steps'] for r in results) / len(results)

    return {
        'split': split,
        'tasks': len(results),
        'successes': successes,
        'success_rate': successes / len(results),
        'mean_steps': mean_steps,
        'results': results,
        'candidate_invalid': False,
    }


# ---------------------------------------------------------------------------
# ECDYSIS Format-A translation WITHOUT evaluator-internal leakage.
# ---------------------------------------------------------------------------
def trajectory_to_messages(trajectory):
    messages = []
    pending_tool_ids = []
    for item in trajectory:
        if item.get('type') == 'assistant':
            calls = item.get('tool_calls') or []
            pending_tool_ids = [c.get('id') for c in calls]
            msg = {'role': 'assistant', 'content': item.get('content')}
            if calls:
                msg['tool_calls'] = [
                    {
                        'id': c.get('id'),
                        'type': 'function',
                        'function': {
                            'name': c.get('name'),
                            'arguments': c.get('arguments', '{}'),
                        },
                    }
                    for c in calls
                ]
            messages.append(msg)
        elif item.get('type') == 'tool_call':
            # Match by tool name because the compact trajectory stores no explicit
            # tool-call id on the tool result record.
            tool_id = None
            if pending_tool_ids:
                tool_id = pending_tool_ids.pop(0)
            messages.append({
                'role': 'tool',
                'content': json.dumps(item.get('result'), ensure_ascii=False),
                'tool_call_id': tool_id or item.get('tool'),
            })
    return messages


def results_to_ecdysis(eval_bundle):
    tasks = json.loads((ROOT / 'tasks' / f"{eval_bundle['split']}.json").read_text())
    simulations = []
    for result in eval_bundle['results']:
        scoring = result['scoring']
        # Deliberately expose only benchmark-level reward components, not the
        # evaluator's internal required/forbidden/keyword diagnostics.
        simulations.append({
            'task_id': result['task_id'],
            'trial': 0,
            'reward_info': {
                'reward': float(result['reward']),
                'reward_breakdown': {'execution': float(result['reward'])},
            },
            'termination_reason': result.get('termination_reason') or (
                'success' if result['reward'] == 1 else 'task_failed'
            ),
            'messages': trajectory_to_messages(result['trajectory']),
            'info': {
                'category': result['category'],
                'user_input': result['user_input'],
                'steps': result['steps'],
                'final_response': result['final_response'],
            },
        })
    return {'tasks': tasks, 'simulations': simulations}


# ---------------------------------------------------------------------------
# Coding agent
# ---------------------------------------------------------------------------
CODER_SYSTEM = '''You are the coding agent in an ECDYSIS harness-evolution loop.

Your job is to modify ONLY the candidate harness source code. You are NOT solving the
customer-support tasks yourself and you must NOT modify the benchmark, task definitions,
runtime tools, evaluator, reward function, or held-out data.

Use the current harness source, the FDCR specification, and the observed failed training
trajectories to implement the smallest justified runtime-harness change that addresses
recurring failures while preserving previously successful behavior.

Rules:
1. No hardcoded task IDs (T01, T02, etc.).
2. No hardcoded held-out/test knowledge.
3. Do not weaken or change benchmark scoring.
4. Do not change tool implementations or tool schemas.
5. Prefer general workflow/dependency handling over keyword hacks.
6. Preserve the initial system instruction unless a change is clearly justified.
7. The harness may add runtime guidance via its hook functions.
8. Do NOT call benchmark/runtime tool functions directly from harness.py.
   In particular, do not introduce direct calls to functions such as
   get_order, get_customer, get_product, get_shipping_status, cancel_order,
   request_return, issue_refund, change_shipping_address, or replace_item.
   Those functions belong to the evaluator runtime, not the harness.
9. Do not introduce references to functions, variables, classes, or modules
   that are not already defined or imported by the candidate harness.
10. The harness should influence the model through its existing system
    instruction and before_model_step/after_tool_result hooks rather than
    executing benchmark operations itself.
11. The result must be valid Python and executable using the existing harness
    interface.

Return ONLY valid JSON with this schema:
{
  "files": {
    "harness.py": "<complete new file contents>"
  },
  "summary": "brief description of the implemented harness change"
}
'''


def build_coder_prompt(
    harness_dir: Path,
    fdcr_spec: dict,
    failures: list[dict],
    groups: dict,
):
    source = {}
    for p in sorted(harness_dir.rglob('*')):
        if p.is_file() and p.suffix == '.py':
            source[str(p.relative_to(harness_dir))] = p.read_text()

    # FDCR receives the complete failure data. The coding agent gets only
    # compact group metadata plus a few representative trajectories.
    compact_groups = {}

    for group_name, group_failures in groups.items():
        compact_groups[group_name] = {
            'count': len(group_failures),
            'task_ids': [
                f.get('task_id')
                for f in group_failures
                if isinstance(f, dict) and f.get('task_id')
            ],
            'categories': sorted({
                f.get('task', {}).get('category')
                for f in group_failures
                if isinstance(f, dict)
                and isinstance(f.get('task'), dict)
                and f.get('task', {}).get('category')
            }),
            'termination_reasons': sorted({
                f.get('termination_reason')
                for f in group_failures
                if isinstance(f, dict) and f.get('termination_reason')
            }),
        }

    evidence = []

    for failure in failures[:3]:
        compact = {
            'task_id': failure.get('task_id'),
            'termination_reason': failure.get('termination_reason'),
            'reward': failure.get('reward'),
            'task': failure.get('task'),
            'messages': failure.get('messages', [])[-4:],
        }
        evidence.append(compact)

    return {
        'current_harness_source': source,
        'fdcr_specification': fdcr_spec,
        'failure_groups': compact_groups,
        'failed_training_trajectories': evidence,
    }


def extract_json(text: str):
    text = text.strip()
    if text.startswith('```'):
        text = re.sub(r'^```(?:json)?\s*', '', text)
        text = re.sub(r'\s*```$', '', text)
    return json.loads(text)


def run_coding_agent(review_client: LLMClient, harness_dir: Path, fdcr_spec: dict,
                     failures: list[dict], groups: dict, out_dir: Path):
    payload = build_coder_prompt(harness_dir, fdcr_spec, failures, groups)
    user = json.dumps(payload, ensure_ascii=False, indent=2)
    messages = [
    {
        "role": "system",
        "content": CODER_SYSTEM,
    },
    {
        "role": "user",
        "content": user,
    },
    ]

    result = review_client.chat_json(
        messages,
        temperature=0.0,
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / 'coding_agent_input.json').write_text(user)
    (out_dir / 'coding_agent_output.json').write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return result


def validate_and_write_candidate(coder_result: dict, candidate_dir: Path):
    files = coder_result.get('files')
    if not isinstance(files, dict):
        raise ValueError('Coding agent output must contain a files object')
    candidate_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for rel, content in files.items():
        rel_path = Path(rel)
        if rel_path.is_absolute() or '..' in rel_path.parts:
            raise ValueError(f'Unsafe candidate path: {rel}')
        if rel != 'harness.py':
            raise ValueError(f'For this first Z2 run only harness.py may be changed; got {rel}')
        if not isinstance(content, str):
            raise ValueError(f'Content for {rel} must be a string')
        target = candidate_dir / rel_path
        target.write_text(content)
        written.append(rel)

    if 'harness.py' not in written:
        raise ValueError('Coding agent did not provide harness.py')

    try:
        compile(
            (candidate_dir / 'harness.py').read_text(),
            str(candidate_dir / 'harness.py'),
            'exec',
        )
    except Exception as exc:
        raise RuntimeError(
            f'Candidate harness compilation failed: '
            f'{type(exc).__name__}: {exc}'
        ) from exc


def preflight_candidate(candidate_dir: Path):
    """
    Cheap runtime validation for a generated harness.

    This deliberately does not execute benchmark tasks, mutate benchmark state,
    or call the model. It verifies that the generated harness can be imported
    and that its required hook interface is callable.
    """
    module = load_source_harness(candidate_dir)

    required_hooks = (
        'get_system_instruction',
        'before_model_step',
        'after_tool_result',
    )

    for name in required_hooks:
        fn = getattr(module, name, None)
        if not callable(fn):
            raise TypeError(
                f'Candidate harness must define callable {name}()'
            )

    # Exercise the hook functions with inert synthetic data. This catches
    # runtime errors such as undefined names introduced by the coding agent.
    dummy_task = {
        'id': '__preflight__',
        'category': '__preflight__',
        'user_input': '',
    }

    dummy_messages = [
        {'role': 'system', 'content': ''},
        {'role': 'user', 'content': ''},
    ]

    dummy_history = []

    instruction = module.get_system_instruction()
    if not isinstance(instruction, str):
        raise TypeError(
            'get_system_instruction() must return a string'
        )

    before = module.before_model_step(
        dummy_task,
        copy.deepcopy(dummy_messages),
        copy.deepcopy(dummy_history),
    )

    if before is not None and not isinstance(before, list):
        raise TypeError(
            'before_model_step() must return a list or None'
        )

    # Exercise after_tool_result across the benchmark tool names. The tool
    # results are inert and no actual benchmark tool is executed.
    for tool_name in base_eval.TOOLS:
        try:
            after = module.after_tool_result(
                dummy_task,
                tool_name,
                {},
                {'preflight': True},
                copy.deepcopy(dummy_history),
            )
        except Exception as exc:
            raise RuntimeError(
                f'after_tool_result() failed during preflight for '
                f'{tool_name}: {type(exc).__name__}: {exc}'
            ) from exc

        if after is not None and not isinstance(after, list):
            raise TypeError(
                f'after_tool_result() must return a list or None '
                f'for {tool_name}'
            )

    print('Candidate preflight PASSED.', flush=True)


def copy_harness(src: Path, dst: Path):
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)


def save_eval(bundle, path: Path):
    path.mkdir(parents=True, exist_ok=True)
    (path / 'summary.json').write_text(json.dumps({k: v for k, v in bundle.items() if k != 'results'}, indent=2))
    (path / 'results.json').write_text(json.dumps(bundle['results'], ensure_ascii=False, indent=2))


# ---------------------------------------------------------------------------
# Main evolution loop
# ---------------------------------------------------------------------------
def main():
    timestamp = time.strftime('%Y%m%d_%H%M%S')
    run_dir = RUN_ROOT / timestamp
    run_dir.mkdir(parents=True, exist_ok=True)

    current_dir = run_dir / 'current_harness'
    copy_harness(BASE_HARNESS, current_dir)

    review_client = LLMClient(
        model=MODEL,
        api_key='dummy',
        base_url=API_BASE,
        temperature=0.0,
        disable_reasoning=True,
    )

    history = []

    for round_idx in range(1, ROUNDS + 1):
        print(f'\n=== ECDYSIS-Z2 ROUND {round_idx}/{ROUNDS} ===', flush=True)
        round_dir = run_dir / f'round_{round_idx}'
        round_dir.mkdir(parents=True, exist_ok=True)

        baseline = evaluate_harness(current_dir, 'train')
        save_eval(baseline, round_dir / 'baseline')
        print(f'Baseline score: {baseline["successes"]}/{baseline["tasks"]} = {baseline["success_rate"]:.3f}', flush=True)

        ecdysis_results = results_to_ecdysis(baseline)
        failed = collect_failed_trajectories(ecdysis_results, failure_threshold=1.0)
        groups = group_failures_by_pattern(failed)
        (round_dir / 'failures.json').write_text(json.dumps(failed, ensure_ascii=False, indent=2))
        (round_dir / 'groups.json').write_text(json.dumps(groups, ensure_ascii=False, indent=2))

        # FDCR sees only benchmark execution evidence, not evaluator-internal scoring.
        fdcr = run_harness_fdcr(
        failed,
        groups,
        client=review_client,
        scope='e-commerce customer-support runtime harness; training tasks T01-T40',
        rounds=2,
        checkpoint_path=round_dir / "fdcr_checkpoint",
        )
        (round_dir / 'fdcr.json').write_text(json.dumps(fdcr, ensure_ascii=False, indent=2))

        coder_result = run_coding_agent(
            review_client,
            current_dir,
            fdcr['spec'],
            failed,
            groups,
            round_dir,
        )

        candidate_dir = round_dir / 'candidate_harness'

        try:
            validate_and_write_candidate(coder_result, candidate_dir)
            candidate_generation_error = None
        except Exception as exc:
            candidate_generation_error = {
                'error_type': type(exc).__name__,
                'error_message': str(exc),
            }
            print(
                f'Candidate generation/compile FAILED — '
                f'{type(exc).__name__}: {exc}',
                flush=True,
            )

        # Cheap validation before the expensive 40-task candidate evaluation.
        if candidate_generation_error is not None:
            candidate = {
                'split': 'train',
                'tasks': 40,
                'successes': 0,
                'success_rate': 0.0,
                'mean_steps': None,
                'results': [],
                'candidate_invalid': True,
                'candidate_error': candidate_generation_error,
            }
        else:
            try:
                preflight_candidate(candidate_dir)
                preflight_error = None
            except Exception as exc:
                preflight_error = {
                    'error_type': type(exc).__name__,
                    'error_message': str(exc),
                }
                print(
                    f'Candidate preflight FAILED — '
                    f'{type(exc).__name__}: {exc}',
                    flush=True,
                )

            if preflight_error is not None:
                candidate = {
                    'split': 'train',
                    'tasks': 40,
                    'successes': 0,
                    'success_rate': 0.0,
                    'mean_steps': None,
                    'results': [],
                    'candidate_invalid': True,
                    'candidate_error': preflight_error,
                }
            else:
                candidate = evaluate_harness(
                    candidate_dir,
                    'train',
                    candidate=True,
                )

        save_eval(candidate, round_dir / 'candidate')

        improved = (
            not candidate.get('candidate_invalid', False)
            and candidate['success_rate'] > baseline['success_rate']
        )
        acceptance = {
            'round': round_idx,
            'baseline_score': baseline['success_rate'],
            'candidate_score': candidate['success_rate'],
            'accepted': improved,
            'candidate_invalid': candidate.get('candidate_invalid', False),
            'candidate_error': candidate.get('candidate_error'),
            'strict_improvement_required': True,
            'coding_agent_summary': coder_result.get('summary', ''),
        }
        (round_dir / 'acceptance.json').write_text(json.dumps(acceptance, indent=2))

        if improved:
            current_dir = run_dir / f'accepted_harness_round_{round_idx}'
            copy_harness(candidate_dir, current_dir)
            print('Candidate ACCEPTED.', flush=True)
        else:
            print('Candidate REJECTED; retained previous harness.', flush=True)

        history.append(acceptance)

    final_dir = run_dir / 'final_harness'
    copy_harness(current_dir, final_dir)
    final_train = evaluate_harness(final_dir, 'train')
    save_eval(final_train, run_dir / 'final_train')

    manifest = {
        'method': 'ECDYSIS-Z2-coding-agent',
        'model': MODEL,
        'api_base': API_BASE,
        'rounds': ROUNDS,
        'initial_harness': str(BASE_HARNESS),
        'final_harness': str(final_dir),
        'final_train_successes': final_train['successes'],
        'final_train_tasks': final_train['tasks'],
        'final_train_success_rate': final_train['success_rate'],
        'history': history,
        'fdcr_evidence_policy': 'benchmark execution evidence only; evaluator-internal scoring diagnostics excluded',
    }
    (run_dir / 'manifest.json').write_text(json.dumps(manifest, indent=2))

    print('\n=== ECDYSIS-Z2 COMPLETE ===')
    print(f'Final training score: {final_train["successes"]}/{final_train["tasks"]} = {final_train["success_rate"]:.3f}')
    print(f'Run directory: {run_dir}')
    print(f'Final harness: {final_dir}')


if __name__ == '__main__':
    main()
