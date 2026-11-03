"""文档级默认值 → 条款级覆盖（spec §4 的“条款级覆盖文档级”）。"""

from typing import Optional

from .models import Clause, Document

DOC_TYPE_LEVEL = {
    "law": 1,
    "admin_regulation": 2,
    "dept_rule": 3,
    "national_std": 4,
    "industry_std": 5,
    "enterprise": 6,
}


def resolve_level(clause: Clause, document: Document) -> Optional[int]:
    if clause.level is not None:
        return clause.level
    return DOC_TYPE_LEVEL.get(document.doc_type)


def resolve_effective_date(clause: Clause, document: Document) -> Optional[str]:
    value = clause.effective_date
    if value is None:
        value = document.effective_date
    if value is None:
        return None
    return value.isoformat()


def resolve_clause_metadata(clause: Clause, document: Document) -> dict:
    return {
        "id": clause.id,
        "level": resolve_level(clause, document),
        "effective_date": resolve_effective_date(clause, document),
        "scope": clause.scope,
    }
