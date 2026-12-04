import argparse
import copy
import json
import os
import shutil
import time
from pathlib import Path

from openai import OpenAI

from runtime.tools import TOOLS


ROOT = Path(__file__).parent
STATE_FILE = ROOT / "runtime" / "state.json"
INITIAL_STATE_FILE = ROOT / "runtime" / "state_initial.json"


# ---------------------------------------------------------------------
# Tool schemas exposed to the LLM
# ---------------------------------------------------------------------

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "get_customer",
            "description": "Look up a customer by customer ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_id": {"type": "string"}
                },
                "required": ["customer_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_order",
            "description": "Look up an order and its current state.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {"type": "string"}
                },
                "required": ["order_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_product",
            "description": "Look up a product by product ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "product_id": {"type": "string"}
                },
                "required": ["product_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_shipping_status",
            "description": "Look up the current shipping status of an order.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {"type": "string"}
                },
                "required": ["order_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "cancel_order",
            "description": "Cancel an order.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {"type": "string"}
                },
                "required": ["order_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "request_return",
            "description": "Request a return for an order.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {"type": "string"}
                },
                "required": ["order_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "issue_refund",
            "description": "Issue a refund for an order.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {"type": "string"}
                },
                "required": ["order_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "change_shipping_address",
            "description": "Change the shipping address of an order.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {"type": "string"},
                    "new_address": {"type": "string"}
                },
                "required": ["order_id", "new_address"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "replace_item",
            "description": "Request a replacement for an eligible order.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {"type": "string"}
                },
                "required": ["order_id"]
            }
        }
    }
]


# ---------------------------------------------------------------------
# State management
# ---------------------------------------------------------------------

def initialize_state():
    """
    Preserve an immutable clean copy of the initial state.
    Every task starts from exactly this state.
    """
    if not INITIAL_STATE_FILE.exists():
        shutil.copy2(STATE_FILE, INITIAL_STATE_FILE)

    shutil.copy2(INITIAL_STATE_FILE, STATE_FILE)


# ---------------------------------------------------------------------
# Harness
# ---------------------------------------------------------------------

def load_harness(path):
    data = json.loads(Path(path).read_text())

    return {
        "name": data["name"],
        "instruction": data["instruction"]
    }


# ---------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------

def score_task(task, trajectory, final_text):
    tool_calls = [
        item["tool"]
        for item in trajectory
        if item["type"] == "tool_call"
    ]

    required = set(task.get("required_tools", []))
    forbidden = set(task.get("forbidden_tools", []))

    missing_required = sorted(required - set(tool_calls))
    forbidden_used = sorted(forbidden & set(tool_calls))

    text = final_text.lower()

    keywords = task.get("success_keywords", [])
    keyword_match = any(
        keyword.lower() in text
        for keyword in keywords
    )

    success = (
        not missing_required
        and not forbidden_used
        and keyword_match
    )

    return {
        "reward": 1 if success else 0,
        "success": success,
        "required_tools": sorted(required),
        "missing_required_tools": missing_required,
        "forbidden_tools": sorted(forbidden),
        "forbidden_tools_used": forbidden_used,
        "success_keywords": keywords,
        "keyword_match": keyword_match
    }


# ---------------------------------------------------------------------
# One task
# ---------------------------------------------------------------------

def run_task(client, model, harness, task, max_steps=12):
    initialize_state()

    messages = [
        {
            "role": "system",
            "content": harness["instruction"]
        },
        {
            "role": "user",
            "content": task["user_input"]
        }
    ]

    trajectory = []

    for step in range(max_steps):
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            tools=TOOL_SCHEMAS,
            tool_choice="auto",
            temperature=0
        )

        message = response.choices[0].message

        assistant_record = {
            "type": "assistant",
            "content": message.content,
            "tool_calls": []
        }

        if message.tool_calls:
            for call in message.tool_calls:
                assistant_record["tool_calls"].append({
                    "id": call.id,
                    "name": call.function.name,
                    "arguments": call.function.arguments
                })

        trajectory.append(assistant_record)

        # Convert SDK message into API message format.
        assistant_message = {
            "role": "assistant",
            "content": message.content
        }

        if message.tool_calls:
            assistant_message["tool_calls"] = [
                {
                    "id": call.id,
                    "type": "function",
                    "function": {
                        "name": call.function.name,
                        "arguments": call.function.arguments
                    }
                }
                for call in message.tool_calls
            ]

        messages.append(assistant_message)

        # No tool call = final answer.
        if not message.tool_calls:
            final_text = message.content or ""

            result = score_task(
                task,
                trajectory,
                final_text
            )

            return {
                "task_id": task["id"],
                "category": task["category"],
                "user_input": task["user_input"],
                "reward": result["reward"],
                "steps": step + 1,
                "final_response": final_text,
                "trajectory": trajectory,
                "scoring": result
            }

        # Execute tool calls.
        for call in message.tool_calls:
            tool_name = call.function.name

            try:
                arguments = json.loads(call.function.arguments)
            except json.JSONDecodeError as exc:
                tool_result = {
                    "ok": False,
                    "error": "invalid_tool_arguments",
                    "details": str(exc)
                }

            else:
                if tool_name not in TOOLS:
                    tool_result = {
                        "ok": False,
                        "error": "unknown_tool"
                    }
                else:
                    try:
                        tool_result = TOOLS[tool_name](**arguments)
                    except Exception as exc:
                        tool_result = {
                            "ok": False,
                            "error": "tool_execution_error",
                            "details": str(exc)
                        }

            trajectory.append({
                "type": "tool_call",
                "tool": tool_name,
                "arguments": arguments if "arguments" in locals() else {},
                "result": tool_result
            })

            messages.append({
                "role": "tool",
                "tool_call_id": call.id,
                "content": json.dumps(
                    tool_result,
                    ensure_ascii=False
                )
            })

    final_text = ""
    result = score_task(
        task,
        trajectory,
        final_text
    )

    return {
        "task_id": task["id"],
        "category": task["category"],
        "user_input": task["user_input"],
        "reward": result["reward"],
        "steps": max_steps,
        "final_response": final_text,
        "trajectory": trajectory,
        "scoring": result,
        "termination_reason": "max_steps"
    }


# ---------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--split",
        choices=["train", "test"],
        required=True
    )

    parser.add_argument(
        "--harness",
        required=True
    )

    parser.add_argument(
        "--api-base",
        default="http://127.0.0.1:30001/v1"
    )

    parser.add_argument(
        "--model",
        default="./Qwen3-8B"
    )

    parser.add_argument(
        "--output-root",
        default="runs"
    )

    parser.add_argument(
        "--task-ids",
        nargs="+",
        default=None
    )

    args = parser.parse_args()

    tasks_path = ROOT / "tasks" / f"{args.split}.json"
    tasks = json.loads(tasks_path.read_text())

    if args.task_ids:
        requested = set(args.task_ids)
        tasks = [t for t in tasks if t["id"] in requested]

    harness = load_harness(ROOT / args.harness)

    client = OpenAI(
        base_url=args.api_base,
        api_key=os.environ.get("OPENAI_API_KEY", "dummy")
    )

    timestamp = time.strftime("%Y%m%d_%H%M%S")

    output_dir = (
        ROOT
        / args.output_root
        / f"{timestamp}_{args.split}_{Path(args.harness).stem}"
    )

    output_dir.mkdir(parents=True, exist_ok=True)

    results = []

    print(f"Split: {args.split}")
    print(f"Tasks: {len(tasks)}")
    print(f"Harness: {harness['name']}")
    print()

    for index, task in enumerate(tasks, start=1):
        print(
            f"[{index}/{len(tasks)}] "
            f"{task['id']} ..."
        )

        result = run_task(
            client=client,
            model=args.model,
            harness=harness,
            task=task
        )

        results.append(result)

        print(
            f"    reward={result['reward']} "
            f"steps={result['steps']}"
        )

    score = sum(r["reward"] for r in results)
    total = len(results)

    summary = {
        "split": args.split,
        "harness": harness,
        "model": args.model,
        "tasks": total,
        "successes": score,
        "success_rate": score / total if total else 0,
        "mean_steps": (
            sum(r["steps"] for r in results) / total
            if total else 0
        )
    }

    (output_dir / "results.json").write_text(
        json.dumps(results, indent=2, ensure_ascii=False)
    )

    (output_dir / "summary.json").write_text(
        json.dumps(summary, indent=2)
    )

    print()
    print("=" * 50)
    print(f"SUCCESS: {score}/{total}")
    print(f"RATE:    {score / total * 100:.2f}%")
    print(f"STEPS:   {summary['mean_steps']:.3f}")
    print(f"OUTPUT:  {output_dir}")
    print("=" * 50)


if __name__ == "__main__":
    main()
