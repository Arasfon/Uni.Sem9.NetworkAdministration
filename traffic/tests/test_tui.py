"""Headless Textual tests. Live runs use an in-memory HTTP transport."""

import asyncio
import json
from pathlib import Path

import httpx
import pytest
from textual.widgets import (
    Button,
    Checkbox,
    DataTable,
    Input,
    OptionList,
    ProgressBar,
    RichLog,
    Select,
    Static,
)

from traffic_sim import engine
from traffic_sim.events import RequestEvent
from traffic_sim.transport import HttpTransport
from traffic_sim.tui import Scenarios, TrafficApp, profile_files
from traffic_sim.tui_widgets import request_line


async def test_profile_selection_and_preview(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    def offline(*args, **kwargs):
        pytest.fail("Preview must not open the HTTP transport")

    monkeypatch.setattr(engine, "HttpTransport", offline)
    app = TrafficApp(profile_files())
    async with app.run_test() as pilot:
        assert app.profile.name == "normal"
        await pilot.press("f1")
        assert isinstance(app.screen, Scenarios)
        await pilot.press("escape")
        app.query_one(Select).value = next(p for p in app.profiles if p.stem == "demo_full")
        await pilot.pause()
        assert app.query_one(DataTable).row_count == 6
        path = tmp_path / "events.jsonl"
        await pilot.click("#save")
        app.query_one(Input).value = str(path)
        await pilot.press("f5")
        await app.workers.wait_for_complete()
        assert app.query_one("#state", Static).content == "Preview complete"
        assert app.query_one(RichLog).lines
        events = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        assert len(events) == 30
        assert all(e["actual_status"] is None and e["purpose"] for e in events)
        assert app.stats.total == sum(app.stats.by_class.values()) == 30
        assert app.stats.preview
        assert app.query_one(ProgressBar).progress == 0


async def test_invalid_profile_blocks_start_and_recovers(tmp_path: Path):
    bad = tmp_path / "bad.yml"
    bad.write_text("not a profile")
    good = profile_files()[0]
    app = TrafficApp([bad, good])
    async with app.run_test() as pilot:
        assert app.query_one("#state", Static).content == "Invalid profile"
        assert app.query_one("#start", Button).disabled
        assert app.query_one("#preview", Button).disabled
        app.query_one(Select).value = good
        await pilot.pause()
        assert not app.query_one("#start", Button).disabled
        await pilot.click("#save")
        app.query_one(Input).value = str(tmp_path)
        await pilot.click("#preview")
        await app.workers.wait_for_complete()
        assert app.query_one("#state", Static).content == "Run failed"
        assert not app.query_one(Select).disabled


async def test_live_run_and_stop(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    sent = asyncio.Event()

    def respond(request: httpx.Request) -> httpx.Response:
        sent.set()
        return httpx.Response(503)

    monkeypatch.setattr(
        engine,
        "HttpTransport",
        lambda base_url, **kwargs: HttpTransport(base_url, transport=httpx.MockTransport(respond)),
    )
    app = TrafficApp(profile_files())
    async with app.run_test() as pilot:
        path = tmp_path / "live.jsonl"
        await pilot.click("#save")
        app.query_one(Input).value = str(path)
        await pilot.click("#start")
        await asyncio.wait_for(sent.wait(), timeout=2)
        assert app.query_one("#start", Button).disabled
        assert app.query_one(Select).disabled
        assert not app.query_one("#stop", Button).disabled
        assert app.phases.get_cell("0", "marker") == "▶"
        assert app.query_one(Checkbox).disabled
        await pilot.resize_terminal(125, 35)
        assert app.query_one("#profiles", OptionList).disabled
        await pilot.press("f8")
        await asyncio.wait_for(app.workers.wait_for_complete(), timeout=2)
        assert app.query_one("#state", Static).content == "Stopped"
        assert not app.query_one("#start", Button).disabled
        assert app.query_one("#stop", Button).disabled
        rows = path.read_text(encoding="utf-8").splitlines()
        assert json.loads(rows[0])["actual_status"] == 503
        assert app.stats.unexpected == app.stats.by_class[5] == len(rows)
        assert app.phases.get_cell("0", "marker") == "■"
        assert app.query_one(ProgressBar).progress < 100


async def test_sidebar_switches_to_compact_view_without_reset(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    app = TrafficApp(profile_files())
    async with app.run_test(size=(120, 34)) as pilot:
        await pilot.pause()
        profiles = app.query_one("#profiles", OptionList)
        assert app.focused is profiles
        await pilot.press("down", "down")
        assert app.profile.name == "demo_full"
        assert not app.query_one(Checkbox).value
        assert app.query_one(Input).disabled
        await pilot.press("f5")
        await app.workers.wait_for_complete()
        assert not list(tmp_path.iterdir())
        await pilot.resize_terminal(80, 24)
        assert app.focused is app.query_one(Select)
        assert app.query_one(Select).value.name == "demo_full.yaml"
        assert app.stats.total == 30
        await pilot.click("#save")
        assert not app.query_one(Input).disabled
        await pilot.press("f5")
        await app.workers.wait_for_complete()
        (output,) = tmp_path.glob("traffic-preview-*.jsonl")
        assert len(output.read_text().splitlines()) == 30
        await pilot.resize_terminal(120, 34)
        assert profiles.highlighted == 2
        assert app.query_one(Checkbox).value


async def test_phase_completion_and_counters(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    path = tmp_path / "short.yaml"
    path.write_text("""
name: short
target:
  base_url: http://127.0.0.1
phases:
  - {name: first, scenario: normal, duration_seconds: 0.1, rps: 1}
  - {name: second, scenario: normal, duration_seconds: 0.1, rps: 1}
""")
    app = TrafficApp([path])
    markers = []

    def respond(request: httpx.Request) -> httpx.Response:
        markers.append(tuple(app.phases.get_cell(str(i), "marker") for i in range(2)))
        if len(markers) == 2:
            raise httpx.ConnectError("offline")
        return httpx.Response(200)

    monkeypatch.setattr(
        engine,
        "HttpTransport",
        lambda base_url, **kwargs: HttpTransport(base_url, transport=httpx.MockTransport(respond)),
    )
    async with app.run_test(size=(120, 34)) as pilot:
        await pilot.click("#start")
        await asyncio.wait_for(app.workers.wait_for_complete(), timeout=3)
        assert markers == [("▶", "·"), ("✓", "▶")]
        assert app.phases.get_cell("1", "marker") == "✓"
        assert app.query_one(ProgressBar).progress == 100
        assert app.stats.total == 2
        assert app.stats.by_class[2] == app.stats.errors == 1
        assert app.stats.unexpected == 0
        assert not app.phases.get_cell("1", "phase").style


def test_log_marks_unexpected_codes_only():
    event = RequestEvent(
        request_id="example",
        scenario="normal",
        purpose="Check",
        virtual_host="app.lab",
        location="/",
        method="GET",
        expected_status=200,
        actual_status=404,
        duration_ms=1.5,
    )
    colors = {"text-warning": "#ffeeaa"}
    line = request_line(event, colors, 130)
    assert "404" in line.plain and "! expected 200" in line.plain
    assert any("#ffeeaa" in span.style for span in line.spans)
    event.expected_status = 404
    assert "! expected" not in request_line(event, colors, 130).plain
