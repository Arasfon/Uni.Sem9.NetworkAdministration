"""Structured request event logging (console + JSONL ground truth)."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path


@dataclass(slots=True)
class RequestEvent:
    request_id: str
    scenario: str
    purpose: str
    virtual_host: str
    location: str
    method: str
    expected_status: int
    actual_status: int | None
    duration_ms: float
    timestamp: str = ""

    def __post_init__(self) -> None:
        if not self.timestamp:
            self.timestamp = datetime.now(UTC).isoformat()


class EventLogger:
    def __init__(self, jsonl_path: Path | None = None) -> None:
        self._jsonl_path = jsonl_path

    def emit(self, event: RequestEvent) -> None:
        status = event.actual_status if event.actual_status is not None else "DRY"
        print(
            f"[{event.scenario}] {event.method} http://{event.virtual_host}{event.location} "
            f"-> {status} (expected {event.expected_status}) | {event.purpose}"
        )
        if self._jsonl_path is not None:
            with self._jsonl_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(asdict(event)) + "\n")
