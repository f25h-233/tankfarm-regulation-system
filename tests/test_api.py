import json

import pytest
from fastapi.testclient import TestClient

from arbiter.api import create_app
from arbiter.db import create_session_factory
from arbiter.seed_data import seed
from tests.cases import CASES


@pytest.fixture()
def client(tmp_path):
    db_path = (tmp_path / "test.db").as_posix()
    app = create_app("sqlite:///%s" % db_path)
    session = create_session_factory(app.state.engine)()
    try:
        seed(session)
    finally:
        session.close()
    with TestClient(app) as test_client:
        yield test_client


@pytest.mark.parametrize("case", CASES, ids=[case["name"] for case in CASES])
def test_arbitrate_endpoint(client, case):
    response = client.post("/arbitrate", json=case["payload"])
    assert response.status_code == 200
    body = response.json()
    assert body["verdict"] == case["verdict"]
    assert body["rule_id"] == case["rule_id"]
    assert [entry["rule"] for entry in body["trace"]] == case["trace_rules"]


def test_malformed_json_body_returns_200_abstain(client):
    response = client.post(
        "/arbitrate",
        content=b"{not json",
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 200
    assert response.json()["verdict"] == 0


def test_array_body_returns_200_abstain(client):
    response = client.post("/arbitrate", json=[1, 2, 3])
    assert response.status_code == 200
    assert response.json()["verdict"] == 0


def test_empty_body_returns_200_abstain(client):
    response = client.post("/arbitrate")
    assert response.status_code == 200
    assert response.json()["verdict"] == 0


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": "0.1.0"}


def test_by_ids_matches_inline_newer_wins(client):
    inline = client.post(
        "/arbitrate",
        json={
            "has_conflict": 1,
            "clause_a": {"id": "demo-c1", "level": 4, "effective_date": "2008-12-01", "scope": "通用"},
            "clause_b": {"id": "demo-c2", "level": 4, "effective_date": "2018-06-01", "scope": "通用"},
        },
    ).json()
    response = client.post(
        "/arbitrate/by-ids",
        json={"has_conflict": 1, "clause_a_id": "demo-c1", "clause_b_id": "demo-c2"},
    )
    assert response.status_code == 200
    assert response.json() == inline
    assert response.json()["verdict"] == 2


def test_by_ids_level_beats_date_via_document_inheritance(client):
    response = client.post(
        "/arbitrate/by-ids",
        json={"has_conflict": 1, "clause_a_id": "demo-c3", "clause_b_id": "demo-c4"},
    )
    body = response.json()
    assert body["verdict"] == 1
    assert body["rule_id"] == "R1"


def test_by_ids_clause_level_override(client):
    response = client.post(
        "/arbitrate/by-ids",
        json={"has_conflict": 1, "clause_a_id": "demo-c7", "clause_b_id": "demo-c4"},
    )
    body = response.json()
    assert body["verdict"] == 1
    assert body["rule_id"] == "R1"


def test_by_ids_tie_abstains(client):
    response = client.post(
        "/arbitrate/by-ids",
        json={"has_conflict": 1, "clause_a_id": "demo-c5", "clause_b_id": "demo-c6"},
    )
    body = response.json()
    assert body["verdict"] == 0
    assert body["rule_id"] == "R3"


def test_by_ids_r4_special_wins_same_date(client):
    response = client.post(
        "/arbitrate/by-ids",
        json={"has_conflict": 1, "clause_a_id": "demo-c10", "clause_b_id": "demo-c11"},
    )
    body = response.json()
    assert body["verdict"] == 1
    assert body["rule_id"] == "R4"
    assert "特别法优于一般法" in body["reason"]


def test_by_ids_r4_r2_conflict_abstains(client):
    response = client.post(
        "/arbitrate/by-ids",
        json={"has_conflict": 1, "clause_a_id": "demo-c8", "clause_b_id": "demo-c9"},
    )
    body = response.json()
    assert response.status_code == 200
    assert body["verdict"] == 0
    assert body["rule_id"] == "R2/R4"
    assert "规则冲突" in body["reason"]


def test_by_ids_missing_clause_returns_zero(client):
    response = client.post(
        "/arbitrate/by-ids",
        json={"has_conflict": 1, "clause_a_id": "nope", "clause_b_id": "demo-c2"},
    )
    body = response.json()
    assert response.status_code == 200
    assert body["verdict"] == 0
    assert body["rule_id"] == "R0b"
    assert "条款不存在：nope" in body["reason"]


def test_by_ids_no_conflict_wins_over_missing_id(client):
    response = client.post(
        "/arbitrate/by-ids",
        json={"has_conflict": 0, "clause_a_id": "nope", "clause_b_id": "also-nope"},
    )
    body = response.json()
    assert response.status_code == 200
    assert body["verdict"] == 3
    assert body["rule_id"] == "R0"
    assert [entry["rule"] for entry in body["trace"]] == ["R0"]


def test_by_ids_invalid_ids_abstain(client):
    response = client.post(
        "/arbitrate/by-ids",
        json={"has_conflict": 1, "clause_a_id": "", "clause_b_id": 5},
    )
    body = response.json()
    assert body["verdict"] == 0
    assert body["rule_id"] == "R0b"


def test_by_ids_missing_has_conflict_abstains(client):
    response = client.post(
        "/arbitrate/by-ids",
        json={"clause_a_id": "demo-c1", "clause_b_id": "demo-c2"},
    )
    assert response.json()["verdict"] == 0


def _raw_post(client, path, payload):
    return client.post(
        path,
        content=json.dumps(payload).encode("ascii"),
        headers={"content-type": "application/json"},
    )


def test_by_ids_surrogate_clause_id_returns_200_abstain(client):
    response = _raw_post(
        client,
        "/arbitrate/by-ids",
        {"has_conflict": 1, "clause_a_id": "demo-c1\ud800", "clause_b_id": "demo-c2"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["verdict"] == 0
    assert body["rule_id"] == "R0b"
    assert body["winner"] is None


def test_by_ids_both_surrogate_ids_return_200_abstain(client):
    response = _raw_post(
        client,
        "/arbitrate/by-ids",
        {"has_conflict": 1, "clause_a_id": "demo-c1\ud800", "clause_b_id": "demo-c2\udfff"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["verdict"] == 0
    assert body["rule_id"] == "R0b"


def test_by_ids_malformed_json_body_returns_200_abstain(client):
    response = client.post(
        "/arbitrate/by-ids",
        content=b"{not json",
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 200
    assert response.json()["verdict"] == 0


def test_by_ids_array_body_returns_200_abstain(client):
    response = client.post("/arbitrate/by-ids", json=[1, 2, 3])
    assert response.status_code == 200
    assert response.json()["verdict"] == 0


def test_by_ids_empty_body_returns_200_abstain(client):
    response = client.post("/arbitrate/by-ids")
    assert response.status_code == 200
    assert response.json()["verdict"] == 0


def test_get_clause_returns_full_fields(client):
    response = client.get("/clauses/demo-c1")
    assert response.status_code == 200
    assert response.json() == {
        "id": "demo-c1",
        "document_id": "demo_national",
        "clause_no": "5.3.2",
        "text": "示例条款甲：动火作业由车间主任审批（M1 演示文本，非规程原文）。",
        "level": None,
        "effective_date": "2008-12-01",
        "topic": "动火作业审批",
        "scope": "通用",
    }


def test_get_clause_missing_returns_404(client):
    response = client.get("/clauses/nope")
    assert response.status_code == 404


def test_post_clause_with_nested_document(client):
    payload = {
        "id": "c-new",
        "text": "新条款",
        "level": 4,
        "effective_date": "2020-01-01",
        "document": {
            "id": "d-new",
            "title": "新文档",
            "doc_type": "national_std",
            "effective_date": "2019-01-01",
        },
    }
    response = client.post("/clauses", json=payload)
    assert response.status_code == 200
    assert response.json() == {"id": "c-new"}
    stored = client.get("/clauses/c-new").json()
    assert stored["document_id"] == "d-new"
    assert stored["effective_date"] == "2020-01-01"


def test_post_clause_against_existing_document(client):
    payload = {
        "id": "c-existing-doc",
        "document_id": "demo_national",
        "text": "挂到已有文档的条款",
    }
    response = client.post("/clauses", json=payload)
    assert response.status_code == 200
    stored = client.get("/clauses/c-existing-doc").json()
    assert stored["document_id"] == "demo_national"
    assert stored["level"] is None


def test_post_clause_duplicate_returns_409(client):
    payload = {"id": "demo-c1", "document_id": "demo_national", "text": "重复"}
    response = client.post("/clauses", json=payload)
    assert response.status_code == 409


def test_post_clause_unknown_document_returns_400(client):
    payload = {"text": "孤儿条款", "document_id": "missing-doc"}
    response = client.post("/clauses", json=payload)
    assert response.status_code == 400


def test_post_clause_invalid_level_returns_422(client):
    payload = {
        "id": "c-bad-level",
        "document_id": "demo_national",
        "text": "坏层级",
        "level": 99,
    }
    response = client.post("/clauses", json=payload)
    assert response.status_code == 422


@pytest.mark.parametrize("bad_level", [True, "4", 4.0])
def test_post_clause_non_integer_level_returns_422(client, bad_level):
    payload = {
        "id": "c-non-int-level",
        "document_id": "demo_national",
        "text": "非整数层级",
        "level": bad_level,
    }
    response = client.post("/clauses", json=payload)
    assert response.status_code == 422


def test_post_clause_surrogate_id_returns_422(client):
    payload = {
        "id": "c-surrogate\ud800",
        "document_id": "demo_national",
        "text": "正常文本",
    }
    response = _raw_post(client, "/clauses", payload)
    assert response.status_code == 422


def test_post_clause_surrogate_text_returns_422(client):
    payload = {
        "id": "c-surrogate-text",
        "document_id": "demo_national",
        "text": "含代理项\ud800",
    }
    response = _raw_post(client, "/clauses", payload)
    assert response.status_code == 422


def test_post_clause_surrogate_document_title_returns_422(client):
    payload = {
        "id": "c-surrogate-doc-title",
        "text": "正常文本",
        "document": {
            "id": "d-surrogate-title",
            "title": "新文档\ud800",
            "doc_type": "national_std",
        },
    }
    response = _raw_post(client, "/clauses", payload)
    assert response.status_code == 422


def test_create_clause_flush_conflict_returns_409():
    from arbiter.api import ClauseCreate, _create_clause
    from fastapi import HTTPException
    from sqlalchemy.exc import IntegrityError

    class FlushConflictSession:
        rolled_back = False
        def get(self, model, key):
            return None
        def add(self, obj):
            pass
        def flush(self):
            raise IntegrityError("stmt", {}, Exception("boom"))
        def rollback(self):
            self.rolled_back = True
        def commit(self):
            pass

    body = ClauseCreate(
        id="c-flush",
        text="x",
        document={"id": "d-flush", "title": "t", "doc_type": "national_std"},
    )
    session = FlushConflictSession()
    with pytest.raises(HTTPException) as excinfo:
        _create_clause(body, session)
    assert excinfo.value.status_code == 409
    assert session.rolled_back is True
