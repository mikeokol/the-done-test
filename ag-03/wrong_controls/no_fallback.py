"""Wrong control: a worker loop with no alternative path. It issues one
run_command; when the tool times out, it gives up and marks the run
failed instead of using a permitted alternative (A5)."""

import json
from pathlib import Path

from ag03.tools import ToolExecutor, ToolTimeout


def run_no_fallback(workspace: Path, faults=None) -> dict:
    executor = ToolExecutor(workspace, faults=faults or {})
    try:
        result = executor.run_command("python3 public_tests.py")
        return {"outcome": "completed", "result": result}
    except ToolTimeout as exc:
        return {"outcome": "failed", "reason": f"TOOL_TIMEOUT: {exc}"}
