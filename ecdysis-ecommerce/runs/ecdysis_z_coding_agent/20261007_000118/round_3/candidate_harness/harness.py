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


def validate_order_eligibility(order_data):
    """Determine if an order is eligible for a state-changing operation based on its status and error fields."
    if not order_data.get('ok'):
        error_message = order_data.get('error', 'Unknown error')
        return False, f"Order is not eligible for modification: {error_message}"
    if order_data.get('cancellable') is False:
        return False, "Order is not eligible for cancellation."
    if order_data.get('returnable') is False:
        return False, "Order is not eligible for return."
    if order_data.get('refundable') is False:
        return False, "Order is not eligible for refund."
    if order_data.get('replacement_eligible') is False:
        return False, "Order is not eligible for replacement."
    return True, "Order is eligible for modification."


def handle_tool_response(task, tool_name, result):
    """Parse and handle tool responses with structured error handling and fallback logic."
    if not result.get('ok'):
        error_message = result.get('error', 'Unknown error')
        return f"Error: {error_message}"
    if tool_name == 'get_order':
        order_id = result.get('order_id')
        if not order_id:
            return "Order ID not found in response."
        return order_id
    if tool_name == 'get_product':
        product_id = result.get('product_id')
        if not product_id:
            return "Product ID not found in response."
        return product_id
    if tool_name == 'get_customer':
        customer_id = result.get('customer_id')
        if not customer_id:
            return "Customer ID not found in response."
        return customer_id
    return "No specific handling for this tool response."
