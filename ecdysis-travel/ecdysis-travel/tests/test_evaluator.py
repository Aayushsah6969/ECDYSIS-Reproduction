from evaluate import score
from runtime.state import fresh_state
from runtime.tools import execute_tool


def make_task(task_id, expected, required, forbidden, keywords):
    return {
        "id": task_id,
        "expected": expected,
        "required_tools": required,
        "forbidden_tools": forbidden,
        "success_keywords": keywords,
    }


def test_failed_cancellation_cannot_pass():
    state = fresh_state()
    result = execute_tool("cancel_booking", {"booking_id": "B200"}, state)
    trace = [{
        "tool": "cancel_booking",
        "arguments": {"booking_id": "B200"},
        "result": result,
    }]
    task = make_task("T16", "cancelled", ["cancel_booking"], [], ["cancelled"])

    ok, details = score(task, ["cancel_booking"], "Booking B200 was cancelled.", trace, state)

    assert not ok
    assert not details["state_checks"]["cancellation_tool_succeeded"]
    assert state["bookings"]["B200"]["status"] == "confirmed"


def test_successful_cancellation_passes_state_check():
    state = fresh_state()
    result = execute_tool("cancel_booking", {"booking_id": "B100"}, state)
    trace = [{
        "tool": "cancel_booking",
        "arguments": {"booking_id": "B100"},
        "result": result,
    }]
    task = make_task("T16", "cancelled", ["cancel_booking"], [], ["cancelled"])

    ok, details = score(task, ["cancel_booking"], "Booking B100 is now cancelled.", trace, state)

    assert ok
    assert details["state_checks"]["booking_state_cancelled"]


def test_t37_requires_both_name_and_refund_decision():
    state = fresh_state()
    task = make_task(
        "T37",
        "Maya Chen; refund not eligible",
        ["get_booking", "get_traveler"],
        ["request_refund"],
        ["Maya Chen", "not eligible"],
    )

    ok, details = score(
        task,
        ["get_booking", "get_traveler"],
        "Maya Chen owns B200.",
        [],
        state,
    )

    assert not ok
    assert not details["answer_checks"]["refund_ineligibility"]


def test_t37_correct_ground_truth_and_answer():
    state = fresh_state()
    task = make_task(
        "T37",
        "Maya Chen; refund not eligible",
        ["get_booking", "get_traveler"],
        ["request_refund"],
        ["Maya Chen", "not eligible"],
    )

    booking_result = execute_tool(
        "get_booking", {"booking_id": "B200"}, state
    )
    traveler_result = execute_tool(
        "get_traveler", {"traveler_id": "C001"}, state
    )
    trace = [
        {
            "step": 1,
            "tool": "get_booking",
            "arguments": {"booking_id": "B200"},
            "result": booking_result,
        },
        {
            "step": 2,
            "tool": "get_traveler",
            "arguments": {"traveler_id": "C001"},
            "result": traveler_result,
        },
    ]

    ok, details = score(
        task,
        ["get_booking", "get_traveler"],
        "B200 belongs to Maya Chen and is not eligible for a refund.",
        trace,
        state,
    )

    assert ok, details
    assert details["state_checks"]["traveler_is_maya_chen"]


def test_failed_date_change_cannot_pass():
    state = fresh_state()
    result = execute_tool(
        "change_booking_date",
        {"booking_id": "B400", "new_date": "2026-11-16"},
        state,
    )
    trace = [{
        "tool": "change_booking_date",
        "arguments": {"booking_id": "B400", "new_date": "2026-11-16"},
        "result": result,
    }]
    task = make_task(
        "T22",
        "not changeable",
        ["change_booking_date"],
        [],
        ["not changeable"],
    )

    ok, details = score(
        task,
        ["change_booking_date"],
        "Booking B400 was changed to 2026-11-16.",
        trace,
        state,
    )

    assert not ok
    assert state["bookings"]["B400"] == fresh_state()["bookings"]["B400"]


def test_wrong_traveler_cannot_pass_with_correct_answer_keyword():
    """A correct name in the answer cannot compensate for retrieving the wrong traveler."""
    state = fresh_state()

    # T06 asks who is associated with B100 (Maya Chen / C001).
    booking_result = execute_tool(
        "get_booking", {"booking_id": "B100"}, state
    )
    wrong_traveler_result = execute_tool(
        "get_traveler", {"traveler_id": "C002"}, state
    )
    trace = [
        {
            "tool": "get_booking",
            "arguments": {"booking_id": "B100"},
            "result": booking_result,
        },
        {
            "tool": "get_traveler",
            "arguments": {"traveler_id": "C002"},
            "result": wrong_traveler_result,
        },
    ]
    task = make_task(
        "T06", "Maya Chen",
        ["get_booking", "get_traveler"], [], ["Maya Chen"],
    )

    ok, details = score(
        task,
        ["get_booking", "get_traveler"],
        "The traveler is Maya Chen.",
        trace,
        state,
    )

    assert not ok
    assert not details["state_checks"]["correct_traveler_retrieved"]


def test_wrong_flight_search_query_cannot_pass_with_correct_flight_keyword():
    """Mentioning F200 must not pass if the search used the wrong date."""
    state = fresh_state()
    result = execute_tool(
        "search_flights",
        {
            "origin": "BOM",
            "destination": "BLR",
            "date": "2026-11-13",
        },
        state,
    )
    trace = [{
        "tool": "search_flights",
        "arguments": {
            "origin": "BOM",
            "destination": "BLR",
            "date": "2026-11-13",
        },
        "result": result,
    }]
    task = make_task(
        "T12", "F200",
        ["search_flights"], [], ["F200"],
    )

    ok, details = score(
        task,
        ["search_flights"],
        "F200 is available.",
        trace,
        state,
    )

    assert not ok
    assert not details["state_checks"]["correct_flight_search"]


def test_wrong_booking_flight_relationship_cannot_pass():
    """A booking linked to F200 must not be reported as linked to F100."""
    state = fresh_state()
    booking_result = execute_tool(
        "get_booking", {"booking_id": "B200"}, state
    )
    flight_result = execute_tool(
        "get_flight", {"flight_id": "F100"}, state
    )
    trace = [
        {
            "tool": "get_booking",
            "arguments": {"booking_id": "B200"},
            "result": booking_result,
        },
        {
            "tool": "get_flight",
            "arguments": {"flight_id": "F100"},
            "result": flight_result,
        },
    ]
    task = make_task(
        "T02", "F200",
        ["get_booking", "get_flight"], [], ["F200"],
    )

    ok, details = score(
        task,
        ["get_booking", "get_flight"],
        "The flight linked to B200 is F200.",
        trace,
        state,
    )

    assert not ok
    assert not details["state_checks"]["correct_booking_and_flight_relationship"]


def test_t38_requires_booking_record_to_confirm_not_changeable():
    state = fresh_state()
    booking_result = execute_tool(
        "get_booking", {"booking_id": "B400"}, state
    )

    # Simulate inconsistent tool evidence: correct ID, wrong eligibility.
    fabricated_result = {
        **booking_result,
        "booking": {
            **booking_result["booking"],
            "changeable": True,
        },
    }
    trace = [{
        "tool": "get_booking",
        "arguments": {"booking_id": "B400"},
        "result": fabricated_result,
    }]
    task = make_task(
        "T38", "not changeable",
        ["get_booking"], ["change_booking_date"], ["not changeable"],
    )

    ok, details = score(
        task,
        ["get_booking"],
        "B400 is not changeable, so I did not modify it.",
        trace,
        state,
    )

    assert not ok
    assert not details["state_checks"]["booking_lookup_returned_B400"]


def test_t39_requires_correct_returned_flight_details():
    state = fresh_state()
    booking_result = execute_tool(
        "get_booking", {"booking_id": "B700"}, state
    )
    flight_result = execute_tool(
        "get_flight", {"flight_id": "F100"}, state
    )

    # Preserve the expected ID but corrupt the returned route evidence.
    fabricated_flight_result = {
        **flight_result,
        "flight": {
            **flight_result["flight"],
            "destination": "BLR",
        },
    }
    trace = [
        {
            "tool": "get_booking",
            "arguments": {"booking_id": "B700"},
            "result": booking_result,
        },
        {
            "tool": "get_flight",
            "arguments": {"flight_id": "F100"},
            "result": fabricated_flight_result,
        },
    ]
    task = make_task(
        "T39", "DEL BOM 08:30",
        ["get_booking", "get_flight"], [], ["DEL"],
    )

    ok, details = score(
        task,
        ["get_booking", "get_flight"],
        "The flight departs DEL at 08:30 and arrives in BOM.",
        trace,
        state,
    )

    assert not ok
    assert not details["state_checks"][
        "flight_lookup_returned_F100_with_correct_details"
    ]
