"""Legitimate high-volume traffic scenario simulating a Flash Sale or Ticket Drop."""

from traffic_sim.registry import PlannedRequest, register_scenario

class FlashSaleScenario:
    name = "flash-sale"
    description = "High-volume legitimate requests to /api/products and /api/checkout, simulating a flash sale (may trigger 429 rate limits)"

    def __init__(self) -> None:
        self._counter = 0

    def next_request(self, allowed_hosts: list[str]) -> PlannedRequest:
        # Используем api.lab для запросов, если он есть в списке, иначе первый доступный
        api_host = allowed_hosts[1] if len(allowed_hosts) > 1 else allowed_hosts[0]
        
        patterns = [
            ("GET", "/api/products", 200, "Legitimate user checking product stock during flash sale"),
            ("POST", "/api/checkout", 200, "Legitimate user attempting to purchase limited item"),
            ("GET", "/api/products", 200, "Legitimate user refreshing stock status"),
            ("GET", "/health", 200, "Legitimate user checking if service is still alive under load"),
        ]
        
        method, location, expected_status, purpose = patterns[self._counter % len(patterns)]
        self._counter += 1
        
        return PlannedRequest(
            client="customer",
            method=method,
            virtual_host=api_host,
            location=location,
            purpose=f"{purpose} on {api_host}{location}",
            expected_status=expected_status,
            headers={"User-Agent": "Mozilla/5.0 (FlashSaleBot/1.0; +http://example.com/bot)"},
        )

# Регистрируем сценарий в системе
register_scenario(FlashSaleScenario())