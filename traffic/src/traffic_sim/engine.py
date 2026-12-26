"""Async execution engine for running traffic profile phases."""

import asyncio
import random
import signal
import uuid
from collections.abc import Callable
from pathlib import Path

import httpx
import yaml

from traffic_sim.config import PhaseConfig, ProfileConfig, load_profile
from traffic_sim.events import EventLogger, RequestEvent
from traffic_sim.registry import PlannedRequest, get_scenario
from traffic_sim.transport import HttpTransport

DRY_RUN_MAX_PER_PHASE = 5


def load_checked_profile(path: Path) -> ProfileConfig:
    """Load a user-selected file and check every referenced scenario."""
    try:
        profile = load_profile(path)
        validate_profile_scenarios(profile)
    except (OSError, KeyError, yaml.YAMLError) as exc:
        raise ValueError(str(exc)) from exc
    return profile


def validate_profile_scenarios(profile: ProfileConfig) -> None:
    for phase in profile.phases:
        get_scenario(phase.scenario)
        if phase.weights:
            for weighted_name in phase.weights:
                get_scenario(weighted_name)


def _plan_for_phase(
    phase: PhaseConfig,
    allowed_hosts: list[str],
) -> tuple[str, PlannedRequest]:
    if phase.scenario == "mixed" and phase.weights:
        names = list(phase.weights.keys())
        weights = list(phase.weights.values())
        chosen_name = random.choices(names, weights=weights, k=1)[0]
        scenario = get_scenario(chosen_name)
        return chosen_name, scenario.next_request(allowed_hosts)

    scenario = get_scenario(phase.scenario)
    return scenario.name, scenario.next_request(allowed_hosts)


def _install_signal_handlers(
    loop: asyncio.AbstractEventLoop,
    stop_event: asyncio.Event,
) -> list[signal.Signals]:
    installed: list[signal.Signals] = []
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
            installed.append(sig)
        except (NotImplementedError, RuntimeError):
            # Windows event loops or non-main threads do not support add_signal_handler.
            pass
    return installed


async def run_profile(
    profile: ProfileConfig,
    *,
    dry_run: bool = False,
    jsonl_path: Path | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
    stop_event: asyncio.Event | None = None,
    on_event: Callable[[RequestEvent], None] | None = None,
    on_phase_start: Callable[[int], None] | None = None,
) -> list[RequestEvent]:
    validate_profile_scenarios(profile)
    logger = EventLogger(jsonl_path=jsonl_path, on_event=on_event)
    events: list[RequestEvent] = []

    if dry_run:
        for phase in profile.phases:
            sample_count = min(
                max(1, int(phase.rps * phase.duration_seconds)),
                DRY_RUN_MAX_PER_PHASE,
            )
            for _ in range(sample_count):
                scenario_name, planned = _plan_for_phase(phase, profile.target.allowed_hosts)
                event = RequestEvent(
                    request_id=str(uuid.uuid4()),
                    target=profile.target.base_url.rstrip("/") + planned.location,
                    client=planned.client,
                    scenario=scenario_name,
                    purpose=planned.purpose,
                    virtual_host=planned.virtual_host,
                    location=planned.location,
                    method=planned.method,
                    expected_status=planned.expected_status,
                    actual_status=None,
                    duration_ms=0.0,
                    phase=phase.name,
                )
                logger.emit(event)
                events.append(event)
        return events

    loop = asyncio.get_running_loop()
    own_stop_event = stop_event is None
    active_stop = stop_event if stop_event is not None else asyncio.Event()
    installed_signals = _install_signal_handlers(loop, active_stop) if own_stop_event else []
    semaphore = asyncio.Semaphore(profile.limits.max_concurrency)

    try:
        async with HttpTransport(profile.target.base_url, transport=transport) as http:

            async def _dispatch(
                phase_name: str,
                scenario_name: str,
                planned: PlannedRequest,
            ) -> None:
                async with semaphore:
                    if active_stop.is_set():
                        return
                    event = await http.send(scenario_name, planned, phase_name=phase_name)
                    logger.emit(event)
                    events.append(event)

            for index, phase in enumerate(profile.phases):
                if active_stop.is_set():
                    break

                if on_phase_start is not None:
                    on_phase_start(index)
                interval = 1.0 / phase.rps
                deadline = loop.time() + phase.duration_seconds
                tasks: list[asyncio.Task[None]] = []
                next_tick = loop.time()

                while not active_stop.is_set() and loop.time() < deadline:
                    scenario_name, planned = _plan_for_phase(phase, profile.target.allowed_hosts)
                    tasks.append(asyncio.create_task(_dispatch(phase.name, scenario_name, planned)))
                    next_tick += interval
                    sleep_for = min(next_tick - loop.time(), deadline - loop.time())
                    if sleep_for > 0:
                        try:
                            await asyncio.wait_for(active_stop.wait(), timeout=sleep_for)
                        except TimeoutError:
                            pass

                if tasks:
                    await asyncio.gather(*tasks)
    finally:
        for sig in installed_signals:
            loop.remove_signal_handler(sig)

    return events
