"""Unit tests for the traffic-simulator skeleton."""

from __future__ import annotations

from pathlib import Path

import pytest

from traffic_sim.cli import main
from traffic_sim.config import load_profile
from traffic_sim.registry import list_scenarios

PROFILES_DIR = Path(__file__).resolve().parent.parent / "profiles"


def test_normal_scenario_registered() -> None:
    scenarios = list_scenarios()
    assert "normal" in scenarios


def test_load_normal_profile() -> None:
    profile = load_profile(PROFILES_DIR / "normal.yaml")
    assert profile.name == "normal"
    assert len(profile.phases) == 1


def test_rejects_unlisted_target_host(tmp_path: Path) -> None:
    bad_profile = tmp_path / "bad.yaml"
    bad_profile.write_text(
        """
name: bad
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


def test_cli_list_validate_and_dry_run(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["list"]) == 0
    assert "normal" in capsys.readouterr().out

    profile_path = str(PROFILES_DIR / "normal.yaml")
    assert main(["validate", profile_path]) == 0
    assert "OK: normal" in capsys.readouterr().out

    assert main(["run", profile_path, "--dry-run"]) == 0
    assert "DRY" in capsys.readouterr().out
