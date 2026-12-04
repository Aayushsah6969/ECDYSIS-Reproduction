# ECDYSIS Minimal Runtime
A deterministic airline-tool environment for testing harness evolution with local Qwen3-8B.

Install: `python -m pip install -r requirements.txt`

Smoke test:
```bash
export ECDYSIS_API_BASE=http://127.0.0.1:30001/v1
export ECDYSIS_API_KEY=local-not-required
export ECDYSIS_MODEL=./Qwen3-8B
python evaluate.py --split smoke
```
Then `python evaluate.py --split train` and `python evaluate.py --split heldout`.
Each run saves `results.json`, `summary.json`, and `harness_used.json` under `runs/`.
The model, runtime, tools, tasks, and scoring stay fixed; only harness instructions should evolve.
This is the benchmark/runtime foundation. The next step is adapting ECDYSIS's existing collector/editor/reviewer to call `evaluate.py` and consume its scores/trajectories.
