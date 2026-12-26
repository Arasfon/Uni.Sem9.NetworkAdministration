import json

import httpx
import pytest

from traffic_sim.events import EventLogger
from traffic_sim.scenarios.normal import NormalScenario
from traffic_sim.scenarios.proxy_chain import ProxyChainScenario
from traffic_sim.transport import HttpTransport


@pytest.mark.parametrize(
    ("scenario_type", "roles"),
    [
        (NormalScenario, ["operator", "operator", "partner", "partner"]),
        (ProxyChainScenario, ["operator", "partner", "partner"]),
    ],
)
async def test_client_matches_jsonl(tmp_path, scenario_type, roles):
    seen = []

    def respond(request):
        seen.append((request.headers["X-Request-ID"], request.headers["X-Lab-Client"]))
        return httpx.Response(500 if request.url.path == "/fault" else 200)

    path = tmp_path / "events.jsonl"
    logger = EventLogger(path)
    scenario = scenario_type()
    async with HttpTransport("http://server-a", transport=httpx.MockTransport(respond)) as http:
        for role in roles:
            planned = scenario.next_request(["app.lab", "api.lab"])
            assert planned.client == role
            planned.headers["x-lab-client"] = "stale"
            planned.headers["x-request-id"] = "stale"
            planned.headers["host"] = "stale.lab"
            logger.emit(await http.send(scenario.name, planned))

    rows = [json.loads(line) for line in path.read_text().splitlines()]
    assert [row["client"] for row in rows] == roles
    assert all(row["target"] == "http://server-a" + row["location"] for row in rows)
    assert seen == [(row["request_id"], row["client"]) for row in rows]
