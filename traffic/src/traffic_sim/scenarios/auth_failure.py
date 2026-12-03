"""Authentication and authorization failure scenario (401/403)."""

from __future__ import annotations

from traffic_sim.registry import PlannedRequest, register_scenario


class AuthFailureScenario:
    name = "auth-failure"
    description = "Unauthenticated /login attempts (401) and unauthorized /admin access (403)"

    def __init__(self) -> None:
        self._counter = 0

    def next_request(self, allowed_hosts: list[str]) -> PlannedRequest:
        app_host = allowed_hosts[0]
        api_host = allowed_hosts[1] if len(allowed_hosts) > 1 else app_host
        patterns: list[tuple[str, str, str, int, str, dict[str, str]]] = [
            ("GET", api_host, "/login", 401, "Login attempt without Authorization header", {}),
            (
                "GET",
                api_host,
                "/login",
                401,
                "Login attempt with expired/invalid bearer token",
                {"Authorization": "Bearer expired-token"},
            ),
            ("GET", app_host, "/admin", 403, "Regular user attempting to access /admin", {}),
        ]
        method, host, location, status, purpose, headers = patterns[self._counter % len(patterns)]
        self._counter += 1
        return PlannedRequest(
            method=method,
            virtual_host=host,
            location=location,
            purpose=purpose,
            expected_status=status,
            headers=headers,
        )


register_scenario(AuthFailureScenario())
