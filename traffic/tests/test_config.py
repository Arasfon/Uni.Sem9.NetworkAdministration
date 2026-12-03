"""Unit tests for YAML profile schema and safety limits."""

from __future__ import annotations

from pathlib import Path

import pytest

from traffic_sim.config import load_profile
from traffic_sim.engine import validate_profile_scenarios

PROFILES_DIR = Path(__file__).resolve().parent.parent / "profiles"


@pytest.mark.parametrize("profile_path", sorted(PROFILES_DIR.glob("*.yaml")))
def test_all_committed_profiles_are_valid(profile_path: Path) -> None:
    profile = load_profile(profile_path)
    validate_profile_scenarios(profile)
    assert profile.phases


def test_rejects_unlisted_target_host(tmp_path: Path) -> None:
    bad_profile = tmp_path / "bad_host.yaml"
    bad_profile.write_text(
        """
name: bad-host
target:
  base_url: http://example.com
  allowed_hosts: [app.lab]
  allowlist: [192.168.150.10]
phases:
  - name: p1
    scenario: normal
    duration_seconds: 5
    rps: 1
""",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="allowlist"):
        load_profile(bad_profile)


def test_rejects_phase_exceeding_max_rps(tmp_path: Path) -> None:
    bad_profile = tmp_path / "bad_rps.yaml"
    bad_profile.write_text(
        """
name: bad-rps
target:
  base_url: http://192.168.150.10
  allowlist: [192.168.150.10]
limits:
  max_rps: 5
phases:
  - name: too-fast
    scenario: normal
    duration_seconds: 5
    rps: 10
""",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="max_rps"):
        load_profile(bad_profile)


def test_rejects_total_duration_exceeding_limit(tmp_path: Path) -> None:
    bad_profile = tmp_path / "bad_duration.yaml"
    bad_profile.write_text(
        """
name: bad-duration
target:
  base_url: http://192.168.150.10
  allowlist: [192.168.150.10]
limits:
  max_duration_seconds: 10
phases:
  - name: p1
    scenario: normal
    duration_seconds: 6
    rps: 1
  - name: p2
    scenario: normal
    duration_seconds: 6
    rps: 1
""",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="max_duration_seconds"):
        load_profile(bad_profile)


def test_rejects_recursive_mixed_weight(tmp_path: Path) -> None:
    bad_profile = tmp_path / "bad_weights.yaml"
    bad_profile.write_text(
        """
name: bad-weights
target:
  base_url: http://192.168.150.10
  allowlist: [192.168.150.10]
phases:
  - name: p1
    scenario: mixed
    duration_seconds: 5
    rps: 1
    weights:
      mixed: 1.0
""",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="cannot reference itself"):
        load_profile(bad_profile)


def test_rejects_unknown_scenario(tmp_path: Path) -> None:
    bad_profile = tmp_path / "unknown_scenario.yaml"
    bad_profile.write_text(
        """
name: unknown
target:
  base_url: http://192.168.150.10
  allowlist: [192.168.150.10]
phases:
  - name: p1
    scenario: does-not-exist
    duration_seconds: 5
    rps: 1
""",
        encoding="utf-8",
    )
    profile = load_profile(bad_profile)
    with pytest.raises(KeyError, match="Unknown scenario"):
        validate_profile_scenarios(profile)
