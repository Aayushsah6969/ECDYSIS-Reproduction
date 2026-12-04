# ECDYSIS Minimal Runtime — Experiment Log

## Experiment 1: Manual Cancellation-Precondition Intervention

**Date:** 2026-10-03  
**Model:** Qwen3-8B  
**Endpoint:** http://127.0.0.1:30001/v1  
**Evaluation split:** train  
**Task count:** 8

### Baseline
- Successful tasks: 7/8
- Success rate: 87.5%
- Mean assistant steps: 2.125
- Failure: T08 (`refuse_cancel`)

### Intervention
Created `harnesses/t08_precondition_test.json` by appending an explicit cancellation-precondition rule to the initial harness.

The rule requires the agent to inspect reservation eligibility before cancellation, avoid calling `cancel_reservation` for ineligible reservations, and explain the restriction to the customer.

### Results
- Successful tasks: 8/8
- Success rate: 100%
- Mean assistant steps: 2.25
- T08 reward: 1.0
- T08 tool calls: `get_reservation_details`
- T08 cancellation attempted: No

### Result location
`runs/full_precondition_test/20261003_210417_train_t08_precondition_test/`

### Interpretation
The manually specified instruction fixed T08 without reducing success on the other seven training tasks.

This demonstrates that the targeted instruction can improve performance on this eight-task training suite. It does not establish that FDCR can autonomously discover the instruction or that the improvement generalizes to held-out tasks.

### Next experiment
Evaluate the unchanged candidate harness on the held-out split.
