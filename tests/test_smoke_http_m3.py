# -*- coding: utf-8 -*-
import importlib.util
import json
from pathlib import Path

from fastapi.testclient import TestClient

from arbiter.api import create_app
from arbiter.db import create_session_factory
from arbiter.m3_import import import_m3, load_clauses, load_documents

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "scripts" / "smoke_http_m3.py"
DOCS = ROOT / "docs" / "m3-documents.csv"
CLAUSES = ROOT / "docs" / "m3-clauses.csv"


def _load():
    spec = importlib.util.spec_from_file_location(
        "smoke_http_m3_under_test", str(MODULE_PATH)
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _make_client(tmp_path):
    app = create_app("sqlite:///%s" % (tmp_path / "smoke-m3.db").as_posix())
    session = create_session_factory(app.state.engine)()
    try:
        import_m3(session, load_documents(DOCS), load_clauses(CLAUSES))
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


def test_all_m3_smoke_checks_pass(tmp_path):
    smoke = _load()
    with _make_client(tmp_path) as client:
        checks = smoke.run_checks(_client_fetch(client))
    failed = [check for check in checks if not check["ok"]]
    assert failed == []
    assert len(checks) == 11


def test_smoke_detects_by_ids_failure(tmp_path):
    smoke = _load()
    with _make_client(tmp_path) as client:
        base_fetch = _client_fetch(client)

        def fetch(method, path, body_bytes=None):
            if path == "/arbitrate/by-ids" and body_bytes and b"c_syt6444_5_6_1" in body_bytes:
                return 200, json.dumps(
                    {"verdict": 1, "rule_id": "R1", "reason": "wrong"}
                ).encode("utf-8")
            return base_fetch(method, path, body_bytes)

        checks = smoke.run_checks(fetch)
    assert any(not check["ok"] for check in checks)
