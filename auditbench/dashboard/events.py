"""Append-only event ledger for AuditBench runs."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def event_path(target_dir: Path) -> Path:
    return Path(target_dir) / "events.jsonl"


def record_event(target_dir: Path, event_type: str, **fields: Any) -> dict[str, Any]:
    """Append a JSON event to runs/<target>/events.jsonl."""
    target_dir = Path(target_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    event = {"time": utc_now(), "type": event_type, **fields}
    path = event_path(target_dir)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(event, sort_keys=True) + "\n")
    return event


def read_events(target_dir: Path, limit: int | None = None) -> list[dict[str, Any]]:
    path = event_path(target_dir)
    if not path.exists():
        return []
    events: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                events.append({"time": "", "type": "malformed_event", "raw": line})
    if limit is not None:
        return events[-limit:]
    return events

