"""Unit tests for all registered traffic scenarios."""

from __future__ import annotations

import pytest

from traffic_sim.registry import list_scenarios

EXPECTED_SCENARIOS = {
    "normal",
    "misconfigured",
    "auth-failure",
    "scanner-attack",
    "backend-failure",
    "slow-backend",
    "mixed",
}


def test_all_core_scenarios_are_registered() -> None:
    registered = set(list_scenarios().keys())
    assert EXPECTED_SCENARIOS.issubset(registered)


@pytest.mark.parametrize("scenario_name", sorted(EXPECTED_SCENARIOS))
def test_scenario_generates_valid_requests(scenario_name: str) -> None:
    scenario = list_scenarios()[scenario_name]
    allowed_hosts = ["app.lab", "api.lab"]

    for _ in range(6):
        req = scenario.next_request(allowed_hosts)
        assert req.method in {"GET", "POST", "PUT", "DELETE", "PATCH", "HEAD"}
        assert req.virtual_host in allowed_hosts
        assert req.location.startswith("/")
        assert req.purpose.strip()
        assert 100 <= req.expected_status <= 599
