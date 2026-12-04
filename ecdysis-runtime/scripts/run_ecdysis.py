"""Run TauBench with the isolated ECDYSIS agent plugin."""

import importlib.util
import sys
from pathlib import Path

TAUBENCH = Path(
    "/mnt/vaultb/Aayush_K_sah/ECDYSIS/reproduction-TauBench"
)
PROJECT = Path(
    "/mnt/vaultb/Aayush_K_sah/ECDYSIS/ecdysis-runtime"
)
EVAL_SCRIPT = TAUBENCH / "scripts" / "eval_harness.py"

# Make the separate ECDYSIS project importable.
sys.path.insert(0, str(PROJECT))
sys.path.insert(0, str(TAUBENCH))

from runtime.tau_plugin import register

# Register our custom agent in this process.
register()

# Load TauBench's existing runner without editing its source.
spec = importlib.util.spec_from_file_location(
    "tau_eval_harness_ecdysis", EVAL_SCRIPT
)
if spec is None or spec.loader is None:
    raise RuntimeError(f"Cannot load TauBench runner: {EVAL_SCRIPT}")

module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

# Select our agent through TextRunConfig while preserving all other
# TauBench configuration and evaluation behavior.
OriginalTextRunConfig = module.TextRunConfig


def EcdysisTextRunConfig(*args, **kwargs):
    kwargs["agent"] = "ecdysis_agent"
    return OriginalTextRunConfig(*args, **kwargs)


module.TextRunConfig = EcdysisTextRunConfig

# Forward the usual TauBench CLI arguments.
sys.argv = [str(EVAL_SCRIPT), *sys.argv[1:]]

print("[ECDYSIS] Custom agent registered.")
print("[ECDYSIS] Launching TauBench with agent=ecdysis_agent.")
sys.exit(module.main())
