"""效力仲裁规则引擎（纯函数、零 IO、零 import）。

本模块的源码会被 scripts/build_adapter.py 原样内联进
arbiter/agentarts_adapter.py。AgentArts 沙箱会拦截正则编译等属性，
因此这里不 import 任何模块、也不调用正则；日期与 scope 都用手写解析。
"""

RULE_IDS = ("R0", "R0b", "R1", "R2", "R4", "R3")
LEVEL_MIN = 1
LEVEL_MAX = 6
_GENERAL_SCOPE_TAGS = ("通用", "*")
_DAYS_IN_MONTH = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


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


def _is_leap(year):
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def _parse_date(value):
    """严格解析 YYYY-MM-DD，返回 (year, month, day) 或 None。"""
    if not isinstance(value, str) or len(value) != 10:
        return None
    if value[4] != "-" or value[7] != "-":
        return None
    for index in (0, 1, 2, 3, 5, 6, 8, 9):
        char = value[index]
        if char < "0" or char > "9":
            return None
    year = int(value[0:4])
    month = int(value[5:7])
    day = int(value[8:10])
    if year < 1 or month < 1 or month > 12 or day < 1:
        return None
    max_day = _DAYS_IN_MONTH[month - 1]
    if month == 2 and _is_leap(year):
        max_day = 29
    if day > max_day:
        return None
    return (year, month, day)


def _parse_scope(value):
    """把 scope 解析成“具体范围标签集合”。

    返回 None 表示 scope 不可用（缺失、空串、非字符串、含孤立代理项）；
    返回空 set 表示“通用范围”（例如 scope=\"通用\" 或 \"*\"）。
    """
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    for char in text:
        if 0xD800 <= ord(char) <= 0xDFFF:
            return None
    parts = [part.strip() for part in text.replace("，", ",").split(",")]
    parts = [part for part in parts if part]
    if not parts:
        return None
    tags = set()
    for part in parts:
        if part not in _GENERAL_SCOPE_TAGS:
            tags.add(part)
    return tags


def _evaluate_r4(scope_a, scope_b):
    """返回 (winner, detail)。

    - 两侧 scope 都可用时返回 (kind, detail)：
      winner=\"a\"/\"b\" 表示特别法命中；winner=None 表示未命中。
    - 任一侧 scope 不可用时返回 (None, None)，表示 R4 未参与求值。
    """
    tags_a = _parse_scope(scope_a)
    tags_b = _parse_scope(scope_b)
    if tags_a is None or tags_b is None:
        return None, None
    if tags_a == tags_b:
        return None, "范围相同或均通用（%s vs %s），特别法不命中" % (scope_a, scope_b)
    if tags_a > tags_b:
        return "a", "A 范围更具体（%s ⊃ %s）" % (scope_a, scope_b)
    if tags_b > tags_a:
        return "b", "B 范围更具体（%s ⊃ %s）" % (scope_b, scope_a)
    return None, "范围无包含关系（%s vs %s）" % (scope_a, scope_b)


def _check_clause(name, clause):
    """返回 (level, date_tuple, date_text, error)；出错时前三者为 None。"""
    if not isinstance(clause, dict):
        return None, None, None, "%s 缺失或不是对象" % name
    raw_level = clause.get("level")
    level = _parse_level(raw_level)
    if level is None:
        return None, None, None, "%s.level 不可用（%r），应为 1-6 的整数" % (name, raw_level)
    raw_date = clause.get("effective_date")
    date_value = _parse_date(raw_date)
    if date_value is None:
        return None, None, None, "%s.effective_date 不可解析（%r），应为 YYYY-MM-DD" % (name, raw_date)
    return level, date_value, raw_date, None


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
        level_a, date_a, date_a_text, error_a = _check_clause("clause_a", payload.get("clause_a"))
        level_b, date_b, date_b_text, error_b = _check_clause("clause_b", payload.get("clause_b"))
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

    # R2 新法优于旧法：先求值不立即返回，以便与 R4 对账
    r2_winner = None
    if date_a != date_b:
        if date_a < date_b:
            r2_winner = "b"
            r2_detail = "%s > %s" % (date_b_text, date_a_text)
        else:
            r2_winner = "a"
            r2_detail = "%s > %s" % (date_a_text, date_b_text)
        trace.append(_entry("R2", True, r2_detail))
    else:
        trace.append(_entry("R2", False, "%s == %s" % (date_a_text, date_b_text)))

    # R4 特别法优于一般法：仅在两侧 scope 都可用时求值
    scope_a = payload["clause_a"].get("scope")
    scope_b = payload["clause_b"].get("scope")
    r4_winner, r4_detail = _evaluate_r4(scope_a, scope_b)
    if r4_detail is not None:
        trace.append(_entry("R4", r4_winner is not None, r4_detail))

    # R2 与 R4 同时命中：一致则共同支撑，相反则规则冲突 → 弃权
    if r2_winner is not None and r4_winner is not None:
        if r2_winner == r4_winner:
            side = "A" if r2_winner == "a" else "B"
            return {
                "verdict": 1 if r2_winner == "a" else 2,
                "winner": r2_winner,
                "rule_id": "R2+R4",
                "reason": "新法与特别法一致：%s 同时满足生效更晚且范围更具体" % side,
                "trace": trace,
            }
        return {
            "verdict": 0,
            "winner": None,
            "rule_id": "R2/R4",
            "reason": (
                "规则冲突：特别法指向 %s，新法指向 %s，"
                "现行法未规定二者优先顺序，转人工"
                % (
                    "A" if r4_winner == "a" else "B",
                    "A" if r2_winner == "a" else "B",
                )
            ),
            "trace": trace,
        }

    if r2_winner is not None:
        if r2_winner == "b":
            reason = "同层级，新法优于旧法：B 生效更晚（%s > %s）" % (date_b_text, date_a_text)
        else:
            reason = "同层级，新法优于旧法：A 生效更晚（%s > %s）" % (date_a_text, date_b_text)
        return {
            "verdict": 1 if r2_winner == "a" else 2,
            "winner": r2_winner,
            "rule_id": "R2",
            "reason": reason,
            "trace": trace,
        }

    if r4_winner is not None:
        if r4_winner == "a":
            reason = "特别法优于一般法：A 的适用范围（%s）包含 B（%s）" % (scope_a, scope_b)
        else:
            reason = "特别法优于一般法：B 的适用范围（%s）包含 A（%s）" % (scope_b, scope_a)
        return {
            "verdict": 1 if r4_winner == "a" else 2,
            "winner": r4_winner,
            "rule_id": "R4",
            "reason": reason,
            "trace": trace,
        }

    # R3 规则用尽
    trace.append(_entry("R3", True, "层级相同且生效日期相同"))
    return _abstain(
        "R3",
        "规则用尽：层级相同且生效日期相同，无法判定，转人工",
        trace,
    )
