"""Execution engine for running profile phases."""

from __future__ import annotations

import uuid
from pathlib import Path

from traffic_sim.config import ProfileConfig
from traffic_sim.events import EventLogger, RequestEvent
from traffic_sim.registry import get_scenario
from traffic_sim.transport import HttpTransport


def validate_profile_scenarios(profile: ProfileConfig) -> None:
    for phase in profile.phases:
        get_scenario(phase.scenario)


async def run_profile(
    profile: ProfileConfig,
    *,
    dry_run: bool = False,
    jsonl_path: Path | None = None,
) -> list[RequestEvent]:
    validate_profile_scenarios(profile)
    logger = EventLogger(jsonl_path=jsonl_path)
    events: list[RequestEvent] = []

    if dry_run:
        for phase in profile.phases:
            scenario = get_scenario(phase.scenario)
            planned = scenario.next_request(profile.target.allowed_hosts)
            event = RequestEvent(
                request_id=str(uuid.uuid4()),
                scenario=scenario.name,
                purpose=planned.purpose,
                virtual_host=planned.virtual_host,
                location=planned.location,
                method=planned.method,
                expected_status=planned.expected_status,
                actual_status=None,
                duration_ms=0.0,
            )
            logger.emit(event)
            events.append(event)
        return events

    async with HttpTransport(profile.target.base_url) as transport:
        for phase in profile.phases:
            scenario = get_scenario(phase.scenario)
            planned = scenario.next_request(profile.target.allowed_hosts)
            event = await transport.send(scenario.name, planned)
            logger.emit(event)
            events.append(event)
    return events
