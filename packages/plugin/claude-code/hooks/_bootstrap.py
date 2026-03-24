from __future__ import annotations

import importlib.util
from pathlib import Path


def load_runtime_module():
    runtime_path = Path(__file__).resolve().parents[1] / "runtime" / "claude_code_hooks.py"
    spec = importlib.util.spec_from_file_location("managed_claude_code_hooks", runtime_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load hook runtime from {runtime_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
