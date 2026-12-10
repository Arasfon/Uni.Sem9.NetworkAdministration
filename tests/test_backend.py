"""Exercise the actual Python HTTP backend and its structured access log."""

import importlib.util
import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location(
    "lab_backend", Path(__file__).parents[1] / "ansible/roles/nginx/files/lab-backend.py"
)
backend = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(backend)


@pytest.fixture
def server(tmp_path):
    log = tmp_path / "access.json"
    backend.configure_logging(log)
    httpd = backend.ThreadingHTTPServer(("127.0.0.1", 0), backend.LabBackendHandler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{httpd.server_port}", log
    httpd.shutdown()
    httpd.server_close()
    for handler in backend.ACCESS_LOG.handlers[:]:
        handler.close()
        backend.ACCESS_LOG.removeHandler(handler)


@pytest.mark.parametrize(
    "method,path,status,reason",
    [
        ("GET", "/api", 200, "success"),
        ("POST", "/api", 200, "success"),
        ("GET", "/api?bad=1", 400, "bad_request"),
        ("DELETE", "/api", 405, "method_not_allowed"),
        ("GET", "/fault?code=500", 500, "simulated_backend_failure"),
        ("GET", "/slow?delay=0.05", 200, "success"),
        ("GET", "/unknown", 404, "not_found"),
    ],
)
def test_response_and_log_share_id(server, method, path, status, reason):
    url, log = server
    req = urllib.request.Request(
        url + path,
        method=method,
        headers={
            "Host": "api.lab",
            "X-Request-ID": "test-123",
            "Authorization": "secret-token",
        },
    )
    try:
        response = urllib.request.urlopen(req)
    except urllib.error.HTTPError as exc:
        response = exc
    with response:
        assert response.status == status
        assert response.headers["X-Request-ID"] == "test-123"
        response.read()
    # Logging happens before response body is sent.
    event = json.loads(log.read_text().splitlines()[-1])
    assert event["request_id"] == "test-123"
    assert event["http_status"] == status
    assert event["reason"] == reason
    assert event["uri_path"] == path.split("?")[0]
    assert event["host"] == "api.lab"
    assert event["server"] == "lab-backend"
    assert event["upstream_addr"] is None
    assert "secret-token" not in log.read_text()


def test_log_survives_rotation(server):
    url, log = server
    urllib.request.urlopen(url + "/api").close()
    old = log.with_suffix(".old")
    log.rename(old)
    urllib.request.urlopen(url + "/api").close()
    assert len(log.read_text().splitlines()) == 1
    assert len(old.read_text().splitlines()) == 1


def test_preflight_has_no_content_length(server):
    url, _ = server
    request = urllib.request.Request(url + "/api", method="OPTIONS",
                                     headers={"Origin": "http://app.lab"})
    with urllib.request.urlopen(request) as response:
        assert response.status == 204
        assert response.headers.get("Content-Length") is None
        assert response.read() == b""
        assert response.headers["Access-Control-Allow-Origin"] == "http://app.lab"


@pytest.mark.parametrize("request_id", ["", "invalid id", "x" * 65])
def test_invalid_id_is_replaced(server, request_id):
    url, log = server
    request = urllib.request.Request(url + "/api", headers={"X-Request-ID": request_id})
    with urllib.request.urlopen(request) as response:
        result_id = response.headers["X-Request-ID"]
        response.read()
        assert len(result_id) == 32
        assert result_id != request_id
        assert json.loads(log.read_text().splitlines()[-1])["request_id"] == result_id
