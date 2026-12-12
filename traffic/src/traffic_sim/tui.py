"""Interactive profile browser and runner for the NGINX lab."""

import asyncio
from pathlib import Path

from textual import on, work
from textual.app import App, ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, DataTable, Footer, Header, Input, RichLog, Select, Static

from traffic_sim.config import ProfileConfig
from traffic_sim.engine import load_checked_profile, run_profile
from traffic_sim.events import RequestEvent, format_event, format_summary
from traffic_sim.registry import list_scenarios


def profile_files(directory: Path | None = None) -> list[Path]:
    """Find profiles in a custom directory, an installed wheel or a source checkout."""
    if directory is None:
        directory = Path(__file__).with_name("profiles")
        if not directory.is_dir():
            directory = Path(__file__).resolve().parents[2] / "profiles"
    files = (
        p for p in directory.iterdir() if p.suffix.lower() in {".yaml", ".yml"} and p.is_file()
    )
    return sorted(files, key=lambda p: (p.name != "normal.yaml", p.name))


class Scenarios(ModalScreen[None]):
    BINDINGS = [("escape", "dismiss", "Close")]

    def compose(self) -> ComposeResult:
        with VerticalScroll():
            yield Static("[bold]Available scenarios[/bold]     Esc to close")
            for name, scenario in list_scenarios().items():
                yield Static(f"\n[bold cyan]{name}[/bold cyan]  {scenario.description}")
            yield Button("Close")

    @on(Button.Pressed)
    def close_list(self) -> None:
        self.dismiss()


class TrafficApp(App[None]):
    TITLE = "NGINX traffic simulator"
    BINDINGS = [
        ("f1", "scenarios", "Scenarios"),
        ("f5", "preview", "Preview"),
        ("f8", "stop", "Stop"),
        ("ctrl+q", "quit", "Quit"),
    ]
    CSS = """
    Screen { padding: 0 1; overflow-y: auto; }
    Header, Footer { background: $panel; }
    Horizontal { height: 3; }
    Select { width: 2fr; margin-right: 1; }
    Input { width: 3fr; }
    #profile > SelectCurrent, #jsonl {
        border-title-color: $text;
        border-title-style: bold;
    }
    #target { color: $accent; padding: 0 1; }
    DataTable { height: auto; min-height: 4; max-height: 38vh; border: round $primary; }
    #actions { height: 1; }
    Button { min-width: 12; margin-right: 1; }
    #state { width: 1fr; text-align: right; text-style: bold; }
    #metrics { padding: 0 1; color: $text-muted; }
    RichLog { height: 1fr; min-height: 5; border: round $primary; padding: 0 1; }
    Scenarios { align: center middle; }
    Scenarios VerticalScroll {
        width: 90%; height: auto; max-height: 90%; padding: 1 2;
        background: $surface; border: round $accent;
    }
    Scenarios Button { margin-top: 1; }
    """

    def __init__(self, profiles: list[Path]) -> None:
        super().__init__()
        self.profiles = profiles
        self.profile: ProfileConfig | None = None
        self.stop_event: asyncio.Event | None = None
        self._quit_after_run = False

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True, icon="⇄")
        with Horizontal():
            yield Select(((p.name, p) for p in self.profiles), allow_blank=False, id="profile")
            yield Input(placeholder="Optional JSONL output path", id="jsonl")
        yield Static(id="target", markup=False)
        yield DataTable(id="phases", zebra_stripes=True, show_cursor=False)
        with Horizontal(id="actions"):
            yield Button("Preview", id="preview", variant="primary", compact=True, disabled=True)
            yield Button("Start live", id="start", variant="success", compact=True, disabled=True)
            yield Button("Stop", id="stop", variant="error", compact=True, disabled=True)
            yield Static(id="state", markup=False)
        yield Static(id="metrics", markup=False)
        yield RichLog(id="events", wrap=True, min_width=1, max_lines=500)
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("SelectCurrent").border_title = "Profile"
        self.query_one(Input).border_title = "Save events"
        phases = self.query_one(DataTable)
        phases.border_title = "Phase plan"
        phases.add_columns("Phase", "Scenario", "Duration", "Req/s")
        self.query_one(RichLog).border_title = "Request log"

    @on(Select.Changed)
    def select_profile(self, event: Select.Changed) -> None:
        if not isinstance(event.value, Path):
            return
        phases = self.query_one(DataTable)
        phases.clear()
        log = self.query_one(RichLog)
        log.clear()
        self.query_one("#metrics", Static).update("")
        try:
            self.profile = load_checked_profile(event.value)
        except ValueError as exc:
            self.profile = None
            self.query_one("#target", Static).update("Check the selected YAML file.")
            self.query_one("#state", Static).update("Invalid profile")
            log.write(str(exc))
        else:
            for phase in self.profile.phases:
                phases.add_row(
                    phase.name, phase.scenario, f"{phase.duration_seconds:g}s", f"{phase.rps:g}"
                )
            target = self.profile.target
            seconds = sum(p.duration_seconds for p in self.profile.phases)
            self.query_one("#target", Static).update(
                f"{target.base_url}   /   {', '.join(target.allowed_hosts)}   /   {seconds:g}s"
            )
            self.query_one("#state", Static).update("Ready")
            limits = self.profile.limits
            self.query_one("#metrics", Static).update(
                f"Limits   {limits.max_rps:g} req/s   ·   {limits.max_concurrency} concurrent"
                f"   ·   {limits.max_duration_seconds}s maximum"
            )
            log.write(self.profile.description)
            log.write("Preview is offline. Start live sends requests to the target.")
        self._update_controls()

    def _update_controls(self) -> None:
        busy = self.stop_event is not None
        self.query_one(Select).disabled = busy
        self.query_one(Input).disabled = busy
        self.query_one("#start", Button).disabled = busy or self.profile is None
        self.query_one("#preview", Button).disabled = busy or self.profile is None
        self.query_one("#stop", Button).disabled = (
            self.stop_event is None or self.stop_event.is_set()
        )

    def action_scenarios(self) -> None:
        self.push_screen(Scenarios())

    @on(Button.Pressed, "#preview")
    def action_preview(self) -> None:
        self._start(dry_run=True)

    @on(Button.Pressed, "#start")
    def start_live(self) -> None:
        self._start(dry_run=False)

    def _start(self, *, dry_run: bool) -> None:
        if self.stop_event is not None or self.profile is None:
            return
        output = self.query_one(Input).value.strip()
        self.stop_event = asyncio.Event()
        self._update_controls()
        self.query_one(RichLog).clear()
        self.query_one("#state", Static).update("Preview" if dry_run else "Running")
        self.query_one("#metrics", Static).update("Waiting for events…")
        self._execute(self.profile, self.stop_event, dry_run, output)

    @on(Button.Pressed, "#stop")
    def action_stop(self) -> None:
        if self.stop_event is not None:
            self.stop_event.set()
            self.query_one("#state", Static).update("Stopping…")
            self._update_controls()

    async def action_quit(self) -> None:
        if self.stop_event is None:
            self.exit()
        else:
            self._quit_after_run = True
            self.action_stop()

    @work
    async def _execute(
        self, profile: ProfileConfig, stop: asyncio.Event, dry_run: bool, output: str
    ) -> None:
        log = self.query_one(RichLog)
        state = self.query_one("#state", Static)
        metrics = self.query_one("#metrics", Static)
        total = unexpected = errors = 0

        def display(event: RequestEvent) -> None:
            nonlocal total, unexpected, errors
            total += 1
            if event.error:
                errors += 1
            elif event.actual_status is not None and event.actual_status != event.expected_status:
                unexpected += 1
            metrics.update(
                f"{event.phase}    Total {total}    Unexpected {unexpected}    Errors {errors}"
            )
            log.write(format_event(event))

        try:
            events = await run_profile(
                profile,
                dry_run=dry_run,
                jsonl_path=Path(output).expanduser() if output else None,
                stop_event=stop,
                on_event=display,
            )
        except (OSError, ValueError, RuntimeError) as exc:
            state.update("Run failed")
            metrics.update("Check the request log.")
            log.write(str(exc))
        else:
            finished = "Preview complete" if dry_run else "Done"
            state.update("Stopped" if stop.is_set() else finished)
            if not events:
                metrics.update("No requests sent.")
            log.write(format_summary(events))
        finally:
            self.stop_event = None
            self._update_controls()
            if self._quit_after_run:
                self.exit()
