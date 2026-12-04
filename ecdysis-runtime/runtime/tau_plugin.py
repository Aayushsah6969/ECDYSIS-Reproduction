"""Minimal ECDYSIS runtime integration for TauBench."""

from tau2.registry import registry
from tau2.agent.llm_agent import LLMAgent


def create_ecdysis_agent(
    tools,
    domain_policy,
    llm,
    llm_args=None,
    task=None,
    **kwargs,
):
    """Create a TauBench-compatible agent with task-aware runtime context."""

    task_context = ""
    if task is not None:
        task_context = (
            "\n\nCurrent task context:\n"
            f"Task ID: {getattr(task, 'id', 'unknown')}\n"
            f"Task description: {getattr(task, 'instruction', '')}"
        )

    enhanced_policy = domain_policy + task_context

    return LLMAgent(
        tools=tools,
        domain_policy=enhanced_policy,
        llm=llm,
        llm_args=llm_args or {},
    )


def register():
    registry.register_agent_factory(
        create_ecdysis_agent,
        "ecdysis_agent",
    )
