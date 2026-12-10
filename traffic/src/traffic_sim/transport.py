"""Async HTTP transport wrapper backed by httpx."""

import time
import uuid
from typing import Self

import httpx

from traffic_sim.events import RequestEvent
from traffic_sim.registry import PlannedRequest


class HttpTransport:
    def __init__(
        self,
        base_url: str,
        timeout_seconds: float = 10.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._client = httpx.AsyncClient(timeout=timeout_seconds, transport=transport)

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *args: object) -> None:
        await self._client.aclose()

    async def send(
        self,
        scenario_name: str,
        planned: PlannedRequest,
        *,
        phase_name: str = "",
    ) -> RequestEvent:
        request_id = str(uuid.uuid4())
        headers = httpx.Headers(planned.headers)
        headers["Host"] = planned.virtual_host
        headers["X-Request-ID"] = request_id
        url = f"{self._base_url}{planned.location}"
        start = time.perf_counter()
        response_request_id: str | None = None
        actual_status: int | None = None
        error: str | None = None
        try:
            response = await self._client.request(planned.method, url, headers=headers)
            actual_status = response.status_code
            response_request_id = response.headers.get("X-Request-ID")
        except httpx.HTTPError as exc:
            error = f"{type(exc).__name__}: {exc}"
        duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
        return RequestEvent(
            request_id=request_id,
            response_request_id=response_request_id,
            scenario=scenario_name,
            purpose=planned.purpose,
            virtual_host=planned.virtual_host,
            location=planned.location,
            method=planned.method,
            expected_status=planned.expected_status,
            actual_status=actual_status,
            duration_ms=duration_ms,
            phase=phase_name,
            error=error,
        )
