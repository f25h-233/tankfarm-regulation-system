# -*- coding: utf-8 -*-
"""M3 真规程 CSV 读取、校验与入库。

数据契约见 docs/m3-data-intake-template.md；真实数据在 docs/m3-*.csv。
冲突卡只用于对拍，不入库。
"""

import csv
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from .models import DOC_STATUSES, DOC_TYPES, Clause, Document

DOCUMENT_COLUMNS = (
    "id",
    "title",
    "doc_type",
    "issuing_authority",
    "issue_date",
    "effective_date",
    "status",
)
CLAUSE_COLUMNS = (
    "id",
    "document_id",
    "clause_no",
    "text",
    "level",
    "effective_date",
    "topic",
    "scope",
)
CONFLICT_COLUMNS = (
    "pair_id",
    "clause_a_id",
    "clause_b_id",
    "expected_verdict",
    "expected_rule",
    "note",
)
CONFLICT_RULES = ("R0", "R0b", "R1", "R2", "R3", "R4", "R2+R4", "R2/R4")


class M3DataError(ValueError):
    """CSV 数据不满足导入契约。"""


def _read_rows(path, columns):
    csv_path = Path(path)
    if not csv_path.exists():
        raise M3DataError("CSV 不存在：%s" % csv_path)
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        header = tuple((name or "").strip() for name in (reader.fieldnames or ()))
        if header != columns:
            raise M3DataError(
                "%s 列名不符：期望 %s；实际 %s"
                % (csv_path.name, ",".join(columns), ",".join(header))
            )
        rows = []
        for line_no, raw in enumerate(reader, start=2):
            row = {key: (raw.get(key) or "").strip() for key in columns}
            row["_line"] = line_no
            rows.append(row)
    return rows


def _parse_date(value: str, where: str) -> Optional[date]:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise M3DataError("%s：日期不可解析 %r（应为 YYYY-MM-DD）" % (where, value))


def load_documents(path) -> List[Dict[str, Any]]:
    """读取文档 CSV；校验 id/枚举/日期。返回可直接构造 Document 的字典列表。"""
    rows = _read_rows(path, DOCUMENT_COLUMNS)
    documents: List[Dict[str, Any]] = []
    seen = set()
    for row in rows:
        where = "%s 第 %d 行" % (Path(path).name, row["_line"])
        doc_id = row["id"]
        if not doc_id:
            raise M3DataError("%s：id 为空" % where)
        if doc_id in seen:
            raise M3DataError("%s：id 重复 %s" % (where, doc_id))
        if not row["title"]:
            raise M3DataError("%s：title 为空" % where)
        if row["doc_type"] not in DOC_TYPES:
            raise M3DataError("%s：doc_type 非法 %r" % (where, row["doc_type"]))
        if row["status"] not in DOC_STATUSES:
            raise M3DataError("%s：status 非法 %r" % (where, row["status"]))
        seen.add(doc_id)
        documents.append(
            {
                "id": doc_id,
                "title": row["title"],
                "doc_type": row["doc_type"],
                "issuing_authority": row["issuing_authority"] or None,
                "issue_date": _parse_date(row["issue_date"], where),
                "effective_date": _parse_date(row["effective_date"], where),
                "status": row["status"],
            }
        )
    return documents


def _parse_level(value: str, where: str) -> Optional[int]:
    if not value:
        return None
    try:
        level = int(value)
    except ValueError:
        raise M3DataError("%s：level 不是整数 %r" % (where, value))
    if level < 1 or level > 6:
        raise M3DataError("%s：level 越界 %d（应为 1-6）" % (where, level))
    return level


def load_clauses(path) -> List[Dict[str, Any]]:
    """读取条款 CSV；校验 id/外键字段/文本/层级/日期。"""
    rows = _read_rows(path, CLAUSE_COLUMNS)
    clauses: List[Dict[str, Any]] = []
    seen = set()
    for row in rows:
        where = "%s 第 %d 行" % (Path(path).name, row["_line"])
        clause_id = row["id"]
        if not clause_id:
            raise M3DataError("%s：id 为空" % where)
        if clause_id in seen:
            raise M3DataError("%s：id 重复 %s" % (where, clause_id))
        if not row["document_id"]:
            raise M3DataError("%s：document_id 为空" % where)
        if not row["text"]:
            raise M3DataError("%s：text 为空" % where)
        seen.add(clause_id)
        clauses.append(
            {
                "id": clause_id,
                "document_id": row["document_id"],
                "clause_no": row["clause_no"] or None,
                "text": row["text"],
                "level": _parse_level(row["level"], where),
                "effective_date": _parse_date(row["effective_date"], where),
                "topic": row["topic"] or None,
                "scope": row["scope"] or None,
            }
        )
    return clauses


def load_conflicts(path, clauses=None) -> List[Dict[str, Any]]:
    """读取冲突卡 CSV；可选地对条款 id 做外键校验。"""
    rows = _read_rows(path, CONFLICT_COLUMNS)
    conflicts: List[Dict[str, Any]] = []
    seen = set()
    for row in rows:
        where = "%s 第 %d 行" % (Path(path).name, row["_line"])
        pair_id = row["pair_id"]
        if not pair_id:
            raise M3DataError("%s：pair_id 为空" % where)
        if pair_id in seen:
            raise M3DataError("%s：pair_id 重复 %s" % (where, pair_id))
        seen.add(pair_id)
        try:
            verdict = int(row["expected_verdict"])
        except ValueError:
            raise M3DataError(
                "%s：expected_verdict 不是整数 %r"
                % (where, row["expected_verdict"])
            )
        if verdict not in (0, 1, 2, 3):
            raise M3DataError("%s：expected_verdict 越界 %d" % (where, verdict))
        if row["expected_rule"] not in CONFLICT_RULES:
            raise M3DataError(
                "%s：expected_rule 非法 %r" % (where, row["expected_rule"])
            )
        conflicts.append(
            {
                "pair_id": pair_id,
                "clause_a_id": row["clause_a_id"],
                "clause_b_id": row["clause_b_id"],
                "expected_verdict": verdict,
                "expected_rule": row["expected_rule"],
                "note": row["note"],
            }
        )
    if clauses is not None:
        clause_ids = {row["id"] for row in clauses}
        for row in conflicts:
            for key in ("clause_a_id", "clause_b_id"):
                if row[key] not in clause_ids:
                    raise M3DataError(
                        "冲突 %s 引用不存在条款 %s" % (row["pair_id"], row[key])
                    )
    return conflicts


def import_m3(
    session: Session,
    documents: List[Dict[str, Any]],
    clauses: List[Dict[str, Any]],
    reset: bool = False,
) -> Dict[str, int]:
    """幂等写入文档与条款；reset=True 时先清空现有文档/条款。"""
    document_ids = {row["id"] for row in documents}
    for clause in clauses:
        if clause["document_id"] not in document_ids:
            raise M3DataError(
                "条款 %s 引用不存在的文档 %s"
                % (clause["id"], clause["document_id"])
            )
    if reset:
        session.query(Clause).delete(synchronize_session=False)
        session.query(Document).delete(synchronize_session=False)
    for row in documents:
        session.merge(Document(**row))
    session.flush()
    for row in clauses:
        session.merge(Clause(**row))
    session.commit()
    return {"documents": len(documents), "clauses": len(clauses)}


def import_m3_from_csvs(session, documents_path, clauses_path, reset=False):
    """从两张 CSV 读取并入库；供 CLI 与测试复用。"""
    documents = load_documents(documents_path)
    clauses = load_clauses(clauses_path)
    return import_m3(session, documents, clauses, reset=reset)
