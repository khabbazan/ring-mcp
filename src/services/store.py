"""Local state for saved watches and price history: one small JSON file. Not a tool module; nothing here talks to Ring."""

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from .result import Err, Ok, Result


def path() -> Path:
    """Where the state file lives."""
    return Path(os.environ.get("RING_MCP_STATE") or Path.home() / ".ring-mcp" / "state.json")


def load() -> dict[str, Any]:
    """The saved state, or an empty one when there is none."""
    try:
        data = json.loads(path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    return {"watches": data.get("watches") or {}, "history": data.get("history") or {}}


def save(state: dict[str, Any]) -> Result[None]:
    """Write the state file atomically."""
    state_path = path()
    try:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        file_descriptor, temporary_path = tempfile.mkstemp(dir=state_path.parent, suffix=".tmp")
        with os.fdopen(file_descriptor, "w", encoding="utf-8") as file:
            json.dump(state, file, ensure_ascii=False, separators=(",", ":"))
        os.replace(temporary_path, state_path)
    except OSError as error:
        return Err(
            f"Could not write the local state file {state_path}: {error}. Set RING_MCP_STATE to a writable path."
        )
    return Ok(None)
