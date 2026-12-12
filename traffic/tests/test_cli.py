"""Click behavior and compatibility with the original console commands."""

import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from traffic_sim.cli import cli, main
from traffic_sim.tui import TrafficApp

NORMAL = Path(__file__).resolve().parents[1] / "profiles" / "normal.yaml"
PROFILE_TEMPLATE = """
name: test
target:
  base_url: http://127.0.0.1
phases:
  - name: baseline
    scenario: {scenario}
    duration_seconds: 1
    rps: {rps}
"""


def test_click_help_and_jsonl_preview(tmp_path: Path) -> None:
    runner = CliRunner()
    help_result = runner.invoke(cli, ["-h"])
    assert help_result.exit_code == 0
    for command in ("list", "validate", "run", "tui"):
        assert command in help_result.output

    output = tmp_path / "events with spaces.jsonl"
    result = runner.invoke(cli, ["run", str(NORMAL), "--dry-run", "--jsonl", str(output)])
    assert result.exit_code == 0
    events = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
    assert len(events) == 5
    assert all(event["actual_status"] is None for event in events)
    assert "Summary: total=5" in result.output


@pytest.mark.parametrize("command", ["validate", "run"])
@pytest.mark.parametrize(
    ("source", "message"),
    [
        ("name: [", "while parsing"),
        (PROFILE_TEMPLATE.format(scenario="absent", rps=1), "Unknown scenario"),
        (PROFILE_TEMPLATE.format(scenario="normal", rps=21), "exceeds limits.max_rps"),
    ],
)
def test_cli_rejects_bad_profiles(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], command: str, source: str, message: str
) -> None:
    path = tmp_path / "bad.yaml"
    path.write_text(source, encoding="utf-8")
    args = [command, str(path)]
    if command == "run":
        args.append("--dry-run")
    assert main(args) == 2
    error = capsys.readouterr().err
    assert message in error
    assert "Traceback" not in error


def test_no_arguments_open_the_same_tui_as_explicit_command(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    launches = []
    monkeypatch.setattr(TrafficApp, "run", lambda app: launches.append(app.profiles))

    assert main([]) == 0
    assert main(["tui"]) == 0
    assert len(launches) == 2
    assert launches[0] == launches[1]
    assert launches[0][0].name == "normal.yaml"


def test_tui_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    runner = CliRunner()
    args = ["tui", "--profiles-dir", str(tmp_path)]
    empty = runner.invoke(cli, args)
    assert empty.exit_code == 1
    assert "No YAML profiles" in empty.output

    selected = []
    monkeypatch.setattr(TrafficApp, "run", lambda app: selected.extend(app.profiles))
    path = tmp_path / "custom.yml"
    path.write_bytes(NORMAL.read_bytes())
    (tmp_path / "notes.txt").touch()
    assert runner.invoke(cli, args).exit_code == 0
    assert selected == [path]
