import json
import os

from tau2.registry import registry
from tau2.agent.llm_agent import create_llm_agent

def create_ecdysis_agent(tools, domain_policy, **kwargs):
    path = os.environ["ECDYSIS_HARNESS_JSON"]
    with open(path) as f:
        harness = json.load(f)

    instruction = harness.get("instruction", "").strip()
    policy = domain_policy
    if instruction:
        policy += (
            "\n\nADDITIONAL LEARNED RUNTIME GUIDANCE:\n"
            + instruction
        )

    return create_llm_agent(
        tools=tools,
        domain_policy=policy,
        **kwargs,
    )

def register():
    registry.register_agent_factory(
        create_ecdysis_agent, "ecdysis_agent"
    )
