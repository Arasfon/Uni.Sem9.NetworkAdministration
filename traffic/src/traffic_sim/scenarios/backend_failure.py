"""Simulated upstream backend failure scenario (500/502/503)."""

from __future__ import annotations

from traffic_sim.registry import PlannedRequest, register_scenario


class BackendFailureScenario:
    name = "backend-failure"
    description = "Requests to /fault triggering 500/502/503 errors from Python backend"

    def __init__(self) -> None:
        self._counter = 0

    def next_request(self, allowed_hosts: list[str]) -> PlannedRequest:
        api_host = allowed_hosts[1] if len(allowed_hosts) > 1 else allowed_hosts[0]
        codes = (500, 502, 503)
        code = codes[self._counter % len(codes)]
        self._counter += 1
        return PlannedRequest(
            method="GET",
            virtual_host=api_host,
            location=f"/fault?code={code}",
            purpose=f"Triggering simulated upstream {code} error on {api_host}/fault",
            expected_status=code,
        )


register_scenario(BackendFailureScenario())
