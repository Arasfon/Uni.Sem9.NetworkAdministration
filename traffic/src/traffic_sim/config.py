"""YAML profile schema and hard safety limits."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import urlparse

import yaml
from pydantic import BaseModel, Field, field_validator

HARD_MAX_RPS = 200.0
HARD_MAX_CONCURRENCY = 100
HARD_MAX_DURATION_SECONDS = 600


class TargetConfig(BaseModel):
    base_url: str = Field(..., description="Target NGINX base URL, e.g. http://192.168.150.10")
    allowed_hosts: list[str] = Field(
        default_factory=lambda: ["app.lab", "api.lab"],
        min_length=1,
    )
    allowlist: list[str] = Field(
        default_factory=lambda: ["192.168.150.10", "127.0.0.1", "localhost"],
        min_length=1,
    )

    @field_validator("base_url")
    @classmethod
    def validate_base_url(cls, value: str) -> str:
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError(f"Invalid base_url: {value!r}")
        return value.rstrip("/")


class LimitsConfig(BaseModel):
    max_rps: float = Field(default=20.0, gt=0, le=HARD_MAX_RPS)
    max_concurrency: int = Field(default=10, ge=1, le=HARD_MAX_CONCURRENCY)
    max_duration_seconds: int = Field(default=60, ge=1, le=HARD_MAX_DURATION_SECONDS)


class PhaseConfig(BaseModel):
    name: str = Field(..., min_length=1)
    scenario: str = Field(..., min_length=1)
    duration_seconds: float = Field(..., gt=0, le=HARD_MAX_DURATION_SECONDS)
    rps: float = Field(default=2.0, gt=0, le=HARD_MAX_RPS)
    weights: dict[str, float] | None = Field(
        default=None,
        description="Optional scenario weights when scenario is 'mixed'",
    )

    @field_validator("weights")
    @classmethod
    def validate_weights(cls, value: dict[str, float] | None) -> dict[str, float] | None:
        if value is None:
            return None
        if not value:
            raise ValueError("weights mapping must not be empty")
        for scenario_name, weight in value.items():
            if scenario_name == "mixed":
                raise ValueError("mixed scenario cannot reference itself in weights")
            if weight <= 0:
                raise ValueError(f"Weight for {scenario_name!r} must be > 0, got {weight}")
        return value


class ProfileConfig(BaseModel):
    name: str = Field(..., min_length=1)
    description: str = ""
    target: TargetConfig
    limits: LimitsConfig = Field(default_factory=LimitsConfig)
    phases: list[PhaseConfig] = Field(..., min_length=1)

    def validate_safety(self) -> None:
        hostname = urlparse(self.target.base_url).hostname
        if hostname not in self.target.allowlist:
            raise ValueError(
                f"Target host {hostname!r} is not in allowlist {self.target.allowlist!r}"
            )
        total_duration = sum(p.duration_seconds for p in self.phases)
        if total_duration > self.limits.max_duration_seconds:
            raise ValueError(
                f"Total phase duration ({total_duration}s) exceeds "
                f"limits.max_duration_seconds ({self.limits.max_duration_seconds}s)"
            )
        for phase in self.phases:
            if phase.rps > self.limits.max_rps:
                raise ValueError(
                    f"Phase {phase.name!r} RPS ({phase.rps}) exceeds "
                    f"limits.max_rps ({self.limits.max_rps})"
                )


def load_profile(path: Path) -> ProfileConfig:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Profile {path} must contain a YAML mapping")
    profile = ProfileConfig.model_validate(raw)
    profile.validate_safety()
    return profile
