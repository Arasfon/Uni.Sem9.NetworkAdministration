"""Structured request event logging (console + JSONL ground truth)."""

import json
from collections import Counter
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
    response_request_id: str | None = None
    phase: str = ""
    error: str | None = None
    timestamp: str = ""

    def __post_init__(self) -> None:
        if not self.timestamp:
            self.timestamp = datetime.now(UTC).isoformat()


class EventLogger:
    def __init__(self, jsonl_path: Path | None = None) -> None:
        self._jsonl_path = jsonl_path
        if self._jsonl_path is not None:
            self._jsonl_path.parent.mkdir(parents=True, exist_ok=True)

    def emit(self, event: RequestEvent) -> None:
        if event.error:
            status_str = f"ERR({event.error})"
        elif event.actual_status is None:
            status_str = "DRY"
        else:
            status_str = str(event.actual_status)

        phase_prefix = f"{event.phase}/" if event.phase else ""
        print(
            f"[{phase_prefix}{event.scenario}] {event.method} "
            f"http://{event.virtual_host}{event.location} -> {status_str} "
            f"(expected {event.expected_status}, {event.duration_ms:.1f}ms) "
            f"id={event.request_id} response_id={event.response_request_id} | {event.purpose}"
        )
        if self._jsonl_path is not None:
            with self._jsonl_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(asdict(event)) + "\n")


def format_summary(events: list[RequestEvent]) -> str:
    if not events:
        return "Summary: 0 requests executed."

    by_scenario = Counter(e.scenario for e in events)
    by_status = Counter(
        "ERR" if e.error else ("DRY" if e.actual_status is None else str(e.actual_status))
        for e in events
    )
    durations = sorted(e.duration_ms for e in events)
    avg_ms = sum(durations) / len(durations)
    p95_idx = min(int(len(durations) * 0.95), len(durations) - 1)
    p95_ms = durations[p95_idx]

    scenario_part = ", ".join(f"{k}={v}" for k, v in sorted(by_scenario.items()))
    status_part = ", ".join(f"{k}={v}" for k, v in sorted(by_status.items()))
    return (
        f"Summary: total={len(events)} | avg={avg_ms:.1f}ms p95={p95_ms:.1f}ms\n"
        f"  Scenarios: {scenario_part}\n"
        f"  Statuses:  {status_part}"
    )
