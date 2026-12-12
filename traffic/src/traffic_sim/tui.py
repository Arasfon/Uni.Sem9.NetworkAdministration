"""Interactive profile browser and runner for the NGINX lab."""

import asyncio
from datetime import datetime
from pathlib import Path

from rich.text import Text
from textual import events, on, work
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import (
    Button,
    Checkbox,
    DataTable,
    Footer,
    Header,
    Input,
    OptionList,
    RichLog,
    Select,
    Static,
)

from traffic_sim.config import ProfileConfig
from traffic_sim.engine import load_checked_profile, run_profile
from traffic_sim.events import RequestEvent, format_summary
from traffic_sim.registry import list_scenarios
from traffic_sim.tui_widgets import RunStats, Timeline, request_line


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
    WIDE = 100
    TALL = 30
    BINDINGS = [
        ("f1", "scenarios", "Scenarios"),
        ("f5", "preview", "Preview"),
        ("f8", "stop", "Stop"),
        ("ctrl+q", "quit", "Quit"),
    ]
    CSS_PATH = "tui.tcss"
    HORIZONTAL_BREAKPOINTS = [(0, "narrow"), (WIDE, "wide")]
    VERTICAL_BREAKPOINTS = [(0, "short"), (TALL, "tall")]

    def __init__(self, profiles: list[Path]) -> None:
        super().__init__()
        self.profiles = profiles
        self.profile: ProfileConfig | None = None
        self.stop_event: asyncio.Event | None = None
        self._quit_after_run = False

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True, icon="⇄")
        with Horizontal(id="headline"):
            yield Static(id="target", markup=False)
            yield Static(id="state", markup=False)
        yield Select(((p.name, p) for p in self.profiles), allow_blank=False, id="profile")
        with Horizontal(id="planner"):
            with Vertical(id="library"):
                yield OptionList(*(p.name for p in self.profiles), markup=False, id="profiles")
                yield Static(id="description", markup=False)
            yield DataTable(id="phases", zebra_stripes=True, cursor_type="none")
        yield Timeline()
        yield RunStats(id="metrics")
        yield RichLog(id="events", wrap=True, min_width=1, max_lines=500)
        with Horizontal(id="actions"):
            yield Button("Preview", id="preview", variant="primary", compact=True, disabled=True)
            yield Button("Start live", id="start", variant="success", compact=True, disabled=True)
            yield Button("Stop", id="stop", variant="error", compact=True, disabled=True)
            yield Checkbox("Save JSONL", id="save", compact=True)
            yield Input(placeholder="Auto filename", id="jsonl", disabled=True)
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("SelectCurrent").border_title = "Profile"
        self.query_one("#library").border_title = "Profiles"
        self.query_one(Input).border_title = "JSONL file (optional)"
        self.query_one(Input).tooltip = "Leave blank for a new file in the current directory."
        self.query_one("#errors").tooltip = "Requests without an HTTP response."
        self.query_one("#unexpected").tooltip = "Responses with a different status than expected."
        self.phases = self.query_one(DataTable)
        self.phases.border_title = "Execution plan"
        self.phases.add_column("", key="marker", width=1)
        self.phases.add_column("Phase", key="phase")
        self.phases.add_columns("Scenario", "Duration", "Req/s")
        self.request_log = self.query_one(RichLog)
        self.timeline = self.query_one(Timeline)
        self.stats = self.query_one(RunStats)
        self.refresh_stats = self.set_interval(0.25, self.stats.show_counts, pause=True)
        self.call_after_refresh(self._focus_profile)

    def _focus_profile(self) -> None:
        if self.focused is None or self.focused.id in {"profile", "profiles"}:
            self.query_one("#profiles" if self.size.width >= self.WIDE else "#profile").focus()

    def on_resize(self, event: events.Resize) -> None:
        compact = event.size.height < self.TALL
        self.query_one(Input).compact = compact
        self.query_one(Checkbox).compact = compact
        for button in self.query("#actions Button"):
            button.compact = compact
        self.query_one(DataTable).cell_padding = 2 if event.size.width >= 120 else 1
        self.call_after_refresh(self._focus_profile)

    @on(OptionList.OptionHighlighted, "#profiles")
    def highlight_profile(self, event: OptionList.OptionHighlighted) -> None:
        self.query_one(Select).value = self.profiles[event.option_index]

    @on(Select.Changed, "#profile")
    def select_profile(self, event: Select.Changed) -> None:
        if not isinstance(event.value, Path):
            return
        self.query_one("#profiles", OptionList).highlighted = self.profiles.index(event.value)
        self.request_log.clear()
        self.request_log.border_title = "Request log"
        self.request_log.border_subtitle = ""
        self.stats.reset()
        target = self.query_one("#target", Static)
        description = self.query_one("#description", Static)
        try:
            self.profile = load_checked_profile(event.value)
        except ValueError as exc:
            self.profile = None
            self._set_state("Invalid profile", failed=True)
            target.update("Check the selected YAML file.")
            description.update("Invalid profile")
            self.request_log.write(str(exc))
        else:
            config = self.profile.target
            target.update(f"Target   {config.base_url}   ·   {', '.join(config.allowed_hosts)}")
            self._set_state("Ready")
            description.update(self.profile.description)
            self.request_log.write(self.profile.description)
            self.request_log.write("F5 previews offline. Start live sends requests to the target.")
        self._reset_plan()
        self._update_controls()

    def _set_state(self, label: str, *, failed: bool = False) -> None:
        state = self.query_one("#state", Static)
        state.update(label)
        state.set_class(label == "Running", "live")
        state.set_class(failed, "failed")

    def _reset_plan(self, preview: bool = False) -> None:
        self.phases.clear()
        self.phases.border_subtitle = ""
        self.timeline.reset(self.profile.phases if self.profile else [], preview)
        if self.profile is None:
            return
        limits = self.profile.limits
        self.phases.border_subtitle = (
            f"Limits  {limits.max_rps:g} req/s  ·  {limits.max_concurrency} concurrent"
            f"  ·  {limits.max_duration_seconds}s"
        )
        for index, phase in enumerate(self.profile.phases):
            self.phases.add_row(
                "·",
                Text(phase.name),
                Text(phase.scenario),
                f"{phase.duration_seconds:g}s",
                f"{phase.rps:g}",
                key=str(index),
            )
        self.phases.move_cursor(row=0)

    def _mark_phase(self, index: int, marker: str) -> None:
        # A table cursor can be moved by the user. Mark the actual phase independently.
        name = self.profile.phases[index].name
        style = "bold reverse" if marker == "▶" else ""
        self.phases.update_cell(str(index), "marker", marker)
        self.phases.update_cell(str(index), "phase", Text(name, style=style))

    def _begin_phase(self, index: int) -> None:
        if index:
            self._mark_phase(index - 1, "✓")
        self._mark_phase(index, "▶")
        self.phases.move_cursor(row=index)
        self.timeline.begin_phase(index)

    def _finish_phase(self, completed: bool) -> None:
        if self.timeline.index is not None:
            self._mark_phase(self.timeline.index, "✓" if completed else "■")
            self.timeline.finish(completed)

    @on(Checkbox.Changed, "#save")
    def _update_controls(self) -> None:
        busy = self.stop_event is not None
        self.query_one(Select).disabled = busy
        self.query_one("#profiles", OptionList).disabled = busy
        save = self.query_one(Checkbox)
        save.disabled = busy
        self.query_one(Input).disabled = busy or not save.value
        self.query_one("#start", Button).disabled = busy or self.profile is None
        self.query_one("#preview", Button).disabled = busy or self.profile is None
        self.query_one("#stop", Button).disabled = (
            self.stop_event is None or self.stop_event.is_set()
        )

    def _output_path(self, dry_run: bool) -> Path | None:
        if not self.query_one(Checkbox).value:
            return None
        output = self.query_one(Input).value.strip()
        if output:
            return Path(output).expanduser()
        mode = "preview" if dry_run else "run"
        return Path.cwd() / f"traffic-{mode}-{datetime.now():%Y%m%d-%H%M%S-%f}.jsonl"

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
        self.stop_event = asyncio.Event()
        self._update_controls()
        self._reset_plan(dry_run)
        self.stats.reset(dry_run)
        self.request_log.clear()
        self.request_log.border_title = "Preview · expected codes" if dry_run else "Request log"
        self.request_log.border_subtitle = ""
        self._set_state("Preview" if dry_run else "Running")
        self._execute(self.profile, self.stop_event, dry_run)

    @on(Button.Pressed, "#stop")
    def action_stop(self) -> None:
        if self.stop_event is not None:
            self.stop_event.set()
            self._set_state("Stopping…")
            self._finish_phase(completed=False)
            self._update_controls()

    async def action_quit(self) -> None:
        if self.stop_event is None:
            self.exit()
        else:
            self._quit_after_run = True
            self.action_stop()

    def _display_event(self, event: RequestEvent) -> None:
        self.stats.record(event)
        width = max(1, self.request_log.scrollable_content_region.width)
        self.request_log.write(request_line(event, self.theme_variables, width), width=width)

    @work
    async def _execute(self, profile: ProfileConfig, stop: asyncio.Event, dry_run: bool) -> None:
        self.refresh_stats.resume()
        try:
            output = self._output_path(dry_run)
            if output:
                self.request_log.border_subtitle = output.name
            results = await run_profile(
                profile,
                dry_run=dry_run,
                jsonl_path=output,
                stop_event=stop,
                on_event=self._display_event,
                on_phase_start=self._begin_phase,
            )
        except (OSError, ValueError, RuntimeError) as exc:
            self._finish_phase(completed=False)
            self._set_state("Run failed", failed=True)
            self.request_log.write(str(exc))
        else:
            self._finish_phase(completed=not stop.is_set())
            finished = "Preview complete" if dry_run else "Done"
            self._set_state("Stopped" if stop.is_set() else finished)
            if not dry_run:
                self.request_log.write(format_summary(results))
            if output:
                self.request_log.write(f"Saved events to {output.absolute()}")
        finally:
            self.refresh_stats.pause()
            self.stats.show_counts()
            self.stop_event = None
            self._update_controls()
            if self._quit_after_run:
                self.exit()
