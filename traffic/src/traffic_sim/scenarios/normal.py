"""Baseline healthy traffic scenario (example template for PRs)."""

from __future__ import annotations

from traffic_sim.registry import PlannedRequest, register_scenario


class NormalScenario:
    name = "normal"
    description = "Baseline healthy GET traffic to /health and / on app.lab"

    def __init__(self) -> None:
        self._counter = 0

    def next_request(self, allowed_hosts: list[str]) -> PlannedRequest:
        host = allowed_hosts[0]
        location = "/health" if self._counter % 2 == 0 else "/"
        self._counter += 1
        return PlannedRequest(
            method="GET",
            virtual_host=host,
            location=location,
            purpose=f"Routine health/page check against {host}{location}",
            expected_status=200,
        )


register_scenario(NormalScenario())
