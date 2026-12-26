"""Automated vulnerability/path scanner attack scenario (403/404 bursts)."""

from traffic_sim.registry import PlannedRequest, register_scenario


class ScannerAttackScenario:
    name = "scanner-attack"
    description = "Aggressive probing of sensitive paths (/.env, /wp-login.php, /admin, /missing)"

    def __init__(self) -> None:
        self._counter = 0

    def next_request(self, allowed_hosts: list[str]) -> PlannedRequest:
        host = allowed_hosts[self._counter % len(allowed_hosts)]
        probes = [
            ("/.env", 404, "Scanner probing for exposed environment secrets (/.env)"),
            ("/wp-login.php", 404, "Scanner probing for WordPress login endpoint"),
            ("/phpmyadmin", 404, "Scanner probing for phpMyAdmin panel"),
            ("/admin", 403, "Scanner probing protected /admin area"),
            ("/missing", 404, "Scanner enumerating nonexistent path"),
        ]
        location, status, purpose = probes[self._counter % len(probes)]
        if location == "/admin" and host != allowed_hosts[-1]:
            status = 404
        self._counter += 1
        return PlannedRequest(
            method="GET",
            virtual_host=host,
            location=location,
            purpose=purpose,
            expected_status=status,
            headers={"User-Agent": "lab-vuln-scanner/1.0"},
        )


register_scenario(ScannerAttackScenario())
