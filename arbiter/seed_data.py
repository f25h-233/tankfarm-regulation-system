"""M1 演示数据。全部标题标注“演示”，不是真实规程条文。"""

from datetime import date
from typing import List

from sqlalchemy.orm import Session

from .models import Clause, Document

DEMO_DOCUMENTS = [
    {
        "id": "demo_national",
        "title": "演示用国家标准：化工装置安全间距（M1 种子数据，非真实规程）",
        "doc_type": "national_std",
        "issuing_authority": "（演示）国家标准发布机构",
        "issue_date": date(2008, 12, 1),
        "effective_date": date(2009, 7, 1),
        "status": "active",
    },
    {
        "id": "demo_admin",
        "title": "演示用行政法规：危险作业审批（M1 种子数据，非真实规程）",
        "doc_type": "admin_regulation",
        "issuing_authority": "（演示）国务院",
        "issue_date": date(2011, 2, 16),
        "effective_date": date(2011, 12, 1),
        "status": "active",
    },
    {
        "id": "demo_industry",
        "title": "演示用行业标准：动火作业管理（M1 种子数据，非真实规程）",
        "doc_type": "industry_std",
        "issuing_authority": "（演示）行业主管部门",
        "issue_date": date(2019, 1, 1),
        "effective_date": date(2019, 7, 1),
        "status": "active",
    },
]

DEMO_CLAUSES = [
    {
        "id": "demo-c1",
        "document_id": "demo_national",
        "clause_no": "5.3.2",
        "text": "示例条款甲：动火作业由车间主任审批（M1 演示文本，非规程原文）。",
        "level": None,
        "effective_date": date(2008, 12, 1),
        "topic": "动火作业审批",
        "scope": "通用",
    },
    {
        "id": "demo-c2",
        "document_id": "demo_national",
        "clause_no": "5.3.2",
        "text": "示例条款乙：动火作业由安全总监审批（M1 演示文本，非规程原文）。",
        "level": None,
        "effective_date": date(2018, 6, 1),
        "topic": "动火作业审批",
        "scope": "通用",
    },
    {
        "id": "demo-c3",
        "document_id": "demo_admin",
        "clause_no": "第二十条",
        "text": "示例条款丙：危险作业须事前审批（M1 演示文本，非规程原文）。",
        "level": None,
        "effective_date": date(2011, 1, 1),
        "topic": "危险作业审批",
        "scope": "通用",
    },
    {
        "id": "demo-c4",
        "document_id": "demo_industry",
        "clause_no": "6.1",
        "text": "示例条款丁：动火作业实行许可管理（M1 演示文本，非规程原文）。",
        "level": None,
        "effective_date": date(2020, 1, 1),
        "topic": "动火作业审批",
        "scope": "石油化工",
    },
    {
        "id": "demo-c5",
        "document_id": "demo_national",
        "clause_no": "7.1",
        "text": "示例条款戊：安全间距按 30 米执行（M1 演示文本，非规程原文）。",
        "level": None,
        "effective_date": date(2018, 1, 1),
        "topic": "安全间距",
        "scope": "通用",
    },
    {
        "id": "demo-c6",
        "document_id": "demo_national",
        "clause_no": "7.1",
        "text": "示例条款己：安全间距按 25 米执行（M1 演示文本，非规程原文）。",
        "level": None,
        "effective_date": date(2018, 1, 1),
        "topic": "安全间距",
        "scope": "通用",
    },
    {
        "id": "demo-c7",
        "document_id": "demo_national",
        "clause_no": "8.2",
        "text": "示例条款庚：局部修订后按部门规章层级执行（M1 演示文本，非规程原文）。",
        "level": 3,
        "effective_date": date(2012, 6, 1),
        "topic": "动火作业审批",
        "scope": "局部修订",
    },
    {
        "id": "demo-c8",
        "document_id": "demo_national",
        "clause_no": "9.1",
        "text": "示例条款辛：储罐区动火作业由安全总监审批（M1 演示文本，非规程原文）。",
        "level": None,
        "effective_date": date(2015, 1, 1),
        "topic": "动火作业审批",
        "scope": "石油化工,动火作业",
    },
    {
        "id": "demo-c9",
        "document_id": "demo_national",
        "clause_no": "9.1",
        "text": "示例条款壬：动火作业由车间主任审批（M1 演示文本，非规程原文）。",
        "level": None,
        "effective_date": date(2018, 1, 1),
        "topic": "动火作业审批",
        "scope": "通用",
    },
    {
        "id": "demo-c10",
        "document_id": "demo_national",
        "clause_no": "9.2",
        "text": "示例条款癸：储罐区动火作业由安全总监审批（M1 演示文本，非规程原文）。",
        "level": None,
        "effective_date": date(2018, 6, 1),
        "topic": "动火作业审批",
        "scope": "石油化工,动火作业",
    },
    {
        "id": "demo-c11",
        "document_id": "demo_national",
        "clause_no": "9.2",
        "text": "示例条款子：动火作业由车间主任审批（M1 演示文本，非规程原文）。",
        "level": None,
        "effective_date": date(2018, 6, 1),
        "topic": "动火作业审批",
        "scope": "通用",
    },
]


def seed(session: Session) -> List[str]:
    for row in DEMO_DOCUMENTS:
        session.merge(Document(**row))
    for row in DEMO_CLAUSES:
        session.merge(Clause(**row))
    session.commit()
    return [row["id"] for row in DEMO_CLAUSES]
