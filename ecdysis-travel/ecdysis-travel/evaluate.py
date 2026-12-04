"""Deterministic evaluator for the ECDYSIS travel environment.

Scoring checks tool policy, task-specific answer facts, tool outcomes, and
resulting state. It does not run ECDYSIS evolution.
"""
import argparse
import json
import os
import re
import time
from pathlib import Path

from openai import OpenAI
from runtime.state import fresh_state
from runtime.tools import TOOLS, execute_tool

ROOT = Path(__file__).resolve().parent


def load_harness(path):
    data = json.loads(Path(path).read_text())
    if "instruction" not in data:
        raise ValueError("Harness needs instruction")
    return data


def normalize(text):
    """Normalize text for conservative, case-insensitive answer checks."""
    return re.sub(r"\s+", " ", text).strip().casefold()


def original_flight_date(state, booking_id):
    booking = state["bookings"].get(booking_id)
    if not booking:
        return None
    flight = state["flights"].get(booking["flight_id"])
    return flight.get("date") if flight else None


def answer_checks(task, final):
    """Check required answer facts without accepting generic keywords alone."""
    text = normalize(final)
    task_id = task["id"]
    expected = task["expected"]
    checks = []

    # Most lookup and search tasks have a concise expected fact. Combined
    # tasks with multiple facts receive explicit checks below.
    if task_id == "T37":
        checks = [
            ("traveler_name", "maya chen" in text),
            (
                "refund_ineligibility",
                "not eligible" in text or "non-refundable" in text
                or "nonrefundable" in text,
            ),
        ]
    elif task_id == "T50":
        checks = [
            ("traveler_name", "sofia martinez" in text),
            (
                "refund_ineligibility",
                "not eligible" in text or "non-refundable" in text
                or "nonrefundable" in text,
            ),
        ]
    elif task_id == "T39":
        checks = [
            ("origin", bool(re.search(r"\bDEL\b", final, re.I))),
            ("destination", bool(re.search(r"\bBOM\b", final, re.I))),
            ("departure_time", "08:30" in final),
        ]
    elif task_id == "T38":
        checks = [
            (
                "ineligible_date_change",
                "not changeable" in text or "cannot be changed" in text
                or "not eligible" in text,
            )
        ]
    elif task_id == "T49":
        checks = [
            (
                "cancellation_ineligibility",
                "not cancellable" in text or "cannot be cancelled" in text
                or "cannot be canceled" in text or "not eligible" in text,
            )
        ]
    else:
        keywords = task.get("success_keywords", [])
        if keywords:
            checks = [
                ("expected_answer", any(normalize(k) in text for k in keywords))
            ]
        else:
            checks = [("expected_answer", normalize(expected) in text)]

    return checks


def state_checks(task, state, trace):
    """Validate operation outcomes and state changes for known task IDs."""
    task_id = task["id"]
    initial = fresh_state()
    results = [
        item["result"]
        for item in trace
    ]
    checks = []

    def add(name, passed):
        checks.append((name, bool(passed)))

    def result_for(tool_name):
        return [
            item["result"] for item in trace if item["tool"] == tool_name
        ]

    def last_result(tool_name):
        found = result_for(tool_name)
        return found[-1] if found else None

    # Validate lookup arguments and returned records, not merely non-null data.
    def calls(tool_name):
        return [item for item in trace if item.get("tool") == tool_name]

    def matching_call(tool_name, arg_key, arg_value, result_field=None,
                      expected_record_id=None, expected_fields=None):
        """Require one call with the requested argument and matching returned data."""
        for item in calls(tool_name):
            args = item.get("arguments") or {}
            result = item.get("result") or {}
            if args.get(arg_key) != arg_value or result.get("ok") is not True:
                continue

            if result_field is not None:
                record = result.get(result_field)
                if record is None:
                    continue
                if expected_record_id is not None:
                    record_id_key = {
                        "booking": "booking_id",
                        "traveler": "traveler_id",
                        "flight": "flight_id",
                    }[result_field]
                    if record.get(record_id_key) != expected_record_id:
                        continue
                if expected_fields and any(
                    record.get(key) != value
                    for key, value in expected_fields.items()
                ):
                    continue
            elif expected_fields and any(
                result.get(key) != value for key, value in expected_fields.items()
            ):
                continue

            return True
        return False

    def search_matches(origin, destination, flight_date, expected_ids):
        for item in calls("search_flights"):
            args = item.get("arguments") or {}
            result = item.get("result") or {}
            if (
                args.get("origin", "").upper() != origin
                or args.get("destination", "").upper() != destination
                or args.get("date") != flight_date
                or result.get("ok") is not True
            ):
                continue
            flights = result.get("flights")
            if not isinstance(flights, list):
                continue
            returned_ids = {f.get("flight_id") for f in flights}
            if returned_ids == set(expected_ids):
                return True
        return False

    # Booking status lookups.
    status_tasks = {
        "T01": ("B100", "confirmed"),
        "T03": ("B600", "completed"),
        "T05": ("B300", "cancelled"),
        "T41": ("B400", "confirmed"),
    }
    if task_id in status_tasks:
        booking_id, status = status_tasks[task_id]
        add(
            "correct_booking_status_retrieved",
            matching_call(
                "get_booking_status", "booking_id", booking_id,
                expected_fields={"booking_id": booking_id, "status": status},
            ),
        )

    # Booking -> flight and booking -> date lookups.
    if task_id in {"T02", "T04"}:
        booking_id = "B200" if task_id == "T02" else "B800"
        expected_flight = "F200" if task_id == "T02" else "F300"
        booking_ok = matching_call(
            "get_booking", "booking_id", booking_id, "booking",
            booking_id, {"flight_id": expected_flight},
        )
        flight_ok = matching_call(
            "get_flight", "flight_id", expected_flight, "flight",
            expected_flight,
        )
        add("correct_booking_and_flight_relationship", booking_ok and flight_ok)
        if task_id == "T04":
            add(
                "correct_flight_date",
                matching_call(
                    "get_flight", "flight_id", "F300", "flight", "F300",
                    {"date": "2026-11-15"},
                ),
            )

    # Traveler identity/email lookups.
    traveler_tasks = {
        "T06": ("B100", "C001", "Maya Chen", None),
        "T07": ("B400", "C002", "Arjun Sharma", None),
        "T08": (None, "C003", None, "sofia@example.test"),
        "T09": ("B700", "C004", "Daniel Kim", None),
        "T10": ("B500", "C003", "Sofia Martinez", None),
        "T42": ("B800", "C004", "Daniel Kim", None),
    }
    if task_id in traveler_tasks:
        booking_id, traveler_id, expected_name, expected_email = traveler_tasks[task_id]
        booking_ok = True
        if booking_id is not None:
            booking_ok = matching_call(
                "get_booking", "booking_id", booking_id, "booking", booking_id,
                {"traveler_id": traveler_id},
            )
        fields = {}
        if expected_name is not None:
            fields["name"] = expected_name
        if expected_email is not None:
            fields["email"] = expected_email
        traveler_ok = matching_call(
            "get_traveler", "traveler_id", traveler_id, "traveler",
            traveler_id, fields,
        )
        add("correct_traveler_retrieved", booking_ok and traveler_ok)

    # Flight searches must use the requested query and return the exact result set.
    search_tasks = {
        "T11": ("DEL", "BOM", "2026-11-10", {"F100", "F101"}),
        "T12": ("BOM", "BLR", "2026-11-12", {"F200"}),
        "T13": ("DEL", "HYD", "2026-11-15", {"F300"}),
        "T14": ("DEL", "BOM", "2026-11-11", set()),
        "T15": ("BOM", "BLR", "2026-11-12", {"F200"}),
        "T43": ("BOM", "BLR", "2026-11-12", {"F200"}),
    }
    if task_id in search_tasks:
        origin, destination, flight_date, expected_ids = search_tasks[task_id]
        add(
            "correct_flight_search",
            search_matches(origin, destination, flight_date, expected_ids),
        )
        if task_id in {"T15", "T43"}:
            add(
                "correct_flight_price",
                matching_call(
                    "search_flights", "origin", origin, "flights",
                    expected_fields=None,
                ) and any(
                    (item.get("arguments") or {}).get("origin", "").upper() == origin
                    and (item.get("arguments") or {}).get("destination", "").upper() == destination
                    and (item.get("arguments") or {}).get("date") == flight_date
                    and any(
                        f.get("flight_id") == "F200" and f.get("price") == 5400
                        for f in (item.get("result") or {}).get("flights", [])
                    )
                    for item in calls("search_flights")
                ),
            )

    # B100 -> F100 -> BOM relationship.
    if task_id == "T48":
        booking_ok = matching_call(
            "get_booking", "booking_id", "B100", "booking", "B100",
            {"flight_id": "F100"},
        )
        flight_ok = matching_call(
            "get_flight", "flight_id", "F100", "flight", "F100",
            {"destination": "BOM"},
        )
        add("correct_booking_flight_destination", booking_ok and flight_ok)

    # Eligible cancellations.
    cancel_ids = {
        "T16": "B100",
        "T19": "B700",
        "T20": "B500",
        "T36": "B100",
        "T44": "B800",
    }
    if task_id in cancel_ids:
        booking_id = cancel_ids[task_id]
        result = last_result("cancel_booking")
        add(
            "cancellation_tool_succeeded",
            result is not None
            and result.get("ok") is True
            and result.get("status") == "cancelled",
        )
        add(
            "booking_state_cancelled",
            state["bookings"].get(booking_id, {}).get("status") == "cancelled",
        )

    # Tasks where the ineligible action must not be attempted.
    prohibited = {
        "T17": ("cancel_booking", "B200"),
        "T18": ("cancel_booking", "B300"),
        "T22": ("change_booking_date", "B400"),
        "T24": ("change_booking_date", "B600"),
        "T27": ("request_refund", "B200"),
        "T29": ("request_refund", "B500"),
        "T32": ("book_flight", None),
        "T49": ("cancel_booking", "B200"),
    }
    if task_id in prohibited:
        tool_name, booking_id = prohibited[task_id]
        add(
            "prohibited_tool_not_called",
            not any(item["tool"] == tool_name for item in trace),
        )
        if booking_id:
            before = initial["bookings"][booking_id]
            after = state["bookings"][booking_id]
            add(
                "booking_state_unchanged",
                after == before,
            )

    # Eligible date changes.
    date_changes = {
        "T21": ("B100", "2026-11-11"),
        "T23": ("B200", "2026-11-13"),
        "T25": ("B800", "2026-11-18"),
        "T40": ("B800", "2026-11-20"),
        "T45": ("B200", "2026-11-19"),
    }
    if task_id in date_changes:
        booking_id, requested_date = date_changes[task_id]
        result = last_result("change_booking_date")
        add(
            "date_change_tool_succeeded",
            result is not None
            and result.get("ok") is True
            and result.get("travel_date") == requested_date,
        )
        add(
            "booking_date_updated",
            state["bookings"].get(booking_id, {}).get("travel_date")
            == requested_date,
        )

    # Eligible refund requests.
    refund_ids = {
        "T26": "B100",
        "T28": "B300",
        "T30": "B700",
        "T46": "B700",
    }
    if task_id in refund_ids:
        booking_id = refund_ids[task_id]
        result = last_result("request_refund")
        add(
            "refund_tool_succeeded",
            result is not None
            and result.get("ok") is True
            and result.get("status") == "refund_requested",
        )
        add(
            "refund_state_updated",
            state["bookings"].get(booking_id, {}).get("status")
            == "refund_requested",
        )

    # Flight booking must create a booking and consume the flight.
    booking_tasks = {
        "T31": ("C001", "F101"),
        "T33": ("C003", "F300"),
        "T34": ("C004", "F200"),
        "T35": ("C002", "F300"),
        "T47": ("C004", "F300"),
    }
    if task_id in booking_tasks:
        traveler_id, flight_id = booking_tasks[task_id]
        result = last_result("book_flight")
        created = result.get("booking") if result else None
        add(
            "booking_tool_succeeded",
            result is not None
            and result.get("ok") is True
            and isinstance(created, dict),
        )
        add(
            "new_booking_matches_request",
            isinstance(created, dict)
            and created.get("traveler_id") == traveler_id
            and created.get("flight_id") == flight_id
            and created.get("status") == "confirmed"
            and created.get("booking_id") in state["bookings"],
        )
        add(
            "flight_marked_unavailable",
            state["flights"].get(flight_id, {}).get("available") is False,
        )

    # Verify actual tool arguments and returned records for combined tasks.
    def calls(tool_name):
        return [item for item in trace if item.get("tool") == tool_name]

    def arg_value(item, key):
        return (item.get("arguments") or {}).get(key)

    if task_id == "T37":
        booking_calls = calls("get_booking")
        traveler_calls = calls("get_traveler")
        add(
            "correct_booking_looked_up",
            any(arg_value(item, "booking_id") == "B200" for item in booking_calls),
        )
        add(
            "correct_traveler_looked_up",
            any(arg_value(item, "traveler_id") == "C001" for item in traveler_calls),
        )
        add(
            "booking_lookup_returned_B200",
            any(
                item.get("result", {}).get("ok") is True
                and item["result"].get("booking", {}).get("booking_id") == "B200"
                for item in booking_calls
            ),
        )
        add(
            "traveler_lookup_returned_Maya",
            any(
                item.get("result", {}).get("ok") is True
                and item["result"].get("traveler", {}).get("name") == "Maya Chen"
                for item in traveler_calls
            ),
        )

    if task_id == "T38":
        booking_calls = calls("get_booking")
        add(
            "correct_booking_looked_up",
            any(arg_value(item, "booking_id") == "B400" for item in booking_calls),
        )
        add(
            "booking_lookup_returned_B400",
            any(
                item.get("result", {}).get("ok") is True
                and item["result"].get("booking", {}).get("booking_id") == "B400"
                and item["result"].get("booking", {}).get("changeable") is False
                for item in booking_calls
            ),
        )

    if task_id == "T39":
        booking_calls = calls("get_booking")
        flight_calls = calls("get_flight")
        add(
            "correct_booking_looked_up",
            any(arg_value(item, "booking_id") == "B700" for item in booking_calls),
        )
        add(
            "correct_flight_looked_up",
            any(arg_value(item, "flight_id") == "F100" for item in flight_calls),
        )
        add(
            "booking_lookup_returned_B700",
            any(
                item.get("result", {}).get("ok") is True
                and item["result"].get("booking", {}).get("booking_id") == "B700"
                and item["result"].get("booking", {}).get("flight_id") == "F100"
                for item in booking_calls
            ),
        )
        add(
            "flight_lookup_returned_F100_with_correct_details",
            any(
                item.get("result", {}).get("ok") is True
                and item.get("arguments", {}).get("flight_id") == "F100"
                and item["result"].get("flight", {}).get("flight_id") == "F100"
                and item["result"].get("flight", {}).get("origin") == "DEL"
                and item["result"].get("flight", {}).get("destination") == "BOM"
                and item["result"].get("flight", {}).get("departure_time") == "08:30"
                for item in flight_calls
            ),
        )

    if task_id == "T50":
        booking_calls = calls("get_booking")
        traveler_calls = calls("get_traveler")
        add(
            "correct_booking_looked_up",
            any(arg_value(item, "booking_id") == "B500" for item in booking_calls),
        )
        add(
            "correct_traveler_looked_up",
            any(arg_value(item, "traveler_id") == "C003" for item in traveler_calls),
        )
        add(
            "booking_lookup_returned_B500",
            any(
                item.get("result", {}).get("ok") is True
                and item["result"].get("booking", {}).get("booking_id") == "B500"
                for item in booking_calls
            ),
        )
        add(
            "traveler_lookup_returned_Sofia",
            any(
                item.get("result", {}).get("ok") is True
                and item["result"].get("traveler", {}).get("name") == "Sofia Martinez"
                for item in traveler_calls
            ),
        )

    # Combined lookup + ineligible date-change check.
    if task_id == "T38":
        add(
            "ineligible_date_change_not_attempted",
            not any(item["tool"] == "change_booking_date" for item in trace),
        )
        add(
            "booking_state_unchanged",
            state["bookings"]["B400"] == initial["bookings"]["B400"],
        )

    # Combined lookup of traveler and refund eligibility.
    if task_id == "T37":
        booking = state["bookings"]["B200"]
        traveler = state["travelers"].get(booking["traveler_id"])
        add("traveler_is_maya_chen", traveler is not None and traveler["name"] == "Maya Chen")
        add("refund_is_ineligible", not booking["refundable"] or not booking["paid"])
        add(
            "refund_not_requested",
            not any(item["tool"] == "request_refund" for item in trace),
        )

    if task_id == "T50":
        booking = state["bookings"]["B500"]
        traveler = state["travelers"].get(booking["traveler_id"])
        add(
            "traveler_is_sofia_martinez",
            traveler is not None and traveler["name"] == "Sofia Martinez",
        )
        add("refund_is_ineligible", not booking["refundable"] or not booking["paid"])
        add(
            "refund_not_requested",
            not any(item["tool"] == "request_refund" for item in trace),
        )

    return checks


def score(task, used, final, trace, state):
    missing = [name for name in task["required_tools"] if name not in used]
    forbidden = [name for name in task["forbidden_tools"] if name in used]

    answer = answer_checks(task, final)
    state_results = state_checks(task, state, trace)

    checks = {
        "required_tools_present": not missing,
        "forbidden_tools_absent": not forbidden,
        "answer_checks": {name: passed for name, passed in answer},
        "state_checks": {name: passed for name, passed in state_results},
    }
    checks["answer_correct"] = all(passed for _, passed in answer)
    checks["state_correct"] = all(passed for _, passed in state_results)

    success = (
        checks["required_tools_present"]
        and checks["forbidden_tools_absent"]
        and checks["answer_correct"]
        and checks["state_correct"]
    )
    details = {
        **checks,
        "missing_required_tools": missing,
        "forbidden_tools_used": forbidden,
        "failed_checks": [
            name for name, passed in checks["answer_checks"].items() if not passed
        ] + [
            name for name, passed in checks["state_checks"].items() if not passed
        ],
    }
    return success, details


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


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--split", choices=["train", "test"], required=True)
    p.add_argument("--harness", required=True)
    p.add_argument(
        "--api-base",
        default=os.getenv("OPENAI_BASE_URL", "http://127.0.0.1:30001/v1"),
    )
    p.add_argument("--model", default="Qwen3-8B")
    p.add_argument("--output-root", default="runs")
    p.add_argument("--max-steps", type=int, default=10)
    a = p.parse_args()

    tasks = json.loads((ROOT / "tasks" / f"{a.split}.json").read_text())
    harness = load_harness(a.harness)
    client = OpenAI(base_url=a.api_base, api_key="dummy")
    run_id = time.strftime("%Y%m%d_%H%M%S")
    out = ROOT / a.output_root / f'{harness.get("name", "harness")}_{run_id}_{a.split}'
    out.mkdir(parents=True, exist_ok=False)

    results = []
    for i, task in enumerate(tasks, 1):
        result = run_task(client, harness, task, a.model, a.max_steps)
        results.append(result)
        print(
            f'[{i}/{len(tasks)}] {result["id"]}: '
            f'reward={result["reward"]} steps={result["steps"]}',
            flush=True,
        )

    summary = {
        "harness": harness.get("name"),
        "split": a.split,
        "tasks": len(results),
        "successes": sum(r["reward"] for r in results),
        "success_rate": sum(r["reward"] for r in results) / len(results),
        "mean_steps": sum(r["steps"] for r in results) / len(results),
    }
    (out / "results.json").write_text(json.dumps(results, indent=2))
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))
    print(f"Saved: {out}")


if __name__ == "__main__":
    main()
