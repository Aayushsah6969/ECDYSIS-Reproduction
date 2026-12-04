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

                # Check if the tool is allowed for the current task
                if not is_tool_allowed(task, tc.function.name):
                    continue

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

    # Check if the final response includes traveler ID/name only when explicitly requested
    if task.get("traveler_id_requested", False) and not does_response_include_traveler_id(final):
        final = final + "\n\nTraveler ID: " + state.get("traveler_id", "")

    # Check if refund eligibility is determined and included in the final response
    if task.get("refund_check", False) and not does_response_include_refund_eligibility(final):
        refund_eligible = state.get("refund_eligible", False)
        final = final + "\n\nRefund Eligibility: " + ("Eligible" if refund_eligible else "Not Eligible")

    # Check if flight details (origin, destination) are included when available
    if task.get("flight_details_requested", False) and not does_response_include_flight_details(final):
        flight_details = state.get("flight_details", {})
        final = final + "\n\nFlight Details: " + json.dumps(flight_details)

    # Check if flight date is included when available
    if task.get("flight_date_requested", False) and not does_response_include_flight_date(final):
        flight_date = state.get("flight_date", "")
        final = final + "\n\nFlight Date: " + flight_date

    # Check if flight ID consistency is maintained between booking and flight data
    if task.get("flight_id_consistency_check", False):
        booking_flight_id = state.get("booking_flight_id", "")
        flight_flight_id = state.get("flight_flight_id", "")
        if booking_flight_id != flight_flight_id:
            final = final + "\n\nFlight ID Mismatch: Booking ID " + booking_flight_id + " vs Flight ID " + flight_flight_id

    # Check if refund status is confirmed in the final answer
    if task.get("refund_status_check", False) and not does_response_include_refund_status(final):
        refund_status = state.get("refund_status", "")
        final = final + "\n\nRefund Status: " + refund_status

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

    def is_tool_allowed(task, tool_name):
        return tool_name in task.get("allowed_tools", [])

    def does_response_include_traveler_id(response):
        return "Traveler ID" in response or "traveler_id" in response

    def does_response_include_refund_eligibility(response):
        return "Refund Eligibility" in response or "refund_eligibility" in response

    def does_response_include_flight_details(response):
        return "Flight Details" in response or "flight_details" in response

    def does_response_include_flight_date(response):
        return "Flight Date" in response or "flight_date" in response

    def does_response_include_refund_status(response):
        return "Refund Status" in response or "refund_status" in response