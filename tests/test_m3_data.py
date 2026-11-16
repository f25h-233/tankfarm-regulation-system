# -*- coding: utf-8 -*-
import csv
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "m3-documents.csv"
CLAUSES = ROOT / "docs" / "m3-clauses.csv"
CONFLICTS = ROOT / "docs" / "m3-conflicts.csv"


def _rows(path):
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def test_documents_csv_has_three_active_real_documents():
    rows = _rows(DOCS)
    assert len(rows) == 3
    assert [row["id"] for row in rows] == [
        "gb30871_2022",
        "sy6303_2016",
        "syt6444_2018",
    ]
    assert [row["doc_type"] for row in rows] == [
        "national_std",
        "industry_std",
        "industry_std",
    ]
    assert all(row["status"] == "active" for row in rows)
    assert [row["effective_date"] for row in rows] == [
        "2022-10-01",
        "2016-06-01",
        "2019-03-01",
    ]


def test_clauses_csv_has_twelve_clauses_with_existing_documents():
    documents = {row["id"] for row in _rows(DOCS)}
    rows = _rows(CLAUSES)
    assert len(rows) == 12
    assert len({row["id"] for row in rows}) == 12
    for row in rows:
        assert row["document_id"] in documents
        assert row["text"].strip()
        assert row["scope"].strip()


def test_conflicts_csv_has_seven_pairs_with_existing_clauses():
    clauses = {row["id"] for row in _rows(CLAUSES)}
    rows = _rows(CONFLICTS)
    assert len(rows) == 7
    assert [row["pair_id"] for row in rows] == [
        "p01",
        "p02",
        "p03",
        "p04",
        "p05",
        "p06",
        "p07",
    ]
    for row in rows:
        assert row["clause_a_id"] in clauses
        assert row["clause_b_id"] in clauses
        assert row["expected_verdict"] in {"0", "1", "2", "3"}
        assert row["expected_rule"] in {
            "R0",
            "R0b",
            "R1",
            "R2",
            "R3",
            "R4",
            "R2+R4",
            "R2/R4",
        }


def test_conflict_coverage_includes_r1_r2_and_r2r4():
    counter = Counter(row["expected_rule"] for row in _rows(CONFLICTS))
    assert counter["R1"] == 4
    assert counter["R2"] == 2
    assert counter["R2/R4"] == 1


def test_key_clause_values_pin_the_verified_text():
    by_id = {row["id"]: row for row in _rows(CLAUSES)}
    assert "23.5%(体积分数)" in by_id["c_gb_5_2_7"]["text"]
    assert "23.4%" in by_id["c_syt6444_5_6_4_b"]["text"]
    assert "12h" in by_id["c_sy6303_6_2"]["text"]
    assert "72 h" in by_id["c_gb_5_1_5"]["text"]
    assert "设施主要负责人审批" in by_id["c_sy6303_6_1"]["text"]
    assert "带压" in by_id["c_syt6444_5_6_6"]["text"]


def test_r2r4_pair_uses_clause_level_general_scope():
    by_id = {row["id"]: row for row in _rows(CLAUSES)}
    assert by_id["c_syt6444_5_6_1"]["scope"] == "通用"
    assert by_id["c_sy6303_6_1"]["scope"] == "海洋石油设施"


def test_no_demo_rows_remain_in_m3_csvs():
    for path in (DOCS, CLAUSES, CONFLICTS):
        for row in _rows(path):
            assert not any(str(value).startswith("demo") for value in row.values())
