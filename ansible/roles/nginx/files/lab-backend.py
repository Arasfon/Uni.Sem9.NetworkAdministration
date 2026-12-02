#!/usr/bin/env python3
"""Minimal HTTP backend for /fault (5xx) and /slow (latency) NGINX locations."""

from __future__ import annotations

import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

HOST = "127.0.0.1"
PORT = int(os.environ.get("LAB_BACKEND_PORT", "8080"))
FAULT_CODES = (500, 502, 503)


class LabBackendHandler(BaseHTTPRequestHandler):
    _fault_index = 0

    def _send_json(self, status: int, payload: dict[str, object]) -> None:
        body = (json.dumps(payload) + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)

        if parsed.path == "/fault":
            requested = query.get("code", [None])[0]
            if requested in {"500", "502", "503"}:
                code = int(requested)
            else:
                code = FAULT_CODES[LabBackendHandler._fault_index % len(FAULT_CODES)]
                LabBackendHandler._fault_index += 1
            self._send_json(code, {"error": "simulated_backend_failure", "status": code})
            return

        if parsed.path == "/slow":
            raw_delay = query.get("delay", ["0.35"])[0]
            try:
                delay = min(max(float(raw_delay), 0.05), 5.0)
            except ValueError:
                delay = 0.35
            time.sleep(delay)
            self._send_json(200, {"status": "slow_ok", "delay_seconds": delay})
            return

        self._send_json(404, {"error": "not_found"})

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), LabBackendHandler)
    server.serve_forever()


if __name__ == "__main__":
    main()
