# ECDYSIS-Travel starter

A deterministic, fictional travel-booking environment intended for a second ECDYSIS evaluation domain.

## Status
Implemented: state model, deterministic tool functions, 40 train + 10 held-out task definitions, baseline/human JSON harnesses, lightweight evaluator, task validator, and unit tests.
Not yet implemented: official ECDYSIS FDCR/evolution integration and Z1/Z2 experiments. No scores have been generated.

## Setup
Use your existing `(tau2)` environment if it has `openai` and `pytest`.
```bash
python -m pytest -q
python validate_tasks.py
python evaluate.py --help
```
Start the same local Qwen3-8B server configuration used for the e-commerce experiments in a separate terminal. Then smoke-test:
```bash
python evaluate.py --split train --harness harnesses/baseline.json --api-base http://127.0.0.1:30001/v1 --model Qwen3-8B
```
This evaluator does not run evolution. Read `EXPERIMENT_PROTOCOL.md` before collecting reportable scores.
