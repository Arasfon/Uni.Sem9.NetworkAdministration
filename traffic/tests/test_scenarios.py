"""Unit tests for all registered traffic scenarios."""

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


def test_proxy_chain_covers_get_and_post_api() -> None:
    scenario = list_scenarios()["proxy-chain"]
    requests = [scenario.next_request(["app.lab", "api.lab"]) for _ in range(4)]
    assert any(req.method == "GET" and req.location == "/api" for req in requests)
    assert any(req.method == "POST" and req.location == "/api" for req in requests)
    assert all(req.expected_status == 200 for req in requests if req.location == "/api")

def test_proxy_chain_covers_local_errors_and_upstream_timeout() -> None:
    from traffic_sim.scenarios.proxy_chain import ProxyChainScenario

    scenario = ProxyChainScenario()
    cases = [scenario.next_request(["app.lab", "api.lab"]) for _ in range(11)]
    assert {(r.virtual_host, r.location, r.expected_status) for r in cases} >= {
        ("app.lab", "/health", 200),
        ("api.lab", "/admin", 403),
        ("api.lab", "/fault?code=502", 502),
        ("api.lab", "/slow?delay=3", 504),
        ("api.lab", "/api-test", 404),
        ("api.lab", "/admin-test", 404),
    }
