"""Generate a CSV performance report from JSONL traffic events."""

import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import mean


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0

    ordered = sorted(values)
    index = max(0, math.ceil(len(ordered) * p / 100) - 1)
    return ordered[index]


def generate_report(input_path: Path, output_path: Path) -> None:
    groups = defaultdict(list)

    with input_path.open(encoding="utf-8") as file:
        for line in file:
            if not line.strip():
                continue

            event = json.loads(line)

            # Skip dry-run events.
            if event["actual_status"] is None and not event.get("error"):
                continue

            groups[event["scenario"]].append(event)

    fields = [
        "scenario",
        "requests",
        "avg_ms",
        "p50_ms",
        "p95_ms",
        "p99_ms",
        "unexpected_responses",
        "transport_errors",
        "error_rate_pct",
    ]

    with output_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()

        for scenario, events in sorted(groups.items()):
            durations = [
                event["duration_ms"]
                for event in events
                if event["actual_status"] is not None
            ]

            unexpected = sum(
                event["actual_status"] is not None
                and event["actual_status"] != event["expected_status"]
                for event in events
            )

            errors = sum(
                event["actual_status"] is None and bool(event.get("error"))
                for event in events
            )

            writer.writerow({
                "scenario": scenario,
                "requests": len(events),
                "avg_ms": round(mean(durations), 2) if durations else 0,
                "p50_ms": round(percentile(durations, 50), 2),
                "p95_ms": round(percentile(durations, 95), 2),
                "p99_ms": round(percentile(durations, 99), 2),
                "unexpected_responses": unexpected,
                "transport_errors": errors,
                "error_rate_pct": round(
                    (unexpected + errors) / len(events) * 100, 2
                ),
            })


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate CSV traffic report")
    parser.add_argument("input", type=Path, help="Input JSONL file")
    parser.add_argument("output", type=Path, help="Output CSV file")
    args = parser.parse_args()

    generate_report(args.input, args.output)
    print(f"Report saved to {args.output}")


if __name__ == "__main__":
    main()
