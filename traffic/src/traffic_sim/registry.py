"""Scenario base contract and automatic scenario registry."""

import importlib
import pkgutil
from dataclasses import dataclass, field
from typing import Literal, Protocol


@dataclass(slots=True)
class PlannedRequest:
    method: str
    virtual_host: str
    location: str
    purpose: str
    expected_status: int
    headers: dict[str, str] = field(default_factory=dict)
    # Scenario identity for lab metrics only, never an authentication credential.
    client: Literal["operator", "partner", "other"] = "other"


class Scenario(Protocol):
    name: str
    description: str

    def next_request(self, allowed_hosts: list[str]) -> PlannedRequest:
        """Build the next planned HTTP request for this scenario."""
        ...


_REGISTRY: dict[str, Scenario] = {}
_DISCOVERED = False


def register_scenario(scenario: Scenario) -> Scenario:
    if scenario.name in _REGISTRY:
        raise ValueError(f"Duplicate scenario name: {scenario.name!r}")
    _REGISTRY[scenario.name] = scenario
    return scenario


def discover_scenarios() -> None:
    global _DISCOVERED
    if _DISCOVERED:
        return
    import traffic_sim.scenarios as scenarios_pkg

    for module_info in pkgutil.iter_modules(scenarios_pkg.__path__):
        if not module_info.name.startswith("_"):
            importlib.import_module(f"traffic_sim.scenarios.{module_info.name}")
    _DISCOVERED = True


def list_scenarios() -> dict[str, Scenario]:
    discover_scenarios()
    return dict(sorted(_REGISTRY.items()))


def get_scenario(name: str) -> Scenario:
    discover_scenarios()
    if name not in _REGISTRY:
        available = ", ".join(sorted(_REGISTRY)) or "<none>"
        raise KeyError(f"Unknown scenario {name!r}. Available: {available}")
    return _REGISTRY[name]
