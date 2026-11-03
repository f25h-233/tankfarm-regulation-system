from datetime import date

import pytest
from sqlalchemy import func, select

from arbiter.db import create_session_factory, init_db, make_engine
from arbiter.models import Clause, Document
from arbiter.resolution import DOC_TYPE_LEVEL, resolve_clause_metadata
from arbiter.seed_data import seed


@pytest.fixture()
def session():
    engine = make_engine("sqlite:///:memory:")
    init_db(engine)
    factory = create_session_factory(engine)
    db = factory()
    try:
        yield db
    finally:
        db.close()
        engine.dispose()


def test_doc_type_mapping_is_frozen():
    assert DOC_TYPE_LEVEL == {
        "law": 1,
        "admin_regulation": 2,
        "dept_rule": 3,
        "national_std": 4,
        "industry_std": 5,
        "enterprise": 6,
    }


def test_clause_inherits_document_level_and_date(session):
    document = Document(
        id="d1",
        title="演示文档",
        doc_type="national_std",
        effective_date=date(2009, 7, 1),
    )
    clause = Clause(id="c1", document_id="d1", text="示例条款")
    session.add_all([document, clause])
    session.commit()

    metadata = resolve_clause_metadata(clause, document)
    assert metadata == {
        "id": "c1",
        "level": 4,
        "effective_date": "2009-07-01",
        "scope": None,
    }


def test_clause_overrides_document_level_and_date(session):
    document = Document(
        id="d2",
        title="演示文档",
        doc_type="national_std",
        effective_date=date(2009, 7, 1),
    )
    clause = Clause(
        id="c2",
        document_id="d2",
        text="示例条款",
        level=3,
        effective_date=date(2012, 6, 1),
        scope="石油化工,动火作业",
    )
    session.add_all([document, clause])
    session.commit()

    metadata = resolve_clause_metadata(clause, document)
    assert metadata == {
        "id": "c2",
        "level": 3,
        "effective_date": "2012-06-01",
        "scope": "石油化工,动火作业",
    }


def test_unknown_doc_type_without_clause_level_is_unusable():
    document = Document(id="d3", title="演示文档", doc_type="local_rule",
                        effective_date=date(2020, 1, 1))
    clause = Clause(id="c3", document_id="d3", text="示例条款")
    metadata = resolve_clause_metadata(clause, document)
    assert metadata["level"] is None
    assert metadata["effective_date"] == "2020-01-01"


def test_missing_date_stays_none():
    document = Document(id="d4", title="演示文档", doc_type="law")
    clause = Clause(id="c4", document_id="d4", text="示例条款")
    metadata = resolve_clause_metadata(clause, document)
    assert metadata == {
        "id": "c4",
        "level": 1,
        "effective_date": None,
        "scope": None,
    }


def test_seed_is_idempotent(session):
    seed(session)
    seed(session)
    assert session.scalar(select(func.count()).select_from(Document)) == 3
    assert session.scalar(select(func.count()).select_from(Clause)) == 11


def test_seed_creates_expected_ids(session):
    ids = seed(session)
    assert set(ids) == {
        "demo-c1", "demo-c2", "demo-c3", "demo-c4",
        "demo-c5", "demo-c6", "demo-c7", "demo-c8",
        "demo-c9", "demo-c10", "demo-c11",
    }
    assert session.get(Clause, "demo-c1") is not None
