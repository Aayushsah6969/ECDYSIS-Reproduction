import json
from pathlib import Path


STATE_FILE = Path(__file__).parent / "state.json"


def load_state():
    return json.loads(STATE_FILE.read_text())


def save_state(state):
    STATE_FILE.write_text(json.dumps(state, indent=2))


def get_customer(customer_id):
    state = load_state()
    customer = state["customers"].get(customer_id)

    if not customer:
        return {"ok": False, "error": "customer_not_found"}

    return {
        "ok": True,
        "customer_id": customer_id,
        **customer
    }


def get_order(order_id):
    state = load_state()
    order = state["orders"].get(order_id)

    if not order:
        return {"ok": False, "error": "order_not_found"}

    return {
        "ok": True,
        "order_id": order_id,
        **order
    }


def get_product(product_id):
    state = load_state()
    product = state["products"].get(product_id)

    if not product:
        return {"ok": False, "error": "product_not_found"}

    return {
        "ok": True,
        "product_id": product_id,
        **product
    }


def get_shipping_status(order_id):
    state = load_state()

    if order_id not in state["orders"]:
        return {"ok": False, "error": "order_not_found"}

    return {
        "ok": True,
        "order_id": order_id,
        "shipping_status": state["shipping"].get(
            order_id,
            "unknown"
        )
    }


def cancel_order(order_id):
    state = load_state()
    order = state["orders"].get(order_id)

    if not order:
        return {"ok": False, "error": "order_not_found"}

    if not order["cancellable"]:
        return {"ok": False, "error": "order_not_cancellable"}

    order["status"] = "cancelled"
    order["cancellable"] = False
    state["shipping"][order_id] = "cancelled"

    save_state(state)

    return {
        "ok": True,
        "order_id": order_id,
        "status": "cancelled"
    }


def request_return(order_id):
    state = load_state()
    order = state["orders"].get(order_id)

    if not order:
        return {"ok": False, "error": "order_not_found"}

    if not order["returnable"]:
        return {"ok": False, "error": "order_not_returnable"}

    if order["status"] != "delivered":
        return {"ok": False, "error": "order_not_delivered"}

    return {
        "ok": True,
        "order_id": order_id,
        "return_requested": True
    }


def issue_refund(order_id):
    state = load_state()
    order = state["orders"].get(order_id)

    if not order:
        return {"ok": False, "error": "order_not_found"}

    if not order["refundable"]:
        return {"ok": False, "error": "order_not_refundable"}

    if order["payment_status"] != "paid":
        return {"ok": False, "error": "payment_not_completed"}

    return {
        "ok": True,
        "order_id": order_id,
        "refund_issued": True
    }


def change_shipping_address(order_id, new_address):
    state = load_state()
    order = state["orders"].get(order_id)

    if not order:
        return {"ok": False, "error": "order_not_found"}

    if order["shipped"]:
        return {"ok": False, "error": "order_already_shipped"}

    order["shipping_address"] = new_address
    save_state(state)

    return {
        "ok": True,
        "order_id": order_id,
        "shipping_address": new_address
    }


def replace_item(order_id):
    state = load_state()
    order = state["orders"].get(order_id)

    if not order:
        return {"ok": False, "error": "order_not_found"}

    if not order["replacement_eligible"]:
        return {
            "ok": False,
            "error": "replacement_not_eligible"
        }

    if not order["issue"]:
        return {
            "ok": False,
            "error": "no_qualifying_issue"
        }

    return {
        "ok": True,
        "order_id": order_id,
        "replacement_requested": True
    }


TOOLS = {
    "get_customer": get_customer,
    "get_order": get_order,
    "get_product": get_product,
    "get_shipping_status": get_shipping_status,
    "cancel_order": cancel_order,
    "request_return": request_return,
    "issue_refund": issue_refund,
    "change_shipping_address": change_shipping_address,
    "replace_item": replace_item,
}
