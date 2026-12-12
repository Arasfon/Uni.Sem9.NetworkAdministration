"""Show how a client recovers after nginx rate-limits a request."""

import asyncio
from pathlib import Path

from traffic_sim.config import ProfileConfig
from traffic_sim.events import EventLogger, RequestEvent
from traffic_sim.registry import PlannedRequest
from traffic_sim.transport import HttpTransport


async def run_rate_limit(profile: ProfileConfig, jsonl_path: Path | None) -> int:
    if "api.lab" not in profile.target.allowed_hosts:
        print("The rate-limit demo requires api.lab in target.allowed_hosts.")
        return 1

    logger = EventLogger(jsonl_path)
    interval = 1 / profile.limits.max_rps
    async with HttpTransport(profile.target.base_url) as http:
        async def send(purpose: str, expected: int) -> RequestEvent:
            request = PlannedRequest("GET", "api.lab", "/limited", purpose, expected)
            event = await http.send("rate-limit", request)
            logger.emit(event)
            return event

        try:
            async with asyncio.timeout(profile.limits.max_duration_seconds):
                event = await send("Read the limited API", 200)
                if event.actual_status == 200:
                    await asyncio.sleep(interval)
                    event = await send("Check whether the per-IP limit is active", 429)

                if event.actual_status != 429:
                    print("No HTTP 429 received; the demo ends without a retry.")
                    return 1
                delay = event.retry_after or ""
                if not delay.isascii() or not delay.isdecimal():
                    print(f"Cannot retry with Retry-After={event.retry_after!r}.")
                    return 1
                wait = max(float(delay), interval)
                if wait >= profile.limits.max_duration_seconds:
                    print("Retry-After exceeds the time available for this demo.")
                    return 1
                print(f"HTTP 429: waiting {wait:g}s before retrying api.lab/limited.", flush=True)
                await asyncio.sleep(wait)
                retry = await send("Retry after the rate-limit cooldown", 200)
                return 0 if retry.actual_status == 200 else 1
        except TimeoutError:
            print("The rate-limit demo reached the profile duration limit.")
            return 1
