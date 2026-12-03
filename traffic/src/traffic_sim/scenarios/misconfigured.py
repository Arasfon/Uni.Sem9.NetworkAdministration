"""Misconfigured client scenario triggering 400/404/405 responses."""

from __future__ import annotations

from traffic_sim.registry import PlannedRequest, register_scenario


class MisconfiguredScenario:
    name = "misconfigured"
    description = "Client sending wrong HTTP methods or malformed parameters to /api"

    def __init__(self) -> None:
        self._counter = 0

    def next_request(self, allowed_hosts: list[str]) -> PlannedRequest:
        api_host = allowed_hosts[1] if len(allowed_hosts) > 1 else allowed_hosts[0]
        patterns = [
            ("DELETE", api_host, "/api", 405, "Client using unsupported DELETE method"),
            ("PUT", api_host, "/api", 405, "Client using unsupported PUT method"),
            ("GET", api_host, "/api?bad=1", 400, "Client sending malformed query param"),
            ("GET", api_host, "/missing", 404, "Client calling deprecated/missing endpoint"),
        ]
        method, host, location, status, purpose = patterns[self._counter % len(patterns)]
        self._counter += 1
        return PlannedRequest(
            method=method,
            virtual_host=host,
            location=location,
            purpose=purpose,
            expected_status=status,
        )


register_scenario(MisconfiguredScenario())
