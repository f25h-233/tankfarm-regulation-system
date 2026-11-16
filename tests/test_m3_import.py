# -*- coding: utf-8 -*-
import csv
import importlib.util
from pathlib import Path

import pytest

from arbiter.db import create_session_factory, init_db, make_engine
from arbiter.m3_import import (
    M3DataError,
    import_m3,
    import_m3_from_csvs,
    load_clauses,
    load_conflicts,
    load_documents,
)
from arbiter.models import Clause, Document
from arbiter.seed_data import seed

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "m3-documents.csv"
CLAUSES = ROOT / "docs" / "m3-clauses.csv"
CONFLICTS = ROOT / "docs" / "m3-conflicts.csv"
IMPORT_SCRIPT = ROOT / "scripts" / "import_m3.py"


@pytest.fixture()
def session(tmp_path):
    engine = make_engine("sqlite:///%s" % (tmp_path / "m3.db").as_posix())
    init_db(engine)
    session = create_session_factory(engine)()
    try:
        yield session
    finally:
        session.close()


def test_import_m3_loads_three_documents_and_twelve_clauses(session):
    counts = import_m3_from_csvs(session, DOCS, CLAUSES)
    assert counts == {"documents": 3, "clauses": 12}
    assert session.get(Document, "gb30871_2022").title == "危险化学品企业特殊作业安全规范"
    assert session.get(Clause, "c_sy6303_6_2").text == "热工（动火）作业方案实施有效期不得超过 12h。"


def test_import_is_idempotent(session):
    import_m3_from_csvs(session, DOCS, CLAUSES)
    counts = import_m3_from_csvs(session, DOCS, CLAUSES)
    assert counts == {"documents": 3, "clauses": 12}
    assert session.query(Clause).count() == 12


def test_import_can_reset_demo_rows(session):
    seed(session)
    assert session.get(Clause, "demo-c1") is not None
    counts = import_m3_from_csvs(session, DOCS, CLAUSES, reset=True)
    assert counts == {"documents": 3, "clauses": 12}
    assert session.get(Clause, "demo-c1") is None
    assert session.query(Clause).count() == 12


def test_import_rejects_clause_with_unknown_document(session):
    documents = load_documents(DOCS)
    clauses = load_clauses(CLAUSES)
    clauses[0]["document_id"] = "missing_doc"
    with pytest.raises(M3DataError, match="不存在的文档"):
        import_m3(session, documents, clauses)


def test_load_clauses_rejects_out_of_range_level(tmp_path):
    path = tmp_path / "clauses.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            ["id", "document_id", "clause_no", "text", "level",
             "effective_date", "topic", "scope"]
        )
        writer.writerow(["c1", "d1", "1.1", "文本", "9", "", "主题", "通用"])
    with pytest.raises(M3DataError, match="level"):
        load_clauses(path)


def test_load_conflicts_rejects_unknown_clause_id():
    clauses = load_clauses(CLAUSES)
    with pytest.raises(M3DataError, match="不存在条款"):
        load_conflicts(
            CONFLICTS,
            [row for row in clauses if row["id"] != "c_sy6303_6_1"],
        )


def test_cli_imports_into_given_database(tmp_path):
    spec = importlib.util.spec_from_file_location(
        "import_m3_under_test", str(IMPORT_SCRIPT)
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    url = "sqlite:///%s" % (tmp_path / "cli.db").as_posix()
    assert module.main([url]) == 0

    engine = make_engine(url)
    session = create_session_factory(engine)()
    try:
        assert session.query(Clause).count() == 12
    finally:
        session.close()
