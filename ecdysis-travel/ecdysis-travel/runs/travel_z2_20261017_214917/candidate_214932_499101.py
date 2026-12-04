def run_task(client, harness, task, model, max_steps=10):
    state = fresh_state()
    msgs = [
        {"role": "system", "content": harness["instruction"]},
        {"role": "user", "content": task["user_input"]},
    ]
    used = []
    trace = []
    final = ""
    steps_taken = 0

    for step in range(max_steps):
        resp = client.chat.completions.create(
            model=model,
            messages=msgs,
            tools=TOOLS,
            tool_choice="auto",
            temperature=0,
        )
        m = resp.choices[0].message
        assistant = {"role": "assistant", "content": m.content or ""}
        steps_taken = step + 1

        if m.tool_calls:
            assistant["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,
                    },
                }
                for tc in m.tool_calls
            ]
            msgs.append(assistant)

            for tc in m.tool_calls:
                try:
                    args = json.loads(tc.function.arguments or "{}")
                    if not isinstance(args, dict):
                        args = {}
                except (json.JSONDecodeError, TypeError):
                    args = {}

                # Inspect current state before mutation
                current_state_snapshot = state.copy()

                result = execute_tool(tc.function.name, args, state)
                used.append(tc.function.name)
                trace.append({
                    "step": step + 1,
                    "tool": tc.function.name,
                    "arguments": args,
                    "result": result,
                    "pre_mutation_state": current_state_snapshot,
                })
                msgs.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(result),
                })
        else:
            final = m.content or ""
            break

    ok, details = score(task, used, final, trace, state)
    return {
        "id": task["id"],
        "category": task["category"],
        "reward": int(ok),
        "steps": steps_taken,
        "final_response": final,
        "used_tools": used,
        "trajectory": trace,
        "scoring": details,
        "expected": task["expected"],
        "final_state": state,
    }