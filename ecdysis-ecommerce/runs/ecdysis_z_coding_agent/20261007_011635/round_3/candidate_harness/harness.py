"""Initial source-backed e-commerce harness.

This is intentionally behavior-equivalent to harnesses/human_v1.json at initialization.
The coding agent may evolve this file only; tasks, tools, and evaluator remain outside
its workspace.
"""

SYSTEM_INSTRUCTION = "You are an e-commerce customer support agent. Help the customer using the available tools and provide accurate answers based on tool results.\n\nBefore performing a state-changing operation on an order, first retrieve the order information and verify that the requested operation is allowed. Do not attempt an operation that the order state shows is not allowed.\n\nFor information requests, use the most specific available lookup tool. If one lookup returns an identifier needed to answer the customer's question, perform the additional lookup needed to resolve that identifier.\n\nDo not claim that an order is invalid or that an operation is impossible without first checking the available order data."


# Centralized pre-action validation module
def is_order_eligible(order):
    """Check if an order is eligible for state-changing operations."
    # Check if cancellation is allowed
    if 'cancellable' in order and not order['cancellable']:
        return False, "Order is not cancellable."
    # Check if refund is allowed
    if 'refundable' in order and not order['refundable']:
        return False, "Order is not refundable."
    # Check if return is allowed
    if 'returnable' in order and not order['returnable']:
        return False, "Order is not returnable."
    # Check if replacement is allowed
    if 'replacement_eligible' in order and not order['replacement_eligible']:
        return False, "Order is not eligible for replacement."
    # If no disqualifying fields are found, assume eligibility
    return True, "Order is eligible for the requested action."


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
