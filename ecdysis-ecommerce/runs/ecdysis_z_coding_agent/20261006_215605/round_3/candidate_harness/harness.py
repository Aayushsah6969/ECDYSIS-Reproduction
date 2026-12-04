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


def validate_order_eligibility(order_id, action):
    """Validate order eligibility for a given action.

    Returns:
        - True if the action is allowed.
        - False if the action is not allowed.
        - None if the order information is not available.
    """
    # Retrieve order information
    order_result = get_order(order_id)
    if not order_result or not order_result.get('ok'):
        return None

    # Check if the action is allowed based on order status
    if action == 'cancel' and order_result.get('cancellable'):
        return True
    elif action == 'return' and order_result.get('returnable'):
        return True
    elif action == 'refund' and order_result.get('refundable'):
        return True
    elif action == 'replace' and order_result.get('replacement_eligible'):
        return True
    else:
        return False


def after_tool_result(task, tool_name, arguments, result, tool_history):
    """Optional runtime hook. Initial harness is a no-op.

    Return a list of additional chat messages to inject after a tool result.
    The coding agent may implement runtime guidance here.
    """
    # Check if the tool result is for a state-changing operation
    if tool_name in ['cancel_order', 'return_order', 'refund_order', 'replace_order']:
        # Validate order eligibility before proceeding
        order_id = arguments.get('order_id')
        action = tool_name.replace('_order', '')
        is_eligible = validate_order_eligibility(order_id, action)

        if is_eligible is None:
            # Order information not available, prompt for clarification
            return ["I cannot verify the eligibility of this order. Could you please provide more details or confirm the order ID?"]
        elif not is_eligible:
            # Order is not eligible for the requested action
            return [f"I cannot perform the requested action on order {order_id}. This order is not eligible for {action}."]

    return []
