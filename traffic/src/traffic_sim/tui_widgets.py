"""Run progress, HTTP counters and request rendering for the terminal UI."""

from collections import Counter
from datetime import datetime
from math import ceil
from time import monotonic

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widgets import ProgressBar, Static

from traffic_sim.config import PhaseConfig
from traffic_sim.events import RequestEvent

STATUS_COLORS = {2: "text-success", 3: "text-accent", 4: "text-warning", 5: "text-error"}


def format_time(seconds: int) -> str:
    minutes, seconds = divmod(seconds, 60)
    return f"{minutes:02d}:{seconds:02d}"


class Timeline(Horizontal):
    """Measure wall time separately from the scheduled time spent in each phase."""

    def compose(self) -> ComposeResult:
        yield Static(id="current", markup=False)
        yield ProgressBar(total=100, show_eta=False, show_percentage=False)
        yield Static(id="timing", markup=False)

    def on_mount(self) -> None:
        self.timer = self.set_interval(0.25, self._tick, pause=True)

    def reset(self, phases: list[PhaseConfig], preview: bool = False) -> None:
        self.timer.pause()
        self.index: int | None = None
        self.durations = [phase.duration_seconds for phase in phases]
        self.total = sum(self.durations)
        self.query_one(ProgressBar).update(progress=0)
        self.query_one("#current", Static).update("Offline preview" if preview else "Run progress")
        self.query_one("#timing", Static).update(
            "No HTTP sent" if preview else f"0%   {format_time(ceil(self.total))} planned"
        )

    def begin_phase(self, index: int) -> None:
        self.index = index
        self.phase_start = monotonic()
        if index == 0:
            self.run_start = self.phase_start
            self.timer.resume()
        self.before = sum(self.durations[:index])
        self.query_one("#current", Static).update(f"Phase {index + 1} of {len(self.durations)}")
        self._tick()

    def _tick(self, *, finished: bool = False, stopped: bool = False) -> None:
        if self.index is None:
            return
        now = monotonic()
        elapsed = format_time(int(now - self.run_start))
        # Responses may still be in flight after a phase's scheduling deadline.
        spent = self.before + min(now - self.phase_start, self.durations[self.index])
        percent = 100 if finished else min(99, int(100 * spent / self.total))
        self.query_one(ProgressBar).update(progress=percent)
        timing = f"{percent}%   {elapsed} elapsed"
        if not (finished or stopped):
            timing += f"   ~{format_time(ceil(max(0, self.total - spent)))} left"
        self.query_one("#timing", Static).update(timing)

    def finish(self, completed: bool) -> None:
        self.timer.pause()
        self._tick(finished=completed, stopped=not completed)
        self.index = None


class RunStats(Horizontal):
    """Count expected failures separately from unexpected responses and network errors."""

    def compose(self) -> ComposeResult:
        for key in ("total", "ok", "client", "server", "latency", "unexpected", "errors"):
            yield Static(id=key)

    def reset(self, preview: bool = False) -> None:
        self.preview = preview
        self.total = self.errors = self.unexpected = 0
        self.duration_ms = 0.0
        self.by_class: Counter[int] = Counter()
        self.show_counts()

    def record(self, event: RequestEvent) -> None:
        self.total += 1
        self.duration_ms += event.duration_ms
        if event.error:
            self.errors += 1
        elif self.preview:
            self.by_class[event.expected_status // 100] += 1
        elif event.actual_status is not None:
            self.by_class[event.actual_status // 100] += 1
            if event.actual_status != event.expected_status:
                self.unexpected += 1

    def show_counts(self) -> None:
        average = "—" if self.preview or not self.total else f"{self.duration_ms / self.total:.1f}"
        values = (
            ("Planned" if self.preview else "Requests", self.total),
            ("2xx", self.by_class[2]),
            ("4xx", self.by_class[4]),
            ("5xx", self.by_class[5]),
            ("Avg ms", average),
            ("Unexpected", "—" if self.preview else self.unexpected),
            ("Errors", "—" if self.preview else self.errors),
        )
        for widget, (label, value) in zip(self.query(Static), values, strict=True):
            widget.update(f"{label}\n[bold]{value}[/bold]")


def request_line(event: RequestEvent, colors: dict[str, str], width: int) -> Text:
    """Style only the status and the mismatch indicator. Render user fields literally."""
    preview = event.actual_status is None and not event.error
    status = event.expected_status if preview else event.actual_status
    clock = datetime.fromisoformat(event.timestamp).astimezone().strftime("%H:%M:%S")
    line = Text()
    line.append(f"{clock}  ", style="dim")
    tone = STATUS_COLORS.get(status // 100, "text-accent") if status else "text-error"
    line.append(f"{status or 'ERR'}", style=f"bold {colors[tone]}")
    line.append(f"  {event.method:<6} {event.virtual_host + event.location:<28}")
    if preview:
        line.append("  planned")
    else:
        line.append(f"  {event.duration_ms:6.1f} ms")
    if event.error:
        line.append(f"  {event.error}", style=f"bold {colors['text-error']}")
    elif status != event.expected_status:
        line.append(f"  ! expected {event.expected_status}", style="bold reverse")
    details = f"{event.scenario}  ·  {event.purpose}"
    line.append("  " if len(line) + len(details) + 2 <= width else "\n    ")
    line.append(details)
    return line
