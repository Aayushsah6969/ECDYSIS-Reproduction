from runtime.state import fresh_state
from runtime.tools import execute_tool
def test_cancel_eligible():
 s=fresh_state(); r=execute_tool("cancel_booking",{"booking_id":"B100"},s); assert r["ok"] and s["bookings"]["B100"]["status"]=="cancelled"
def test_cancel_ineligible():
 s=fresh_state(); r=execute_tool("cancel_booking",{"booking_id":"B200"},s); assert not r["ok"] and r["error"]=="booking_not_cancellable"
def test_refund_unpaid_rejected():
 s=fresh_state(); r=execute_tool("request_refund",{"booking_id":"B500"},s); assert not r["ok"] and r["error"]=="refund_not_eligible"
def test_date_change_ineligible():
 s=fresh_state(); r=execute_tool("change_booking_date",{"booking_id":"B400","new_date":"2026-11-16"},s); assert not r["ok"] and r["error"]=="booking_not_changeable"
def test_unavailable_flight_rejected():
 s=fresh_state(); r=execute_tool("book_flight",{"traveler_id":"C002","flight_id":"F201"},s); assert not r["ok"] and r["error"]=="flight_unavailable"
def test_booking_consumes_flight():
 s=fresh_state(); r=execute_tool("book_flight",{"traveler_id":"C001","flight_id":"F101"},s); assert r["ok"] and not s["flights"]["F101"]["available"]
def test_unknown_booking():
 assert not execute_tool("get_booking",{"booking_id":"B999"},fresh_state())["ok"]
