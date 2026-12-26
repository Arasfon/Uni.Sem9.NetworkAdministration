"""Legitimate high-volume traffic scenario simulating a flash sale or ticket drop."""

from traffic_sim.registry import PlannedRequest, register_scenario


class FlashSaleScenario:
    name = "flash-sale"
    description = (
        "High-volume legitimate requests to /api, /limited, and /health, "
        "simulating a flash sale (may trigger 429 rate limits)"
    )

    def __init__(self) -> None:
        self._counter = 0

    def next_request(self, allowed_hosts: list[str]) -> PlannedRequest:
        api_host = allowed_hosts[1] if len(allowed_hosts) > 1 else allowed_hosts[0]
        patterns = [
            ("GET", "/api", 200, "Legitimate user checking product stock during flash sale"),
            ("POST", "/api", 200, "Legitimate user attempting to purchase limited item"),
            ("GET", "/limited", 200, "Legitimate user hitting rate-limited checkout endpoint"),
            ("GET", "/health", 200, "Legitimate user checking if service is alive under load"),
        ]

        method, location, expected_status, purpose = patterns[self._counter % len(patterns)]
        self._counter += 1

        target_host = allowed_hosts[0] if location == "/health" else api_host
        return PlannedRequest(
            client="partner" if location != "/health" else "operator",
            method=method,
            virtual_host=target_host,
            location=location,
            purpose=f"{purpose} on {target_host}{location}",
            expected_status=expected_status,
            headers={"User-Agent": "Mozilla/5.0 (FlashSaleBot/1.0; +http://example.com/bot)"},
        )


register_scenario(FlashSaleScenario())
