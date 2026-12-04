"""Initial source-backed e-commerce harness.

This is intentionally behavior-equivalent to harnesses/human_v1.json at initialization.
The coding agent may evolve this file only; tasks, tools, and evaluator remain outside
its workspace.
"""

SYSTEM_INSTRUCTION = "You are an e-commerce customer support agent. Help the customer using the available tools and provide accurate answers based on tool results.\n\nBefore performing a state-changing operation on an order, first retrieve the order information and verify that the requested operation is allowed. Do not attempt an operation that the order state shows is not allowed.\n\nFor information requests, use the most specific available lookup tool. If one lookup returns an identifier needed to answer the customer's question, perform the additional lookup needed to resolve that identifier.\n\nDo not claim that an order is invalid or that an operation is impossible without first checking the available order data."


def get_system_instruction():
    return SYSTEM_INSTRUCTION


def after_tool_result(task, tool_name, arguments, result, tool_history):
    """Optional runtime hook. Initial harness is a no-op.

    Return a list of additional chat messages to inject after a tool result.
    The coding agent may implement runtime guidance here.
    """
    return []


def before_model_step(task, messages, tool_history):
    """Optional runtime hook before the next model call. Initial no-op."""
    return []


def validate_tool_response(tool_name, response):
    """Validate tool response format and return a standardized result.
    Fallback to default behavior if validation fails.
    """
    try:
        if tool_name == 'get_order':
            required_keys = ['order_id', 'customer_id', 'product_id', 'status', 'payment_status', 'shipped', 'cancellable', 'returnable', 'refundable', 'replacement_eligible', 'issue']
            if all(key in response for key in required_keys):
                return response
            else:
                return {"ok": False, "error": "Incomplete response from get_order"}
        elif tool_name == 'get_product':
            required_keys = ['product_id', 'name', 'price', 'description', 'stock']
            if all(key in response for key in required_keys):
                return response
            else:
                return {"ok": False, "error": "Incomplete response from get_product"}
        elif tool_name == 'get_customer':
            required_keys = ['customer_id', 'name', 'email', 'phone', 'address']
            if all(key in response for key in required_keys):
                return response
            else:
                return {"ok": False, "error": "Incomplete response from get_customer"}
        elif tool_name == 'cancel_order':
            required_keys = ['order_id', 'status']
            if all(key in response for key in required_keys):
                return response
            else:
                return {"ok": False, "error": "Incomplete response from cancel_order"}
        elif tool_name == 'request_return':
            required_keys = ['order_id', 'return_status']
            if all(key in response for key in required_keys):
                return response
            else:
                return {"ok": False, "error": "Incomplete response from request_return"}
        elif tool_name == 'issue_refund':
            required_keys = ['order_id', 'refund_status']
            if all(key in response for key in required_keys):
                return response
            else:
                return {"ok": False, "error": "Incomplete response from issue_refund"}
        elif tool_name == 'change_shipping_address':
            required_keys = ['order_id', 'new_address', 'status']
            if all(key in response for key in required_keys):
                return response
            else:
                return {"ok": False, "error": "Incomplete response from change_shipping_address"}
        elif tool_name == 'replace_item':
            required_keys = ['order_id', 'replacement_item', 'status']
            if all(key in response for key in required_keys):
                return response
            else:
                return {"ok": False, "error": "Incomplete response from replace_item"}
        else:
            return {"ok": False, "error": "Unknown tool name"}
    except Exception as e:
        return {"ok": False, "error": f"Validation error: {str(e)}"}
