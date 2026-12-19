"""Unit tests for the rate-limit retry demo and Click subcommand."""

import json
from pathlib import Path

import httpx
import pytest

from traffic_sim.cli import main
from traffic_sim.config import LimitsConfig, PhaseConfig, ProfileConfig, TargetConfig
from traffic_sim.rate_limit import run_rate_limit


def _make_profile(
    *,
    allowed_hosts: list[str] | None = None,
    max_duration_seconds: int = 10,
) -> ProfileConfig:
    return ProfileConfig(
        name="rate-limit-test",
        target=TargetConfig(
            base_url="http://192.168.150.10",
            allowed_hosts=allowed_hosts or ["app.lab", "api.lab"],
            allowlist=["192.168.150.10"],
        ),
        limits=LimitsConfig(
            max_rps=10,
            max_concurrency=2,
            max_duration_seconds=max_duration_seconds,
        ),
        phases=[PhaseConfig(name="p1", scenario="normal", duration_seconds=5, rps=1)],
    )


async def test_rate_limit_retries_after_429_and_writes_jsonl(tmp_path: Path) -> None:
    statuses = iter([
        (200, {}),
        (429, {"Retry-After": "1"}),
        (200, {}),
    ])
    sleeps: list[float] = []
    seen_clients: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_clients.append(request.headers["x-lab-client"])
        assert request.headers["host"] == "api.lab"
        assert request.url.path == "/limited"
        code, headers = next(statuses)
        return httpx.Response(code, headers=headers)

    async def fake_sleep(seconds: float) -> None:
        sleeps.append(seconds)

    jsonl = tmp_path / "limited.jsonl"
    rc = await run_rate_limit(
        _make_profile(),
        jsonl,
        transport=httpx.MockTransport(handler),
        sleep=fake_sleep,
    )

    assert rc == 0
    assert seen_clients == ["partner", "partner", "partner"]
    assert sleeps == [0.1, 1.0]
    rows = [json.loads(line) for line in jsonl.read_text(encoding="utf-8").splitlines()]
    assert [r["actual_status"] for r in rows] == [200, 429, 200]
    assert rows[1]["retry_after"] == "1"


async def test_rate_limit_requires_api_lab_host() -> None:
    rc = await run_rate_limit(_make_profile(allowed_hosts=["app.lab"]), None)
    assert rc == 1


@pytest.mark.parametrize("retry_after", [None, "abc", "60"])
async def test_rate_limit_rejects_invalid_or_excessive_retry_after(
    retry_after: str | None,
) -> None:
    headers = {} if retry_after is None else {"Retry-After": retry_after}

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, headers=headers)

    async def fake_sleep(seconds: float) -> None:
        return None

    rc = await run_rate_limit(
        _make_profile(max_duration_seconds=5),
        None,
        transport=httpx.MockTransport(handler),
        sleep=fake_sleep,
    )
    assert rc == 1


async def test_rate_limit_exits_nonzero_when_no_429() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200)

    async def fake_sleep(seconds: float) -> None:
        return None

    rc = await run_rate_limit(
        _make_profile(),
        None,
        transport=httpx.MockTransport(handler),
        sleep=fake_sleep,
    )
    assert rc == 1


def test_cli_exposes_rate_limit_command(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["rate-limit", "--help"]) == 0
    assert "rate-limit" in capsys.readouterr().out
