from pathlib import Path
import textwrap

ROOT = Path('/mnt/vaultb/Aayush_K_sah/ECDYSIS/ecdysis-ecommerce')
if not ROOT.exists():
    raise SystemExit(f'Project root not found: {ROOT}')

hdir = ROOT / 'harnesses' / 'human_v1_source'
hdir.mkdir(parents=True, exist_ok=True)

BASE = """You are an e-commerce customer support agent. Help the customer using the available tools and provide accurate answers based on tool results.

Before performing a state-changing operation on an order, first retrieve the order information and verify that the requested operation is allowed. Do not attempt an operation that the order state shows is not allowed.

For information requests, use the most specific available lookup tool. If one lookup returns an identifier needed to answer the customer's question, perform the additional lookup needed to resolve that identifier.

Do not claim that an order is invalid or that an operation is impossible without first checking the available order data."""

(hdir / 'harness.py').write_text(textwrap.dedent(f'''\
"""Initial source-backed e-commerce harness.

This is intentionally behavior-equivalent to harnesses/human_v1.json at initialization.
The coding agent may evolve this file only; tasks, tools, and evaluator remain outside
its workspace.
"""

SYSTEM_INSTRUCTION = {BASE!r}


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
'''))

(hdir / 'README.md').write_text(textwrap.dedent('''\
# Source-backed E-commerce Harness

The initial harness reproduces the human_v1 system instruction. The harness is the
only component the coding agent is allowed to edit during ECDYSIS-Z2.

Allowed behavior surface:
- `get_system_instruction()`
- `before_model_step(...)`
- `after_tool_result(...)`

The coding agent must not edit tasks, runtime tools, evaluator/scoring, or held-out data.
'''))

print(f'Created {hdir}')
print('Next run: python /path/to/ecdysis_z2.py')
