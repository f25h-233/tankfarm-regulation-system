"""效力仲裁规则引擎（纯函数、零 IO、只用标准库）。

本模块的源码会被 scripts/build_adapter.py 原样内联进
arbiter/agentarts_adapter.py，因此必须保持 Python 3.9 兼容且不得
引入标准库以外的依赖。
"""

import re
from datetime import datetime

RULE_IDS = ("R0", "R0b", "R1", "R2", "R3")
LEVEL_MIN = 1
LEVEL_MAX = 6
_DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")


def _entry(rule, hit, detail):
    return {"rule": rule, "hit": bool(hit), "detail": str(detail)}


def _abstain(rule_id, reason, trace):
    return {
        "verdict": 0,
        "winner": None,
        "rule_id": rule_id,
        "reason": reason,
        "trace": trace,
    }


def normalize_conflict_flag(value):
    """把 has_conflict 归一为 0/1；不可用时返回 None。"""
    if isinstance(value, bool):
        return 1 if value else 0
    if isinstance(value, int):
        if value == 0 or value == 1:
            return value
        return None
    if isinstance(value, float):
        if value == 1.0:
            return 1
        if value == 0.0:
            return 0
    return None


def _parse_level(value):
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    if value < LEVEL_MIN or value > LEVEL_MAX:
        return None
    return value


def _parse_date(value):
    if not isinstance(value, str):
        return None
    if _DATE_RE.match(value) is None:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None


def _check_clause(name, clause):
    """返回 (level, date, error)；出错时 level 与 date 均为 None。"""
    if not isinstance(clause, dict):
        return None, None, "%s 缺失或不是对象" % name
    raw_level = clause.get("level")
    level = _parse_level(raw_level)
    if level is None:
        return None, None, "%s.level 不可用（%r），应为 1-6 的整数" % (name, raw_level)
    raw_date = clause.get("effective_date")
    date_value = _parse_date(raw_date)
    if date_value is None:
        return None, None, "%s.effective_date 不可解析（%r），应为 YYYY-MM-DD" % (name, raw_date)
    return level, date_value, None


def arbitrate(payload):
    """对两条条款的元数据做确定性仲裁。任何输入都返回 dict，不抛异常。"""
    trace = []

    has_conflict = payload.get("has_conflict") if isinstance(payload, dict) else None
    flag = normalize_conflict_flag(has_conflict)

    # R0 无冲突
    if flag == 0:
        trace.append(_entry("R0", True, "has_conflict=%r，无需仲裁" % (has_conflict,)))
        return {
            "verdict": 3,
            "winner": None,
            "rule_id": "R0",
            "reason": "无冲突，不触发仲裁（has_conflict=0）",
            "trace": trace,
        }
    trace.append(_entry("R0", False, "has_conflict=%r" % (has_conflict,)))

    # R0b 元数据不可用
    if not isinstance(payload, dict):
        detail = "请求体不是对象"
    elif flag is None:
        detail = "has_conflict 不可用（%r），应为 0 或 1" % (has_conflict,)
    else:
        level_a, date_a, error_a = _check_clause("clause_a", payload.get("clause_a"))
        level_b, date_b, error_b = _check_clause("clause_b", payload.get("clause_b"))
        detail = error_a or error_b
    if detail:
        trace.append(_entry("R0b", True, detail))
        return _abstain("R0b", "元数据不可用，无法仲裁：%s" % detail, trace)
    trace.append(_entry("R0b", False, "两层元数据完整"))

    # R1 上位法优先
    if level_a != level_b:
        if level_a < level_b:
            verdict, winner = 1, "a"
            reason = "上位法优先：A 效力层级（%d）高于 B（%d）" % (level_a, level_b)
        else:
            verdict, winner = 2, "b"
            reason = "上位法优先：B 效力层级（%d）高于 A（%d）" % (level_b, level_a)
        trace.append(_entry("R1", True, "level_a=%d, level_b=%d" % (level_a, level_b)))
        return {
            "verdict": verdict,
            "winner": winner,
            "rule_id": "R1",
            "reason": reason,
            "trace": trace,
        }
    trace.append(_entry("R1", False, "level_a=%d, level_b=%d" % (level_a, level_b)))

    # R2 新法优于旧法
    date_a_text = date_a.isoformat()
    date_b_text = date_b.isoformat()
    if date_a != date_b:
        if date_a < date_b:
            verdict, winner = 2, "b"
            detail = "%s > %s" % (date_b_text, date_a_text)
            reason = "同层级，新法优于旧法：B 生效更晚（%s > %s）" % (date_b_text, date_a_text)
        else:
            verdict, winner = 1, "a"
            detail = "%s > %s" % (date_a_text, date_b_text)
            reason = "同层级，新法优于旧法：A 生效更晚（%s > %s）" % (date_a_text, date_b_text)
        trace.append(_entry("R2", True, detail))
        return {
            "verdict": verdict,
            "winner": winner,
            "rule_id": "R2",
            "reason": reason,
            "trace": trace,
        }
    trace.append(_entry("R2", False, "%s == %s" % (date_a_text, date_b_text)))

    # R3 规则用尽
    trace.append(_entry("R3", True, "层级相同且生效日期相同"))
    return _abstain(
        "R3",
        "规则用尽：层级相同且生效日期相同，无法判定，转人工",
        trace,
    )
