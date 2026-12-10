#!/usr/bin/env python3
"""Probe from client-B, then verify recorded hops and metrics on server-A."""

import argparse
import json
import re
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

CASES = [
    ("app.lab", "/", "GET", 200, ["front", "back"]),
    ("api.lab", "/api", "GET", 200, ["front", "back", "app"]),
    ("api.lab", "/api", "POST", 200, ["front", "back", "app"]),
    ("api.lab", "/api?bad=1", "GET", 400, ["front", "back", "app"]),
    ("api.lab", "/api", "DELETE", 405, ["front", "back", "app"]),
    ("api.lab", "/fault?code=500", "GET", 500, ["front", "back", "app"]),
    ("api.lab", "/api", "GET", 200, ["front", "back", "app"]),
]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def probe(target, host, path, method, status, roles, supplied_id=True, invalid_id=False):
    request_id = "verify-" + uuid.uuid4().hex
    headers = {"Host": host}
    if supplied_id:
        headers["X-Request-ID"] = "invalid id" if invalid_id else request_id
    request = urllib.request.Request(target.rstrip("/") + path, headers=headers, method=method)
    try:
        response = urllib.request.urlopen(request, timeout=15)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        body = response.read().decode()
        require(response.status == status, f"{host}{path}: {response.status}, expected {status}")
        ids = response.headers.get_all("X-Request-ID") or []
        require(len(ids) == 1 and ids[0], f"Missing or duplicate response ID: {ids}")
        if supplied_id and not invalid_id:
            require(ids[0] == request_id, "Response request ID changed")
        else:
            require(re.fullmatch(r"[a-f0-9]{32}", ids[0]), "Invalid generated request ID")
        if path == "/":
            require("text/html" in response.headers.get("Content-Type", ""), "Expected HTML")
        if path == "/api" and status == 200:
            require(json.loads(body)["service"] == "lab-backend", "API bypasses Python")
    return {
        "request_id": ids[0],
        "host": host,
        "path": path.split("?")[0],
        "method": method,
        "status": status,
        "roles": roles,
    }


def get_json(url):
    with urllib.request.urlopen(url, timeout=10) as response:
        return json.load(response)


def wait_for(check, attempts=30):
    for attempt in range(attempts):
        try:
            return check()
        except (RuntimeError, urllib.error.URLError, OSError):
            if attempt == attempts - 1:
                raise
            time.sleep(2)


def check_event(event, loki_url):
    query = '{service=~"nginx-front|nginx-back|lab-backend"} | json | request_id = ' + json.dumps(
        event["request_id"]
    )
    params = urllib.parse.urlencode(
        {"query": query, "limit": 100, "start": int((time.time() - 600) * 1e9)}
    )
    result = get_json(loki_url + "/loki/api/v1/query_range?" + params)["data"]["result"]
    observed = {}
    for stream in result:
        role = stream["stream"]["role"]
        require(stream["stream"].get("node"), "Node label missing")
        for _, line in stream["values"]:
            record = json.loads(line)
            observed.setdefault(role, []).append(record)
    require(set(observed) == set(event["roles"]), f"{event['request_id']}: roles {list(observed)}")
    for role, records in observed.items():
        require(len(records) == 1, f"Duplicate {role} event")
        record = records[0]
        for name in [
            "timestamp",
            "host",
            "server",
            "uri_path",
            "http_method",
            "http_status",
            "src",
            "request_id",
            "upstream_addr",
            "upstream_status",
            "upstream_response_time",
        ]:
            require(name in record, f"Missing field {name} in {role}")
        require(record["host"] == event["host"], f"Host changed in {role}")
        require(record["uri_path"] == event["path"], f"Path changed in {role}")
        require(record["http_method"] == event["method"], f"Method changed in {role}")
        require(record["http_status"] == event["status"], f"Status mismatch in {role}")
        if role == "front":
            require(record["upstream_addr"] == "127.0.0.1:8081", "Wrong front upstream")
        if role == "back" and "app" in event["roles"]:
            require(record["upstream_addr"] == "127.0.0.1:8080", "Wrong back upstream")
        if role == "app" and event["status"] == 500:
            require(record["reason"] == "simulated_backend_failure", "500 reason missing")
    return {"request_id": event["request_id"], "status": event["status"], "roles": sorted(observed)}


def check_targets(prometheus_url):
    targets = get_json(prometheus_url + "/api/v1/targets")["data"]["activeTargets"]
    required = [t for t in targets if t["labels"]["job"] in {"nginx", "nginx-log"}]
    require(len(required) == 3 and all(t["health"] == "up" for t in required), "Exporters not UP")
    for role in ["front", "back"]:
        for query in [
            f'nginx_up{{role="{role}"}}',
            f'sum(nginx_http_response_count_total{{role="{role}"}})',
        ]:
            result = get_json(
                prometheus_url + "/api/v1/query?" + urllib.parse.urlencode({"query": query})
            )["data"]["result"]
            require(result and float(result[0]["value"][1]) > 0, f"Missing metrics: {query}")
    return "3 exporters UP; both nginx instances and request counters available"


def verify_faults(target, loki_url):
    results = []
    for service, roles in [("lab-backend", ["front", "back"]), ("nginx-back", ["front"])]:
        try:
            subprocess.run(["systemctl", "stop", service], check=True)
            event = probe(target, "api.lab", "/api", "GET", 502, roles)
            results.append(wait_for(lambda event=event: check_event(event, loki_url)))
        finally:
            subprocess.run(["systemctl", "start", service], check=True)
            wait_for(lambda: probe(target, "api.lab", "/api", "GET", 200, ["front", "back", "app"]))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", default="http://127.0.0.1")
    parser.add_argument("--events", type=Path, required=True)
    parser.add_argument(
        "--probe-only", action="store_true", help="Run on client-B and write events"
    )
    parser.add_argument("--loki-url", default="http://127.0.0.1:3100")
    parser.add_argument("--prometheus-url", default="http://127.0.0.1:9090")
    parser.add_argument(
        "--faults", action="store_true", help="Stop/restart dedicated lab services; server-A only"
    )
    args = parser.parse_args()
    if args.probe_only:
        events = [probe(args.target, *case) for case in CASES]
        events.append(
            probe(
                args.target,
                "api.lab",
                "/api",
                "GET",
                200,
                ["front", "back", "app"],
                supplied_id=False,
            )
        )
        events.append(
            probe(args.target, "api.lab", "/api", "GET", 200,
                  ["front", "back", "app"], invalid_id=True)
        )
        args.events.write_text(json.dumps(events, indent=2) + "\n")
        print(json.dumps({"probes": len(events), "status": "passed"}))
        return
    events = json.loads(args.events.read_text())
    results = [wait_for(lambda event=event: check_event(event, args.loki_url)) for event in events]
    targets = wait_for(lambda: check_targets(args.prometheus_url))
    if args.faults:
        results += verify_faults(args.target, args.loki_url)
    print(json.dumps({"status": "passed", "metrics": targets, "requests": results}, indent=2))


if __name__ == "__main__":
    main()
