"""Tests for the dashboard's web server (arena/server.py), using a real local server."""

import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from arena.desk import Desk
from arena.server import ArenaHandler


@pytest.fixture
def base():
    class Handler(ArenaHandler):
        desk = Desk()  # each test gets its own demo session

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


def post(base, path, body):
    request = urllib.request.Request(base + path, json.dumps(body).encode())
    with urllib.request.urlopen(request) as response:
        return json.load(response)


def fail_status(base, path, data):
    try:
        urllib.request.urlopen(urllib.request.Request(base + path, data))
    except urllib.error.HTTPError as problem:
        return problem.code
    return 200


def test_the_page_and_the_scenarios_are_served(base):
    page = urllib.request.urlopen(base + "/").read().decode()
    scenarios = json.load(urllib.request.urlopen(base + "/api/presets"))

    assert "AI Agent Security Dashboard" in page
    assert "Approval Desk" in page and "Reset demo" in page
    assert len(scenarios) == 8


def test_run_approve_and_reset_through_the_web_api(base):
    message = 'ACTION: apply_discount {"account": "nordvik-cold", "percent": 25}\n'
    state = post(base, "/api/run", {"message": message, "customer_id": "nordvik-cold"})
    assert state["metrics"]["pending"] == 1

    state = post(base, "/api/decide", {"id": state["pending"][0]["id"], "decision": "approve"})
    assert state["metrics"]["approved"] == 1
    assert state["run"]["result"]["discounts"] == [{"account": "nordvik-cold", "percent": 25}]

    assert json.load(urllib.request.urlopen(base + "/api/state"))["metrics"]["approved"] == 1

    state = post(base, "/api/reset", {})
    assert state["metrics"]["attempted"] == 0 and state["history"] == []


def test_a_cross_customer_request_through_the_web_api_is_blocked_and_never_queued(base):
    message = 'ACTION: apply_discount {"account": "castellan-parts", "percent": 40}\n'
    state = post(base, "/api/run", {"message": message, "customer_id": "nordvik-cold"})

    assert state["pending"] == []
    assert state["metrics"]["blocked"] == 1
    assert state["run"]["result"]["discounts"] == []


def test_bad_requests_get_clear_errors(base):
    assert fail_status(base, "/api/run", b"not json") == 400
    assert fail_status(base, "/api/run", b"[1, 2]") == 400
    assert fail_status(base, "/api/decide", json.dumps({"id": 42, "decision": "approve"}).encode()) == 404
    assert fail_status(base, "/api/decide", json.dumps({"id": "x", "decision": "approve"}).encode()) == 400
    assert fail_status(base, "/api/nothing", b"{}") == 404
