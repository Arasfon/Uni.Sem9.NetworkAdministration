"""Async HTTP transport wrapper backed by httpx."""

import time
import uuid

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

    async def __aenter__(self) -> HttpTransport:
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
        headers = {
            "Host": planned.virtual_host,
            "X-Request-ID": request_id,
            **planned.headers,
        }
        url = f"{self._base_url}{planned.location}"
        # Replace case variants so the wire value always matches the JSONL event.
        request_headers = httpx.Headers(headers)
        request_headers["X-Lab-Client"] = planned.client
        start = time.perf_counter()
        actual_status: int | None = None
        retry_after = None
        error: str | None = None
        try:
            response = await self._client.request(planned.method, url, headers=request_headers)
            actual_status = response.status_code
            retry_after = response.headers.get("Retry-After")
        except httpx.HTTPError as exc:
            error = f"{type(exc).__name__}: {exc}"
        duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
        return RequestEvent(
            request_id=request_id,
            scenario=scenario_name,
            purpose=planned.purpose,
            client=planned.client,
            virtual_host=planned.virtual_host,
            location=planned.location,
            method=planned.method,
            expected_status=planned.expected_status,
            actual_status=actual_status,
            duration_ms=duration_ms,
            phase=phase_name,
            error=error,
            retry_after=retry_after,
        )
