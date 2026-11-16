# M3 真规程数据入库 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把 3 份真规程、12 条条款、7 组冲突对从 `docs/m3-*.csv` 灌进 arbiter，跑出 7/7 的 by-ids 对拍证据，并让 Docker/ECS 能一键切到 M3 真数据。

**Architecture:** 数据与代码分离——CSV 是唯一数据源；`arbiter/m3_import.py` 负责读取/校验/幂等入库；`scripts/m3_crosscheck.py` 用 `_arbitrate_by_ids`（与 HTTP 端点同源）产出证据表；`scripts/smoke_http_m3.py` 做真实 HTTP 冒烟；Dockerfile 用 `ARBITER_DATA_SOURCE` 开关在 demo/M3 两套数据间切换。引擎 `arbiter/rules.py` 零改动。

**Tech Stack:** Python 3.11（容器）/ 3.14（本机）、SQLAlchemy 2、FastAPI TestClient、pytest、stdlib csv/json/urllib、Docker、AgentArts JSONL。

**Spec:**
- `docs/m3-data-review-20261116.md`（数据核验结论与编码决策——尤其是 §4 的 #5 scope=`通用` 决策）
- `docs/m3-data-intake-template.md`（CSV 列契约）
- `docs/m2-handoff.md`（M2 基线：223 passed、ECS/AgentArts 现状）

## Global Constraints

- **不得改动 `arbiter/rules.py` 的任何规则语义**；M1/M2 已冻结（223 passed 是基线）。
- 不得改动既有 `integrations/agentarts/workflow_*.jsonl`（M2 证据文件）；M3 只新增文件。
- 不新增第三方依赖；只用 stdlib + requirements.txt 现有包。
- CSV 一律 UTF-8；日期 `YYYY-MM-DD`；列名必须与模板逐字一致。
- 条款文本**逐字照抄** `materials/E_M3真规程数据_20261116/动火作业安全管理_更新版_提取.txt`，不得改写、不得补字。
- 每个任务一个独立 commit；提交信息前缀 `feat(m3):` / `test(m3):` / `docs(m3):`。
- 每个任务结束时全量 `python -m pytest -q` 必须全绿（基线 223 + 新增）。
- 路径用 `pathlib`，不写死盘符；Windows 下中文 CSV 读取用 `utf-8-sig`。
- 引擎 Python 3.9 兼容性只约束 `arbiter/agentarts_adapter.py` 生成物；本里程碑新模块按仓库既有风格（typing.List/Dict, `%` 格式化）。

## Review Focus

1. **CSV 长文本含中文逗号/括号、字段带引号** → 导入后条款文本不得被截断（Task 2 roundtrip 测试逐字对比 `c_sy6303_6_1`）。
2. **重复导入 / 在已有 demo 数据的库上导入** → `merge` 幂等、`--reset` 清空重建（Task 2 两个测试）。
3. **#5 的 `scope=通用` 编码** → 必须触发 R2/R4 弃权；改成文档级 scope 或 `通用动火` 都会退化为 R2 判甲（Task 1/3 测试钉死）。
4. **既有 223 测试与 demo 冒烟不回归** → 全量套件 + `tests/test_smoke_http.py` 保持通过（Task 2-5 每步全量跑）。
5. **Docker 数据源开关与旧 volume** → `ARBITER_DATA_SOURCE=m3|demo` 两分支都存在；旧 volume 用 `--reset` 一次性清理（Task 4 Dockerfile 测试 + Task 5 runbook）。

---

### Task 1: M3 CSV 数据定稿与契约测试

**Files:**
- Modify: `docs/m3-documents.csv`（当前是 demo 行，整表替换）
- Modify: `docs/m3-clauses.csv`（整表替换）
- Modify: `docs/m3-conflicts.csv`（整表替换）
- Test: `tests/test_m3_data.py`（新建）

**Interfaces:**
- Consumes: 无（纯数据）
- Produces: 三张 CSV 的稳定契约——3 个文档 id（`gb30871_2022` / `sy6303_2016` / `syt6444_2018`）、12 个条款 id（见 CSV）、7 个 pair id（`p01`–`p07`）；`c_syt6444_5_6_1.scope == "通用"`、`c_sy6303_6_1.scope == "海洋石油设施"`。

**数据来源（逐字照抄，不得改写）：** `materials/E_M3真规程数据_20261116/动火作业安全管理_更新版_提取.txt`；该文本已与 7 张原文页照片逐字核对（见 `docs/m3-data-review-20261116.md` §2）。`c_syt6444_5_6_4_b` 的 text 取 5.6.4 b) **全条**（含 30min、0.5%/0.2%、23.4% 三个并列要求）。

- [ ] **Step 1: 写失败测试**

创建 `tests/test_m3_data.py`：

```python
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
```

- [ ] **Step 2: 跑测试确认失败**

Run: `python -m pytest tests/test_m3_data.py -q`
Expected: FAIL（现有 CSV 是 demo 行，数量/枚举不符）

- [ ] **Step 3: 写三张 CSV（整表替换）**

`docs/m3-documents.csv`（全部字段加引号，下同）：

```csv
"id","title","doc_type","issuing_authority","issue_date","effective_date","status"
"gb30871_2022","危险化学品企业特殊作业安全规范","national_std","国家市场监督管理总局、国家标准化管理委员会","2022-03-15","2022-10-01","active"
"sy6303_2016","海洋石油设施热工（动火）作业安全规程","industry_std","国家能源局","2016-01-07","2016-06-01","active"
"syt6444_2018","石油工程建设施工安全规范","industry_std","国家能源局","2018-10-29","2019-03-01","active"
```

`docs/m3-clauses.csv`：

```csv
"id","document_id","clause_no","text","level","effective_date","topic","scope"
"c_gb_5_1_5","gb30871_2022","5.1.5","特级、一级动火安全作业票有效期不应超过 8 h；二级动火安全作业票有效期不应超过 72 h。","","","动火作业票有效期","危险化学品企业"
"c_gb_5_1_1","gb30871_2022","5.1.1","固定动火区外的动火作业分为特级动火、一级动火和二级动火三个级别；遇节假日、公休日、夜间或其他特殊情况，动火作业应升级管理。","","","动火作业分级","危险化学品企业"
"c_gb_5_2_7","gb30871_2022","5.2.7","在生产、使用、储存氧气的设备上进行动火作业时，设备内氧含量不应超过 23.5%(体积分数)。","","","富氧设备动火氧含量","危险化学品企业"
"c_gb_5_3_1_d","gb30871_2022","5.3.1 d)","特级、一级动火作业中断时间超过 30 min，二级动火作业中断时间超过 60 min，应重新进行气体分析；每日动火前均应进行气体分析；特级动火作业期间应连续进行监测。","","","动火中断后气体分析","危险化学品企业"
"c_sy6303_6_2","sy6303_2016","6.2","热工（动火）作业方案实施有效期不得超过 12h。","","","作业方案有效期","海洋石油设施"
"c_sy6303_5_1","sy6303_2016","5.1","热工（动火）作业分为一级、二级、三级，一级为最高级别。","","","热工作业分级","海洋石油设施"
"c_sy6303_6_1","sy6303_2016","6.1","海洋石油设施热工（动火）作业应按以下原则审批：a）一级热工（动火）方案应由设施所属单位审批，必要时安排专人对现场进行落实。b）二级热工（动火）方案应由设施管理单位审批并报设施所属单位安全部门备案，必要时安排专人对现场进行落实。c）三级热工（动火）方案由设施主要负责人审批。","","","热工作业分级审批","海洋石油设施"
"c_sy6303_5_3","sy6303_2016","5.3","海洋石油设施危险区域应按以下原则划分：a） 0 类危险区：在正常操作条件下，连续地出现达到引燃或爆炸浓度的可燃性气体或蒸气的区域。b） Ⅰ 类危险区：在正常操作条件下，断续地或周期性地出现达到引燃或爆炸浓度的可燃性气体或蒸气的区域。c） Ⅱ 类危险区：在正常操作条件下，不大可能出现达到引燃或爆炸浓度的可燃性气体或蒸气，但在不正常操作条件下，有可能出现达到引燃或爆炸浓度的可燃性气体或蒸气的区域。d） 安全区：危险区以外的区域。","","","危险区域划分","海洋石油设施"
"c_syt6444_5_6_1","syt6444_2018","5.6.1","动火作业前，应执行作业许可管理制度。设置警戒区域，配备消防器材，严禁无关人员靠近。","","","动火作业许可","通用"
"c_syt6444_5_6_3","syt6444_2018","5.6.3","动火作业时，距动火点 30m 内不得排放各类可燃气体；距动火点 15m 内不得排放各类可燃液体；不得在动火点 10m 范围内及动火点下方同时进行可燃溶剂清洗或油漆喷涂等作业。","","","动火点周边管控","石油天然气工程建设"
"c_syt6444_5_6_4_b","syt6444_2018","5.6.4 b)","取样与动火时间间隔不得超过 30min，如超过此间隔或动火作业中断时间超过 30min，应重新取样分析。当被测气体或蒸气的爆炸下限大于或等于 4%时，其被测浓度应不大于 0.5%（体积分数）；当被测气体或蒸气的爆炸下限小于 4%时，其被测浓度应不大于 0.2%（体积分数）；在生产、使用、储存氧气的设备上进行动火作业时，设备内氧含量不应超过 23.4%。","","","气体检测与氧含量","石油天然气工程建设"
"c_syt6444_5_6_6","syt6444_2018","5.6.6","未经论证、批准，不得在带压、可燃、有毒介质管道、设备或处于吊装状态的物体上进行动火作业。确需在生产、储存、输送可燃物料的设备、容器及管道上动火时，应先切断物料来源，采取可靠封堵隔离措施，并经彻底吹扫、清洗、置换，取样分析合格后方可进行作业，不得在生产不稳定、不置换的情况下进行带压动火作业。","","","带压动火条件","石油天然气工程建设"
```

`docs/m3-conflicts.csv`：

```csv
"pair_id","clause_a_id","clause_b_id","expected_verdict","expected_rule","note"
"p01","c_gb_5_1_5","c_sy6303_6_2","1","R1","学姐=甲/高；跨文件衔接：作业票 8h/72h vs 作业方案 12h"
"p02","c_gb_5_1_1","c_sy6303_5_1","1","R1","学姐=甲/高；分级体系：特级/一级/二级 vs 一级/二级/三级"
"p03","c_gb_5_2_7","c_syt6444_5_6_4_b","1","R1","学姐=甲/高；氧含量 23.5% vs 23.4%"
"p04","c_gb_5_3_1_d","c_syt6444_5_6_4_b","1","R1","学姐=甲/高；中断复测 30/60min vs 30min"
"p05","c_syt6444_5_6_1","c_sy6303_6_1","0","R2/R4","学姐=说不清/中；新一般（许可制）vs 旧特别（分级审批）→ 弃权"
"p06","c_sy6303_6_1","c_syt6444_5_6_6","2","R2","学姐=乙/高；新标对带压动火加严"
"p07","c_sy6303_5_3","c_syt6444_5_6_3","2","R2","学姐=乙/高；定性存疑：分区原则 vs 量化距离，疑非同一事项（待确认）"
```

- [ ] **Step 4: 跑测试确认通过**

Run: `python -m pytest tests/test_m3_data.py -q`
Expected: 7 passed

- [ ] **Step 5: Commit**

```bash
git add docs/m3-documents.csv docs/m3-clauses.csv docs/m3-conflicts.csv tests/test_m3_data.py
git commit -m "feat(m3): add verified real-regulation CSVs and contract tests"
```

---

### Task 2: 导入模块与 CLI

**Files:**
- Create: `arbiter/m3_import.py`
- Create: `scripts/import_m3.py`
- Test: `tests/test_m3_import.py`（新建）

**Interfaces:**
- Consumes: `arbiter.models.Document/Clause`、`arbiter.db.make_engine/init_db/create_session_factory`、`arbiter.seed_data.seed`（仅测试用）
- Produces:
  - `load_documents(path) -> List[dict]`、`load_clauses(path) -> List[dict]`、`load_conflicts(path, clauses=None) -> List[dict]`
  - `import_m3(session, documents, clauses, reset=False) -> dict`（返回 `{"documents": n, "clauses": n}`）
  - `import_m3_from_csvs(session, documents_path, clauses_path, reset=False) -> dict`
  - `scripts/import_m3.py` 的 `main(argv=None) -> int`（默认库 `sqlite:///./m3.db`；`--reset` 清空后导入）

- [ ] **Step 1: 写失败测试**

创建 `tests/test_m3_import.py`：

```python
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
```

- [ ] **Step 2: 跑测试确认失败**

Run: `python -m pytest tests/test_m3_import.py -q`
Expected: FAIL，`ModuleNotFoundError: No module named 'arbiter.m3_import'`

- [ ] **Step 3: 实现 `arbiter/m3_import.py`**

完整代码：

```python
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
```

- [ ] **Step 4: 实现 `scripts/import_m3.py`**

完整代码：

```python
# -*- coding: utf-8 -*-
"""把 M3 真规程 CSV 导入 SQLite。

用法：
    python scripts/import_m3.py                    # 导入到 ./m3.db
    python scripts/import_m3.py sqlite:///./m3.db
    python scripts/import_m3.py --reset sqlite:////data/arbiter.db
"""

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from arbiter.db import create_session_factory, init_db, make_engine  # noqa: E402
from arbiter.m3_import import import_m3_from_csvs  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="导入 M3 真规程 CSV")
    parser.add_argument(
        "database_url",
        nargs="?",
        default=os.environ.get("ARBITER_DATABASE_URL", "sqlite:///./m3.db"),
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="导入前清空 clauses/documents",
    )
    args = parser.parse_args(argv)

    engine = make_engine(args.database_url)
    init_db(engine)
    session = create_session_factory(engine)()
    try:
        counts = import_m3_from_csvs(
            session,
            ROOT / "docs" / "m3-documents.csv",
            ROOT / "docs" / "m3-clauses.csv",
            reset=args.reset,
        )
    finally:
        session.close()
    print(json.dumps(counts, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 5: 跑测试确认通过（含全量）**

Run: `python -m pytest tests/test_m3_import.py -q`
Expected: 7 passed

Run: `python -m pytest -q`
Expected: 全部通过（223 + 7 + 7 = 237 左右，以实际为准）

- [ ] **Step 6: Commit**

```bash
git add arbiter/m3_import.py scripts/import_m3.py tests/test_m3_import.py
git commit -m "feat(m3): add CSV importer with validation and reset"
```

---

### Task 3: 七组对拍脚本与 by-ids 测试

**Files:**
- Create: `scripts/m3_crosscheck.py`
- Create: `tests/test_m3_crosscheck.py`
- Create: `tests/test_m3_api.py`

**Interfaces:**
- Consumes: `arbiter.api._arbitrate_by_ids(payload, db)`（与 `/arbitrate/by-ids` 端点同源）、Task 2 的 `load_*` / `import_m3`
- Produces: `collect(base_url=None, timeout=10.0) -> List[dict]`（每行含 `pair_id / clause_a / clause_b / expected / engine / http / expert / note / match`）；`render_markdown(rows) -> str`；`main(argv=None) -> int`（默认写 `docs/m3-evidence.md` 与 `docs/m3-evidence.json`）

- [ ] **Step 1: 写失败测试**

创建 `tests/test_m3_crosscheck.py`：

```python
# -*- coding: utf-8 -*-
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "scripts" / "m3_crosscheck.py"


def _load():
    spec = importlib.util.spec_from_file_location(
        "m3_crosscheck_under_test", str(MODULE_PATH)
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_collect_matches_all_seven_pairs():
    rows = _load().collect()
    assert len(rows) == 7
    assert [row["match"] for row in rows] == [True] * 7


def test_rules_cover_r1_r2_and_r2r4():
    rows = _load().collect()
    rules = [row["engine"]["rule_id"] for row in rows]
    assert rules == ["R1", "R1", "R1", "R1", "R2/R4", "R2", "R2"]


def test_expert_labels_are_parsed_from_notes():
    rows = _load().collect()
    assert [row["expert"] for row in rows] == [
        "甲", "甲", "甲", "甲", "说不清", "乙", "乙",
    ]


def test_collect_flags_http_mismatch(monkeypatch):
    module = _load()
    monkeypatch.setattr(
        module,
        "_post_by_ids",
        lambda base_url, pair, timeout=10.0: {
            "verdict": 99,
            "rule_id": "R0",
            "reason": "wrong",
        },
    )
    rows = module.collect(base_url="http://stub")
    assert all(not row["match"] for row in rows)


def test_render_markdown_lists_all_pairs():
    module = _load()
    text = module.render_markdown(module.collect())
    assert "R2/R4" in text
    assert "规则冲突" in text
    for pair_id in ("p01", "p02", "p03", "p04", "p05", "p06", "p07"):
        assert pair_id in text


def test_main_writes_outputs(tmp_path):
    module = _load()
    md = tmp_path / "m3-evidence.md"
    js = tmp_path / "m3-evidence.json"
    assert module.main(["--out", str(md), "--json-out", str(js)]) == 0
    assert len(json.loads(js.read_text(encoding="utf-8"))) == 7
    assert "M3 七组真规程对拍证据" in md.read_text(encoding="utf-8")
```

创建 `tests/test_m3_api.py`：

```python
# -*- coding: utf-8 -*-
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from arbiter.api import create_app
from arbiter.db import create_session_factory
from arbiter.m3_import import import_m3, load_clauses, load_conflicts, load_documents

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "m3-documents.csv"
CLAUSES = ROOT / "docs" / "m3-clauses.csv"
CONFLICTS = ROOT / "docs" / "m3-conflicts.csv"

PAIRS = load_conflicts(CONFLICTS, load_clauses(CLAUSES))


@pytest.fixture()
def client(tmp_path):
    app = create_app("sqlite:///%s" % (tmp_path / "m3-api.db").as_posix())
    session = create_session_factory(app.state.engine)()
    try:
        import_m3(session, load_documents(DOCS), load_clauses(CLAUSES))
    finally:
        session.close()
    with TestClient(app) as test_client:
        yield test_client


@pytest.mark.parametrize("pair", PAIRS, ids=[pair["pair_id"] for pair in PAIRS])
def test_by_ids_matches_expected_verdict_and_rule(client, pair):
    response = client.post(
        "/arbitrate/by-ids",
        json={
            "has_conflict": 1,
            "clause_a_id": pair["clause_a_id"],
            "clause_b_id": pair["clause_b_id"],
        },
    )
    body = response.json()
    assert response.status_code == 200
    assert (body["verdict"], body["rule_id"]) == (
        pair["expected_verdict"],
        pair["expected_rule"],
    )


def test_r2r4_pair_abstains_with_rule_conflict_reason(client):
    body = client.post(
        "/arbitrate/by-ids",
        json={
            "has_conflict": 1,
            "clause_a_id": "c_syt6444_5_6_1",
            "clause_b_id": "c_sy6303_6_1",
        },
    ).json()
    assert body["verdict"] == 0
    assert body["rule_id"] == "R2/R4"
    assert "规则冲突" in body["reason"]


def test_get_clause_returns_verified_text(client):
    body = client.get("/clauses/c_gb_5_1_5").json()
    assert body["document_id"] == "gb30871_2022"
    assert "72 h" in body["text"]
```

- [ ] **Step 2: 跑测试确认失败**

Run: `python -m pytest tests/test_m3_crosscheck.py tests/test_m3_api.py -q`
Expected: FAIL——crosscheck 模块不存在；API 测试因导入模块缺失/CSV 未就绪而失败（Task 1/2 已完成时，API 测试应只在缺少 m3_import 时失败）

- [ ] **Step 3: 实现 `scripts/m3_crosscheck.py`**

完整代码：

```python
# -*- coding: utf-8 -*-
"""M3 七组真规程对拍（by-ids 口径），生成证据表。"""

import argparse
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from arbiter.api import _arbitrate_by_ids  # noqa: E402
from arbiter.db import create_session_factory, init_db, make_engine  # noqa: E402
from arbiter.m3_import import (  # noqa: E402
    import_m3,
    load_clauses,
    load_conflicts,
    load_documents,
)

DOCS = ROOT / "docs" / "m3-documents.csv"
CLAUSES = ROOT / "docs" / "m3-clauses.csv"
CONFLICTS = ROOT / "docs" / "m3-conflicts.csv"
DOC_SHORT = {
    "gb30871_2022": "GB 30871-2022",
    "sy6303_2016": "SY 6303-2016",
    "syt6444_2018": "SY/T 6444-2018",
}


def build_session():
    engine = make_engine("sqlite://")
    init_db(engine)
    session = create_session_factory(engine)()
    documents = load_documents(DOCS)
    clauses = load_clauses(CLAUSES)
    import_m3(session, documents, clauses)
    conflicts = load_conflicts(CONFLICTS, clauses)
    by_id = {row["id"]: row for row in clauses}
    return session, conflicts, by_id


def _post_by_ids(base_url, pair, timeout=10.0):
    payload = {
        "has_conflict": 1,
        "clause_a_id": pair["clause_a_id"],
        "clause_b_id": pair["clause_b_id"],
    }
    request = urllib.request.Request(
        base_url.rstrip("/") + "/arbitrate/by-ids",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _expert_label(note):
    head = note.split("；", 1)[0]
    if "=" not in head:
        return "—"
    value = head.split("=", 1)[1].split("/", 1)[0].strip()
    return value or "—"


def _label(by_id, clause_id):
    clause = by_id[clause_id]
    doc = DOC_SHORT.get(clause["document_id"], clause["document_id"])
    return "%s %s" % (doc, clause["clause_no"])


def _matches(pair, result):
    return (
        result.get("verdict") == pair["expected_verdict"]
        and result.get("rule_id") == pair["expected_rule"]
    )


def collect(base_url=None, timeout=10.0):
    session, conflicts, by_id = build_session()
    try:
        rows = []
        for pair in conflicts:
            payload = {
                "has_conflict": 1,
                "clause_a_id": pair["clause_a_id"],
                "clause_b_id": pair["clause_b_id"],
            }
            engine = _arbitrate_by_ids(payload, session)
            http = _post_by_ids(base_url, pair, timeout) if base_url else None
            matched = _matches(pair, engine)
            if http is not None:
                matched = matched and _matches(pair, http)
            rows.append(
                {
                    "pair_id": pair["pair_id"],
                    "clause_a": _label(by_id, pair["clause_a_id"]),
                    "clause_b": _label(by_id, pair["clause_b_id"]),
                    "expected": {
                        "verdict": pair["expected_verdict"],
                        "rule_id": pair["expected_rule"],
                    },
                    "engine": engine,
                    "http": http,
                    "expert": _expert_label(pair["note"]),
                    "note": pair["note"],
                    "match": matched,
                }
            )
        return rows
    finally:
        session.close()


def render_markdown(rows):
    lines = [
        "# M3 七组真规程对拍证据",
        "",
        "> 由 `scripts/m3_crosscheck.py` 生成；数据源 `docs/m3-*.csv`。"
        "`--base-url` 为空时 HTTP 列为「未测」。",
        "",
        "| # | 组 | 甲 · 条款 | 乙 · 条款 | 期望（verdict / rule） | 引擎（verdict / rule） | 学姐现场判断 | HTTP | 结论 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for index, row in enumerate(rows, 1):
        http_value = (
            "%s / %s" % (row["http"]["verdict"], row["http"]["rule_id"])
            if row["http"]
            else "未测"
        )
        lines.append(
            "| %d | %s | %s | %s | %s / %s | %s / %s | %s | %s | %s |"
            % (
                index,
                row["pair_id"],
                row["clause_a"],
                row["clause_b"],
                row["expected"]["verdict"],
                row["expected"]["rule_id"],
                row["engine"]["verdict"],
                row["engine"]["rule_id"],
                row["expert"],
                http_value,
                "✅" if row["match"] else "❌",
            )
        )
    lines.extend(["", "## 判定依据（引擎 reason 与 trace）", ""])
    for row in rows:
        trace = " → ".join(entry["rule"] for entry in row["engine"]["trace"])
        lines.append(
            "- **%s**：`%s`；rule=`%s`；reason=%s"
            % (
                row["pair_id"],
                trace,
                row["engine"]["rule_id"],
                row["engine"]["reason"],
            )
        )
    lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="M3 七组真规程对拍")
    parser.add_argument("--base-url", default=None)
    parser.add_argument("--timeout", type=float, default=10.0)
    parser.add_argument("--out", default=str(ROOT / "docs" / "m3-evidence.md"))
    parser.add_argument(
        "--json-out", default=str(ROOT / "docs" / "m3-evidence.json")
    )
    args = parser.parse_args(argv)

    rows = collect(args.base_url, timeout=args.timeout)
    Path(args.out).write_text(render_markdown(rows), encoding="utf-8", newline="\n")
    Path(args.json_out).write_text(
        json.dumps(rows, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    failures = [row for row in rows if not row["match"]]
    print(
        json.dumps(
            {
                "pairs": len(rows),
                "failures": len(failures),
                "http": bool(args.base_url),
            },
            ensure_ascii=True,
        )
    )
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: 跑测试确认通过（含全量）**

Run: `python -m pytest tests/test_m3_crosscheck.py tests/test_m3_api.py -q`
Expected: 6 + 9 passed

Run: `python -m pytest -q`
Expected: 全部通过

- [ ] **Step 5: Commit**

```bash
git add scripts/m3_crosscheck.py tests/test_m3_crosscheck.py tests/test_m3_api.py
git commit -m "feat(m3): add seven-pair crosscheck and by-ids tests"
```

---

### Task 4: Docker 数据源开关与 M3 HTTP 冒烟

**Files:**
- Modify: `Dockerfile`（改 ENV/CMD，加 COPY）
- Create: `scripts/smoke_http_m3.py`
- Test: `tests/test_smoke_http_m3.py`（新建）
- Test: `tests/test_m3_dockerfile.py`（新建）

**Interfaces:**
- Consumes: `scripts/smoke_http.py` 的 `_case_check / _by_ids_check / _make_fetch / _safe_fetch`；Task 2 的 `load_clauses/load_conflicts`
- Produces: `scripts/smoke_http_m3.py` 的 `run_checks(fetch) -> List[dict]`、`main(argv=None) -> int`；Docker 环境变量 `ARBITER_DATA_SOURCE=m3|demo`

- [ ] **Step 1: 写失败测试**

创建 `tests/test_smoke_http_m3.py`：

```python
# -*- coding: utf-8 -*-
import importlib.util
import json
from pathlib import Path

from fastapi.testclient import TestClient

from arbiter.api import create_app
from arbiter.db import create_session_factory
from arbiter.m3_import import import_m3, load_clauses, load_documents

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "scripts" / "smoke_http_m3.py"
DOCS = ROOT / "docs" / "m3-documents.csv"
CLAUSES = ROOT / "docs" / "m3-clauses.csv"


def _load():
    spec = importlib.util.spec_from_file_location(
        "smoke_http_m3_under_test", str(MODULE_PATH)
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _make_client(tmp_path):
    app = create_app("sqlite:///%s" % (tmp_path / "smoke-m3.db").as_posix())
    session = create_session_factory(app.state.engine)()
    try:
        import_m3(session, load_documents(DOCS), load_clauses(CLAUSES))
    finally:
        session.close()
    return TestClient(app)


def _client_fetch(client):
    def fetch(method, path, body_bytes=None):
        if method == "GET":
            response = client.get(path)
        else:
            response = client.post(
                path,
                content=body_bytes if body_bytes is not None else b"",
                headers={"Content-Type": "application/json"},
            )
        return response.status_code, response.content

    return fetch


def test_all_m3_smoke_checks_pass(tmp_path):
    smoke = _load()
    with _make_client(tmp_path) as client:
        checks = smoke.run_checks(_client_fetch(client))
    failed = [check for check in checks if not check["ok"]]
    assert failed == []
    assert len(checks) == 11


def test_smoke_detects_by_ids_failure(tmp_path):
    smoke = _load()
    with _make_client(tmp_path) as client:
        base_fetch = _client_fetch(client)

        def fetch(method, path, body_bytes=None):
            if path == "/arbitrate/by-ids" and body_bytes and b"c_syt6444_5_6_1" in body_bytes:
                return 200, json.dumps(
                    {"verdict": 1, "rule_id": "R1", "reason": "wrong"}
                ).encode("utf-8")
            return base_fetch(method, path, body_bytes)

        checks = smoke.run_checks(fetch)
    assert any(not check["ok"] for check in checks)
```

创建 `tests/test_m3_dockerfile.py`：

```python
# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_dockerfile_copies_m3_csvs_and_supports_data_source_switch():
    text = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "COPY docs/m3-*.csv ./docs/" in text
    assert "ARBITER_DATA_SOURCE=m3" in text
    assert "scripts/import_m3.py" in text
    assert "scripts/seed.py" in text
```

- [ ] **Step 2: 跑测试确认失败**

Run: `python -m pytest tests/test_smoke_http_m3.py tests/test_m3_dockerfile.py -q`
Expected: FAIL——脚本不存在；Dockerfile 无 M3 行

- [ ] **Step 3: 实现 `scripts/smoke_http_m3.py`**

完整代码：

```python
# -*- coding: utf-8 -*-
"""M3 真实 HTTP 冒烟：health + 7 组真规程 by-ids + 缺 ID + 2 个内联规则。"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from smoke_http import (  # noqa: E402
    _by_ids_check,
    _case_check,
    _make_fetch,
    _safe_fetch,
)

from arbiter.m3_import import load_clauses, load_conflicts  # noqa: E402

CONFLICTS = ROOT / "docs" / "m3-conflicts.csv"
CLAUSES = ROOT / "docs" / "m3-clauses.csv"
M3_PAIRS = load_conflicts(CONFLICTS, load_clauses(CLAUSES))

INLINE_CASES = [
    {
        "name": "inline:R1",
        "payload": {
            "has_conflict": 1,
            "clause_a": {"level": 4, "effective_date": "2022-10-01"},
            "clause_b": {"level": 5, "effective_date": "2016-06-01"},
        },
        "verdict": 1,
        "rule_id": "R1",
        "reason_contains": "上位法优先",
    },
    {
        "name": "inline:R2/R4",
        "payload": {
            "has_conflict": 1,
            "clause_a": {
                "level": 5,
                "effective_date": "2019-03-01",
                "scope": "通用",
            },
            "clause_b": {
                "level": 5,
                "effective_date": "2016-06-01",
                "scope": "海洋石油设施",
            },
        },
        "verdict": 0,
        "rule_id": "R2/R4",
        "reason_contains": "规则冲突",
    },
]


def run_checks(fetch):
    checks = []

    status, body = _safe_fetch(fetch, "GET", "/health", None)
    try:
        health = json.loads(body.decode("utf-8"))
    except Exception:
        health = {}
    checks.append(
        {
            "name": "health",
            "ok": status == 200 and health.get("status") == "ok",
            "detail": {"status": status},
        }
    )

    for pair in M3_PAIRS:
        checks.append(
            _by_ids_check(
                fetch,
                "m3:%s" % pair["pair_id"],
                {
                    "has_conflict": 1,
                    "clause_a_id": pair["clause_a_id"],
                    "clause_b_id": pair["clause_b_id"],
                },
                pair["expected_verdict"],
                pair["expected_rule"],
            )
        )

    checks.append(
        _by_ids_check(
            fetch,
            "m3:missing",
            {
                "has_conflict": 1,
                "clause_a_id": "c_gb_5_1_5",
                "clause_b_id": "missing-id",
            },
            0,
            "R0b",
        )
    )

    for case in INLINE_CASES:
        checks.append(_case_check(fetch, case))

    return checks


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="M3 真实 HTTP 冒烟")
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--timeout", type=float, default=10.0)
    args = parser.parse_args(argv)

    checks = run_checks(_make_fetch(args.base_url, args.timeout))
    failures = [check for check in checks if not check["ok"]]
    print(
        json.dumps(
            {
                "base_url": args.base_url,
                "checks": len(checks),
                "passed": len(checks) - len(failures),
                "failures": failures,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: 修改 Dockerfile**

完整文件替换为：

```dockerfile
ARG BASE_IMAGE=python:3.11-slim
FROM ${BASE_IMAGE}

ENV PYTHONUNBUFFERED=1 \
    ARBITER_DATABASE_URL=sqlite:////data/arbiter.db \
    ARBITER_DATA_SOURCE=m3

WORKDIR /app

COPY requirements.txt ./
ARG PIP_INDEX_URL=https://pypi.org/simple
RUN pip install --no-cache-dir -i "$PIP_INDEX_URL" -r requirements.txt

COPY arbiter ./arbiter
COPY scripts ./scripts
COPY docs/m3-*.csv ./docs/

RUN mkdir -p /data
VOLUME ["/data"]
EXPOSE 8000

CMD ["sh", "-c", "if [ \"$ARBITER_DATA_SOURCE\" = \"m3\" ]; then python scripts/import_m3.py \"$ARBITER_DATABASE_URL\"; else python scripts/seed.py \"$ARBITER_DATABASE_URL\"; fi && exec python -m uvicorn --factory arbiter.api:create_app --host 0.0.0.0 --port 8000"]
```

- [ ] **Step 5: 跑测试确认通过（含全量）**

Run: `python -m pytest tests/test_smoke_http_m3.py tests/test_m3_dockerfile.py -q`
Expected: 2 + 1 passed

Run: `python -m pytest -q`
Expected: 全部通过（含 `tests/test_smoke_http.py` 的 demo 冒烟不回归）

- [ ] **Step 6: Commit**

```bash
git add Dockerfile scripts/smoke_http_m3.py tests/test_smoke_http_m3.py tests/test_m3_dockerfile.py
git commit -m "feat(m3): add M3 HTTP smoke and data-source switch in Docker"
```

---

### Task 5: AgentArts 真数据工作流、证据包与交付报告

**Files:**
- Create: `integrations/agentarts/workflow_HTTP_by_ids_m3_r2r4_20261116.jsonl`
- Create: `integrations/agentarts/workflow_HTTP_by_ids_m3_r1_20261116.jsonl`
- Create: `docs/evidence/m3/`（docx + 提取 txt + img1–7 + README.md）
- Create: `docs/m3-ecs-deployment.md`
- Create: `docs/M3-delivery-report.md`
- Modify: `README.md`（里程碑表 + 数据小节 + 快速开始）
- Test: `tests/test_m3_workflows.py`（新建）
- Test: `tests/test_m3_evidence.py`（新建）

**Interfaces:**
- Consumes: `scripts/build_http_workflow.py` 的 `load_workflow/build_http_workflow/validate`；`docs/m3-*.csv`；`materials/E_M3真规程数据_20261116/`
- Produces: 两条可导入 AgentArts 的 JSONL（真实 clause id、ECS endpoint）；自包含证据包；M3 交付报告；ECS 操作单

- [ ] **Step 1: 生成两条 AgentArts 工作流**

Run（在 `arbiter/` 根目录）：

```bash
python scripts/build_http_workflow.py \
  --input integrations/agentarts/workflow_TEST_20261107154823.jsonl \
  --output integrations/agentarts/workflow_HTTP_by_ids_m3_r2r4_20261116.jsonl \
  --endpoint http://1.95.183.6:8000 \
  --body '{"has_conflict":1,"clause_a_id":"c_syt6444_5_6_1","clause_b_id":"c_sy6303_6_1"}' \
  --name TEST_HTTP_by_ids_m3_r2r4 \
  --id a3c1e5f7-2b4d-4e6f-8a9b-0c1d2e3f4a5b \
  --format

python scripts/build_http_workflow.py \
  --input integrations/agentarts/workflow_TEST_20261107154823.jsonl \
  --output integrations/agentarts/workflow_HTTP_by_ids_m3_r1_20261116.jsonl \
  --endpoint http://1.95.183.6:8000 \
  --body '{"has_conflict":1,"clause_a_id":"c_gb_5_2_7","clause_b_id":"c_syt6444_5_6_4_b"}' \
  --name TEST_HTTP_by_ids_m3_r1 \
  --id b4d2f6a8-3c5e-4f7a-9b0c-1d2e3f4a5b6c \
  --format
```

Expected: 两个文件生成，`load_workflow` 各含 3 个 resource、Http 节点 body 分别为 p05 / p03 的真实 id。

- [ ] **Step 2: 写工作流与证据测试**

创建 `tests/test_m3_workflows.py`：

```python
# -*- coding: utf-8 -*-
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = ROOT / "scripts" / "build_http_workflow.py"
CASES = [
    (
        ROOT / "integrations" / "agentarts" / "workflow_HTTP_by_ids_m3_r2r4_20261116.jsonl",
        "c_syt6444_5_6_1",
        "c_sy6303_6_1",
    ),
    (
        ROOT / "integrations" / "agentarts" / "workflow_HTTP_by_ids_m3_r1_20261116.jsonl",
        "c_gb_5_2_7",
        "c_syt6444_5_6_4_b",
    ),
]


def _load_script():
    spec = importlib.util.spec_from_file_location(
        "build_http_workflow_m3_under_test", str(SCRIPT_PATH)
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_m3_workflows_use_real_clause_ids_and_ecs_endpoint():
    script = _load_script()
    for path, clause_a, clause_b in CASES:
        _resources, workflow = script.load_workflow(path)
        http = next(node for node in workflow["dsl"]["nodes"] if node["type"] == "Http")
        assert http["configs"]["endpoint"] == "http://1.95.183.6:8000"
        assert json.loads(http["configs"]["request_body"]) == {
            "has_conflict": 1,
            "clause_a_id": clause_a,
            "clause_b_id": clause_b,
        }
        assert script.validate(workflow, format_output=True) is True


def test_m3_workflow_ids_exist_in_conflicts_csv():
    import csv

    with (ROOT / "docs" / "m3-conflicts.csv").open(
        "r", encoding="utf-8-sig", newline=""
    ) as handle:
        pairs = {
            (row["clause_a_id"], row["clause_b_id"])
            for row in csv.DictReader(handle)
        }
    for _path, clause_a, clause_b in CASES:
        assert (clause_a, clause_b) in pairs
```

创建 `tests/test_m3_evidence.py`：

```python
# -*- coding: utf-8 -*-
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "docs" / "evidence" / "m3"

EXPECTED_SHA256 = {
    "动火作业安全管理_更新版_20261114-2138.docx": (
        "07f640f6d70ef9ea28c642b5974e38e4cb69387a97441161bef8e7c7633d968d"
    ),
    "动火作业安全管理_更新版_提取.txt": (
        "9cd5a954513790e86647f5b60eb8d0fdd6ab3dd8f6065fe66c837853d636fd4c"
    ),
    "img1.jpeg": "ff4b5fbb021dcbd38bcb60986574db3348052d1ce069ddc3e5c82860f3fe3775",
    "img2.jpeg": "897fc2b13ea93a707c30e2b5a2c114ace5df5744644fe557b58bc530e54513ce",
    "img3.jpeg": "65bc51c05cae952c3e13aa8cb06b2b561bad58feec08154fbb32cce94e2fcbe9",
    "img4.jpeg": "3ed47fdf3cb806ec30ae215b4c9c77d6755d277eaa307ce623cab68349ebc061",
    "img5.jpeg": "690664734eda336eea87514755d543f68728fdae4e4508ccbd8032ff6b26c004",
    "img6.jpeg": "457fc79e551d5a0404bc584b875912dffd83e172c4de2cadab8b00894d30079c",
    "img7.jpeg": "0b3dbe95b7944807b12b2f5f1e66650b1d1e4602233a27a39d391df43db88de7",
}


def _sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_evidence_pack_contains_all_files_with_expected_hashes():
    for name, digest in EXPECTED_SHA256.items():
        path = EVIDENCE / name
        assert path.exists(), name
        assert _sha256(path) == digest, name


def test_evidence_readme_lists_hashes_and_mapping():
    readme = (EVIDENCE / "README.md").read_text(encoding="utf-8")
    for digest in EXPECTED_SHA256.values():
        assert digest in readme
    for keyword in ("img1", "img7", "B 级", "m3-data-review-20261116.md"):
        assert keyword in readme
```

- [ ] **Step 3: 复制证据包并写 README**

Run：

```bash
mkdir -p docs/evidence/m3
cp "D:/github/College_Competitions/materials/E_M3真规程数据_20261116/动火作业安全管理_更新版_20261114-2138.docx" docs/evidence/m3/
cp "D:/github/College_Competitions/materials/E_M3真规程数据_20261116/动火作业安全管理_更新版_提取.txt" docs/evidence/m3/
cp "D:/github/College_Competitions/materials/E_M3真规程数据_20261116/media/img"*.jpeg docs/evidence/m3/
ls docs/evidence/m3/
```

Expected: 9 个文件（docx、txt、img1–7）。

创建 `docs/evidence/m3/README.md`，内容如下（哈希表逐字复制）：

```markdown
# M3 证据包（真规程数据）

> 来源：领域学姐 A 于 2026-11-14 通过聊天交付；更新版 docx 保存时间 2026-11-14 21:38。
> 归档：2026-11-16。证据级别：**B 级**（用户提供的标准原文页屏幕翻拍；非官方查询页，无 URL/查询日期）。
> 复核报告：[`../../m3-data-review-20261116.md`](../../m3-data-review-20261116.md)

## 文件与 SHA-256

| 文件 | 说明 | SHA-256 |
|---|---|---|
| `动火作业安全管理_更新版_20261114-2138.docx` | 学姐交付的更新版原件（3.66 MB，含 7 张图） | `07f640f6d70ef9ea28c642b5974e38e4cb69387a97441161bef8e7c7633d968d` |
| `动火作业安全管理_更新版_提取.txt` | 段落+表格的机器可读提取（编码源文本） | `9cd5a954513790e86647f5b60eb8d0fdd6ab3dd8f6065fe66c837853d636fd4c` |
| `img1.jpeg` | SY 6303-2016 第 5 章（5.1–5.3）、第 6 章（6.1–6.3） | `ff4b5fbb021dcbd38bcb60986574db3348052d1ce069ddc3e5c82860f3fe3775` |
| `img2.jpeg` | SY/T 6444-2018 5.6.1–5.6.5（含 5.6.4 b) 的 30min / 0.5% / 0.2% / 23.4%） | `897fc2b13ea93a707c30e2b5a2c114ace5df5744644fe557b58bc530e54513ce` |
| `img3.jpeg` | SY/T 6444-2018 5.6.6–5.6.9 | `65bc51c05cae952c3e13aa8cb06b2b561bad58feec08154fbb32cce94e2fcbe9` |
| `img4.jpeg` | GB 30871-2022 5.1.1–5.1.5 | `3ed47fdf3cb806ec30ae215b4c9c77d6755d277eaa307ce623cab68349ebc061` |
| `img5.jpeg` | GB 30871-2022 5.2.1–5.2.10（含 5.2.7、5.2.9） | `690664734eda336eea87514755d543f68728fdae4e4508ccbd8032ff6b26c004` |
| `img6.jpeg` | GB 30871-2022 5.3.1 a/b、5.4、5.5（上下文页） | `457fc79e551d5a0404bc584b875912dffd83e172c4de2cadab8b00894d30079c` |
| `img7.jpeg` | GB 30871-2022 5.2.11–5.3.2（含 5.3.1 d)） | `0b3dbe95b7944807b12b2f5f1e66650b1d1e4602233a27a39d391df43db88de7` |

## 图与冲突组的对应

| 图 | 支撑的组 |
|---|---|
| img1 | #1/#2/#5/#6/#7（6303 5.1/5.3/6.1/6.2） |
| img2 | #3/#4/#5/#7（6444 5.6.1/5.6.3/5.6.4 b)） |
| img3 | #6（6444 5.6.6） |
| img4 | #1/#2（GB 5.1.1/5.1.5） |
| img5 | #3（GB 5.2.7；5.2.9 佐证 #7 同源） |
| img6 | 上下文页（GB 5.3.1 a/b 浓度分档） |
| img7 | #4（GB 5.3.1 d)） |

> 早期版本按工具返回顺序错标，2026-11-16 按 OCR 实测修正；文件内容与哈希未变。

## 使用口径

- 对外材料写「B 级副本 + 领域专家转录」，**不要写「官方核验」**。
- 14 条引用已与 7 张图逐字核对（见复核报告 §2），零差异。
- 标准状态与日期来自交付表与公开检索，缺官方查询页截图；如需升级为 A 级，需补查询结果页 URL + 核查日期。
```

- [ ] **Step 4: 跑测试确认通过**

Run: `python -m pytest tests/test_m3_workflows.py tests/test_m3_evidence.py -q`
Expected: 2 + 2 passed

- [ ] **Step 5: 写 ECS 操作单 `docs/m3-ecs-deployment.md`**

内容至少包含以下章节与命令（可参考 `docs/m2-ecs-deployment.md`，补 M3 差异）：

1. **前置检查**：`curl -m 8 http://1.95.183.6:8000/health`；ECS 必须运行中且安全组放行 22/8000。2026-11-16 实测超时，需先在华为云控制台开机/检查 EIP。
2. **本地已验证部分**：`python scripts/m3_crosscheck.py`（7/7）、`python scripts/smoke_http_m3.py --base-url http://127.0.0.1:<端口>`（11/11）。
3. **上传与构建**（Windows Git Bash）：

```bash
cd D:/github/College_Competitions
tar --exclude=.git --exclude=.superpowers --exclude=docs/evidence --exclude=__pycache__ -czf arbiter.tar.gz arbiter
scp -o StrictHostKeyChecking=accept-new arbiter.tar.gz root@1.95.183.6:/root/
# 服务器：
cd /root && tar -xzf arbiter.tar.gz && cd arbiter
sudo docker build --build-arg PIP_INDEX_URL=https://mirrors.huaweicloud.com/repository/pypi/simple -t arbiter:0.1.0 .
```

4. **切换真数据（两种等价路径，二选一）**：

```bash
# 路径 A：复用现有容器，清空后导入 M3（保留 volume）
sudo docker exec arbiter python scripts/import_m3.py --reset sqlite:////data/arbiter.db
sudo docker restart arbiter

# 路径 B：全新 volume
sudo docker rm -f arbiter
sudo docker volume rm arbiter-data
sudo docker run -d --name arbiter --restart unless-stopped -p 8000:8000 -v arbiter-data:/data -e ARBITER_DATA_SOURCE=m3 arbiter:0.1.0
```

5. **验收**：

```bash
# 服务器
curl -s http://127.0.0.1:8000/health
curl -s -X POST http://127.0.0.1:8000/arbitrate/by-ids -H "Content-Type: application/json" -d '{"has_conflict":1,"clause_a_id":"c_syt6444_5_6_1","clause_b_id":"c_sy6303_6_1"}'
# 期望 verdict=0 rule_id=R2/R4
# Windows
python scripts/smoke_http_m3.py --base-url http://1.95.183.6:8000
python scripts/m3_crosscheck.py --base-url http://1.95.183.6:8000 --out docs/m3-evidence-ecs.md --json-out docs/m3-evidence-ecs.json
```

6. **AgentArts 平台 Manual Gate**：导入两条 M3 工作流（`workflow_HTTP_by_ids_m3_r2r4_20261116.jsonl` / `..._m3_r1_20261116.jsonl`），试运行；期望 R2/R4 版 answer 以「弃权，转人工（规则 R2/R4）」开头，R1 版为「A 优先（规则 R1）」。保存截图到 `docs/evidence/m3/agentarts-*.png`。
7. **回滚**：`-e ARBITER_DATA_SOURCE=demo` 重建容器，或恢复旧镜像/volume。
8. **费用**：演示后关机/释放 EIP；无鉴权端口演示后收紧。

- [ ] **Step 6: 写交付报告 `docs/M3-delivery-report.md`**

必须包含：
- 结论：M3 数据侧完成；本地对拍 7/7；ECS 切换待执行（截至 2026-11-16 `http://1.95.183.6:8000/health` 超时，见操作单）。
- 数据清单表（3 文档 / 12 条款 / 7 对）。
- 覆盖矩阵：R1×4、R2×2、R2/R4×1；引用 `docs/m3-evidence.md` 的 7 行对拍表。
- 核验：14 条引用逐字一致（链接复核报告 §2）；证据包 `docs/evidence/m3/`。
- 口径与限制：`#7` 定性存疑待学姐确认；`#1` 执行衔接型；`#6` 新法加严型；适用性判定在下一层；标准性质/查询日期缺失（P2）。
- 复现命令：`python scripts/import_m3.py --reset sqlite:///./m3.db`；`python scripts/m3_crosscheck.py`；`python -m pytest -q`。
- 测试计数：记录当时 `pytest -q` 的实际数字。

- [ ] **Step 7: 更新 `README.md`**

三处修改：
1. 里程碑表 M3 行改为：`| M3 | 真实规程入库（3 份标准 + 7 组冲突 + 对拍证据） | ✅ 数据侧完成（ECS 切换见 docs/m3-ecs-deployment.md） |`
2. 「数据」小节追加一段：M3 真数据在 `docs/m3-*.csv`，导入命令 `python scripts/import_m3.py --reset sqlite:///./m3.db`；演示库与种子库分离（`m3.db` vs `arbiter.db`）。
3. 「快速开始」追加 M3 变体：

```bash
python scripts/import_m3.py --reset sqlite:///./m3.db
ARBITER_DATABASE_URL=sqlite:///./m3.db python -m uvicorn --factory arbiter.api:create_app --host 127.0.0.1 --port 8000
```

- [ ] **Step 8: 跑全量测试**

Run: `python -m pytest -q`
Expected: 全部通过

- [ ] **Step 9: Commit**

```bash
git add integrations/agentarts/workflow_HTTP_by_ids_m3_r2r4_20261116.jsonl \
        integrations/agentarts/workflow_HTTP_by_ids_m3_r1_20261116.jsonl \
        docs/evidence/m3/ docs/m3-ecs-deployment.md docs/M3-delivery-report.md \
        README.md tests/test_m3_workflows.py tests/test_m3_evidence.py
git commit -m "docs(m3): add evidence pack, AgentArts workflows and delivery report"
```

---

## Self-Review

**1. Spec coverage**
- 数据入库：Task 1（CSV）+ Task 2（导入）✅
- 7 组对拍：Task 3（本地 + by-ids + HTTP 可选）✅
- 证据包：Task 5（7 图 + docx + 提取 + 哈希 + 来源说明）✅
- Docker/ECS 真数据：Task 4（开关）+ Task 5（操作单；ECS 当前不可达，标 manual gate）✅
- AgentArts 真数据工作流：Task 5（两条 JSONL + 平台 gate）✅
- 材料口径（#7/#1/#6、适用性下一层）：Task 5 交付报告 ✅

**2. 占位符扫描**：无 TBD/TODO；所有代码块完整；所有命令带期望输出。

**3. 类型/签名一致性**：`import_m3(session, documents, clauses, reset)`、`import_m3_from_csvs(...)`、`load_conflicts(path, clauses=None)`、`collect(base_url=None, timeout=10.0)`、`run_checks(fetch)` 在测试与实现中一致；`_arbitrate_by_ids(payload, db)` 与 `arbiter/api.py:159` 一致；`build_http_workflow.load_workflow/validate` 与现有脚本一致。

**4. Review Focus 对应测试**：CSV 长文本（Task 2 `test_import_m3_loads...` 逐字断言）；幂等/reset（Task 2 两测）；#5 scope（Task 1 + Task 3 `test_r2r4_pair...`）；既有回归（每任务全量）；Docker 开关（Task 4 Dockerfile 测试 + Task 5 runbook）。

**5. Proportion**：计划以数据/契约/命令为主，代码块均为可转录实现；未把 M1/M2 已有代码复述进计划。
