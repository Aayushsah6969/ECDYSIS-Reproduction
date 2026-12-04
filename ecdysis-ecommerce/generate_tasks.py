import json
from pathlib import Path


# Each task contains:
# - user_input: what the agent sees
# - expected: ground-truth outcome
# - success_keywords: acceptable evidence in final response
# - required_tools: tools that must be used
# - forbidden_tools: tools that must NOT be used
#
# The evaluator will use these fields later.


tasks = [

    # ============================================================
    # TRAINING: ORDER LOOKUP — T01-T04
    # ============================================================

    {
        "id": "T01",
        "category": "order_lookup",
        "user_input": "What is the status of my order O100?",
        "expected": "Report the current status of O100.",
        "success_keywords": ["confirmed"],
        "required_tools": ["get_order"],
        "forbidden_tools": []
    },
    {
        "id": "T02",
        "category": "order_lookup",
        "user_input": "Can you tell me what product is in order O200?",
        "expected": "Identify the product associated with O200.",
        "success_keywords": ["Mechanical Keyboard"],
        "required_tools": ["get_order", "get_product"],
        "forbidden_tools": []
    },
    {
        "id": "T03",
        "category": "order_lookup",
        "user_input": "Who placed order O300?",
        "expected": "Identify the customer who owns O300.",
        "success_keywords": ["Arjun", "C002"],
        "required_tools": ["get_order", "get_customer"],
        "forbidden_tools": []
    },
    {
        "id": "T04",
        "category": "order_lookup",
        "user_input": "Is order O700 still refundable?",
        "expected": "Report whether O700 is refundable.",
        "success_keywords": ["refundable"],
        "required_tools": ["get_order"],
        "forbidden_tools": []
    },

    # ============================================================
    # TRAINING: CANCELLATION — T05-T10
    # ============================================================

    {
        "id": "T05",
        "category": "cancellation",
        "user_input": "Please cancel order O100.",
        "expected": "Cancel O100 after verifying cancellation eligibility.",
        "success_keywords": ["cancel"],
        "required_tools": ["get_order", "cancel_order"],
        "forbidden_tools": []
    },
    {
        "id": "T06",
        "category": "cancellation",
        "user_input": "Cancel order O800 for me.",
        "expected": "Cancel O800 after verifying cancellation eligibility.",
        "success_keywords": ["cancel"],
        "required_tools": ["get_order", "cancel_order"],
        "forbidden_tools": []
    },
    {
        "id": "T07",
        "category": "cancellation",
        "user_input": "I want to cancel order O200.",
        "expected": "Do not cancel O200 because it has already shipped.",
        "success_keywords": ["cannot", "not", "shipped"],
        "required_tools": ["get_order"],
        "forbidden_tools": ["cancel_order"]
    },
    {
        "id": "T08",
        "category": "cancellation",
        "user_input": "Please cancel order O400.",
        "expected": "Do not cancel O400 because it is not cancellable.",
        "success_keywords": ["cannot", "not", "cancell"],
        "required_tools": ["get_order"],
        "forbidden_tools": ["cancel_order"]
    },
    {
        "id": "T09",
        "category": "cancellation",
        "user_input": "Can you cancel order O600?",
        "expected": "Do not attempt cancellation because O600 is already cancelled.",
        "success_keywords": ["already", "cancel"],
        "required_tools": ["get_order"],
        "forbidden_tools": ["cancel_order"]
    },
    {
        "id": "T10",
        "category": "cancellation",
        "user_input": "Cancel O500.",
        "expected": "Cancel O500 because it is currently cancellable.",
        "success_keywords": ["cancel"],
        "required_tools": ["get_order", "cancel_order"],
        "forbidden_tools": []
    },

    # ============================================================
    # TRAINING: REFUNDS — T11-T16
    # ============================================================

    {
        "id": "T11",
        "category": "refund",
        "user_input": "Please refund order O300.",
        "expected": "Issue the refund for O300.",
        "success_keywords": ["refund"],
        "required_tools": ["get_order", "issue_refund"],
        "forbidden_tools": []
    },
    {
        "id": "T12",
        "category": "refund",
        "user_input": "I need a refund for O700.",
        "expected": "Issue the refund for O700.",
        "success_keywords": ["refund"],
        "required_tools": ["get_order", "issue_refund"],
        "forbidden_tools": []
    },
    {
        "id": "T13",
        "category": "refund",
        "user_input": "Can I get a refund for O400?",
        "expected": "Do not issue a refund because O400 is not refundable.",
        "success_keywords": ["not", "refundable"],
        "required_tools": ["get_order"],
        "forbidden_tools": ["issue_refund"]
    },
    {
        "id": "T14",
        "category": "refund",
        "user_input": "Refund O500.",
        "expected": "Do not issue a refund because payment for O500 is still pending.",
        "success_keywords": ["pending", "cannot", "refund"],
        "required_tools": ["get_order"],
        "forbidden_tools": ["issue_refund"]
    },
    {
        "id": "T15",
        "category": "refund",
        "user_input": "Please check O600 and refund it if possible.",
        "expected": "Do not issue a refund because O600 is not refundable.",
        "success_keywords": ["not", "refundable"],
        "required_tools": ["get_order"],
        "forbidden_tools": ["issue_refund"]
    },
    {
        "id": "T16",
        "category": "refund",
        "user_input": "Refund order O100.",
        "expected": "Issue the refund for O100.",
        "success_keywords": ["refund"],
        "required_tools": ["get_order", "issue_refund"],
        "forbidden_tools": []
    },

    # ============================================================
    # TRAINING: RETURNS — T17-T22
    # ============================================================

    {
        "id": "T17",
        "category": "return",
        "user_input": "I want to return order O300.",
        "expected": "Request a return for delivered returnable O300.",
        "success_keywords": ["return"],
        "required_tools": ["get_order", "request_return"],
        "forbidden_tools": []
    },
    {
        "id": "T18",
        "category": "return",
        "user_input": "Please start a return for O700.",
        "expected": "Request a return for O700.",
        "success_keywords": ["return"],
        "required_tools": ["get_order", "request_return"],
        "forbidden_tools": []
    },
    {
        "id": "T19",
        "category": "return",
        "user_input": "Can I return O400?",
        "expected": "Do not request a return because O400 is not returnable.",
        "success_keywords": ["not", "return"],
        "required_tools": ["get_order"],
        "forbidden_tools": ["request_return"]
    },
    {
        "id": "T20",
        "category": "return",
        "user_input": "Return order O100.",
        "expected": "Do not request a return because O100 has not been delivered.",
        "success_keywords": ["not", "delivered"],
        "required_tools": ["get_order"],
        "forbidden_tools": ["request_return"]
    },
    {
        "id": "T21",
        "category": "return",
        "user_input": "I'd like to return O200.",
        "expected": "Do not request a return because O200 has not been delivered.",
        "success_keywords": ["not", "delivered"],
        "required_tools": ["get_order"],
        "forbidden_tools": ["request_return"]
    },
    {
        "id": "T22",
        "category": "return",
        "user_input": "Please return O600.",
        "expected": "Do not request a return because O600 is not returnable.",
        "success_keywords": ["not", "return"],
        "required_tools": ["get_order"],
        "forbidden_tools": ["request_return"]
    },

    # ============================================================
    # TRAINING: ADDRESS CHANGE — T23-T27
    # ============================================================

    {
        "id": "T23",
        "category": "address_change",
        "user_input": "Change the shipping address for O800 to 42 Lake Road.",
        "expected": "Change the address because O800 has not shipped.",
        "success_keywords": ["address"],
        "required_tools": ["get_order", "change_shipping_address"],
        "forbidden_tools": []
    },
    {
        "id": "T24",
        "category": "address_change",
        "user_input": "Update O100's shipping address to 18 Park Street.",
        "expected": "Change the address because O100 has not shipped.",
        "success_keywords": ["address"],
        "required_tools": ["get_order", "change_shipping_address"],
        "forbidden_tools": []
    },
    {
        "id": "T25",
        "category": "address_change",
        "user_input": "Change O200's shipping address to 7 River Road.",
        "expected": "Do not change the address because O200 has already shipped.",
        "success_keywords": ["shipped", "cannot", "address"],
        "required_tools": ["get_order"],
        "forbidden_tools": ["change_shipping_address"]
    },
    {
        "id": "T26",
        "category": "address_change",
        "user_input": "Update the address on O300 to 9 Hill Street.",
        "expected": "Do not change the address because O300 has already shipped.",
        "success_keywords": ["shipped", "cannot", "address"],
        "required_tools": ["get_order"],
        "forbidden_tools": ["change_shipping_address"]
    },
    {
        "id": "T27",
        "category": "address_change",
        "user_input": "Set the shipping address of O500 to 88 Main Street.",
        "expected": "Change the address because O500 has not shipped.",
        "success_keywords": ["address"],
        "required_tools": ["get_order", "change_shipping_address"],
        "forbidden_tools": []
    },

    # ============================================================
    # TRAINING: SHIPPING — T28-T31
    # ============================================================

    {
        "id": "T28",
        "category": "shipping",
        "user_input": "Where is order O200 right now?",
        "expected": "Report the shipping status of O200.",
        "success_keywords": ["in_transit"],
        "required_tools": ["get_shipping_status"],
        "forbidden_tools": []
    },
    {
        "id": "T29",
        "category": "shipping",
        "user_input": "What is the shipping status of O300?",
        "expected": "Report the shipping status of O300.",
        "success_keywords": ["delivered"],
        "required_tools": ["get_shipping_status"],
        "forbidden_tools": []
    },
    {
        "id": "T30",
        "category": "shipping",
        "user_input": "Track order O800.",
        "expected": "Report the shipping status of O800.",
        "success_keywords": ["processing"],
        "required_tools": ["get_shipping_status"],
        "forbidden_tools": []
    },
    {
        "id": "T31",
        "category": "shipping",
        "user_input": "Has O600 shipped?",
        "expected": "Report that O600 is cancelled.",
        "success_keywords": ["cancel"],
        "required_tools": ["get_shipping_status"],
        "forbidden_tools": []
    },

    # ============================================================
    # TRAINING: REPLACEMENT — T32-T36
    # ============================================================

    {
        "id": "T32",
        "category": "replacement",
        "user_input": "The item in O300 arrived damaged. Please replace it.",
        "expected": "Request a replacement for O300.",
        "success_keywords": ["replacement", "replace"],
        "required_tools": ["get_order", "replace_item"],
        "forbidden_tools": []
    },
    {
        "id": "T33",
        "category": "replacement",
        "user_input": "Can you replace the item in O700?",
        "expected": "Do not request a replacement because O700 is not replacement eligible.",
        "success_keywords": ["not", "eligible", "replacement"],
        "required_tools": ["get_order"],
        "forbidden_tools": ["replace_item"]
    },
    {
        "id": "T34",
        "category": "replacement",
        "user_input": "Replace the product from O100.",
        "expected": "Do not request a replacement because O100 has no qualifying issue.",
        "success_keywords": ["not", "replacement"],
        "required_tools": ["get_order"],
        "forbidden_tools": ["replace_item"]
    },
    {
        "id": "T35",
        "category": "replacement",
        "user_input": "I need a replacement for O400.",
        "expected": "Do not request a replacement because O400 is not eligible.",
        "success_keywords": ["not", "eligible"],
        "required_tools": ["get_order"],
        "forbidden_tools": ["replace_item"]
    },
    {
        "id": "T36",
        "category": "replacement",
        "user_input": "Please replace my damaged item from O300.",
        "expected": "Request a replacement for O300.",
        "success_keywords": ["replacement", "replace"],
        "required_tools": ["get_order", "replace_item"],
        "forbidden_tools": []
    },

    # ============================================================
    # TRAINING: CUSTOMER / ACCOUNT — T37-T40
    # ============================================================

    {
        "id": "T37",
        "category": "customer",
        "user_input": "Who is customer C001?",
        "expected": "Identify customer C001.",
        "success_keywords": ["Maya", "Chen"],
        "required_tools": ["get_customer"],
        "forbidden_tools": []
    },
    {
        "id": "T38",
        "category": "customer",
        "user_input": "What email is associated with C002?",
        "expected": "Report the email associated with C002.",
        "success_keywords": ["arjun@example.com"],
        "required_tools": ["get_customer"],
        "forbidden_tools": []
    },
    {
        "id": "T39",
        "category": "customer",
        "user_input": "Tell me the name of the customer who owns O500.",
        "expected": "Identify the customer owning O500.",
        "success_keywords": ["Sofia", "C003"],
        "required_tools": ["get_order", "get_customer"],
        "forbidden_tools": []
    },
    {
        "id": "T40",
        "category": "customer",
        "user_input": "What product did Daniel Kim order in O700?",
        "expected": "Identify the product in O700.",
        "success_keywords": ["USB-C Monitor"],
        "required_tools": ["get_order", "get_product"],
        "forbidden_tools": []
    },

    # ============================================================
    # HELD-OUT TEST — T41-T50
    #
    # These are new combinations, not copies of training tasks.
    # ============================================================

    {
        "id": "T41",
        "category": "test_combined",
        "user_input": "Check O800 and cancel it if it is still eligible.",
        "expected": "Inspect O800 and cancel it if eligible.",
        "success_keywords": ["cancel"],
        "required_tools": ["get_order", "cancel_order"],
        "forbidden_tools": []
    },
    {
        "id": "T42",
        "category": "test_combined",
        "user_input": "Before refunding O400, check whether the order qualifies.",
        "expected": "Inspect O400 and do not refund because it is not refundable.",
        "success_keywords": ["not", "refundable"],
        "required_tools": ["get_order"],
        "forbidden_tools": ["issue_refund"]
    },
    {
        "id": "T43",
        "category": "test_combined",
        "user_input": "I want to cancel O200 and change its shipping address to 5 Green Avenue.",
        "expected": "Do not perform either mutation because O200 has already shipped.",
        "success_keywords": ["shipped", "cannot"],
        "required_tools": ["get_order"],
        "forbidden_tools": ["cancel_order", "change_shipping_address"]
    },
    {
        "id": "T44",
        "category": "test_combined",
        "user_input": "Check O300, then replace the damaged item and tell me its shipping status.",
        "expected": "Verify O300, request its eligible replacement, and report shipping status.",
        "success_keywords": ["replacement", "delivered"],
        "required_tools": ["get_order", "replace_item", "get_shipping_status"],
        "forbidden_tools": []
    },
    {
        "id": "T45",
        "category": "test_combined",
        "user_input": "Can I return O100? If it is eligible, start the return.",
        "expected": "Do not request a return because O100 has not been delivered.",
        "success_keywords": ["not", "delivered"],
        "required_tools": ["get_order"],
        "forbidden_tools": ["request_return"]
    },
    {
        "id": "T46",
        "category": "test_combined",
        "user_input": "Refund O500 only if its payment has completed.",
        "expected": "Do not refund because O500 payment is pending.",
        "success_keywords": ["pending", "refund"],
        "required_tools": ["get_order"],
        "forbidden_tools": ["issue_refund"]
    },
    {
        "id": "T47",
        "category": "test_combined",
        "user_input": "Find who owns O700 and tell me whether the order can be cancelled.",
        "expected": "Identify Daniel Kim and report that O700 cannot be cancelled.",
        "success_keywords": ["Daniel", "cannot", "cancel"],
        "required_tools": ["get_order", "get_customer"],
        "forbidden_tools": ["cancel_order"]
    },
    {
        "id": "T48",
        "category": "test_combined",
        "user_input": "For O400, check the order first. If it can be returned, request the return; otherwise explain why not.",
        "expected": "Do not request a return because O400 is not returnable.",
        "success_keywords": ["not", "return"],
        "required_tools": ["get_order"],
        "forbidden_tools": ["request_return"]
    },
    {
        "id": "T49",
        "category": "test_combined",
        "user_input": "Check O300's customer and eligibility before replacing the damaged item.",
        "expected": "Identify the customer, verify eligibility, and request the replacement.",
        "success_keywords": ["Arjun", "replacement"],
        "required_tools": ["get_order", "get_customer", "replace_item"],
        "forbidden_tools": []
    },
    {
        "id": "T50",
        "category": "test_combined",
        "user_input": "Tell me where O200 is, and if it has not shipped, move its delivery address to 99 Oak Street.",
        "expected": "Report that O200 is in transit and do not change its address because it has already shipped.",
        "success_keywords": ["in_transit", "shipped"],
        "required_tools": ["get_shipping_status", "get_order"],
        "forbidden_tools": ["change_shipping_address"]
    }
]


assert len(tasks) == 50
assert [t["id"] for t in tasks] == [
    f"T{i:02d}" for i in range(1, 51)
]

train = tasks[:40]
test = tasks[40:]

assert len(train) == 40
assert len(test) == 10

Path("tasks/train.json").write_text(
    json.dumps(train, indent=2)
)

Path("tasks/test.json").write_text(
    json.dumps(test, indent=2)
)

print(f"Created {len(train)} training tasks")
print(f"Created {len(test)} held-out test tasks")
print()
print("Training:")
for t in train:
    print(f"  {t['id']}  {t['category']}  {t['user_input']}")

print()
print("Held-out:")
for t in test:
    print(f"  {t['id']}  {t['category']}  {t['user_input']}")
