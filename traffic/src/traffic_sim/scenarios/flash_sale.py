"""Legitimate burst traffic using the lab's actual endpoints."""

from traffic_sim.registry import PlannedRequest, register_scenario


class FlashSaleScenario:
    name = "flash-sale"
    description = "High-volume legitimate GET/POST traffic to the API and health endpoint"

    def __init__(self) -> None:
        self._counter = 0

    def next_request(self, allowed_hosts: list[str]) -> PlannedRequest:
        app_host = allowed_hosts[0]
        api_host = allowed_hosts[1] if len(allowed_hosts) > 1 else app_host
        patterns = [
            ("GET", api_host, "/api", "Query stock"),
            ("POST", api_host, "/api", "Send purchase request"),
            ("GET", api_host, "/api", "Refresh stock status"),
            ("GET", app_host, "/health", "Check service availability"),
        ]
        method, host, location, purpose = patterns[self._counter % len(patterns)]
        self._counter += 1
        return PlannedRequest(
            client="partner",
            method=method,
            virtual_host=host,
            location=location,
            purpose=f"{purpose} on {host}{location}",
            expected_status=200,
        )


register_scenario(FlashSaleScenario())
