# -*- coding: utf-8 -*-
"""M2 验收的六条代表用例（docs/m2-status.md 用例矩阵的唯一事实来源）。"""

M2_CASES = [
    {
        "name": "R2 同层级 B 更新",
        "payload": {
            "has_conflict": 1,
            "clause_a": {"id": "a", "level": 4, "effective_date": "2008-12-01", "scope": "通用"},
            "clause_b": {"id": "b", "level": 4, "effective_date": "2018-06-01", "scope": "通用"},
        },
        "verdict": 2,
        "rule_id": "R2",
        "reason_contains": "新法优于旧法",
    },
    {
        "name": "R4 特别法（同层级同日期）",
        "payload": {
            "has_conflict": 1,
            "clause_a": {"id": "a", "level": 4, "effective_date": "2018-01-01", "scope": "石油化工,动火作业"},
            "clause_b": {"id": "b", "level": 4, "effective_date": "2018-01-01", "scope": "通用"},
        },
        "verdict": 1,
        "rule_id": "R4",
        "reason_contains": "特别法优于一般法",
    },
    {
        "name": "R2/R4 规则冲突",
        "payload": {
            "has_conflict": 1,
            "clause_a": {"id": "a", "level": 4, "effective_date": "2015-01-01", "scope": "石油化工,动火作业"},
            "clause_b": {"id": "b", "level": 4, "effective_date": "2018-01-01", "scope": "通用"},
        },
        "verdict": 0,
        "rule_id": "R2/R4",
        "reason_contains": "规则冲突",
    },
    {
        "name": "R0 无冲突",
        "payload": {
            "has_conflict": 0,
            "clause_a": {"id": "a", "level": 4, "effective_date": "2018-01-01", "scope": "通用"},
            "clause_b": {"id": "b", "level": 4, "effective_date": "2008-01-01", "scope": "通用"},
        },
        "verdict": 3,
        "rule_id": "R0",
        "reason_contains": "无冲突",
    },
    {
        "name": "R0b 元数据坏",
        "payload": {
            "has_conflict": 1,
            "clause_a": {"id": "a", "level": 99, "effective_date": "2018-01-01", "scope": "通用"},
            "clause_b": {"id": "b", "level": 4, "effective_date": "2018-01-01", "scope": "通用"},
        },
        "verdict": 0,
        "rule_id": "R0b",
        "reason_contains": "元数据不可用",
    },
    {
        "name": "R3 规则用尽",
        "payload": {
            "has_conflict": 1,
            "clause_a": {"id": "a", "level": 4, "effective_date": "2018-01-01", "scope": "通用"},
            "clause_b": {"id": "b", "level": 4, "effective_date": "2018-01-01", "scope": "通用"},
        },
        "verdict": 0,
        "rule_id": "R3",
        "reason_contains": "规则用尽",
    },
]
