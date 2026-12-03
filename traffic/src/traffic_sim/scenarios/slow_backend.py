"""Simulated slow upstream backend scenario (latency spike)."""

from __future__ import annotations

from traffic_sim.registry import PlannedRequest, register_scenario


class SlowBackendScenario:
    name = "slow-backend"
    description = "Requests to /slow simulating upstream latency spikes (p95/p99)"

    def __init__(self) -> None:
        self._counter = 0

    def next_request(self, allowed_hosts: list[str]) -> PlannedRequest:
        api_host = allowed_hosts[1] if len(allowed_hosts) > 1 else allowed_hosts[0]
        delays = ("0.3", "0.6", "1.0")
        delay = delays[self._counter % len(delays)]
        self._counter += 1
        return PlannedRequest(
            method="GET",
            virtual_host=api_host,
            location=f"/slow?delay={delay}",
            purpose=f"Simulating slow backend response ({delay}s delay) on {api_host}/slow",
            expected_status=200,
        )


register_scenario(SlowBackendScenario())
