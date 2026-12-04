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

                # Pre-tool-call validation: Check if tool is allowed based on task context
                if not is_tool_allowed(tc.function.name, task):
                    print(f"Warning: Prohibited tool {tc.function.name} not allowed in this context.")
                    continue

                # Conditional check for get_booking before cancellation or modification
                if tc.function.name in ["cancel_booking", "change_booking_date"]:
                    if not state.get("booking_id") or state.get("booking_status") != "confirmed":
                        # If booking ID is not known or status is not confirmed, call get_booking
                        if "get_booking" not in used:
                            # Log a warning if get_booking is not called
                            print(f"Warning: get_booking not called before using {tc.function.name}.")
                            # Force call get_booking to ensure booking details are known
                            result = execute_tool("get_booking", {"booking_id": args.get("booking_id", "")}, state)
                            used.append("get_booking")
                            trace.append({
                                "step": step + 1,
                                "tool": "get_booking",
                                "arguments": {"booking_id": args.get("booking_id", "")},
                                "result": result,
                            })
                            msgs.append({
                                "role": "tool",
                                "tool_call_id": "get_booking_call_id",
                                "content": json.dumps(result),
                            })
                
                # Conditional tool usage policy for cancel_booking or change_booking_date
                if tc.function.name in ["cancel_booking", "change_booking_date"]:
                    if not state.get("booking_eligibility") or state.get("booking_eligibility") != "eligible":
                        # If booking is not eligible, log a warning but proceed
                        print(f"Warning: Booking is not eligible for {tc.function.name}.")
                
                result = execute_tool(tc.function.name, args, state)
                used.append(tc.function.name)
                trace.append({
                    "step": step + 1,
                    "tool": tc.function.name,
                    "arguments": args,
                    "result": result,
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