# ECDYSIS-Z2: Coding-Agent Harness Evolution

This is the next experiment after the existing Z1 run.

## What changes

Z1:
`FDCR -> append FDCR text to system prompt -> evaluate`

Z2:
`FDCR -> Qwen3-8B coding agent -> modify actual harness source -> evaluate -> strict accept/reject`

The coding agent is the **same Qwen3-8B vLLM server** used by the experiment.

## Important isolation

The coding agent is allowed to modify only:

`harnesses/human_v1_source/harness.py`

It cannot modify:
- tasks/train.json
- tasks/test.json
- runtime/tools.py
- evaluate.py
- reward/scoring
- held-out data

The Z2 FDCR evidence intentionally excludes evaluator-internal diagnostics such as
`missing_required_tools`, `forbidden_tools_used`, and `keyword_match`. This avoids the
leakage discovered in Z1, where those fields were exposed through `original_scoring`.

Because of that cleanup, Z1 vs Z2 is not a perfectly isolated coding-agent ablation.
After Z2, if needed, run a **clean no-coding-agent control** with the same evidence
interface for the strict ablation.

## Step 1: copy scripts to the server

Copy these two files into:

`/mnt/vaultb/Aayush_K_sah/ECDYSIS/ecdysis-ecommerce/`

- `bootstrap_z2.py`
- `ecdysis_z2.py`

## Step 2: activate the same environment

```bash
cd /mnt/vaultb/Aayush_K_sah/ECDYSIS/ecdysis-ecommerce
source ../tau2/bin/activate  # use the existing environment if this is the correct path
```

If your existing `(tau2)` environment is already active, do not activate another one.

## Step 3: create the source-backed initial harness

```bash
python bootstrap_z2.py
```

Expected:

```text
Created .../harnesses/human_v1_source
```

## Step 4: verify the local Qwen server

```bash
curl -s http://127.0.0.1:30001/v1/models | python -m json.tool | head -30
```

Do not restart vLLM if the existing server is already working.

## Step 5: run Z2

```bash
export PYTHONPATH=/mnt/vaultb/Aayush_K_sah/ECDYSIS/ecdysis/src
python ecdysis_z2.py
```

The script runs 3 ECDYSIS rounds. Each round is:

1. Evaluate current harness on all 40 training tasks.
2. Collect failed trajectories.
3. Run FDCR (2 refinement passes, matching the previous setup).
4. Send current harness + FDCR spec + failed trajectories to Qwen3-8B coding agent.
5. Apply only the returned harness source.
6. Syntax-check the candidate.
7. Re-evaluate all 40 training tasks.
8. Accept candidate only on strict training-score improvement.

## Artifacts

The run will create:

```text
runs/ecdysis_z_coding_agent/<timestamp>/
├── round_1/
│   ├── baseline/
│   ├── candidate/
│   ├── failures.json
│   ├── groups.json
│   ├── fdcr.json
│   ├── coding_agent_input.json
│   ├── coding_agent_output.json
│   ├── candidate_harness/
│   └── acceptance.json
├── round_2/
├── round_3/
├── final_harness/
├── final_train/
└── manifest.json
```

Do **not** run the held-out test yet. First inspect the training evolution and final score.
