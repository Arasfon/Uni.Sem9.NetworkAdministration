"""Command-line interface for traffic-simulator."""

import asyncio
from pathlib import Path

import click

from traffic_sim.config import ProfileConfig
from traffic_sim.engine import load_checked_profile, run_profile
from traffic_sim.events import format_summary
from traffic_sim.rate_limit import run_rate_limit
from traffic_sim.registry import list_scenarios

PROFILE = click.Path(exists=True, dir_okay=False, readable=True, path_type=Path)


@click.group(invoke_without_command=True, context_settings={"help_option_names": ["-h", "--help"]})
@click.pass_context
def cli(ctx: click.Context) -> None:
    """Simulate HTTP traffic for the NGINX lab. Run without arguments to open the TUI."""
    if ctx.invoked_subcommand is None:
        ctx.invoke(tui)


@cli.command("list")
def show_scenarios() -> None:
    """List available traffic scenarios."""
    for name, scenario in list_scenarios().items():
        click.echo(f"{name:20s} {scenario.description}")


def _read_profile(path: Path) -> ProfileConfig:
    try:
        return load_checked_profile(path)
    except ValueError as exc:
        raise click.BadParameter(str(exc), param_hint="PROFILE") from exc


@cli.command()
@click.argument("profile", type=PROFILE)
def validate(profile: Path) -> None:
    """Validate a YAML profile, scenarios and safety limits."""
    config = _read_profile(profile)
    click.echo(f"OK: {config.name} ({len(config.phases)} phase(s))")


@cli.command("rate-limit")
@click.argument("profile", type=PROFILE)
@click.option(
    "--jsonl",
    type=click.Path(dir_okay=False, path_type=Path),
    help="Append events to a JSONL file.",
)
def rate_limit(profile: Path, jsonl: Path | None) -> None:
    """Request the limited API and retry once on HTTP 429."""
    config = _read_profile(profile)
    exit_code = asyncio.run(run_rate_limit(config, jsonl))
    if exit_code != 0:
        raise SystemExit(exit_code)


@cli.command()
@click.argument("profile", type=PROFILE)
@click.option("--dry-run", is_flag=True, help="Preview requests without sending HTTP traffic.")
@click.option(
    "--jsonl",
    type=click.Path(dir_okay=False, path_type=Path),
    help="Append events to a JSONL file.",
)
def run(profile: Path, dry_run: bool, jsonl: Path | None) -> None:
    """Run a traffic profile against server-A."""
    config = _read_profile(profile)
    try:
        events = asyncio.run(run_profile(config, dry_run=dry_run, jsonl_path=jsonl))
    except OSError as exc:
        raise click.ClickException(str(exc)) from exc
    click.echo(format_summary(events))


@cli.command()
@click.option(
    "--profiles-dir",
    type=click.Path(exists=True, file_okay=False, readable=True, path_type=Path),
    help="Load YAML profiles from this directory instead of the bundled profiles.",
)
def tui(profiles_dir: Path | None) -> None:
    """Browse profiles and run the simulator in a terminal UI."""
    from traffic_sim.tui import TrafficApp, profile_files

    try:
        files = profile_files(profiles_dir)
    except OSError as exc:
        raise click.ClickException(str(exc)) from exc
    if not files:
        raise click.ClickException("No YAML profiles found. Check --profiles-dir.")
    TrafficApp(files).run()


def main(argv: list[str] | None = None) -> int:
    """Keep the console script and the programmatic main(argv) interface."""
    try:
        return cli.main(args=argv, prog_name="traffic-simulator", standalone_mode=False) or 0
    except click.ClickException as exc:
        exc.show()
        return exc.exit_code
    except click.Abort:
        click.echo("Aborted!", err=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
