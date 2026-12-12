#!/usr/bin/env python3
"""Minimal HTTP backend for /fault (5xx) and /slow (latency) NGINX locations."""

from __future__ import annotations

import json
import os
import re
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

HOST = "127.0.0.1"
PORT = int(os.environ.get("LAB_BACKEND_PORT", "8080"))
FAULT_CODES = (500, 502, 503)


class LabBackendHandler(BaseHTTPRequestHandler):
    _fault_index = 0

    def _send_json(self, status: int, payload: dict[str, object]) -> None:
        supplied_id = self.headers.get("X-Request-ID", "")
        request_id = (
            supplied_id if re.fullmatch(r"[A-Za-z0-9_-]{1,64}", supplied_id) else uuid4().hex
        )
        body = (json.dumps(payload) + "\n").encode("utf-8")
        # stdout is captured by systemd; flush each event for live journal inspection.
        print(
            json.dumps(
                {
                    "timestamp": time.time(),
                    "request_id": request_id,
                    "host": self.headers.get("Host", ""),
                    "server": "lab-backend",
                    "uri_path": urlparse(self.path).path,
                    "http_method": self.command,
                    "http_status": status,
                    "src": self.client_address[0],
                    "reason": payload.get("error", payload.get("status")),
                }
            ),
            flush=True,
        )
        self.send_response(status)
        self.send_header("X-Request-ID", request_id)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)

        if parsed.path == "/limited":
            self._send_json(200, {"service": "lab-backend", "status": "ok"})
            return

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
