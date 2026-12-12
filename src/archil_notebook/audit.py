"""JSONL audit log — one line per tool call.

Every step the agent takes (list, extract, llm, write) is recorded
with a timestamp, duration and outcome, so the notebook can be
checked against the work that produced it.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path


@dataclass
class AuditLog:
    entries: list[dict] = field(default_factory=list)

    def record(self, tool: str, detail: str = "", status: str = "ok",
               duration_ms: float | None = None, **extra) -> dict:
        entry = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "tool": tool,
            "status": status,
            "detail": detail,
            **({"duration_ms": round(duration_ms, 1)} if duration_ms is not None else {}),
            **extra,
        }
        self.entries.append(entry)
        return entry

    def timed(self, tool: str, detail: str = ""):
        """Context manager: `with audit.timed('extract', 'file.pdf'): ...`"""
        return _Timed(self, tool, detail)

    def write(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as f:
            for e in self.entries:
                f.write(json.dumps(e, ensure_ascii=False) + "\n")


class _Timed:
    def __init__(self, log: AuditLog, tool: str, detail: str):
        self.log, self.tool, self.detail = log, tool, detail
        self.start = 0.0

    def __enter__(self):
        self.start = time.monotonic()
        return self

    def __exit__(self, exc_type, exc, tb):
        ms = (time.monotonic() - self.start) * 1000
        self.log.record(self.tool, self.detail,
                        status="error" if exc else "ok", duration_ms=ms,
                        **({"error": str(exc)} if exc else {}))
        return False  # do not swallow exceptions
