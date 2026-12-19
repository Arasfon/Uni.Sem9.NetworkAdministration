"""Baseline healthy traffic scenario across app.lab and api.lab."""

from traffic_sim.registry import PlannedRequest, register_scenario


class NormalScenario:
    name = "normal"
    description = "Baseline healthy GET/POST traffic on /, /health, and /api"

    def __init__(self) -> None:
        self._counter = 0

    def next_request(self, allowed_hosts: list[str]) -> PlannedRequest:
        app_host = allowed_hosts[0]
        api_host = allowed_hosts[1] if len(allowed_hosts) > 1 else app_host
        patterns = [
            ("GET", app_host, "/", "Routine homepage visit"),
            ("GET", app_host, "/health", "Routine liveness healthcheck"),
            ("GET", api_host, "/api", "Normal API read request"),
            ("POST", api_host, "/api", "Normal API write request"),
        ]
        method, host, location, purpose = patterns[self._counter % len(patterns)]
        self._counter += 1
        return PlannedRequest(
            client="partner" if location == "/api" else "operator",
            method=method,
            virtual_host=host,
            location=location,
            purpose=f"{purpose} against {host}{location}",
            expected_status=200,
        )


register_scenario(NormalScenario())
