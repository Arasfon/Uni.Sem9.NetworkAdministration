#!/usr/bin/env python3
"""HTTP lab backend with correlated, rotating JSON access logs."""

from __future__ import annotations

import json
import logging
import math
import os
import re
import time
import uuid
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from logging.handlers import WatchedFileHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HOST = "127.0.0.1"
PORT = int(os.environ.get("LAB_BACKEND_PORT", "8080"))
ACCESS_LOG = logging.getLogger("lab.access")


def configure_logging(path: str | Path) -> None:
    handler = WatchedFileHandler(path, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(message)s"))
    ACCESS_LOG.addHandler(handler)
    ACCESS_LOG.setLevel(logging.INFO)
    ACCESS_LOG.propagate = False


class LabBackendHandler(BaseHTTPRequestHandler):
    def _respond(self, status: int, reason: str, payload: dict[str, object]) -> None:
        raw_id = self.headers.get("X-Request-ID", "")
        request_id = raw_id if re.fullmatch(r"[A-Za-z0-9._-]{1,64}", raw_id) else uuid.uuid4().hex
        body = (json.dumps(payload) + "\n").encode()
        event = {
            "timestamp": datetime.now(UTC).isoformat(),
            "host": self.headers.get("Host", ""),
            "server": "lab-backend",
            "uri_path": urlparse(self.path).path,
            "http_method": self.command,
            "http_status": status,
            "src": self.client_address[0],
            "client_ip": self.headers.get("X-Forwarded-For", self.client_address[0]),
            "request_id": request_id,
            "upstream_addr": None,
            "upstream_status": None,
            "upstream_response_time": None,
            "duration_seconds": round(time.monotonic() - self._started, 6),
            "reason": reason,
        }
        ACCESS_LOG.info(json.dumps(event, ensure_ascii=False))
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        if status != 204:
            self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Request-ID", request_id)
        self.send_header("X-Lab-Reason", reason)
        if self.headers.get("Origin") == "http://app.lab":
            self.send_header("Access-Control-Allow-Origin", "http://app.lab")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "X-Request-ID, Content-Type")
            self.send_header("Access-Control-Expose-Headers", "X-Request-ID")
        self.send_header("Vary", "Origin")
        self.end_headers()
        if self.command != "HEAD" and status != 204:
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def _handle(self) -> None:
        self._started = time.monotonic()
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)
        if self.command == "OPTIONS":
            self._respond(204, "cors_preflight", {})
        elif parsed.path.startswith("/api"):
            if self.command not in {"GET", "POST", "HEAD"}:
                self._respond(405, "method_not_allowed", {"error": "method_not_allowed"})
            elif query.get("bad") == ["1"]:
                self._respond(400, "bad_request", {"error": "bad_request"})
            else:
                self._respond(200, "success", {"service": "lab-backend", "status": "ok"})
        elif parsed.path == "/fault":
            requested = query.get("code", ["500"])[0]
            status = int(requested) if requested in {"500", "502", "503"} else 500
            self._respond(
                status,
                "simulated_backend_failure",
                {
                    "error": "simulated_backend_failure",
                    "status": status,
                },
            )
        elif parsed.path == "/slow":
            try:
                delay = float(query.get("delay", ["0.35"])[0])
                delay = min(max(delay, 0.05), 5.0) if math.isfinite(delay) else 0.35
            except ValueError:
                delay = 0.35
            time.sleep(delay)
            self._respond(200, "success", {"status": "slow_ok", "delay_seconds": delay})
        else:
            self._respond(404, "not_found", {"error": "not_found"})

    do_GET = _handle
    do_POST = _handle
    do_HEAD = _handle
    do_OPTIONS = _handle
    do_PUT = _handle
    do_DELETE = _handle
    do_PATCH = _handle

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


def main() -> None:
    configure_logging(os.environ.get("LAB_ACCESS_LOG", "/var/log/lab-backend/access.json"))
    ThreadingHTTPServer((HOST, PORT), LabBackendHandler).serve_forever()


if __name__ == "__main__":
    main()
