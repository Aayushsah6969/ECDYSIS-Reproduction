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


def before_tool_call(task, tool_name, arguments):
    """Optional runtime hook before a tool call. This hook is used to implement lightweight rule-based checks and ensure data integrity.

    This hook is used to:
    1. Check if the order is eligible for the requested operation based on its status.
    2. Ensure that the required data is available before making a tool call.
    3. Implement fallback behavior for parsing failures.
    """
    # Check if the task involves an order operation
    if 'order_id' in arguments:
        order_id = arguments['order_id']
        # Retrieve order information to check eligibility
        try:
            order_result = get_order(order_id)
            if not order_result.get('ok'):
                return [f"Order {order_id} could not be retrieved. Please try again later."]
            order_status = order_result.get('status', 'unknown')
            # Check if the operation is allowed based on the order status
            if tool_name == 'cancel_order' and order_status != 'pending':
                return [f"Order {order_id} cannot be cancelled as it is in the {order_status} state."]
            if tool_name == 'return_order' and order_status not in ['shipped', 'delivered']:
                return [f"Order {order_id} cannot be returned as it is in the {order_status} state."]
            if tool_name == 'refund_order' and order_status not in ['shipped', 'delivered', 'cancelled']:
                return [f"Order {order_id} cannot be refunded as it is in the {order_status} state."]
            if tool_name == 'replace_order' and order_status not in ['shipped', 'delivered']:
                return [f"Order {order_id} cannot be replaced as it is in the {order_status} state."]
        except Exception as e:
            return [f"An error occurred while checking order {order_id}: {str(e)}"]
    return []
