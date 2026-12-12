"""Command-line interface for traffic-simulator."""

import argparse
import asyncio
import sys
from pathlib import Path

from traffic_sim.config import load_profile
from traffic_sim.engine import run_profile, validate_profile_scenarios
from traffic_sim.events import format_summary
from traffic_sim.rate_limit import run_rate_limit
from traffic_sim.registry import list_scenarios


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="traffic-simulator",
        description="HTTP traffic simulator for Uni.Sem9.NetworkAdministration",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="List available traffic scenarios")

    limit_p = sub.add_parser("rate-limit", help="Request the limited API and retry once on 429")
    limit_p.add_argument("profile", type=Path, help="Profile supplying the target and limits")
    limit_p.add_argument("--jsonl", type=Path, help="Optional path for JSONL output")

    val_p = sub.add_parser("validate", help="Validate a YAML profile and its safety limits")
    val_p.add_argument("profile", type=Path, help="Path to YAML profile")

    run_p = sub.add_parser("run", help="Run a traffic profile against server-A")
    run_p.add_argument("profile", type=Path, help="Path to YAML profile")
    run_p.add_argument("--dry-run", action="store_true", help="Plan requests without sending HTTP")
    run_p.add_argument("--jsonl", type=Path, default=None, help="Optional path for JSONL output")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "list":
        for name, scenario in list_scenarios().items():
            print(f"{name:20s} {scenario.description}")
        return 0

    if args.command == "rate-limit":
        return asyncio.run(run_rate_limit(load_profile(args.profile), args.jsonl))

    if args.command == "validate":
        profile = load_profile(args.profile)
        validate_profile_scenarios(profile)
        print(f"OK: {profile.name} ({len(profile.phases)} phase(s))")
        return 0

    if args.command == "run":
        profile = load_profile(args.profile)
        events = asyncio.run(
            run_profile(profile, dry_run=args.dry_run, jsonl_path=args.jsonl)
        )
        print(format_summary(events))
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
