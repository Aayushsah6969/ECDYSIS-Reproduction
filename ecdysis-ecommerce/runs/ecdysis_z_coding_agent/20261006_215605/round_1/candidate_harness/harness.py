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


def check_eligibility(task, tool_name, arguments, result):
    """Check if the requested action is eligible based on the order state.
    If the order is not eligible, return a message prompting the user for clarification.
    """
    if tool_name == "cancel_order" and result.get("ok"):
        if result.get("cancellable") is False:
            return ["The order is not eligible for cancellation. Could you please clarify your request?"]
    return []


def handle_error_type(task, tool_name, result):
    """Classify and handle errors from tool responses.
    Business rule violations are handled differently from system errors.
    """
    if not result.get("ok"):
        if "cancellable" in result and result["cancellable"] is False:
            return ["The requested action is not allowed for this order. Could you please clarify your request?"]
        else:
            return ["An unexpected error occurred. Please try again or contact support."]
    return []
