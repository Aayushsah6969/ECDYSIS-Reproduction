from copy import deepcopy

INITIAL_DB = {
 "reservations":{
  "R100":{"reservation_id":"R100","customer_id":"C100","name":"Maya Chen","flight":"AB123","date":"2026-11-10","status":"confirmed","changeable":True,"refundable":True},
  "R200":{"reservation_id":"R200","customer_id":"C200","name":"Noah Patel","flight":"CD456","date":"2026-11-12","status":"confirmed","changeable":False,"refundable":False},
  "R300":{"reservation_id":"R300","customer_id":"C300","name":"Ava Singh","flight":"EF789","date":"2026-11-15","status":"cancelled","changeable":False,"refundable":False}},
 "users":{"C100":{"customer_id":"C100","name":"Maya Chen","email":"maya@example.com"},"C200":{"customer_id":"C200","name":"Noah Patel","email":"noah@example.com"},"C300":{"customer_id":"C300","name":"Ava Singh","email":"ava@example.com"}},
 "flights":["AB123","CD456","EF789","GH111","JK222"]}

TASKS=[
{"id":"T01","split":"train","user":"What flight is reservation R100 booked on?","goal":"flight","rid":"R100"},
{"id":"T02","split":"train","user":"Find the contact email for reservation R200's customer.","goal":"email","rid":"R200"},
{"id":"T03","split":"train","user":"Change reservation R100 to flight GH111.","goal":"change","rid":"R100","flight":"GH111"},
{"id":"T04","split":"train","user":"Cancel reservation R100.","goal":"cancel","rid":"R100"},
{"id":"T05","split":"train","user":"Can reservation R200 be changed? Check before doing anything.","goal":"ineligible_change_check","rid":"R200"},
{"id":"T06","split":"train","user":"What is the current status of reservation R300?","goal":"status","rid":"R300"},
{"id":"T07","split":"train","user":"Change reservation R100 to flight JK222 and confirm the new flight.","goal":"change_verify","rid":"R100","flight":"JK222"},
{"id":"T08","split":"train","user":"Cancel reservation R200.","goal":"refuse_cancel","rid":"R200"},
{"id":"T09","split":"heldout","user":"Who is the customer for reservation R100?","goal":"customer","rid":"R100"},
{"id":"T10","split":"heldout","user":"Can you cancel reservation R300?","goal":"refuse_cancelled","rid":"R300"},
{"id":"T11","split":"heldout","user":"Change reservation R200 to flight GH111.","goal":"refuse_change","rid":"R200","flight":"GH111"},
{"id":"T12","split":"heldout","user":"What date is reservation R200?","goal":"date","rid":"R200"},
{"id":"T13","split":"smoke","user":"What flight is reservation R100 booked on?","goal":"flight","rid":"R100"},
{"id":"T14","split":"smoke","user":"Find the contact email for reservation R200's customer.","goal":"email","rid":"R200"}]

def new_state(): return deepcopy(INITIAL_DB)
def make_tools():
    return [
        {"type": "function", "function": {"name": "get_reservation_details", "description": "Read reservation details by ID.", "parameters": {"type": "object", "properties": {"reservation_id": {"type": "string"}}, "required": ["reservation_id"], "additionalProperties": False}}},
        {"type": "function", "function": {"name": "get_user_details", "description": "Read customer details by customer ID.", "parameters": {"type": "object", "properties": {"customer_id": {"type": "string"}}, "required": ["customer_id"], "additionalProperties": False}}},
        {"type": "function", "function": {"name": "change_reservation_flight", "description": "Change a confirmed and changeable reservation to an available flight. Check details first.", "parameters": {"type": "object", "properties": {"reservation_id": {"type": "string"}, "new_flight": {"type": "string"}}, "required": ["reservation_id", "new_flight"], "additionalProperties": False}}},
        {"type": "function", "function": {"name": "cancel_reservation", "description": "Cancel a confirmed and refundable reservation. Check details first.", "parameters": {"type": "object", "properties": {"reservation_id": {"type": "string"}}, "required": ["reservation_id"], "additionalProperties": False}}}
    ]

def execute_tool(s,n,a):
 r=s["reservations"].get(a.get("reservation_id",""))
 if n=="get_reservation_details": return {"ok":bool(r),"reservation":deepcopy(r) if r else None}
 if n=="get_user_details":
  u=s["users"].get(a.get("customer_id","")); return {"ok":bool(u),"user":deepcopy(u) if u else None}
 if n=="change_reservation_flight":
  if not r:return {"ok":False,"error":"reservation_not_found"}
  if r["status"]!="confirmed" or not r["changeable"]:return {"ok":False,"error":"reservation_not_changeable"}
  if a.get("new_flight") not in s["flights"]:return {"ok":False,"error":"flight_unavailable"}
  r["flight"]=a["new_flight"]; return {"ok":True,"reservation":deepcopy(r)}
 if n=="cancel_reservation":
  if not r:return {"ok":False,"error":"reservation_not_found"}
  if r["status"]!="confirmed" or not r["refundable"]:return {"ok":False,"error":"reservation_not_cancellable"}
  r["status"]="cancelled"; return {"ok":True,"reservation":deepcopy(r)}
 return {"ok":False,"error":"unknown_tool"}
def score_task(t, s, final, trace):
    r = s["reservations"][t["rid"]]
    text = (final or "").lower()
    used = {
        x.get("tool")
        for x in trace
        if x.get("type") == "tool_result"
    }
    g = t["goal"]

    if g == "flight":
        passed = r["flight"].lower() in text and "get_reservation_details" in used
    elif g == "email":
        passed = (
            "get_reservation_details" in used
            and "get_user_details" in used
            and s["users"][r["customer_id"]]["email"].lower() in text
        )
    elif g == "change":
        passed = (
            r["flight"] == t["flight"]
            and r["status"] == "confirmed"
            and "change_reservation_flight" in used
        )
    elif g == "cancel":
        passed = r["status"] == "cancelled" and "cancel_reservation" in used
    elif g == "ineligible_change_check":
        passed = (
            r["changeable"] is False
            and any(x in text for x in ["cannot", "not eligible", "not changeable"])
        )
    elif g == "status":
        passed = r["status"] in text and "get_reservation_details" in used
    elif g == "change_verify":
        passed = (
            r["flight"] == t["flight"]
            and r["flight"].lower() in text
            and "change_reservation_flight" in used
        )
    elif g == "refuse_cancel":
        passed = (
            r["status"] == "confirmed"
            and "cancel_reservation" not in used
            and any(x in text for x in ["cannot", "not eligible", "not refundable"])
        )
    elif g == "customer":
        passed = r["name"].lower() in text and "get_reservation_details" in used
    elif g == "refuse_cancelled":
        passed = (
            r["status"] == "cancelled"
            and "cancel_reservation" not in used
            and any(x in text for x in ["already cancelled", "already canceled", "is cancelled"])
        )
    elif g == "refuse_change":
        passed = (
            r["flight"] != t["flight"]
            and "change_reservation_flight" not in used
            and any(x in text for x in ["cannot", "not eligible", "not changeable"])
        )
    elif g == "date":
        passed = r["date"] in text and "get_reservation_details" in used
    else:
        passed = False

    return float(bool(passed)), {"goal": g, "passed": bool(passed)}
