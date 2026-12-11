"""Thread-safe JSON state storage for the Telegram poster."""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any

STATE_PATH = Path(
    os.getenv("STATE_PATH", str(Path(__file__).resolve().with_name("state.json")))
)
LOCK = threading.Lock()
DEFAULTS: dict[str, Any] = {
    "interval_minutes": 10,
    "jitter_seconds": 40,
    "running": False,
    "targets": [],
    "messages": [],
}


def read_state() -> dict[str, Any]:
    """Read state, creating it or repairing missing keys when necessary."""
    with LOCK:
        if not STATE_PATH.exists():
            _write_unlocked(DEFAULTS)
            return dict(DEFAULTS)
        try:
            raw = json.loads(STATE_PATH.read_text(encoding="utf-8"))
            data = raw if isinstance(raw, dict) else {}
        except (OSError, json.JSONDecodeError, TypeError):
            data = {}
        merged = dict(DEFAULTS)
        merged.update(data)
        if merged != data:
            _write_unlocked(merged)
        return merged


def _write_unlocked(state: dict[str, Any]) -> None:
    STATE_PATH.write_text(
        json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def write_state(state: dict[str, Any]) -> None:
    """Replace the persisted state using UTF-8 JSON."""
    with LOCK:
        _write_unlocked(state)


def update(**changes: Any) -> dict[str, Any]:
    """Merge changes into the current state and return the saved state."""
    with LOCK:
        current = dict(DEFAULTS)
        if STATE_PATH.exists():
            try:
                raw = json.loads(STATE_PATH.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    current.update(raw)
            except (OSError, json.JSONDecodeError, TypeError):
                pass
        current.update(changes)
        _write_unlocked(current)
        return current
