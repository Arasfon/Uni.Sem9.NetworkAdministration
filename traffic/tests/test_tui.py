"""Headless Textual tests. Live runs use an in-memory HTTP transport."""

import asyncio
import json
from pathlib import Path

import httpx
import pytest
from textual.widgets import Button, DataTable, Input, RichLog, Select, Static

from traffic_sim import engine
from traffic_sim.transport import HttpTransport
from traffic_sim.tui import Scenarios, TrafficApp, profile_files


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
        app.query_one(Input).value = str(path)
        await pilot.press("f5")
        await app.workers.wait_for_complete()
        assert app.query_one("#state", Static).content == "Preview complete"
        assert app.query_one(RichLog).lines
        events = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        assert len(events) == 30
        assert all(e["actual_status"] is None and e["purpose"] for e in events)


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
        app.query_one(Input).value = str(path)
        await pilot.click("#start")
        await asyncio.wait_for(sent.wait(), timeout=2)
        assert app.query_one("#start", Button).disabled
        assert app.query_one(Select).disabled
        assert not app.query_one("#stop", Button).disabled
        await pilot.press("f8")
        await asyncio.wait_for(app.workers.wait_for_complete(), timeout=2)
        assert app.query_one("#state", Static).content == "Stopped"
        assert not app.query_one("#start", Button).disabled
        assert app.query_one("#stop", Button).disabled
        rows = path.read_text(encoding="utf-8").splitlines()
        assert json.loads(rows[0])["actual_status"] == 503
        assert f"Unexpected {len(rows)}" in app.query_one("#metrics", Static).content
