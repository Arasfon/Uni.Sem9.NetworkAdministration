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
            ("GET", app_host, "/health", 200, "nginx-front health"),
            ("GET", api_host, "/admin", 403, "nginx-front access denied"),
            ("GET", api_host, "/fault?code=502", 502, "nginx-back -> Python fault"),
            ("GET", api_host, "/slow?delay=0.3", 200, "nginx-back -> Python slow"),
            ("GET", api_host, "/slow?delay=3", 504, "nginx-back timeout"),
            ("GET", api_host, "/api-test", 404, "nginx-front exact route rejection"),
            ("GET", api_host, "/admin-test", 404, "nginx-front exact route rejection"),
        )
        method, host, location, status, chain = patterns[self._counter % len(patterns)]
        self._counter += 1
        return PlannedRequest(
            client="partner" if host == api_host and location != "/admin" else "operator",
            method=method,
            virtual_host=host,
            location=location,
            purpose=f"Trace client -> {chain} via {host}{location}",
            expected_status=status,
        )


register_scenario(ProxyChainScenario())
