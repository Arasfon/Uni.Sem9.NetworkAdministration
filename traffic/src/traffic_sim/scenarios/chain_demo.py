"""Deterministic requests showing the two- and three-hop paths."""

from traffic_sim.registry import PlannedRequest, register_scenario


class ChainDemoScenario:
    name = "chain-demo"
    description = "HTML, API read/write, Python 500, recovery"

    def __init__(self) -> None:
        self._counter = 0

    def next_request(self, allowed_hosts: list[str]) -> PlannedRequest:
        app = allowed_hosts[0]
        api = allowed_hosts[1] if len(allowed_hosts) > 1 else app
        steps = [
            (app, "GET", "/", 200, "HTML through front and back"),
            (api, "GET", "/api", 200, "API through front, back and Python"),
            (api, "POST", "/api", 200, "API write through the entire chain"),
            (api, "GET", "/fault?code=500", 500, "Python explains its simulated 500"),
            (api, "GET", "/api", 200, "Successful API request after the fault"),
        ]
        host, method, path, status, purpose = steps[self._counter % len(steps)]
        self._counter += 1
        return PlannedRequest(
            method=method, virtual_host=host, location=path, expected_status=status, purpose=purpose
        )


register_scenario(ChainDemoScenario())
