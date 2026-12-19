"""Unit tests for JSONL-to-CSV traffic report generation."""

import csv
import json
from pathlib import Path

from traffic_sim.report import generate_report, percentile


def test_percentile_empty_and_ordered() -> None:
    assert percentile([], 95) == 0.0
    assert percentile([10.0, 20.0, 30.0, 40.0, 50.0], 50) == 30.0
    assert percentile([10.0, 20.0, 30.0, 40.0, 50.0], 95) == 50.0


def test_generate_report_groups_skips_dry_run_and_counts_errors(tmp_path: Path) -> None:
    events = [
        # Dry-run event should be ignored
        {
            "scenario": "normal",
            "expected_status": 200,
            "actual_status": None,
            "duration_ms": 0.0,
            "error": None,
        },
        # Normal OK responses
        {
            "scenario": "normal",
            "expected_status": 200,
            "actual_status": 200,
            "duration_ms": 10.0,
            "error": None,
        },
        {
            "scenario": "normal",
            "expected_status": 200,
            "actual_status": 200,
            "duration_ms": 30.0,
            "error": None,
        },
        # Unexpected response + transport error (and legacy record without "error" key)
        {
            "scenario": "fault",
            "expected_status": 200,
            "actual_status": 500,
            "duration_ms": 100.0,
        },
        {
            "scenario": "fault",
            "expected_status": 200,
            "actual_status": None,
            "duration_ms": 50.0,
            "error": "ConnectError: refused",
        },
    ]
    jsonl = tmp_path / "run.jsonl"
    jsonl.write_text("\n".join(json.dumps(e) for e in events) + "\n\n", encoding="utf-8")
    out_csv = tmp_path / "report.csv"

    generate_report(jsonl, out_csv)

    with out_csv.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))

    assert [r["scenario"] for r in rows] == ["fault", "normal"]

    fault = rows[0]
    assert fault["requests"] == "2"
    assert fault["avg_ms"] == "100.0"
    assert fault["unexpected_responses"] == "1"
    assert fault["transport_errors"] == "1"
    assert fault["error_rate_pct"] == "100.0"

    normal = rows[1]
    assert normal["requests"] == "2"
    assert normal["avg_ms"] == "20.0"
    assert normal["p50_ms"] == "10.0"
    assert normal["p95_ms"] == "30.0"
    assert normal["p99_ms"] == "30.0"
    assert normal["unexpected_responses"] == "0"
    assert normal["transport_errors"] == "0"
    assert normal["error_rate_pct"] == "0.0"
