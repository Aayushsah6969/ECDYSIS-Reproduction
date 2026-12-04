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


def validate_tool_response(task, tool_name, arguments, result):
    """Generalized pre-check validation for all tool calls.

    Ensures that the tool response is valid and contains the necessary information
    before proceeding with the next step.
    """
    if not result.get('ok', False):
        return False, f"Tool {tool_name} failed with error: {result.get('error', 'Unknown error')}", None

    if tool_name == 'cancel_order' and not result.get('cancellable', False):
        return False, "Order is not cancellable. Please check the order status before attempting cancellation.", None

    if tool_name == 'return_order' and not result.get('returnable', False):
        return False, "Order is not returnable. Please check the order status before attempting return.", None

    if tool_name == 'refund_order' and not result.get('refundable', False):
        return False, "Order is not refundable. Please check the order status before attempting refund.", None

    if tool_name == 'replace_order' and not result.get('replacement_eligible', False):
        return False, "Order is not eligible for replacement. Please check the order status before attempting replacement.", None

    return True, "", result


def after_tool_result(task, tool_name, arguments, result, tool_history):
    """Optional runtime hook. Initial harness is a no-op.

    Return a list of additional chat messages to inject after a tool result.
    The coding agent may implement runtime guidance here.
    """
    # Validate the tool response before proceeding
    is_valid, error_message, tool_result = validate_tool_response(task, tool_name, arguments, result)

    if not is_valid:
        return [f"Error: {error_message}"]

    return []
