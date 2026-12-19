"""Check request correlation against the real lab HTTP backend."""

import importlib.util
import json
import threading
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

SPEC = importlib.util.spec_from_file_location(
    "lab_backend",
    Path(__file__).resolve().parents[2] / "ansible/roles/nginx/files/lab-backend.py",
)
backend = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(backend)


@pytest.fixture
def server():
    httpd = backend.ThreadingHTTPServer(("127.0.0.1", 0), backend.LabBackendHandler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()
    thread.join()
    httpd.server_close()


@pytest.mark.parametrize(
    "method,path,status,reason",
    [
        ("GET", "/api", 200, "ok"),
        ("POST", "/api", 200, "ok"),
        ("GET", "/api?bad=1", 400, "bad_request"),
        ("GET", "/limited", 200, "ok"),
        ("GET", "/api-test", 404, "not_found"),
        ("POST", "/api-test", 404, "not_found"),
        ("GET", "/fault?code=500", 500, "simulated_backend_failure"),
        ("GET", "/fault?code=502", 502, "simulated_backend_failure"),
        ("GET", "/fault?code=503", 503, "simulated_backend_failure"),
        ("GET", "/slow?delay=0.05", 200, "slow_ok"),
        ("GET", "/unknown?token=secret", 404, "not_found"),
    ],
)
def test_response_matches_log(server, capsys, method, path, status, reason):
    request = Request(
        server + path,
        method=method,
        data=b"{}" if method == "POST" else None,
        headers={"X-Request-ID": "demo-123", "Host": "api.lab", "X-Lab-Origin": "spoofed"},
    )
    try:
        response = urlopen(request, timeout=3)
    except HTTPError as exc:
        response = exc
    with response:
        body = json.load(response)
        assert response.status == status
        assert response.headers["X-Request-ID"] == "demo-123"
        assert response.headers.get_all("X-Lab-Origin") == ["python-api"]
    log = capsys.readouterr().out
    event = json.loads(log)
    assert event["request_id"] == "demo-123"
    assert event["http_status"] == status
    assert event["reason"] == reason
    assert event["host"] == "api.lab"
    assert event["server"] == "lab-backend"
    assert event["uri_path"] == path.split("?")[0]
    assert event["http_method"] == method
    assert event["src"] == "127.0.0.1"
    assert "secret" not in log
    assert body.get("error", body.get("status")) == reason


def test_default_http_error_has_origin(server):
    with pytest.raises(HTTPError) as exc:
        urlopen(Request(server + "/api", method="PATCH"), timeout=3)
    with exc.value as response:
        assert response.status == 501
        assert response.headers.get_all("X-Lab-Origin") == ["python-api"]


@pytest.mark.parametrize("request_id", [None, "", "bad id", "x" * 65])
def test_missing_or_invalid_id_is_generated(server, capsys, request_id):
    headers = {} if request_id is None else {"X-Request-ID": request_id}
    with urlopen(Request(server + "/slow?delay=0.05", headers=headers), timeout=3) as response:
        response.read()
        result_id = response.headers["X-Request-ID"]
    assert result_id is not None
    assert len(result_id) == 32
    assert int(result_id, 16) >= 0
    assert json.loads(capsys.readouterr().out)["request_id"] == result_id
