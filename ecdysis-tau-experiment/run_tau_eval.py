import importlib.util
import sys
from pathlib import Path

tau = Path(__import__("os").environ["TAU"])
entry = tau / "scripts" / "eval_harness.py"

spec = importlib.util.spec_from_file_location("tau_eval_harness", entry)
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)

OriginalConfig = module.TextRunConfig
fields = (
    getattr(OriginalConfig, "model_fields", None)
    or getattr(OriginalConfig, "__dataclass_fields__", {})
)
if "agent" not in fields:
    raise RuntimeError(
        "TextRunConfig has no 'agent' field; refusing to run with the "
        "default agent. Available fields: " + ", ".join(fields)
    )

def CustomConfig(*args, **kwargs):
    kwargs["agent"] = "ecdysis_agent"
    return OriginalConfig(*args, **kwargs)

module.TextRunConfig = CustomConfig
sys.argv = [str(entry), *sys.argv[1:]]
raise SystemExit(module.main())
