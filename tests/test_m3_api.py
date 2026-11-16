# -*- coding: utf-8 -*-
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from arbiter.api import create_app
from arbiter.db import create_session_factory
from arbiter.m3_import import import_m3, load_clauses, load_conflicts, load_documents

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "m3-documents.csv"
CLAUSES = ROOT / "docs" / "m3-clauses.csv"
CONFLICTS = ROOT / "docs" / "m3-conflicts.csv"

PAIRS = load_conflicts(CONFLICTS, load_clauses(CLAUSES))


@pytest.fixture()
def client(tmp_path):
    app = create_app("sqlite:///%s" % (tmp_path / "m3-api.db").as_posix())
    session = create_session_factory(app.state.engine)()
    try:
        import_m3(session, load_documents(DOCS), load_clauses(CLAUSES))
    finally:
        session.close()
    with TestClient(app) as test_client:
        yield test_client


@pytest.mark.parametrize("pair", PAIRS, ids=[pair["pair_id"] for pair in PAIRS])
def test_by_ids_matches_expected_verdict_and_rule(client, pair):
    response = client.post(
        "/arbitrate/by-ids",
        json={
            "has_conflict": 1,
            "clause_a_id": pair["clause_a_id"],
            "clause_b_id": pair["clause_b_id"],
        },
    )
    body = response.json()
    assert response.status_code == 200
    assert (body["verdict"], body["rule_id"]) == (
        pair["expected_verdict"],
        pair["expected_rule"],
    )


def test_r2r4_pair_abstains_with_rule_conflict_reason(client):
    body = client.post(
        "/arbitrate/by-ids",
        json={
            "has_conflict": 1,
            "clause_a_id": "c_syt6444_5_6_1",
            "clause_b_id": "c_sy6303_6_1",
        },
    ).json()
    assert body["verdict"] == 0
    assert body["rule_id"] == "R2/R4"
    assert "规则冲突" in body["reason"]


def test_get_clause_returns_verified_text(client):
    body = client.get("/clauses/c_gb_5_1_5").json()
    assert body["document_id"] == "gb30871_2022"
    assert "72 h" in body["text"]
