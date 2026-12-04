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


def validate_order_eligibility(order):
    """Centralized validation layer for order eligibility.
    Ensures consistent and scalable validation across all order-related tasks.
    """
    if not order.get('ok', False):
        return False
    if not order.get('cancellable', False):
        return False
    if not order.get('refundable', False):
        return False
    if not order.get('returnable', False):
        return False
    if not order.get('replacement_eligible', False):
        return False
    return True


def classify_error(error):
    """Classifies errors based on their type and content.
    Returns a string representing the error type.
    """
    if 'not eligible' in error.lower():
        return 'ineligible_operation'
    if 'invalid' in error.lower() or 'error' in error.lower():
        return 'general_error'
    if 'not found' in error.lower():
        return 'not_found'
    return 'unknown_error'


def generate_fallback_message(error_type):
    """Generates a user-friendly message based on the error type.
    Returns a string representing the fallback message.
    """
    if error_type == 'ineligible_operation':
        return "I cannot perform that operation on this order. Please check the order details to ensure it is eligible for the requested action."
    if error_type == 'general_error':
        return "I encountered an error while processing your request. Please try again or contact support for assistance."
    if error_type == 'not_found':
        return "I cannot find the requested information. Please verify the details and try again."
    return "I encountered an unexpected error. Please try again or contact support for assistance."


def validate_tool_response(tool_response):
    """Validates tool responses against a defined contract schema.
    Returns True if the response is valid, False otherwise.
    """
    if not isinstance(tool_response, dict):
        return False
    if not tool_response.get('ok', False):
        return False
    if not all(key in tool_response for key in ['order_id', 'customer_id', 'product_id', 'status', 'payment_status', 'shipped', 'cancellable', 'returnable', 'refundable', 'replacement_eligible', 'issue']):
        return False
    return True