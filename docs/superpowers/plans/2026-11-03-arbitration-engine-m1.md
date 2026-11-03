# 效力仲裁引擎 M1 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 实现 M1 的确定性效力仲裁引擎：纯函数规则引擎 + SQLite 数据模型 + HTTP API + 零依赖 AgentArts 适配器 + 覆盖 spec §9 十个用例的 pytest 套件。

**Architecture:** `arbiter/rules.py` 是一个零 IO、仅依赖标准库的纯函数模块，按 R0→R0b→R1→R2→R3 严格短路返回 `{verdict, winner, rule_id, reason, trace}`。HTTP 层（`arbiter/api.py`）只做请求解析、数据库取数、把元数据交给同一个 `arbitrate()`。AgentArts 适配器由 `scripts/build_adapter.py` 从 `rules.py` 源码**生成**，保证单文件、零第三方依赖且与引擎同源；参数化对拍测试守住一致性。

**Tech Stack:** Python 3.14（服务端）/ Python 3.9（适配器沙箱）、FastAPI + uvicorn、SQLAlchemy 2.x + SQLite、pytest、httpx TestClient。

**Spec:** `D:/github/College_Competitions/specs/arbitration-engine.md`（本计划的唯一需求来源）

**Repo root:** `D:/github/College_Competitions/arbiter`（已 `git init`，所有命令在此目录执行）

## Global Constraints

- 规则引擎必须零 IO：不读数据库、不发网络、不读文件，只吃 dict 吐 dict（spec §3.1）。
- 元数据（`level` / `effective_date`）不由 LLM 生成；本引擎只接收 `has_conflict` 结论（spec §3.2）。
- 规则用尽必须弃权：返回 `verdict=0`，绝不返回 1/2（spec §3.3）。
- 每次判定必须带 `trace`，包含所有被求值的规则（含未命中）（spec §3.4、§6.3）。
- 不抛异常给调用方：任何非法输入降级为 `verdict=0 + reason`；仲裁接口 HTTP 状态码永远 200（spec §3.5、§5.1）。
- `verdict` 取值只能是 0/1/2/3；`winner` 只能是 `null`/`"a"`/`"b"`。
- AgentArts 适配器 `arbiter/agentarts_adapter.py` 必须单文件、零第三方依赖、只用标准库；入口 `def main(args: dict) -> dict`；返回 `verdict` 必须是 Integer；Python 3.9 语法；禁止 `requests`/`urllib`/`socket`/`subprocess`/`open()`（spec §7）。
- 服务端数据库用 SQLite，通过 SQLAlchemy 隔离（spec §2 非目标）。
- M1 不引入 LLM、前端、认证、冲突检测、寻址引擎（spec §2）。
- 所有文本文件 UTF-8；中文 reason/detail 为产品语言，不得改成英文。
- 不得提交 `*.db`、`__pycache__`、`.pytest_cache`、`.superpowers/`。

## Review Focus

- **非对象 JSON body（数组/字符串/数字/空 body/坏 JSON）**：调用方期望 200 + `verdict=0`，而不是 422/500。测试落在 Task 3（`test_malformed_json_body_returns_200_abstain`、`test_array_body_returns_200_abstain`、`test_empty_body_returns_200_abstain`）。
- **`has_conflict` 的类型边界（bool / float / 字符串 / 缺失）**：bool 与 `1.0` 视为合法 0/1；字符串 `"1"`、`1.5`、缺失必须弃权而非猜测。测试落在 Task 1 的 `EXTRA_CASES`。
- **日期字符串的近失格式（`2018-1-1`、`2018-02-30`、`20180101`、带时间、整数）**：必须显式解析并拒绝；`2018-13-45` 这类只有正则能过、strptime 不能过的输入必须弃权。测试落在 Task 1。
- **条款级覆盖与文档级继承（含未知 `doc_type` 且条款无 level）**：条款有值必须覆盖；两者都不可用必须把 `None` 交给引擎弃权，不能在取数层猜默认值。测试落在 Task 2 / Task 3。
- **`has_conflict=0` 且条款 ID 不存在时 by-ids 的优先级**：R0 先于查库，返回 3 而不是 0。测试落在 Task 3（`test_by_ids_no_conflict_wins_over_missing_id`）。
- **适配器生成物漂移与第三方 import**：生成物必须与 `rules.py` 逐字节同源；AST 扫描只允许 `re`/`datetime`。测试落在 Task 4。

---

## File Structure

```
arbiter/
├── .gitignore
├── requirements.txt
├── pytest.ini
├── README.md                          # 运行说明、API 表、M1 边界
├── arbiter/
│   ├── __init__.py                    # __version__ = "0.1.0"
│   ├── rules.py                       # 纯函数引擎（零 IO，3.9 兼容）
│   ├── models.py                      # SQLAlchemy ORM：documents / clauses
│   ├── db.py                          # engine / session factory / init_db
│   ├── resolution.py                  # doc_type→level 映射 + 条款级覆盖
│   ├── seed_data.py                   # M1 演示数据 + 幂等 seed()
│   ├── api.py                         # FastAPI 应用工厂 create_app()
│   └── agentarts_adapter.py           # 生成物：单文件 AgentArts 适配器
├── scripts/
│   ├── seed.py                        # CLI：建库 + 灌演示数据
│   ├── build_adapter.py               # 从 rules.py 生成 agentarts_adapter.py
│   └── check_adapter_py39.py          # 用 3.9 解释器跑适配器对拍
├── tests/
│   ├── __init__.py
│   ├── cases.py                       # §9 十例 + 边界例（三处复用）
│   ├── test_rules.py                  # 引擎裁决 / trace / reason / 不变式
│   ├── test_engine_purity.py          # AC-5：import 与调用期零 IO
│   ├── test_persistence.py            # 模型 / 继承覆盖 / seed 幂等
│   ├── test_api.py                    # AC-1..AC-4, AC-8（TestClient）
│   └── test_adapter.py                # AC-6, AC-7 静态部分
└── docs/superpowers/plans/2026-11-03-arbitration-engine-m1.md
```

设计取舍：
- `rules.py` 不 import 项目内任何模块，保证 `build_adapter.py` 拼接后仍是单文件。
- `api.py` 用应用工厂而非模块级 `app`，避免 `import arbiter.api` 时在仓库里创建 `arbiter.db`。
- `POST /arbitrate` 与 `/arbitrate/by-ids` 用 `Request` 手动读 JSON，绕过 FastAPI 请求模型校验，保证仲裁接口永远 200。

---

### Task 1: 项目骨架 + 纯函数规则引擎

**Files:**
- Create: `.gitignore`
- Create: `requirements.txt`
- Create: `pytest.ini`
- Create: `arbiter/__init__.py`
- Create: `arbiter/rules.py`
- Create: `tests/__init__.py`
- Create: `tests/cases.py`
- Create: `tests/test_rules.py`
- Create: `tests/test_engine_purity.py`

**Interfaces:**
- Consumes: 无（本任务是最底层）。
- Produces:
  - `arbiter.rules.arbitrate(payload) -> dict`，返回 `{"verdict": int, "winner": Optional[str], "rule_id": str, "reason": str, "trace": list}`。
  - `arbiter.rules.normalize_conflict_flag(value) -> Optional[int]`（0/1/None）。
  - `arbiter.rules.RULE_IDS == ("R0", "R0b", "R1", "R2", "R3")`。
  - `tests.cases.CASES`（list[dict]），每项含 `name / payload / verdict / rule_id / trace_rules`；`tests.cases.SPEC_CASES` 为其中 §9 十例。

- [ ] **Step 0: 确认仓库状态**

Run: `git rev-parse --show-toplevel`
Expected: 输出 `D:/github/College_Competitions/arbiter`（或反斜杠等价路径）。若不在仓库内，先在该目录 `git init`。

- [ ] **Step 1: 写入测试与骨架文件（先红）**

`.gitignore`
```
__pycache__/
*.py[cod]
.pytest_cache/
.venv/
*.db
*.db-journal
.superpowers/
```

`requirements.txt`
```
fastapi>=0.110
uvicorn>=0.27
SQLAlchemy>=2.0
pytest>=8
httpx>=0.27
```

`pytest.ini`
```
[pytest]
testpaths = tests
pythonpath = .
addopts = -q
```

`arbiter/__init__.py`
```python
"""效力仲裁引擎（M1）。"""

__version__ = "0.1.0"
```

`tests/__init__.py`
```python
```

`tests/cases.py`
```python
"""Spec §9 的十个用例，外加 M1 边界输入。engine / API / adapter 三处复用。"""


def _clause(level, effective_date, clause_id):
    return {"id": clause_id, "level": level, "effective_date": effective_date}


def _payload(level_a, date_a, level_b, date_b, has_conflict=1,
             include_a=True, include_b=True,
             clause_a=None, clause_b=None):
    payload = {"has_conflict": has_conflict}
    if include_a:
        payload["clause_a"] = clause_a if clause_a is not None else _clause(level_a, date_a, "a")
    if include_b:
        payload["clause_b"] = clause_b if clause_b is not None else _clause(level_b, date_b, "b")
    return payload


SPEC_CASES = [
    {
        "name": "01_same_level_b_newer",
        "payload": _payload(4, "2008-12-01", 4, "2018-06-01"),
        "verdict": 2,
        "rule_id": "R2",
        "trace_rules": ["R0", "R0b", "R1", "R2"],
    },
    {
        "name": "02_same_level_a_newer",
        "payload": _payload(4, "2020-01-01", 4, "2010-01-01"),
        "verdict": 1,
        "rule_id": "R2",
        "trace_rules": ["R0", "R0b", "R1", "R2"],
    },
    {
        "name": "03_a_higher_authority",
        "payload": _payload(3, "2020-01-01", 4, "2020-01-01"),
        "verdict": 1,
        "rule_id": "R1",
        "trace_rules": ["R0", "R0b", "R1"],
    },
    {
        "name": "04_b_higher_authority_and_older",
        "payload": _payload(5, "2020-01-01", 2, "2010-01-01"),
        "verdict": 2,
        "rule_id": "R1",
        "trace_rules": ["R0", "R0b", "R1"],
    },
    {
        "name": "05_complete_tie",
        "payload": _payload(4, "2018-01-01", 4, "2018-01-01"),
        "verdict": 0,
        "rule_id": "R3",
        "trace_rules": ["R0", "R0b", "R1", "R2", "R3"],
    },
    {
        "name": "06_no_conflict",
        "payload": _payload(4, "2018-01-01", 4, "2008-01-01", has_conflict=0),
        "verdict": 3,
        "rule_id": "R0",
        "trace_rules": ["R0"],
    },
    {
        "name": "07_a_level_missing",
        "payload": _payload(None, "2018-01-01", 4, "2018-01-01"),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "08_date_unparseable",
        "payload": _payload(4, "不是日期", 4, "2018-01-01"),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "09_level_out_of_range",
        "payload": _payload(99, "2018-01-01", 4, "2018-01-01"),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "10_a_missing_entirely",
        "payload": _payload(4, "2018-01-01", 4, "2018-01-01", include_a=False),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
]

EXTRA_CASES = [
    {
        "name": "11_has_conflict_false",
        "payload": _payload(4, "2018-01-01", 4, "2008-01-01", has_conflict=False),
        "verdict": 3,
        "rule_id": "R0",
        "trace_rules": ["R0"],
    },
    {
        "name": "12_has_conflict_float_one",
        "payload": _payload(4, "2008-12-01", 4, "2018-06-01", has_conflict=1.0),
        "verdict": 2,
        "rule_id": "R2",
        "trace_rules": ["R0", "R0b", "R1", "R2"],
    },
    {
        "name": "13_has_conflict_string",
        "payload": _payload(4, "2008-12-01", 4, "2018-06-01", has_conflict="1"),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "14_has_conflict_missing",
        "payload": {"clause_a": _clause(4, "2008-12-01", "a"),
                    "clause_b": _clause(4, "2018-06-01", "b")},
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "15_has_conflict_two",
        "payload": _payload(4, "2008-12-01", 4, "2018-06-01", has_conflict=2),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "16_payload_not_object",
        "payload": [1, 2, 3],
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "17_clause_a_not_object",
        "payload": {"has_conflict": 1, "clause_a": "oops",
                    "clause_b": _clause(4, "2018-01-01", "b")},
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "18_level_zero",
        "payload": _payload(0, "2018-01-01", 4, "2018-01-01"),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "19_level_seven",
        "payload": _payload(7, "2018-01-01", 4, "2018-01-01"),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "20_level_bool",
        "payload": _payload(True, "2018-01-01", 4, "2018-01-01"),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "21_date_empty",
        "payload": _payload(4, "", 4, "2018-01-01"),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "22_date_null",
        "payload": _payload(4, None, 4, "2018-01-01"),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "23_date_month_13",
        "payload": _payload(4, "2018-13-45", 4, "2018-01-01"),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "24_date_non_padded",
        "payload": _payload(4, "2018-1-1", 4, "2018-01-01"),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "25_date_compact",
        "payload": _payload(4, "20180101", 4, "2018-01-01"),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "26_date_feb_30",
        "payload": _payload(4, "2018-02-30", 4, "2018-01-01"),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
    {
        "name": "27_date_integer",
        "payload": _payload(4, 20180101, 4, "2018-01-01"),
        "verdict": 0,
        "rule_id": "R0b",
        "trace_rules": ["R0", "R0b"],
    },
]

CASES = SPEC_CASES + EXTRA_CASES
```

`tests/test_rules.py`
```python
import copy

import pytest

from arbiter.rules import RULE_IDS, arbitrate
from tests.cases import CASES


@pytest.mark.parametrize("case", CASES, ids=[case["name"] for case in CASES])
def test_verdict_rule_and_trace(case):
    result = arbitrate(copy.deepcopy(case["payload"]))
    assert result["verdict"] == case["verdict"]
    assert result["rule_id"] == case["rule_id"]
    assert [entry["rule"] for entry in result["trace"]] == case["trace_rules"]


def test_rule_ids_are_the_documented_sequence():
    assert RULE_IDS == ("R0", "R0b", "R1", "R2", "R3")


def test_winner_contract():
    for case in CASES:
        result = arbitrate(copy.deepcopy(case["payload"]))
        if result["verdict"] == 1:
            assert result["winner"] == "a"
        elif result["verdict"] == 2:
            assert result["winner"] == "b"
        else:
            assert result["winner"] is None


def test_trace_shape():
    for case in CASES:
        result = arbitrate(copy.deepcopy(case["payload"]))
        assert result["trace"]
        for entry in result["trace"]:
            assert set(entry) == {"rule", "hit", "detail"}
            assert isinstance(entry["hit"], bool)
            assert isinstance(entry["detail"], str) and entry["detail"]
            assert entry["rule"] in RULE_IDS


def test_reason_messages():
    by_name = {case["name"]: case for case in CASES}
    assert arbitrate(by_name["01_same_level_b_newer"]["payload"])["reason"] == (
        "同层级，新法优于旧法：B 生效更晚（2018-06-01 > 2008-12-01）"
    )
    assert arbitrate(by_name["02_same_level_a_newer"]["payload"])["reason"] == (
        "同层级，新法优于旧法：A 生效更晚（2020-01-01 > 2010-01-01）"
    )
    assert arbitrate(by_name["03_a_higher_authority"]["payload"])["reason"] == (
        "上位法优先：A 效力层级（3）高于 B（4）"
    )
    assert arbitrate(by_name["04_b_higher_authority_and_older"]["payload"])["reason"] == (
        "上位法优先：B 效力层级（2）高于 A（5）"
    )
    assert arbitrate(by_name["05_complete_tie"]["payload"])["reason"] == (
        "规则用尽：层级相同且生效日期相同，无法判定，转人工"
    )
    assert arbitrate(by_name["06_no_conflict"]["payload"])["reason"] == (
        "无冲突，不触发仲裁（has_conflict=0）"
    )
    assert "clause_a.level 不可用" in arbitrate(by_name["07_a_level_missing"]["payload"])["reason"]
    assert "clause_b.effective_date 不可解析" not in arbitrate(
        by_name["08_date_unparseable"]["payload"]
    )["reason"]
    assert "clause_a.effective_date 不可解析" in arbitrate(
        by_name["08_date_unparseable"]["payload"]
    )["reason"]
    assert "level 不可用（99）" in arbitrate(by_name["09_level_out_of_range"]["payload"])["reason"]
    assert "clause_a 缺失或不是对象" in arbitrate(
        by_name["10_a_missing_entirely"]["payload"]
    )["reason"]


def test_level_precedes_date():
    payload = {
        "has_conflict": 1,
        "clause_a": {"id": "a", "level": 5, "effective_date": "2020-01-01"},
        "clause_b": {"id": "b", "level": 2, "effective_date": "2010-01-01"},
    }
    result = arbitrate(payload)
    assert result["verdict"] == 2
    assert result["rule_id"] == "R1"
    assert [entry["rule"] for entry in result["trace"]] == ["R0", "R0b", "R1"]


def test_input_is_not_mutated():
    for case in CASES:
        payload = copy.deepcopy(case["payload"])
        snapshot = copy.deepcopy(payload)
        arbitrate(payload)
        assert payload == snapshot


@pytest.mark.parametrize("garbage", [None, 0, 1, "1", [], {}, object(), 3.14])
def test_never_raises_on_garbage(garbage):
    result = arbitrate(garbage)
    assert result["verdict"] == 0
    assert result["winner"] is None
    assert result["trace"]
```

`tests/test_engine_purity.py`
```python
import ast
import builtins
import socket
import sqlite3
from pathlib import Path

import arbiter.rules as rules
from tests.cases import CASES

ROOT = Path(__file__).resolve().parents[1]


def test_rules_source_imports_only_stdlib():
    source = (ROOT / "arbiter" / "rules.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert imported <= {"re", "datetime"}


def test_arbitrate_performs_no_io(monkeypatch):
    def boom(*args, **kwargs):
        raise AssertionError("规则引擎在调用期发生了 IO")

    real_open = builtins.open
    monkeypatch.setattr(builtins, "open", boom)
    monkeypatch.setattr(socket, "socket", boom)
    monkeypatch.setattr(sqlite3, "connect", boom)
    try:
        for case in CASES:
            result = rules.arbitrate(case["payload"])
            assert "verdict" in result
    finally:
        monkeypatch.setattr(builtins, "open", real_open)
```

- [ ] **Step 2: 跑测试确认失败（红）**

Run: `python -m pytest tests/test_rules.py tests/test_engine_purity.py -q`
Expected: 收集阶段报 `ModuleNotFoundError: No module named 'arbiter.rules'`（因为 `arbiter/rules.py` 尚未创建）。

- [ ] **Step 3: 实现 `arbiter/rules.py`**

```python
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
```

- [ ] **Step 4: 跑测试确认通过（绿）**

Run: `python -m pytest tests/test_rules.py tests/test_engine_purity.py -q`
Expected: 全部 passed（约 45 项：27 参数化 + 其余）。

- [ ] **Step 5: 提交**

```bash
git add .gitignore requirements.txt pytest.ini arbiter/__init__.py arbiter/rules.py tests/__init__.py tests/cases.py tests/test_rules.py tests/test_engine_purity.py
git commit -m "feat: add pure arbitration rule engine with spec case matrix" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 2: 数据模型、文档级/条款级元数据解析、演示种子

**Files:**
- Create: `arbiter/models.py`
- Create: `arbiter/db.py`
- Create: `arbiter/resolution.py`
- Create: `arbiter/seed_data.py`
- Create: `scripts/seed.py`
- Create: `tests/test_persistence.py`

**Interfaces:**
- Consumes: `arbiter/__init__.py`（包存在即可）。
- Produces:
  - `arbiter.models.Document` / `arbiter.models.Clause`（SQLAlchemy ORM，字段见 spec §4）。
  - `arbiter.models.DOC_TYPES`、`arbiter.models.DOC_STATUSES`。
  - `arbiter.db.make_engine(url: str, **kwargs) -> Engine`；`arbiter.db.create_session_factory(engine) -> sessionmaker`；`arbiter.db.init_db(engine) -> None`。
  - `arbiter.resolution.DOC_TYPE_LEVEL: dict[str, int]`。
  - `arbiter.resolution.resolve_clause_metadata(clause, document) -> dict`，返回 `{"id": str, "level": Optional[int], "effective_date": Optional[str]}`（日期为 ISO 字符串）。
  - `arbiter.seed_data.seed(session) -> list[str]`（幂等，返回 7 个 clause id）。
  - CLI：`python scripts/seed.py [database_url]`。

- [ ] **Step 1: 写失败测试**

`tests/test_persistence.py`
```python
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
    assert metadata == {"id": "c1", "level": 4, "effective_date": "2009-07-01"}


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
    )
    session.add_all([document, clause])
    session.commit()

    metadata = resolve_clause_metadata(clause, document)
    assert metadata == {"id": "c2", "level": 3, "effective_date": "2012-06-01"}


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
    assert metadata == {"id": "c4", "level": 1, "effective_date": None}


def test_seed_is_idempotent(session):
    seed(session)
    seed(session)
    assert session.scalar(select(func.count()).select_from(Document)) == 3
    assert session.scalar(select(func.count()).select_from(Clause)) == 7


def test_seed_creates_expected_ids(session):
    ids = seed(session)
    assert set(ids) == {
        "demo-c1", "demo-c2", "demo-c3", "demo-c4",
        "demo-c5", "demo-c6", "demo-c7",
    }
    assert session.get(Clause, "demo-c1") is not None
```

- [ ] **Step 2: 跑测试确认失败**

Run: `python -m pytest tests/test_persistence.py -q`
Expected: 收集阶段 `ModuleNotFoundError: No module named 'arbiter.models'`。

- [ ] **Step 3: 实现 ORM 与数据库层**

`arbiter/models.py`
```python
"""SQLAlchemy ORM：规程文档与条款（spec §4）。"""

from datetime import date
from typing import List, Optional

from sqlalchemy import CheckConstraint, Date, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

DOC_TYPES = (
    "law",
    "admin_regulation",
    "dept_rule",
    "national_std",
    "industry_std",
    "enterprise",
)
DOC_STATUSES = ("active", "repealed")


class Base(DeclarativeBase):
    pass


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (
        CheckConstraint(
            "doc_type IN ('law','admin_regulation','dept_rule',"
            "'national_std','industry_std','enterprise')",
            name="ck_documents_doc_type",
        ),
        CheckConstraint("status IN ('active','repealed')", name="ck_documents_status"),
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    title: Mapped[str] = mapped_column(String, nullable=False)
    doc_type: Mapped[str] = mapped_column(String, nullable=False)
    issuing_authority: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    issue_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    effective_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String, nullable=False, default="active")

    clauses: Mapped[List["Clause"]] = relationship("Clause", back_populates="document")


class Clause(Base):
    __tablename__ = "clauses"
    __table_args__ = (
        CheckConstraint(
            "level IS NULL OR (level >= 1 AND level <= 6)",
            name="ck_clauses_level",
        ),
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    document_id: Mapped[str] = mapped_column(
        String, ForeignKey("documents.id"), nullable=False
    )
    clause_no: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    level: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    effective_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    topic: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    scope: Mapped[Optional[str]] = mapped_column(String, nullable=True)

    document: Mapped["Document"] = relationship("Document", back_populates="clauses")
```

`arbiter/db.py`
```python
"""数据库连接与会话（SQLite / SQLAlchemy 隔离）。"""

from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from .models import Base


def make_engine(url: str, **kwargs: Any) -> Engine:
    connect_args = dict(kwargs.pop("connect_args", {}))
    if url.startswith("sqlite"):
        connect_args.setdefault("check_same_thread", False)
    if url in ("sqlite://", "sqlite:///:memory:") and "poolclass" not in kwargs:
        kwargs["poolclass"] = StaticPool
    return create_engine(url, connect_args=connect_args, **kwargs)


def create_session_factory(engine: Engine):
    return sessionmaker(bind=engine, expire_on_commit=False)


def init_db(engine: Engine) -> None:
    Base.metadata.create_all(engine)
```

`arbiter/resolution.py`
```python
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
    }
```

`arbiter/seed_data.py`
```python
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
]


def seed(session: Session) -> List[str]:
    for row in DEMO_DOCUMENTS:
        session.merge(Document(**row))
    for row in DEMO_CLAUSES:
        session.merge(Clause(**row))
    session.commit()
    return [row["id"] for row in DEMO_CLAUSES]
```

`scripts/seed.py`
```python
# -*- coding: utf-8 -*-
"""建库并灌入 M1 演示数据。

用法：
    python scripts/seed.py
    python scripts/seed.py sqlite:///./demo.db
    ARBITER_DATABASE_URL=sqlite:///./demo.db python scripts/seed.py
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from arbiter.db import create_session_factory, init_db, make_engine  # noqa: E402
from arbiter.seed_data import seed  # noqa: E402


def main() -> None:
    url = sys.argv[1] if len(sys.argv) > 1 else os.environ.get(
        "ARBITER_DATABASE_URL", "sqlite:///./arbiter.db"
    )
    engine = make_engine(url)
    init_db(engine)
    session = create_session_factory(engine)()
    try:
        ids = seed(session)
    finally:
        session.close()
    print("seeded clauses: %s" % ", ".join(ids))


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: 跑测试确认通过**

Run: `python -m pytest tests/test_persistence.py -q`
Expected: 7 passed。

- [ ] **Step 5: 跑 seed CLI 冒烟（临时库）**

Run: `python scripts/seed.py sqlite:///./seed-smoke.db`
Expected: 输出 `seeded clauses: demo-c1, demo-c2, demo-c3, demo-c4, demo-c5, demo-c6, demo-c7`。随后删除临时库：`rm -f seed-smoke.db`。

- [ ] **Step 6: 提交**

```bash
git add arbiter/models.py arbiter/db.py arbiter/resolution.py arbiter/seed_data.py scripts/seed.py tests/test_persistence.py
git commit -m "feat: add clause data model, metadata resolution and demo seed" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 3: HTTP API（5 个端点，仲裁接口永远 200）

**Files:**
- Create: `arbiter/api.py`
- Create: `tests/test_api.py`

**Interfaces:**
- Consumes:
  - `arbiter.rules.arbitrate(payload) -> dict`、`arbiter.rules.normalize_conflict_flag(value) -> Optional[int]`
  - `arbiter.db.make_engine / create_session_factory / init_db`
  - `arbiter.models.Clause / Document / DOC_TYPES / DOC_STATUSES`
  - `arbiter.resolution.resolve_clause_metadata`
  - `arbiter.seed_data.seed`（仅测试使用）
- Produces:
  - `arbiter.api.create_app(database_url: Optional[str] = None) -> FastAPI`；数据库 URL 优先级：参数 > `ARBITER_DATABASE_URL` > `sqlite:///./arbiter.db`。
  - 路由：`GET /health`、`POST /arbitrate`、`POST /arbitrate/by-ids`、`GET /clauses/{id}`、`POST /clauses`。
  - `app.state.engine`、`app.state.session_factory`（测试与冒烟用来灌库）。

- [ ] **Step 1: 写失败测试**

`tests/test_api.py`
```python
import pytest
from fastapi.testclient import TestClient

from arbiter.api import create_app
from arbiter.db import create_session_factory
from arbiter.seed_data import seed
from tests.cases import CASES


@pytest.fixture()
def client(tmp_path):
    db_path = (tmp_path / "test.db").as_posix()
    app = create_app("sqlite:///%s" % db_path)
    session = create_session_factory(app.state.engine)()
    try:
        seed(session)
    finally:
        session.close()
    with TestClient(app) as test_client:
        yield test_client


@pytest.mark.parametrize("case", CASES, ids=[case["name"] for case in CASES])
def test_arbitrate_endpoint(client, case):
    response = client.post("/arbitrate", json=case["payload"])
    assert response.status_code == 200
    body = response.json()
    assert body["verdict"] == case["verdict"]
    assert body["rule_id"] == case["rule_id"]
    assert [entry["rule"] for entry in body["trace"]] == case["trace_rules"]


def test_malformed_json_body_returns_200_abstain(client):
    response = client.post(
        "/arbitrate",
        content=b"{not json",
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 200
    assert response.json()["verdict"] == 0


def test_array_body_returns_200_abstain(client):
    response = client.post("/arbitrate", json=[1, 2, 3])
    assert response.status_code == 200
    assert response.json()["verdict"] == 0


def test_empty_body_returns_200_abstain(client):
    response = client.post("/arbitrate")
    assert response.status_code == 200
    assert response.json()["verdict"] == 0


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": "0.1.0"}


def test_by_ids_matches_inline_newer_wins(client):
    inline = client.post(
        "/arbitrate",
        json={
            "has_conflict": 1,
            "clause_a": {"id": "demo-c1", "level": 4, "effective_date": "2008-12-01"},
            "clause_b": {"id": "demo-c2", "level": 4, "effective_date": "2018-06-01"},
        },
    ).json()
    response = client.post(
        "/arbitrate/by-ids",
        json={"has_conflict": 1, "clause_a_id": "demo-c1", "clause_b_id": "demo-c2"},
    )
    assert response.status_code == 200
    assert response.json() == inline
    assert response.json()["verdict"] == 2


def test_by_ids_level_beats_date_via_document_inheritance(client):
    response = client.post(
        "/arbitrate/by-ids",
        json={"has_conflict": 1, "clause_a_id": "demo-c3", "clause_b_id": "demo-c4"},
    )
    body = response.json()
    assert body["verdict"] == 1
    assert body["rule_id"] == "R1"


def test_by_ids_clause_level_override(client):
    response = client.post(
        "/arbitrate/by-ids",
        json={"has_conflict": 1, "clause_a_id": "demo-c7", "clause_b_id": "demo-c4"},
    )
    body = response.json()
    assert body["verdict"] == 1
    assert body["rule_id"] == "R1"


def test_by_ids_tie_abstains(client):
    response = client.post(
        "/arbitrate/by-ids",
        json={"has_conflict": 1, "clause_a_id": "demo-c5", "clause_b_id": "demo-c6"},
    )
    body = response.json()
    assert body["verdict"] == 0
    assert body["rule_id"] == "R3"


def test_by_ids_missing_clause_returns_zero(client):
    response = client.post(
        "/arbitrate/by-ids",
        json={"has_conflict": 1, "clause_a_id": "nope", "clause_b_id": "demo-c2"},
    )
    body = response.json()
    assert response.status_code == 200
    assert body["verdict"] == 0
    assert body["rule_id"] == "R0b"
    assert "条款不存在：nope" in body["reason"]


def test_by_ids_no_conflict_wins_over_missing_id(client):
    response = client.post(
        "/arbitrate/by-ids",
        json={"has_conflict": 0, "clause_a_id": "nope", "clause_b_id": "also-nope"},
    )
    body = response.json()
    assert response.status_code == 200
    assert body["verdict"] == 3
    assert body["rule_id"] == "R0"
    assert [entry["rule"] for entry in body["trace"]] == ["R0"]


def test_by_ids_invalid_ids_abstain(client):
    response = client.post(
        "/arbitrate/by-ids",
        json={"has_conflict": 1, "clause_a_id": "", "clause_b_id": 5},
    )
    body = response.json()
    assert body["verdict"] == 0
    assert body["rule_id"] == "R0b"


def test_by_ids_missing_has_conflict_abstains(client):
    response = client.post(
        "/arbitrate/by-ids",
        json={"clause_a_id": "demo-c1", "clause_b_id": "demo-c2"},
    )
    assert response.json()["verdict"] == 0


def test_get_clause_returns_full_fields(client):
    response = client.get("/clauses/demo-c1")
    assert response.status_code == 200
    assert response.json() == {
        "id": "demo-c1",
        "document_id": "demo_national",
        "clause_no": "5.3.2",
        "text": "示例条款甲：动火作业由车间主任审批（M1 演示文本，非规程原文）。",
        "level": None,
        "effective_date": "2008-12-01",
        "topic": "动火作业审批",
        "scope": "通用",
    }


def test_get_clause_missing_returns_404(client):
    response = client.get("/clauses/nope")
    assert response.status_code == 404


def test_post_clause_with_nested_document(client):
    payload = {
        "id": "c-new",
        "text": "新条款",
        "level": 4,
        "effective_date": "2020-01-01",
        "document": {
            "id": "d-new",
            "title": "新文档",
            "doc_type": "national_std",
            "effective_date": "2019-01-01",
        },
    }
    response = client.post("/clauses", json=payload)
    assert response.status_code == 200
    assert response.json() == {"id": "c-new"}
    stored = client.get("/clauses/c-new").json()
    assert stored["document_id"] == "d-new"
    assert stored["effective_date"] == "2020-01-01"


def test_post_clause_against_existing_document(client):
    payload = {
        "id": "c-existing-doc",
        "document_id": "demo_national",
        "text": "挂到已有文档的条款",
    }
    response = client.post("/clauses", json=payload)
    assert response.status_code == 200
    stored = client.get("/clauses/c-existing-doc").json()
    assert stored["document_id"] == "demo_national"
    assert stored["level"] is None


def test_post_clause_duplicate_returns_409(client):
    payload = {"id": "demo-c1", "document_id": "demo_national", "text": "重复"}
    response = client.post("/clauses", json=payload)
    assert response.status_code == 409


def test_post_clause_unknown_document_returns_400(client):
    payload = {"text": "孤儿条款", "document_id": "missing-doc"}
    response = client.post("/clauses", json=payload)
    assert response.status_code == 400


def test_post_clause_invalid_level_returns_422(client):
    payload = {
        "id": "c-bad-level",
        "document_id": "demo_national",
        "text": "坏层级",
        "level": 99,
    }
    response = client.post("/clauses", json=payload)
    assert response.status_code == 422
```

- [ ] **Step 2: 跑测试确认失败**

Run: `python -m pytest tests/test_api.py -q`
Expected: 收集阶段 `ModuleNotFoundError: No module named 'arbiter.api'`。

- [ ] **Step 3: 实现 `arbiter/api.py`**

```python
"""FastAPI 应用工厂：把 HTTP 请求接到纯函数引擎与 SQLite（spec §5）。"""

import os
from datetime import date
from typing import Any, Optional
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Request
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import __version__
from .db import create_session_factory, init_db, make_engine
from .models import DOC_STATUSES, DOC_TYPES, Clause, Document
from .resolution import resolve_clause_metadata
from .rules import arbitrate, normalize_conflict_flag

DEFAULT_DATABASE_URL = "sqlite:///./arbiter.db"


class DocumentIn(BaseModel):
    id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    doc_type: str
    issuing_authority: Optional[str] = None
    issue_date: Optional[date] = None
    effective_date: Optional[date] = None
    status: str = "active"

    @field_validator("doc_type")
    @classmethod
    def _check_doc_type(cls, value: str) -> str:
        if value not in DOC_TYPES:
            raise ValueError("doc_type 必须是：%s" % ", ".join(DOC_TYPES))
        return value

    @field_validator("status")
    @classmethod
    def _check_status(cls, value: str) -> str:
        if value not in DOC_STATUSES:
            raise ValueError("status 必须是：%s" % ", ".join(DOC_STATUSES))
        return value


class ClauseCreate(BaseModel):
    id: Optional[str] = None
    document_id: Optional[str] = None
    document: Optional[DocumentIn] = None
    clause_no: Optional[str] = None
    text: str = Field(min_length=1)
    level: Optional[int] = Field(default=None, ge=1, le=6)
    effective_date: Optional[date] = None
    topic: Optional[str] = None
    scope: Optional[str] = None

    @model_validator(mode="after")
    def _check_document_ref(self):
        if self.document is None and not self.document_id:
            raise ValueError("必须提供 document_id 或 document")
        if self.document is not None and self.document_id:
            if self.document.id != self.document_id:
                raise ValueError("document.id 与 document_id 不一致")
        return self


async def _read_json(request: Request) -> Any:
    try:
        return await request.json()
    except Exception:
        return None


def _metadata_abstain(reason: str) -> dict:
    return {
        "verdict": 0,
        "winner": None,
        "rule_id": "R0b",
        "reason": reason,
        "trace": [
            {"rule": "R0", "hit": False, "detail": "has_conflict=1"},
            {"rule": "R0b", "hit": True, "detail": reason},
        ],
    }


def _clause_to_dict(clause: Clause) -> dict:
    return {
        "id": clause.id,
        "document_id": clause.document_id,
        "clause_no": clause.clause_no,
        "text": clause.text,
        "level": clause.level,
        "effective_date": (
            clause.effective_date.isoformat() if clause.effective_date else None
        ),
        "topic": clause.topic,
        "scope": clause.scope,
    }


def _arbitrate_by_ids(payload: Any, db: Session) -> dict:
    if not isinstance(payload, dict):
        return arbitrate(payload)
    flag = normalize_conflict_flag(payload.get("has_conflict"))
    if flag != 1:
        # flag == 0 → R0 (verdict 3)；flag is None → R0b (verdict 0)。
        return arbitrate(payload)

    clause_a_id = payload.get("clause_a_id")
    clause_b_id = payload.get("clause_b_id")
    if (
        not isinstance(clause_a_id, str)
        or not clause_a_id
        or not isinstance(clause_b_id, str)
        or not clause_b_id
    ):
        return _metadata_abstain("clause_a_id 与 clause_b_id 必须是非空字符串")

    clause_a = db.get(Clause, clause_a_id)
    clause_b = db.get(Clause, clause_b_id)
    missing = [
        clause_id
        for clause_id, clause in ((clause_a_id, clause_a), (clause_b_id, clause_b))
        if clause is None
    ]
    if missing:
        return _metadata_abstain("条款不存在：%s" % "、".join(missing))

    document_a = db.get(Document, clause_a.document_id)
    document_b = db.get(Document, clause_b.document_id)
    missing_documents = [
        clause.id
        for clause, document in ((clause_a, document_a), (clause_b, document_b))
        if document is None
    ]
    if missing_documents:
        return _metadata_abstain("条款所属文档不存在：%s" % "、".join(missing_documents))

    return arbitrate(
        {
            "has_conflict": 1,
            "clause_a": resolve_clause_metadata(clause_a, document_a),
            "clause_b": resolve_clause_metadata(clause_b, document_b),
        }
    )


def _create_clause(body: ClauseCreate, db: Session) -> dict:
    clause_id = body.id or uuid4().hex
    if db.get(Clause, clause_id) is not None:
        raise HTTPException(status_code=409, detail="条款已存在：%s" % clause_id)

    document_id = body.document_id
    if body.document is not None:
        document_id = body.document.id
    document = db.get(Document, document_id)
    if document is None:
        if body.document is None:
            raise HTTPException(status_code=400, detail="文档不存在：%s" % document_id)
        document = Document(**body.document.model_dump())
        db.add(document)
        db.flush()

    clause = Clause(
        id=clause_id,
        document_id=document_id,
        clause_no=body.clause_no,
        text=body.text,
        level=body.level,
        effective_date=body.effective_date,
        topic=body.topic,
        scope=body.scope,
    )
    db.add(clause)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="条款或文档写入冲突")
    return {"id": clause_id}


def create_app(database_url: Optional[str] = None) -> FastAPI:
    url = database_url or os.environ.get("ARBITER_DATABASE_URL", DEFAULT_DATABASE_URL)
    engine = make_engine(url)
    init_db(engine)
    session_factory = create_session_factory(engine)

    app = FastAPI(title="效力仲裁引擎", version=__version__)
    app.state.engine = engine
    app.state.session_factory = session_factory

    def get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "version": __version__}

    @app.post("/arbitrate")
    async def arbitrate_inline(request: Request) -> dict:
        return arbitrate(await _read_json(request))

    @app.post("/arbitrate/by-ids")
    async def arbitrate_by_ids(request: Request, db: Session = Depends(get_db)) -> dict:
        return _arbitrate_by_ids(await _read_json(request), db)

    @app.get("/clauses/{clause_id}")
    def get_clause(clause_id: str, db: Session = Depends(get_db)) -> dict:
        clause = db.get(Clause, clause_id)
        if clause is None:
            raise HTTPException(status_code=404, detail="条款不存在")
        return _clause_to_dict(clause)

    @app.post("/clauses")
    def create_clause_endpoint(
        body: ClauseCreate, db: Session = Depends(get_db)
    ) -> dict:
        return _create_clause(body, db)

    return app
```

- [ ] **Step 4: 跑测试确认通过**

Run: `python -m pytest tests/test_api.py -q`
Expected: 全部 passed（约 44 项）。

- [ ] **Step 5: 全量回归**

Run: `python -m pytest -q`
Expected: 全部 passed，无 failure/skip/xfail。

- [ ] **Step 6: 提交**

```bash
git add arbiter/api.py tests/test_api.py
git commit -m "feat: add HTTP arbitration API with by-ids lookup and clause CRUD" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

---

### Task 4: AgentArts 单文件适配器（从引擎源码生成）+ 交付文档

**Files:**
- Create: `scripts/build_adapter.py`
- Create: `arbiter/agentarts_adapter.py`（生成物，必须提交）
- Create: `scripts/check_adapter_py39.py`
- Create: `tests/test_adapter.py`
- Create: `README.md`

**Interfaces:**
- Consumes: `arbiter/rules.py` 的源码文本与 `arbitrate(payload)`；`tests.cases.CASES`。
- Produces:
  - `arbiter.agentarts_adapter.main(args: dict) -> dict`，返回 `{"verdict": int, "reason": str}`（单文件、标准库、Python 3.9）。
  - `scripts/build_adapter.py`：`build_source(rules_path=...) -> str`、`write_source(source, target=...)`、CLI `--check`。
  - `scripts/check_adapter_py39.py`：用当前解释器（应为 3.9）跑全部 CASES，输出 JSON，失败退出码 1。
  - `README.md`：安装、seed、启动、接口、规则、适配器、测试、M1 边界。

- [ ] **Step 1: 写失败测试**

`tests/test_adapter.py`
```python
import ast
import importlib.util
from pathlib import Path

from arbiter.rules import arbitrate
from tests.cases import CASES

ROOT = Path(__file__).resolve().parents[1]
ADAPTER_PATH = ROOT / "arbiter" / "agentarts_adapter.py"


def _load_adapter():
    spec = importlib.util.spec_from_file_location(
        "agentarts_adapter_under_test", str(ADAPTER_PATH)
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_build_module():
    spec = importlib.util.spec_from_file_location(
        "build_adapter_under_test", str(ROOT / "scripts" / "build_adapter.py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_generated_adapter_is_up_to_date():
    build_adapter = _load_build_module()
    assert ADAPTER_PATH.read_text(encoding="utf-8") == build_adapter.build_source()


def test_adapter_source_is_python39_syntax():
    source = ADAPTER_PATH.read_text(encoding="utf-8")
    ast.parse(source, filename=str(ADAPTER_PATH), feature_version=(3, 9))
    tree = ast.parse(source)
    annotations = []
    for node in ast.walk(tree):
        if isinstance(node, ast.arg) and node.annotation is not None:
            annotations.append(node.annotation)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.returns is not None:
            annotations.append(node.returns)
        elif isinstance(node, ast.AnnAssign):
            annotations.append(node.annotation)
    pepe604 = []
    for annotation in annotations:
        for inner in ast.walk(annotation):
            if isinstance(inner, ast.BinOp) and isinstance(inner.op, ast.BitOr):
                pepe604.append(ast.dump(annotation))
    assert pepe604 == []


def test_adapter_imports_only_stdlib():
    tree = ast.parse(ADAPTER_PATH.read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert imported <= {"re", "datetime"}


def test_adapter_has_no_forbidden_calls():
    tree = ast.parse(ADAPTER_PATH.read_text(encoding="utf-8"))
    called = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            called.add(node.func.id)
    assert called.isdisjoint({"open", "exec", "eval", "compile", "__import__"})


def test_adapter_matches_engine_on_all_cases():
    adapter = _load_adapter()
    for case in CASES:
        assert (
            adapter.main(case["payload"])["verdict"]
            == arbitrate(case["payload"])["verdict"]
        ), case["name"]


def test_adapter_returns_int_verdict_and_reason():
    adapter = _load_adapter()
    result = adapter.main(
        {
            "has_conflict": 1,
            "clause_a": {"level": 4, "effective_date": "2008-12-01"},
            "clause_b": {"level": 4, "effective_date": "2018-06-01"},
        }
    )
    assert result["verdict"] == 2
    assert isinstance(result["verdict"], int)
    assert not isinstance(result["verdict"], bool)
    assert isinstance(result["reason"], str) and result["reason"]
```

- [ ] **Step 2: 跑测试确认失败**

Run: `python -m pytest tests/test_adapter.py -q`
Expected: 因 `arbiter/agentarts_adapter.py` / `scripts/build_adapter.py` 不存在而失败（FileNotFoundError）。

- [ ] **Step 3: 实现生成器并生成适配器**

`scripts/build_adapter.py`
```python
# -*- coding: utf-8 -*-
"""从 arbiter/rules.py 生成单文件 AgentArts 适配器。

用法：
    python scripts/build_adapter.py          # 写入 arbiter/agentarts_adapter.py
    python scripts/build_adapter.py --check  # 只校验生成物是否最新
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RULES_PATH = ROOT / "arbiter" / "rules.py"
ADAPTER_PATH = ROOT / "arbiter" / "agentarts_adapter.py"

HEADER = """# -*- coding: utf-8 -*-
# AUTO-GENERATED FILE - DO NOT EDIT BY HAND.
# Generated by scripts/build_adapter.py from arbiter/rules.py.
# Single file, standard library only: paste the whole file into an
# AgentArts code node (Python 3.9 sandbox).
"""

WRAPPER = """

# ---------------------------------------------------------------------------
# AgentArts code-node entry point
# ---------------------------------------------------------------------------
def main(args: dict) -> dict:
    result = arbitrate(args)
    return {"verdict": int(result["verdict"]), "reason": result["reason"]}
"""


def build_source(rules_path: Path = RULES_PATH) -> str:
    rules_source = rules_path.read_text(encoding="utf-8")
    return HEADER + rules_source.rstrip() + "\n" + WRAPPER


def write_source(source: str, target: Path = ADAPTER_PATH) -> None:
    with target.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(source)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    source = build_source()
    if args.check:
        current = (
            ADAPTER_PATH.read_text(encoding="utf-8") if ADAPTER_PATH.exists() else ""
        )
        if current != source:
            print("out of date: %s" % ADAPTER_PATH)
            return 1
        print("up to date: %s" % ADAPTER_PATH)
        return 0
    write_source(source)
    print("wrote %s" % ADAPTER_PATH)
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

`scripts/check_adapter_py39.py`
```python
# -*- coding: utf-8 -*-
"""在 Python 3.9 解释器下跑生成物的全部对拍用例。

用法（必须用 3.9 解释器执行）：
    python3.9 scripts/check_adapter_py39.py
"""

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.cases import CASES  # noqa: E402

ADAPTER_PATH = ROOT / "arbiter" / "agentarts_adapter.py"


def load_adapter():
    spec = importlib.util.spec_from_file_location(
        "agentarts_adapter_check", str(ADAPTER_PATH)
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> int:
    adapter = load_adapter()
    failures = []
    for case in CASES:
        got = adapter.main(case["payload"])
        if got.get("verdict") != case["verdict"]:
            failures.append(
                {"case": case["name"], "expected": case["verdict"], "got": got}
            )
    print(
        json.dumps(
            {
                "python": sys.version.split()[0],
                "cases": len(CASES),
                "failures": failures,
            },
            ensure_ascii=True,
        )
    )
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
```

生成适配器：

Run: `python scripts/build_adapter.py`
Expected: `wrote D:/github/College_Competitions/arbiter/arbiter/agentarts_adapter.py`（或反斜杠等价路径）。

- [ ] **Step 4: 跑适配器测试确认通过**

Run: `python -m pytest tests/test_adapter.py -q`
Expected: 6 passed。

- [ ] **Step 5: 用真实 Python 3.9 解释器验收 AC-7**

本机已通过 `uv python install 3.9` 安装 3.9.25。先确认路径：

Run: `python -c "import os; print(os.path.expanduser('~/.local/bin/python3.9.exe'))"` 然后：
```bash
"C:/Users/qwe13/.local/bin/python3.9.exe" scripts/check_adapter_py39.py
```
（若该路径不存在，用 `uv python list` 找到 3.9 的 `python.exe` 全路径替换。）
Expected: 输出一行 JSON，`"python": "3.9.25"`、`"cases": 27`、`"failures": []`，退出码 0。

- [ ] **Step 6: 写 `README.md`**

````markdown
# 效力仲裁引擎（M1）

给定两条冲突条款的元数据，判定哪一条优先适用；判不了就明确弃权（`verdict=0`）转人工。这是华为 ICT 赛题二垂直薄片的第 3 层。

## 快速开始

```bash
python -m pip install -r requirements.txt
python scripts/seed.py
python -m uvicorn --factory arbiter.api:create_app --host 127.0.0.1 --port 8000
```

另开终端：

```bash
curl http://127.0.0.1:8000/health
curl -X POST http://127.0.0.1:8000/arbitrate \
  -H "Content-Type: application/json" \
  -d "{\"has_conflict\":1,\"clause_a\":{\"level\":4,\"effective_date\":\"2008-12-01\"},\"clause_b\":{\"level\":4,\"effective_date\":\"2018-06-01\"}}"
```

Windows 下中文 JSON 建议写入文件后用 `curl --data @body.json`，避免命令行编码损坏。

## 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | `{"status":"ok","version":"0.1.0"}` |
| POST | `/arbitrate` | 内联两条条款元数据，返回裁决 |
| POST | `/arbitrate/by-ids` | 传 `clause_a_id` / `clause_b_id`，服务端查库后走同一套规则 |
| GET | `/clauses/{id}` | 条款全字段；不存在 404 |
| POST | `/clauses` | 录入条款；可带 `document_id` 或嵌套 `document`；返回 `{"id": ...}` |

仲裁接口**永远返回 HTTP 200**：弃权是业务结论，不是 HTTP 错误。

响应固定五字段：`verdict`（0 弃权 / 1 A 优先 / 2 B 优先 / 3 无冲突）、`winner`（`null`/`"a"`/`"b"`）、`rule_id`、`reason`、`trace`。

## 规则（严格短路）

| 规则 | 条件 | 结果 |
|---|---|---|
| R0 | `has_conflict == 0` | `verdict=3` |
| R0b | 层级缺失/非整数/越界，或日期缺失/不可解析，或条款整体缺失 | `verdict=0` |
| R1 | `level_a < level_b` / `level_b < level_a` | A / B 优先 |
| R2 | 同层级，日期不同 | 生效更晚者优先 |
| R3 | 以上均不命中 | `verdict=0`，转人工 |

效力层级按 1–6 单调近似：法律 1、行政法规 2、部门规章 3、国家标准 4、行业标准 5、企业规程 6。**这是刻意简化**，答辩材料必须说明；真实《立法法》体系里地方性法规与部门规章同位阶、标准强制力取决于强制性/推荐性。

## 数据

`documents` 存规程文档，`clauses` 存条款。条款的 `level` / `effective_date` 为空时继承文档；非空时**覆盖**文档级（局部修订场景）。`doc_type → level` 映射在 `arbiter/resolution.py`。

演示数据（`arbiter/seed_data.py`）全部标注“M1 种子数据，非真实规程”，只用于跑通机制。M3 再换真实规程。

## AgentArts 适配器

`arbiter/agentarts_adapter.py` 是**生成物**，由 `scripts/build_adapter.py` 从 `arbiter/rules.py` 拼接而来：

```bash
python scripts/build_adapter.py          # 重新生成
python scripts/build_adapter.py --check  # 校验生成物是否最新
```

生成物单文件、只用标准库、Python 3.9 语法。整个文件粘进 AgentArts「代码」节点的代码区；入口是：

```python
def main(args: dict) -> dict:
    ...
    return {"verdict": <int>, "reason": <str>}
```

在 AgentArts 侧把输出参数 `verdict` 声明为 **Integer**、`reason` 声明为 String，并把这两个名字与 `main` 返回的 key 保持逐字一致。

用真实 3.9 解释器对拍：

```bash
python3.9 scripts/check_adapter_py39.py
```

## 测试

```bash
python -m pytest -q
```

- `tests/test_rules.py`：spec §9 十例 + 边界输入 + trace/reason 契约
- `tests/test_engine_purity.py`：引擎只 import `re`/`datetime`，调用期无 IO
- `tests/test_persistence.py`：条款级覆盖/文档级继承、seed 幂等
- `tests/test_api.py`：五个端点、非法 body 仍 200、by-ids 与 inline 同源
- `tests/test_adapter.py`：生成物最新、3.9 语法、仅标准库、全用例对拍

## M1 边界

- 不做冲突检测（`has_conflict` 由上层 LLM 给出）
- 不做寻址引擎（位置 + 职能 + 片区）
- 不做工单/回执/案例库回流
- 无前端、无认证、无多租户
- SQLite + SQLAlchemy；换 Postgres 只改连接串
- 元数据由规程入库时的形式化产物给出，不由 LLM 生成
````

- [ ] **Step 7: 全量回归 + 生成物校验 + 提交**

```bash
python scripts/build_adapter.py --check
python -m pytest -q
git add scripts/build_adapter.py scripts/check_adapter_py39.py arbiter/agentarts_adapter.py tests/test_adapter.py README.md
git commit -m "feat: generate single-file AgentArts adapter from engine source" -m "Co-Authored-By: Claude Code <noreply@anthropic.com>"
```

Expected: `up to date: ...`；pytest 全部 passed；commit 成功。

---

## Self-Review（写完后按 writing-plans 自查）

### 1. Spec 覆盖对照

| Spec 章节 | 覆盖任务 |
|---|---|
| §3 核心不变量 1（零 IO） | Task 1 `test_engine_purity.py`；Task 4 适配器无 IO |
| §3.2 元数据不由 LLM 生成 | 接口只接收元数据；Task 2/3 |
| §3.3 规则用尽弃权 | Task 1 用例 5、R3 |
| §3.4 每次带 trace | Task 1 `test_trace_shape`、`trace_rules` |
| §3.5 不抛异常 / 永远 200 | Task 1 garbage 用例；Task 3 非法 body 用例 |
| §4.1 documents | Task 2 `models.py` |
| §4.2 clauses（含条款级覆盖） | Task 2 `models.py` + `resolution.py` + 测试 |
| §5.1 `POST /arbitrate` | Task 3 |
| §5.2 `POST /arbitrate/by-ids` | Task 3 |
| §5.3 `GET /clauses/{id}` | Task 3 |
| §5.4 `POST /clauses` | Task 3 |
| §5.5 `GET /health` | Task 3 |
| §6.1 层级映射 | Task 2 `DOC_TYPE_LEVEL` + 测试 |
| §6.2 R0/R0b/R1/R2/R3 短路 | Task 1 `rules.py` + 用例矩阵 |
| §6.3 trace 契约 | Task 1 |
| §7 AgentArts 适配器 | Task 4 |
| §8 AC-1~AC-9 | Task 1/3/4 + 冒烟（见下） |
| §9 十个用例 | `tests/cases.py` SPEC_CASES |
| §10 M1 出口 | 冒烟阶段 AC-1~AC-9 全过 |

### 2. 占位符扫描

计划中无 `TBD` / `TODO` / 悬空 stub；每个任务都给出可照抄代码与可执行验证命令。

### 3. 接口一致性

- `arbitrate` / `normalize_conflict_flag` 在 Task 1 定义，Task 3 消费。
- `resolve_clause_metadata` 在 Task 2 定义，Task 3 消费；返回的 `effective_date` 是 ISO 字符串，正好是引擎要求的输入类型。
- `create_app` 在 Task 3 定义，冒烟以 `uvicorn --factory arbiter.api:create_app` 消费。
- 适配器生成器 Task 4 读取 Task 1 的 `rules.py`，不依赖任何后续接口。
- `tests.cases.CASES` 字段在 Task 1 定义，Task 3/4 只读。

### 4. 计划阶段已裁决的设计点（审查时可挑战，不得静默偏离）

1. **适配器用代码生成而非手抄第二份逻辑**：spec 提示“不要两套逻辑各写一遍”，而单文件粘贴又要求不能 import 项目模块，生成是同时满足两条的唯一做法。`--check` + 字节比对守住漂移。
2. **`has_conflict` 的类型校验归入 R0b**：spec §6.2 的 R0b 只列了元数据三条，但 §3.5 要求任何非法输入弃权。把非法 `has_conflict` 放在 R0b 命中，既保留规则 id 集合不变，也覆盖不变量 5。
3. **仲裁路由用 `Request` 手动读 JSON**：避免 FastAPI 对请求体做 Pydantic 校验返回 422，兑现“HTTP 永远 200”。
4. **`POST /clauses` 支持嵌套 `document`**：spec 没定义文档录入端点，但演示需要一条命令建文档+条款；保留 `document_id` 引用路径，API 面不新增。
5. **AC-7 用真实 3.9.25 解释器跑**（uv 安装），不是仅靠静态扫描；静态扫描只是 pytest 内的常驻守卫。
6. **规则优先级固定为 R0 → R0b → R1 → R2 → R3**；因此 `has_conflict=0` 且条款 ID 不存在时返回 3（无冲突优先于查库失败），与 §6.2 的严格短路一致。

### 5. 篇幅比例

Task 1 约 380 行（引擎 + 27 例矩阵），Task 2 约 260 行（模型 + 数据），Task 3 约 330 行（API + 测试），Task 4 约 260 行（生成器 + 文档）。计划与 spec（284 行）比例约 4.5:1，属于“含完整代码”的预期；没有“类似 Task N”式省略。

---

## 冒烟与验收（控制器在 Task 1–4 完成后执行，不派 implementer）

1. `python -m pytest -q` → 全绿，无 skip/xfail。
2. `ARBITER_DATABASE_URL=sqlite:///./smoke.db python scripts/seed.py` → 7 个 id。
3. `ARBITER_DATABASE_URL=sqlite:///./smoke.db python -m uvicorn --factory arbiter.api:create_app --host 127.0.0.1 --port 8000`（后台进程）。
4. `GET /health` → 200 `{"status":"ok","version":"0.1.0"}`（AC-8）。
5. `POST /arbitrate` 用 §5.1 示例体 → `verdict=2, winner="b", rule_id="R2"`（AC-1）。
6. `POST /arbitrate/by-ids` 用 `demo-c1/demo-c2` → 与内联同结果（AC-6 的 HTTP 侧）。
7. `GET /clauses/demo-c1` → 200 全字段；`GET /clauses/nope` → 404。
8. `python3.9 scripts/check_adapter_py39.py` → `failures: []`（AC-7）。
9. 停掉 uvicorn（只杀该 PID；先确认命令行匹配 `arbiter.api:create_app`），删除 `smoke.db`。
10. 记录 AC-1~AC-9 逐条证据到交付报告。

## Execution Notes（SDD）

- 模式：`pipeline`（默认）。任务 1→2→3→4 顺序派 implementer；每任务完成后立即构建 review-package 并派 reviewer，与下一任务实现流水重叠。
- 每个 implementer 只读自己的 task brief、`docs/superpowers/plans/2026-11-03-arbitration-engine-m1.md` 中相邻 Interfaces、以及 ledger 中的 Ruling；不得读别的任务报告。
- 逃逸舱：若断言数字/测试输出与实现不符，按实际修正并在 `task-N-report.md` 记录偏差；**若需求自相矛盾或无法同时满足 → 停下报告，不许挑一半照做。**
- 测试命令默认在 `D:/github/College_Competitions/arbiter` 执行；pytest 配置已把仓库根加入 `pythonpath`。

