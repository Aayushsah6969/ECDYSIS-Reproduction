# Source-backed E-commerce Harness

The initial harness reproduces the human_v1 system instruction. The harness is the
only component the coding agent is allowed to edit during ECDYSIS-Z2.

Allowed behavior surface:
- `get_system_instruction()`
- `before_model_step(...)`
- `after_tool_result(...)`

The coding agent must not edit tasks, runtime tools, evaluator/scoring, or held-out data.
