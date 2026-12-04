"""Deterministic travel tools and state transitions."""
from datetime import date
TOOLS = [
 {"type":"function","function":{"name":"get_traveler","description":"Retrieve traveler details by traveler ID.","parameters":{"type":"object","properties":{"traveler_id":{"type":"string"}},"required":["traveler_id"]}}},
 {"type":"function","function":{"name":"get_booking","description":"Retrieve booking details by booking ID.","parameters":{"type":"object","properties":{"booking_id":{"type":"string"}},"required":["booking_id"]}}},
 {"type":"function","function":{"name":"search_flights","description":"Search available flights by origin, destination, and date.","parameters":{"type":"object","properties":{"origin":{"type":"string"},"destination":{"type":"string"},"date":{"type":"string"}},"required":["origin","destination","date"]}}},
 {"type":"function","function":{"name":"get_flight","description":"Retrieve flight details by flight ID.","parameters":{"type":"object","properties":{"flight_id":{"type":"string"}},"required":["flight_id"]}}},
 {"type":"function","function":{"name":"get_booking_status","description":"Get current booking status.","parameters":{"type":"object","properties":{"booking_id":{"type":"string"}},"required":["booking_id"]}}},
 {"type":"function","function":{"name":"cancel_booking","description":"Cancel a booking if it is eligible.","parameters":{"type":"object","properties":{"booking_id":{"type":"string"}},"required":["booking_id"]}}},
 {"type":"function","function":{"name":"change_booking_date","description":"Change a booking date if eligible.","parameters":{"type":"object","properties":{"booking_id":{"type":"string"},"new_date":{"type":"string"}},"required":["booking_id","new_date"]}}},
 {"type":"function","function":{"name":"request_refund","description":"Request a refund if the booking is refundable and paid.","parameters":{"type":"object","properties":{"booking_id":{"type":"string"}},"required":["booking_id"]}}},
 {"type":"function","function":{"name":"book_flight","description":"Book an available flight for a traveler.","parameters":{"type":"object","properties":{"traveler_id":{"type":"string"},"flight_id":{"type":"string"}},"required":["traveler_id","flight_id"]}}}]
def execute_tool(name,args,state):
    if name=="get_traveler":
        x=state["travelers"].get(args["traveler_id"]); return {"ok":x is not None,"traveler":x.copy() if x else None,"error":None if x else "traveler_not_found"}
    if name=="get_booking":
        x=state["bookings"].get(args["booking_id"]); return {"ok":x is not None,"booking":x.copy() if x else None,"error":None if x else "booking_not_found"}
    if name=="search_flights":
        xs=[x.copy() for x in state["flights"].values() if x["origin"]==args["origin"].upper() and x["destination"]==args["destination"].upper() and x["date"]==args["date"] and x["available"]]
        return {"ok":True,"flights":xs,"count":len(xs)}
    if name=="get_flight":
        x=state["flights"].get(args["flight_id"]); return {"ok":x is not None,"flight":x.copy() if x else None,"error":None if x else "flight_not_found"}
    if name=="get_booking_status":
        x=state["bookings"].get(args["booking_id"]); return {"ok":x is not None,"booking_id":args["booking_id"],"status":x["status"] if x else None,"error":None if x else "booking_not_found"}
    if name=="cancel_booking":
        x=state["bookings"].get(args["booking_id"])
        if not x: return {"ok":False,"error":"booking_not_found"}
        if not x["cancellable"] or x["status"]!="confirmed": return {"ok":False,"error":"booking_not_cancellable","status":x["status"]}
        x["status"]="cancelled"; x["cancellable"]=False; x["changeable"]=False
        return {"ok":True,"booking_id":x["booking_id"],"status":x["status"]}
    if name=="change_booking_date":
        x=state["bookings"].get(args["booking_id"])
        if not x: return {"ok":False,"error":"booking_not_found"}
        try: date.fromisoformat(args["new_date"])
        except ValueError: return {"ok":False,"error":"invalid_date_format"}
        if not x["changeable"] or x["status"]!="confirmed": return {"ok":False,"error":"booking_not_changeable","status":x["status"]}
        x["travel_date"]=args["new_date"]; return {"ok":True,"booking_id":x["booking_id"],"travel_date":args["new_date"]}
    if name=="request_refund":
        x=state["bookings"].get(args["booking_id"])
        if not x: return {"ok":False,"error":"booking_not_found"}
        if not x["refundable"] or not x["paid"]: return {"ok":False,"error":"refund_not_eligible"}
        x["status"]="refund_requested"; return {"ok":True,"booking_id":x["booking_id"],"status":x["status"]}
    if name=="book_flight":
        traveler=state["travelers"].get(args["traveler_id"]); flight=state["flights"].get(args["flight_id"])
        if not traveler: return {"ok":False,"error":"traveler_not_found"}
        if not flight: return {"ok":False,"error":"flight_not_found"}
        if not flight["available"]: return {"ok":False,"error":"flight_unavailable"}
        flight["available"]=False
        new_id=f"B{max(int(k[1:]) for k in state['bookings'])+100:03d}"
        b={"booking_id":new_id,"traveler_id":traveler["traveler_id"],"flight_id":flight["flight_id"],"status":"confirmed","paid":False,"cancellable":True,"changeable":True,"refundable":False}
        state["bookings"][new_id]=b; return {"ok":True,"booking":b.copy()}
    return {"ok":False,"error":"unknown_tool"}
