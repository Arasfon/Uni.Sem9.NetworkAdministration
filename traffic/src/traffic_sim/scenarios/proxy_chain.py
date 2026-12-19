"""Traffic that makes the front -> back -> Python request chain visible."""

from traffic_sim.registry import PlannedRequest, register_scenario


class ProxyChainScenario:
    name = "proxy-chain"
    description = "Trace app and API requests through both NGINX nodes and Python"

    def __init__(self) -> None:
        self._counter = 0

    def next_request(self, allowed_hosts: list[str]) -> PlannedRequest:
        app_host = allowed_hosts[0]
        api_host = allowed_hosts[1] if len(allowed_hosts) > 1 else app_host
        patterns = (
            ("GET", app_host, "/", 200, "nginx-front -> nginx-back -> HTML"),
            ("GET", api_host, "/api", 200, "nginx-front -> nginx-back -> Python API GET"),
            ("POST", api_host, "/api", 200, "nginx-front -> nginx-back -> Python API POST"),
            ("GET", api_host, "/fault?code=500", 500, "nginx-front -> nginx-back -> Python fault"),
        )
        method, host, location, status, chain = patterns[self._counter % len(patterns)]
        self._counter += 1
        return PlannedRequest(
            client="partner" if host == api_host else "operator",
            method=method,
            virtual_host=host,
            location=location,
            purpose=f"Trace client -> {chain} via {host}{location}",
            expected_status=status,
        )


register_scenario(ProxyChainScenario())
