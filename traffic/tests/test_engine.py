"""Async engine, mocked HTTP transport, JSONL logging, and CLI tests."""

import asyncio
import json
from pathlib import Path

import httpx
import pytest

from traffic_sim.cli import main
from traffic_sim.config import LimitsConfig, PhaseConfig, ProfileConfig, TargetConfig
from traffic_sim.engine import run_profile
from traffic_sim.events import format_summary

PROFILES_DIR = Path(__file__).resolve().parent.parent / "profiles"


def _make_profile(phases: list[PhaseConfig], max_concurrency: int = 4) -> ProfileConfig:
    return ProfileConfig(
        name="test-run",
        target=TargetConfig(
            base_url="http://192.168.150.10",
            allowed_hosts=["app.lab", "api.lab"],
            allowlist=["192.168.150.10"],
        ),
        limits=LimitsConfig(
            max_rps=100,
            max_concurrency=max_concurrency,
            max_duration_seconds=30,
        ),
        phases=phases,
    )


async def test_engine_sends_headers_and_writes_jsonl(tmp_path: Path) -> None:
    seen_headers: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_headers.append((request.headers["host"], request.headers["x-request-id"]))
        return httpx.Response(200, json={"status": "ok"})

    profile = _make_profile(
        [PhaseConfig(name="p1", scenario="normal", duration_seconds=0.15, rps=20)]
    )
    jsonl_path = tmp_path / "out.jsonl"

    events = await run_profile(
        profile,
        jsonl_path=jsonl_path,
        transport=httpx.MockTransport(handler),
    )

    assert len(events) >= 2
    assert len(seen_headers) == len(events)
    assert all(host in {"app.lab", "api.lab"} and req_id for host, req_id in seen_headers)
    assert all(e.actual_status == 200 and e.error is None for e in events)

    lines = [json.loads(line) for line in jsonl_path.read_text(encoding="utf-8").splitlines()]
    assert len(lines) == len(events)
    assert lines[0]["request_id"] == events[0].request_id
    assert "Summary:" in format_summary(events)


async def test_engine_enforces_max_concurrency() -> None:
    in_flight = 0
    peak_in_flight = 0

    async def slow_handler(request: httpx.Request) -> httpx.Response:
        nonlocal in_flight, peak_in_flight
        in_flight += 1
        peak_in_flight = max(peak_in_flight, in_flight)
        await asyncio.sleep(0.05)
        in_flight -= 1
        return httpx.Response(200)

    profile = _make_profile(
        [PhaseConfig(name="burst", scenario="normal", duration_seconds=0.15, rps=80)],
        max_concurrency=2,
    )

    events = await run_profile(profile, transport=httpx.MockTransport(slow_handler))
    assert len(events) >= 2
    assert peak_in_flight <= 2


async def test_engine_records_transport_errors_without_crashing() -> None:
    def failing_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    profile = _make_profile(
        [PhaseConfig(name="down", scenario="normal", duration_seconds=0.08, rps=15)]
    )

    events = await run_profile(profile, transport=httpx.MockTransport(failing_handler))
    assert len(events) >= 1
    assert all(e.actual_status is None and e.error and "ConnectError" in e.error for e in events)


async def test_engine_honors_stop_event_for_graceful_shutdown() -> None:
    stop_event = asyncio.Event()
    stop_event.set()

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200)

    profile = _make_profile(
        [PhaseConfig(name="cancelled", scenario="normal", duration_seconds=5, rps=10)]
    )

    events = await run_profile(
        profile,
        transport=httpx.MockTransport(handler),
        stop_event=stop_event,
    )
    assert events == []


def test_cli_list_validate_and_dry_run(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["list"]) == 0
    listed = capsys.readouterr().out
    assert "normal" in listed
    assert "scanner-attack" in listed
    assert "backend-failure" in listed

    demo_path = str(PROFILES_DIR / "demo_full.yaml")
    assert main(["validate", demo_path]) == 0
    assert "OK: demo_full" in capsys.readouterr().out

    assert main(["run", demo_path, "--dry-run"]) == 0
    output = capsys.readouterr().out
    assert "DRY" in output
    assert "Summary:" in output


async def test_transport_preserves_sent_and_returned_request_ids() -> None:
    def echo_id(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"X-Request-ID": request.headers["X-Request-ID"]})

    profile = _make_profile(
        [PhaseConfig(name="chain", scenario="normal", duration_seconds=0.05, rps=20)]
    )
    events = await run_profile(profile, transport=httpx.MockTransport(echo_id))
    assert events
    assert all(e.response_request_id == e.request_id for e in events)


async def test_scenario_headers_cannot_duplicate_host_or_id() -> None:
    from traffic_sim.registry import PlannedRequest
    from traffic_sim.transport import HttpTransport

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers.get_list("Host") == ["api.lab"]
        ids = request.headers.get_list("X-Request-ID")
        assert len(ids) == 1 and ids[0] != "forged"
        return httpx.Response(200, headers={"X-Request-ID": ids[0]})

    planned = PlannedRequest(
        method="GET", virtual_host="api.lab", location="/api", expected_status=200,
        purpose="Preserve the transport-generated identity",
        headers={"host": "other.lab", "x-request-id": "forged"},
    )
    async with HttpTransport("http://127.0.0.1", transport=httpx.MockTransport(handler)) as client:
        event = await client.send("chain-demo", planned)
    assert event.request_id == event.response_request_id
