"""Default weighted mixed scenario blending normal traffic with anomalies."""

from __future__ import annotations

import random

from traffic_sim.registry import PlannedRequest, get_scenario, register_scenario

DEFAULT_MIXED_WEIGHTS: dict[str, float] = {
    "normal": 0.65,
    "misconfigured": 0.10,
    "auth-failure": 0.10,
    "scanner-attack": 0.05,
    "backend-failure": 0.05,
    "slow-backend": 0.05,
}


class MixedScenario:
    name = "mixed"
    description = "Weighted blend of normal traffic, client errors, scans, and backend faults"

    def next_request(self, allowed_hosts: list[str]) -> PlannedRequest:
        names = list(DEFAULT_MIXED_WEIGHTS.keys())
        weights = list(DEFAULT_MIXED_WEIGHTS.values())
        chosen = random.choices(names, weights=weights, k=1)[0]
        return get_scenario(chosen).next_request(allowed_hosts)


register_scenario(MixedScenario())
