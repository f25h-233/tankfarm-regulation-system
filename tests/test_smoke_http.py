# -*- coding: utf-8 -*-
import importlib.util
from pathlib import Path

from fastapi.testclient import TestClient

from arbiter.api import create_app
from arbiter.db import create_session_factory
from arbiter.seed_data import seed

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "scripts" / "smoke_http.py"


def _load():
    spec = importlib.util.spec_from_file_location("smoke_http_under_test", str(MODULE_PATH))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _make_client(tmp_path):
    app = create_app("sqlite:///%s" % (tmp_path / "smoke.db").as_posix())
    session = create_session_factory(app.state.engine)()
    try:
        seed(session)
    finally:
        session.close()
    return TestClient(app)


def _client_fetch(client):
    def fetch(method, path, body_bytes=None):
        if method == "GET":
            response = client.get(path)
        else:
            response = client.post(
                path,
                content=body_bytes if body_bytes is not None else b"",
                headers={"Content-Type": "application/json"},
            )
        return response.status_code, response.content

    return fetch


def test_all_smoke_checks_pass(tmp_path):
    smoke = _load()
    with _make_client(tmp_path) as client:
        checks = smoke.run_checks(_client_fetch(client))
    failed = [check for check in checks if not check["ok"]]
    assert failed == []
    assert len(checks) == 13


def test_smoke_detects_health_failure(tmp_path):
    smoke = _load()
    with _make_client(tmp_path) as client:
        base_fetch = _client_fetch(client)

        def fetch(method, path, body_bytes=None):
            if path == "/health":
                return 500, b"{}"
            return base_fetch(method, path, body_bytes)

        checks = smoke.run_checks(fetch)
    assert any(check["name"] == "health" and not check["ok"] for check in checks)


def test_smoke_detects_timeout_without_crashing(tmp_path):
    smoke = _load()
    with _make_client(tmp_path) as client:
        base_fetch = _client_fetch(client)

        def fetch(method, path, body_bytes=None):
            if path == "/arbitrate" and body_bytes and b"2008-12-01" in body_bytes:
                raise TimeoutError("timed out")
            return base_fetch(method, path, body_bytes)

        checks = smoke.run_checks(fetch)
    assert any(not check["ok"] and "R2" in check["name"] for check in checks)
