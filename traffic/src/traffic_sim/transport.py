"""Async HTTP transport wrapper backed by httpx."""

from __future__ import annotations

import time
import uuid

import httpx

from traffic_sim.events import RequestEvent
from traffic_sim.registry import PlannedRequest


class HttpTransport:
    def __init__(self, base_url: str, timeout_seconds: float = 10.0) -> None:
        self._base_url = base_url.rstrip("/")
        self._client = httpx.AsyncClient(timeout=timeout_seconds)

    async def __aenter__(self) -> HttpTransport:
        return self

    async def __aexit__(self, *args: object) -> None:
        await self._client.aclose()

    async def send(self, scenario_name: str, planned: PlannedRequest) -> RequestEvent:
        request_id = str(uuid.uuid4())
        headers = {
            "Host": planned.virtual_host,
            "X-Request-ID": request_id,
            **planned.headers,
        }
        url = f"{self._base_url}{planned.location}"
        start = time.perf_counter()
        response = await self._client.request(planned.method, url, headers=headers)
        duration_ms = (time.perf_counter() - start) * 1000.0
        return RequestEvent(
            request_id=request_id,
            scenario=scenario_name,
            purpose=planned.purpose,
            virtual_host=planned.virtual_host,
            location=planned.location,
            method=planned.method,
            expected_status=planned.expected_status,
            actual_status=response.status_code,
            duration_ms=round(duration_ms, 2),
        )
