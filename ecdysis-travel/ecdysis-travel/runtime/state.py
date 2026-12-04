"""Deterministic fictional travel state."""
from copy import deepcopy
INITIAL_STATE = {
 "travelers": {
  "C001":{"traveler_id":"C001","name":"Maya Chen","email":"maya@example.test"},
  "C002":{"traveler_id":"C002","name":"Arjun Sharma","email":"arjun@example.test"},
  "C003":{"traveler_id":"C003","name":"Sofia Martinez","email":"sofia@example.test"},
  "C004":{"traveler_id":"C004","name":"Daniel Kim","email":"daniel@example.test"}},
 "flights": {
  "F100":{"flight_id":"F100","origin":"DEL","destination":"BOM","date":"2026-11-10","departure":"08:30","arrival":"10:45","price":6200,"available":True},
  "F101":{"flight_id":"F101","origin":"DEL","destination":"BOM","date":"2026-11-10","departure":"15:00","arrival":"17:15","price":7100,"available":True},
  "F200":{"flight_id":"F200","origin":"BOM","destination":"BLR","date":"2026-11-12","departure":"09:00","arrival":"10:40","price":5400,"available":True},
  "F201":{"flight_id":"F201","origin":"BOM","destination":"BLR","date":"2026-11-12","departure":"18:20","arrival":"20:00","price":4900,"available":False},
  "F300":{"flight_id":"F300","origin":"DEL","destination":"HYD","date":"2026-11-15","departure":"11:10","arrival":"13:20","price":5800,"available":True}},
 "bookings": {
  "B100":{"booking_id":"B100","traveler_id":"C001","flight_id":"F100","status":"confirmed","paid":True,"cancellable":True,"changeable":True,"refundable":True},
  "B200":{"booking_id":"B200","traveler_id":"C001","flight_id":"F200","status":"confirmed","paid":True,"cancellable":False,"changeable":True,"refundable":False},
  "B300":{"booking_id":"B300","traveler_id":"C002","flight_id":"F101","status":"cancelled","paid":True,"cancellable":False,"changeable":False,"refundable":True},
  "B400":{"booking_id":"B400","traveler_id":"C002","flight_id":"F300","status":"confirmed","paid":True,"cancellable":True,"changeable":False,"refundable":True},
  "B500":{"booking_id":"B500","traveler_id":"C003","flight_id":"F201","status":"confirmed","paid":False,"cancellable":True,"changeable":True,"refundable":False},
  "B600":{"booking_id":"B600","traveler_id":"C003","flight_id":"F200","status":"completed","paid":True,"cancellable":False,"changeable":False,"refundable":False},
  "B700":{"booking_id":"B700","traveler_id":"C004","flight_id":"F100","status":"confirmed","paid":True,"cancellable":True,"changeable":True,"refundable":True},
  "B800":{"booking_id":"B800","traveler_id":"C004","flight_id":"F300","status":"confirmed","paid":True,"cancellable":True,"changeable":True,"refundable":True}}
}
def fresh_state():
    return deepcopy(INITIAL_STATE)
