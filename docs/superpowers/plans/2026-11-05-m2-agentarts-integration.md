# M2 AgentArts 对接 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
>
> **SDD 执行说明：** 本计划按 `/SDD` **pipeline** 模式执行：task-brief → implementer → review-package → reviewer → 裁决。平台 UI / 公网隧道 / 云主机操作是 **Manual Gate（MG）**，由用户执行并回报，**不得伪造证据**。

**Goal:** 把 M1 的确定性仲裁引擎接进 AgentArts 工作流，产出 A（代码节点）与 B（HTTP 节点）两条路线的可复核证据，并让 LLM 只负责冲突检测（`has_conflict`），元数据始终来自规程库/记忆变量而非 LLM。

**Architecture:** 引擎仍是零 IO 纯函数；适配器由 `scripts/build_adapter.py` 从 `rules.py` 生成，新增 `rule_id` / `trace_json` 输出，并支持从 LLM 原始文本提取 `has_conflict`；`scripts/patch_agentarts_workflow.py` 生成两个工作流变体——`test`（记忆变量驱动，确定性 6 例）与 `llm`（LLM 输出驱动 `has_conflict`，元数据仍走记忆变量）；HTTP 侧复用现有 FastAPI，本轮用 cpolar 内网穿透拿公网证据，ECS 作为演示前的硬门槛。

**Tech Stack:** Python 3.9-compatible engine/adapter、FastAPI、SQLAlchemy、pytest、AgentArts workflow JSONL、Docker、cpolar。

**Spec:** `docs/m2-plan.md`（M2 范围与出口）、`specs/arbitration-engine.md` §5/§7（接口与适配器硬约束）、`docs/m2-handoff.md`（交接与已踩坑）。

## Global Constraints

- 适配器必须**零 import**、不得出现 `open` / `exec` / `eval` / `compile` / `__import__`，且必须是 Python 3.9 语法（不能用 `match`、`X | Y` 注解）。
- 适配器只能由 `python scripts/build_adapter.py` 生成；`arbiter/agentarts_adapter.py` 禁止手改，`--check` 必须通过。
- `main(args)` 返回 dict 的 key 逐字为：`verdict`（int）、`reason`（str）、`rule_id`（str）、`trace_json`（str）。
- AgentArts 代码节点输出声明逐字为：`verdict` = integer，`reason` = string，`rule_id` = string，`trace_json` = string。
- **不修改 `arbiter/rules.py` 的规则语义**（R0/R0b/R1/R2/R4/R3 顺序、R2/R4 对账、弃权逻辑一律不动）。
- HTTP 端 `/arbitrate` 与 `/arbitrate/by-ids` 永远返回 200；非法输入降级为 `verdict=0`（或 R0 的 3），不得 500。
- 元数据（`level` / `effective_date` / `scope`）**永远不由 LLM 生成**；LLM 只输出 `has_conflict` 0/1。
- 平台的类型、绑定、HTTP 节点可用性是未知量：必须按 Manual Gate 实测，不得按推测写“已通过”。
- 本轮不接入真实规程（M3）；演示数据必须标注“M1 种子数据，非真实规程”。
- 基线测试：`python -m pytest -o addopts=""` = **148 passed**；每个任务收尾不得出现 skip/xfail。
- Commit 消息用 `feat:` / `fix:` / `test:` / `docs:`，每个任务独立 commit。

## Review Focus

1. **LLM 输出不确定性**：模型可能多话、加 Markdown 围栏、把 0/1 写成字符串、或在解释里引用示例 `"has_conflict": 0`。适配器必须取**最后一个**合法出现；找不到就交给引擎走 R0b 弃权，**绝不猜**。由 Task 2 的解析测试覆盖。
2. **`trace_json` 转义**：detail 里可能出现双引号、反斜杠、换行、制表符、孤立代理项。手写序列化必须让 `json.loads(trace_json)` 精确还原引擎 trace。由 Task 1 的转义测试覆盖。
3. **工作流 ref 悬空**：补输出、改 `input` 绑定、生成 llm 变体后，所有 `ref_node_id` / `memory.*` 必须存在。由 Task 2 的 `validate` + 测试覆盖。
4. **HTTP 公网假象与超时**：cpolar 免费隧道可能返回警告页/HTML，或请求超时。AgentArts HTTP 节点会拿到非 JSON/空响应。冒烟脚本必须解析 JSON、捕获超时并明确失败，不能抛 traceback。由 Task 4 的冒烟与 MG-3 覆盖。
5. **空库/空 volume**：容器首次启动若没 seed，by-ids 全部 R0b。Dockerfile 必须先 seed 再起 uvicorn；冒烟必须检查 by-ids 的 R2/R4/R2-R4 三条。由 Task 4 覆盖。
6. **平台输出类型**：`verdict` 必须是 Integer（判断节点做数值比较），其余三个是 String；导入后人工核对。由 MG-1 清单覆盖。

---

## File Structure

| 文件 | 责任 |
|---|---|
| `scripts/build_adapter.py` | 生成单文件适配器；新增 trace_json 序列化与 LLM 冲突标记提取 |
| `arbiter/agentarts_adapter.py` | 生成物（不手改） |
| `scripts/patch_agentarts_workflow.py` | 生成 test / llm 两个工作流变体，补 4 个输出参数 |
| `integrations/agentarts/llm_conflict_prompt.txt` | LLM 冲突检测的唯一提示词（输出严格 JSON） |
| `integrations/agentarts/workflow_TEST_fixed_20261104.jsonl` | 确定性 6 例用（记忆变量驱动） |
| `integrations/agentarts/workflow_E2E_llm_20261105.jsonl` | LLM 端到端用（LLM 输出驱动 has_conflict） |
| `scripts/m2_cases.py` | M2 六条代表用例（唯一事实来源） |
| `scripts/m2_crosscheck.py` | 六例对拍：引擎 / 适配器两种形状 / 可选 HTTP，产出证据表 |
| `scripts/smoke_http.py` | 真实 HTTP 冒烟：health / 六例 / 错误处理 / by-ids |
| `Dockerfile` | 容器化 FastAPI（先 seed 再 uvicorn） |
| `docs/m2-http-deployment.md` | cpolar（本轮）/ ECS（演示前硬门槛）部署手册 |
| `docs/m2-platform-runbook.md` | 平台 Manual Gate 操作单（A / LLM-E2E / B） |
| `docs/M2-delivery-report.md` | M2 验收记录 |
| `tests/test_adapter.py` | 适配器输出与解析测试 |
| `tests/test_workflow_patch.py` | 工作流 DSL 补丁测试 |
| `tests/test_m2_crosscheck.py` | 对拍脚本测试 |
| `tests/test_smoke_http.py` | 冒烟脚本测试（TestClient 注入） |

---

## Manual Gate 0（开工前，建议当天做，0.5–1 小时）

> **2026-11-05 用户裁决：MG-0 后延，合并进 MG-1。** 用户手头忙，本轮先不做预检；不阻塞 T1–T4。代价：R4/scope 绑定问题会晚到 MG-1 才发现；MG-1 在新工作流上跑六例，已覆盖 MG-0 的全部用例。
>
> 这是上一会话说的「最小闭环」：先用**现有** `workflow_TEST_fixed_20261104.jsonl`（还没有新输出参数）跑完 R4、R2/R4、R0、R0b、R3 五条，R2 已通。目的不是验收，而是提前暴露 R4/scope 绑定和分支文案问题；若 R4 失败，先修平台绑定，再进入 Task 1。
>
> 操作：导入现有 fixed 工作流 → 按 `docs/m2-status.md` 的表逐条改 7 个扁平记忆变量 → 记录 `verdict` 与 `answer` → 截图存 `docs/evidence/m2/mg0-<case>.png`。
>
> 回报格式：`case | verdict | answer | 备注`。结果只作预检；M2 验收仍以 MG-1 在新工作流上的六例为准。

---

### Task 1: 适配器输出扩展——`rule_id` + `trace_json`

**Files:**
- Modify: `scripts/build_adapter.py`（WRAPPER）
- Regenerate: `arbiter/agentarts_adapter.py`
- Test: `tests/test_adapter.py`
- Modify: `scripts/check_adapter_py39.py`

**Interfaces:**
- Consumes: `arbiter.rules.arbitrate(payload) -> dict`，返回 `{verdict, winner, rule_id, reason, trace}`（M1 已有，不改）。
- Produces: `main(args: dict) -> dict`，返回 `{"verdict": int, "reason": str, "rule_id": str, "trace_json": str}`；适配器内部 `_json_escape(text: str) -> str`、`_trace_to_json(trace: list) -> str`。

**Dependencies:** 无
**Touches:** `scripts/build_adapter.py`、`arbiter/agentarts_adapter.py`、`tests/test_adapter.py`、`scripts/check_adapter_py39.py`

- [ ] **Step 1: 写失败测试（退回 key + JSON 转义）**

在 `tests/test_adapter.py` 顶部把导入改成：

```python
import ast
import importlib.util
import json
from pathlib import Path

import pytest

from arbiter.rules import arbitrate
from tests.cases import CASES
```

在文件末尾追加：

```python
def test_adapter_returns_rule_id_and_trace_json():
    adapter = _load_adapter()
    payload = CASES[0]["payload"]
    expected = arbitrate(payload)
    result = adapter.main(payload)
    assert result["rule_id"] == expected["rule_id"] == "R2"
    assert json.loads(result["trace_json"]) == expected["trace"]


@pytest.mark.parametrize("case", CASES, ids=[case["name"] for case in CASES])
def test_adapter_rule_id_and_trace_match_engine_for_all_cases(case):
    adapter = _load_adapter()
    expected = arbitrate(case["payload"])
    for args in (case["payload"], _to_flat(case["payload"])):
        result = adapter.main(args)
        assert result["rule_id"] == case["rule_id"], case["name"]
        assert json.loads(result["trace_json"]) == expected["trace"], case["name"]


def test_trace_json_escapes_quotes_backslashes_and_control_chars():
    adapter = _load_adapter()
    trace = [{"rule": "R0", "hit": True, "detail": 'a"b\\c\nd\te'}]
    assert json.loads(adapter._trace_to_json(trace)) == trace


def test_trace_json_serializes_empty_trace():
    adapter = _load_adapter()
    assert adapter._trace_to_json([]) == "[]"
```

- [ ] **Step 2: 跑测试确认失败**

Run:

```bash
cd D:/github/College_Competitions/arbiter
python -m pytest -o addopts="" tests/test_adapter.py -q
```

Expected: `test_adapter_returns_rule_id_and_trace_json` 与参数化用例因 `KeyError: 'rule_id'` FAIL；转义测试因 `AttributeError: ... _trace_to_json` FAIL。

- [ ] **Step 3: 修改 `scripts/build_adapter.py` 的 `WRAPPER`**

把 `WRAPPER` 整段替换为下面内容（`_adapt_args` 保持原样，只是新增三个 helper 并替换 `main`）：

```python
WRAPPER = """

# ---------------------------------------------------------------------------
# AgentArts code-node entry point
# ---------------------------------------------------------------------------
_JSON_WS = (" ", chr(9), chr(10), chr(13))


def _json_escape(text):
    \"\"\"转义 JSON 字符串内容（不依赖 json 模块）。\"\"\"
    out = []
    for char in text:
        code = ord(char)
        if char == chr(34):
            out.append(chr(92) + chr(34))
        elif char == chr(92):
            out.append(chr(92) + chr(92))
        elif char == chr(10):
            out.append(chr(92) + "n")
        elif char == chr(13):
            out.append(chr(92) + "r")
        elif char == chr(9):
            out.append(chr(92) + "t")
        elif code < 32 or 0xD800 <= code <= 0xDFFF:
            out.append(chr(92) + "u%04x" % code)
        else:
            out.append(char)
    return "".join(out)


def _trace_to_json(trace):
    \"\"\"把 engine trace 序列化成 JSON 字符串。\"\"\"
    items = []
    for entry in trace:
        items.append(
            '{"rule":"%s","hit":%s,"detail":"%s"}'
            % (
                _json_escape(str(entry.get("rule", ""))),
                "true" if entry.get("hit") else "false",
                _json_escape(str(entry.get("detail", ""))),
            )
        )
    return "[" + ",".join(items) + "]"


def _adapt_args(args):
    \"\"\"Accept both nested clause objects and the flat AgentArts shape.

    Nested (canonical HTTP shape) wins; flat fields only fill gaps.
    \"\"\"
    if not isinstance(args, dict):
        return args
    adapted = dict(args)
    pairs = (
        ("a_level", "clause_a", "level", "a"),
        ("a_effective", "clause_a", "effective_date", "a"),
        ("a_scope", "clause_a", "scope", "a"),
        ("b_level", "clause_b", "level", "b"),
        ("b_effective", "clause_b", "effective_date", "b"),
        ("b_scope", "clause_b", "scope", "b"),
    )
    for key, clause_key, field, default_id in pairs:
        if key not in args:
            continue
        existing = adapted.get(clause_key)
        if existing is None:
            existing = {}
        elif isinstance(existing, dict):
            existing = dict(existing)
        else:
            # A malformed nested value must stay malformed; do not repair it.
            continue
        existing.setdefault(field, args[key])
        existing.setdefault("id", default_id)
        adapted[clause_key] = existing
    return adapted


def main(args: dict) -> dict:
    result = arbitrate(_adapt_args(args))
    return {
        "verdict": int(result["verdict"]),
        "reason": result["reason"],
        "rule_id": result["rule_id"],
        "trace_json": _trace_to_json(result["trace"]),
    }
"""
```

- [ ] **Step 4: 重新生成适配器并跑测试**

Run:

```bash
cd D:/github/College_Competitions/arbiter
python scripts/build_adapter.py
python -m pytest -o addopts="" tests/test_adapter.py -q
python scripts/build_adapter.py --check
```

Expected: 适配器测试全 PASS；`--check` 输出 `up to date`。

- [ ] **Step 5: 扩展 Python 3.9 对拍脚本**

把 `scripts/check_adapter_py39.py` 的循环体替换为：

```python
    failures = []
    for case in CASES:
        for shape, args in (("nested", case["payload"]), ("flat", to_flat(case["payload"]))):
            got = adapter.main(args)
            trace_ok = False
            try:
                trace = json.loads(got.get("trace_json", ""))
                trace_ok = [entry["rule"] for entry in trace] == case["trace_rules"]
            except Exception:
                trace_ok = False
            if (
                got.get("verdict") != case["verdict"]
                or got.get("rule_id") != case["rule_id"]
                or not trace_ok
            ):
                failures.append(
                    {
                        "case": case["name"],
                        "shape": shape,
                        "expected": {
                            "verdict": case["verdict"],
                            "rule_id": case["rule_id"],
                            "trace_rules": case["trace_rules"],
                        },
                        "got": got,
                    }
                )
```

- [ ] **Step 6: 用真实 3.9 跑对拍 + 全量测试**

Run:

```bash
cd D:/github/College_Competitions/arbiter
python3.9 scripts/check_adapter_py39.py
python -m pytest -o addopts="" -q
```

Expected: `check_adapter_py39.py` 输出 `{"python": "3.9.x", "cases": 40, "shapes": 2, "failures": []}`；全量测试 **148+ passed**（新增测试后数量上升）。

- [ ] **Step 7: Commit**

```bash
git add scripts/build_adapter.py arbiter/agentarts_adapter.py tests/test_adapter.py scripts/check_adapter_py39.py
git commit -m "feat: expose rule_id and trace_json from AgentArts adapter"
```

---

### Task 2: LLM 冲突检测接线 + 工作流双变体

**Files:**
- Modify: `scripts/build_adapter.py`（新增 `_extract_conflict_flag` / `_resolve_has_conflict`，改 `main`）
- Regenerate: `arbiter/agentarts_adapter.py`
- Create: `integrations/agentarts/llm_conflict_prompt.txt`
- Modify: `scripts/patch_agentarts_workflow.py`
- Regenerate: `integrations/agentarts/workflow_TEST_fixed_20261104.jsonl`
- Create: `integrations/agentarts/workflow_E2E_llm_20261105.jsonl`
- Test: `tests/test_adapter.py`、`tests/test_workflow_patch.py`

**Interfaces:**
- Consumes: Task 1 的 `main` 返回四字段；`normalize_conflict_flag(value)`（`rules.py` 已有）。
- Produces:
  - `_extract_conflict_flag(text) -> int | None`：扫描文本，取最后一个 `"has_conflict": 0/1`（允许引号包裹的字符串 0/1），找不到返回 `None`。
  - `_resolve_has_conflict(args: dict, adapted: dict) -> dict`：显式合法 `has_conflict` 优先；否则依次从 `input` / `raw_output` / `query` 文本提取。
  - `patch_workflow(workflow, adapter_text=None, llm_prompt=None, mode="test") -> dict`；`validate(workflow, mode="test") -> True`。
  - 两个工作流文件：`test` 变体保留 `has_conflict` 记忆变量输入；`llm` 变体删除该输入，把 `input` 绑定到 `node_llm.raw_output`。

**Dependencies:** Task 1
**Touches:** `scripts/build_adapter.py`、`arbiter/agentarts_adapter.py`、`integrations/agentarts/llm_conflict_prompt.txt`、`scripts/patch_agentarts_workflow.py`、`integrations/agentarts/workflow_TEST_fixed_20261104.jsonl`、`integrations/agentarts/workflow_E2E_llm_20261105.jsonl`、`tests/test_adapter.py`、`tests/test_workflow_patch.py`

- [ ] **Step 1: 写失败测试（LLM 文本解析）**

在 `tests/test_adapter.py` 末尾追加：

```python
def test_extract_conflict_flag_from_json_and_code_fence():
    adapter = _load_adapter()
    assert adapter._extract_conflict_flag('{"has_conflict": 1}') == 1
    assert adapter._extract_conflict_flag('结论：\n```json\n{"has_conflict": 0}\n```') == 0
    assert adapter._extract_conflict_flag('"has_conflict": "1"') == 1
    assert adapter._extract_conflict_flag('"has_conflict": 10') is None
    assert adapter._extract_conflict_flag('has_conflict: 1') is None
    assert adapter._extract_conflict_flag(None) is None


def test_extract_conflict_flag_takes_last_occurrence():
    adapter = _load_adapter()
    assert adapter._extract_conflict_flag('"has_conflict": 0 ... "has_conflict": 1') == 1


def test_main_uses_llm_text_when_explicit_flag_absent():
    adapter = _load_adapter()
    payload = {
        "input": '{"has_conflict": 1}',
        "a_level": 4,
        "a_effective": "2008-12-01",
        "b_level": 4,
        "b_effective": "2018-06-01",
    }
    assert adapter.main(payload)["verdict"] == 2


def test_main_explicit_valid_flag_wins_over_llm_text():
    adapter = _load_adapter()
    payload = {
        "has_conflict": 0,
        "input": '{"has_conflict": 1}',
        "a_level": 4,
        "a_effective": "2008-12-01",
        "b_level": 4,
        "b_effective": "2018-06-01",
    }
    assert adapter.main(payload)["verdict"] == 3
```

Run:

```bash
python -m pytest -o addopts="" tests/test_adapter.py -q
```

Expected: 前四个新测试因 `AttributeError: _extract_conflict_flag` 或结果不符 FAIL。

- [ ] **Step 2: 在 `scripts/build_adapter.py` 的 `WRAPPER` 中加入解析函数并改 `main`**

在 `_trace_to_json` 之后、`_adapt_args` 之前插入：

```python
def _extract_conflict_flag(text):
    \"\"\"从 LLM 输出里提取最后一个 "has_conflict": 0/1；找不到返回 None。\"\"\"
    if not isinstance(text, str):
        return None
    key = '"has_conflict"'
    found = None
    index = text.find(key)
    while index != -1:
        pos = index + len(key)
        length = len(text)
        while pos < length and text[pos] in _JSON_WS:
            pos += 1
        if pos < length and text[pos] == ":":
            pos += 1
            while pos < length and (text[pos] in _JSON_WS or text[pos] == '"'):
                pos += 1
            if pos < length and (text[pos] == "0" or text[pos] == "1"):
                end = pos + 1
                if end >= length or text[end] < "0" or text[end] > "9":
                    found = int(text[pos])
        index = text.find(key, index + 1)
    return found


def _resolve_has_conflict(args, adapted):
    \"\"\"显式 has_conflict 优先；无效时从 LLM 文本兜底提取。\"\"\"
    if not isinstance(args, dict):
        return adapted
    explicit = adapted.get("has_conflict")
    if normalize_conflict_flag(explicit) is not None:
        return adapted
    for source in ("input", "raw_output", "query"):
        candidate = _extract_conflict_flag(args.get(source))
        if candidate is not None:
            adapted = dict(adapted)
            adapted["has_conflict"] = candidate
            return adapted
    return adapted
```

把 `main` 替换为：

```python
def main(args: dict) -> dict:
    adapted = _adapt_args(args)
    adapted = _resolve_has_conflict(args, adapted)
    result = arbitrate(adapted)
    return {
        "verdict": int(result["verdict"]),
        "reason": result["reason"],
        "rule_id": result["rule_id"],
        "trace_json": _trace_to_json(result["trace"]),
    }
```

- [ ] **Step 3: 重新生成并跑适配器测试**

Run:

```bash
python scripts/build_adapter.py
python -m pytest -o addopts="" tests/test_adapter.py -q
python3.9 scripts/check_adapter_py39.py
```

Expected: 全 PASS；3.9 对拍 `failures: []`（注意：`check_adapter_py39.py` 只传嵌套/扁平结构，不经过 LLM 文本路径，结果不变）。

- [ ] **Step 4: 创建 LLM 提示词文件**

`integrations/agentarts/llm_conflict_prompt.txt` 内容：

```text
你是规程冲突检测器。用户会给出两条规程条款的原文或摘要。你只回答一件事：这两条条款是否对同一事项给出了互相冲突的要求。
只输出一行 JSON，不要输出解释、Markdown 或代码围栏：
{"has_conflict": 0}
或
{"has_conflict": 1}
判定为冲突（1）时，两条条款必须针对同一事项，且要求不能同时满足。
判定为不冲突（0）时，包括：两条条款针对不同事项、要求一致、或其中一条明显不适用。
不要判断哪条优先，不要输出理由。
```

- [ ] **Step 5: 写工作流补丁失败测试**

创建 `tests/test_workflow_patch.py`：

```python
# -*- coding: utf-8 -*-
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATCH_PATH = ROOT / "scripts" / "patch_agentarts_workflow.py"
TEST_WORKFLOW = ROOT / "integrations" / "agentarts" / "workflow_TEST_fixed_20261104.jsonl"
LLM_WORKFLOW = ROOT / "integrations" / "agentarts" / "workflow_E2E_llm_20261105.jsonl"


def _load_patch_module():
    spec = importlib.util.spec_from_file_location("patch_under_test", str(PATCH_PATH))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_workflow(path):
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    resources = [json.loads(line) for line in lines]
    workflow = next(item for item in resources if item.get("resource_type") == "workflow")
    return resources, workflow


def _code_node(workflow):
    return next(node for node in workflow["dsl"]["nodes"] if node["type"] == "Code")


def test_test_mode_declares_four_outputs_and_keeps_memory_flag():
    patcher = _load_patch_module()
    _resources, workflow = _load_workflow(TEST_WORKFLOW)
    patcher.patch_workflow(workflow, adapter_text="# code", llm_prompt="PROMPT", mode="test")
    code = _code_node(workflow)
    assert [item["name"] for item in code["outputs"]] == ["verdict", "reason", "rule_id", "trace_json"]
    inputs = {item["name"]: item for item in code["inputs"]}
    assert "has_conflict" in inputs
    assert inputs["input"]["value"]["content"]["ref_node_id"] == "node_start"
    llm = next(node for node in workflow["dsl"]["nodes"] if node["type"] == "LLM")
    assert llm["configs"]["system_prompt"] == "PROMPT"
    assert llm["configs"]["temperature"] == 0


def test_llm_mode_wires_llm_output_and_drops_manual_flag():
    patcher = _load_patch_module()
    _resources, workflow = _load_workflow(TEST_WORKFLOW)
    patcher.patch_workflow(workflow, adapter_text="# code", llm_prompt="PROMPT", mode="llm")
    code = _code_node(workflow)
    inputs = {item["name"]: item for item in code["inputs"]}
    memory_names = {entry["name"] for entry in workflow["dsl"]["configs"]["memory"]}
    assert "has_conflict" not in inputs
    assert "has_conflict" not in memory_names
    assert inputs["input"]["value"]["content"]["ref_node_id"] == "node_llm"
    assert inputs["input"]["value"]["content"]["ref_var_name"] == "raw_output"
    assert patcher.validate(workflow, "llm") is True


def test_committed_workflows_are_patched():
    patcher = _load_patch_module()
    for path, mode in ((TEST_WORKFLOW, "test"), (LLM_WORKFLOW, "llm")):
        _resources, workflow = _load_workflow(path)
        code = _code_node(workflow)
        assert [item["name"] for item in code["outputs"]] == ["verdict", "reason", "rule_id", "trace_json"]
        inputs = {item["name"] for item in code["inputs"]}
        memory_names = {entry["name"] for entry in workflow["dsl"]["configs"]["memory"]}
        if mode == "llm":
            assert "has_conflict" not in inputs
            assert "has_conflict" not in memory_names
        else:
            assert "has_conflict" in inputs
            assert "has_conflict" in memory_names
        patcher.validate(workflow, mode)
```

Run:

```bash
python -m pytest -o addopts="" tests/test_workflow_patch.py -q
```

Expected: FAIL（`patch_workflow` 还没有 `mode` 参数；`workflow_E2E_llm_20261105.jsonl` 不存在）。

- [ ] **Step 6: 修改 `scripts/patch_agentarts_workflow.py`**

在常量区加入：

```python
DEFAULT_LLM_PROMPT = (
    Path(__file__).resolve().parents[1]
    / "integrations"
    / "agentarts"
    / "llm_conflict_prompt.txt"
)
CODE_OUTPUTS = (
    ("verdict", "integer", "规则引擎结论"),
    ("reason", "string", "判定依据"),
    ("rule_id", "string", "命中的规则 ID"),
    ("trace_json", "string", "规则求值链（JSON 字符串）"),
)
```

在 `code_input` 之后加入：

```python
def code_output(name, type_name, description):
    return {
        "name": name,
        "type": type_name,
        "description": description,
        "required": True,
        "source": "user",
        "reflection": False,
        "value": {"default": "", "type": "generated", "hint": ""},
    }


def llm_input(node_id):
    return {
        "name": "input",
        "type": "string",
        "description": "LLM 冲突检测原始输出",
        "required": True,
        "source": "user",
        "reflection": False,
        "value": {
            "type": "ref",
            "content": {
                "ref_node_id": node_id,
                "ref_var_name": "raw_output",
                "source": "user",
            },
            "hint": "",
        },
    }
```

把 `patch_workflow` 替换为：

```python
def patch_workflow(workflow, adapter_text=None, llm_prompt=None, mode="test"):
    dsl = workflow["dsl"]

    # --- memory: drop broken objects, keep answer, upsert flat scalars ---
    skipped = ("has_conflict",) if mode == "llm" else ()
    dsl["configs"]["memory"] = [
        entry
        for entry in dsl["configs"]["memory"]
        if entry["name"] not in ("clause_a", "clause_b") + skipped
    ]
    by_name = {entry["name"]: entry for entry in dsl["configs"]["memory"]}
    for name, type_name, description, default, required in FLAT_SCALARS:
        if name in skipped:
            continue
        by_name[name] = memory_entry(name, type_name, description, default, required)
    order = ["answer"] + [row[0] for row in FLAT_SCALARS if row[0] not in skipped]
    dsl["configs"]["memory"] = [by_name[name] for name in order if name in by_name]

    # --- code node: inputs / outputs ---
    code_node = next(node for node in dsl["nodes"] if node["type"] == "Code")
    llm_node = next(node for node in dsl["nodes"] if node["type"] == "LLM")
    old_inputs = {item["name"]: item for item in code_node["inputs"]}
    inputs = []
    if mode == "llm":
        inputs.append(llm_input(llm_node["id"]))
    elif "input" in old_inputs:
        inputs.append(old_inputs["input"])
    for name, type_name, _description, _default, required in FLAT_SCALARS:
        if mode == "llm" and name == "has_conflict":
            continue
        inputs.append(code_input(name, type_name, required))
    code_node["inputs"] = inputs
    code_node["outputs"] = [code_output(*row) for row in CODE_OUTPUTS]
    if adapter_text is not None:
        code_node["configs"]["code"] = adapter_text

    # --- LLM: deterministic conflict detection prompt ---
    if llm_prompt is not None:
        llm_node["configs"]["system_prompt"] = llm_prompt
        llm_node["configs"]["temperature"] = 0
        llm_node["configs"]["enable_thinking"] = False

    # --- branch outputs: use engine reason, not hard-coded text ---
    for node in dsl["nodes"]:
        if node["type"] != "SetVariable":
            continue
        settings = node.get("configs", {}).get("settings", [])
        if settings:
            settings[0]["right"] = reason_ref()
            settings[0]["right"]["value"]["content"]["ref_node_id"] = code_node["id"]

    return workflow
```

把 `validate` 替换为：

```python
def validate(workflow, mode="test"):
    dsl = workflow["dsl"]
    node_ids = {node["id"] for node in dsl["nodes"]}
    memory_names = {entry["name"] for entry in dsl["configs"]["memory"]}

    def walk(value):
        if isinstance(value, dict):
            if value.get("type") == "ref":
                content = value.get("content", {})
                node_id = content.get("ref_node_id")
                var_name = content.get("ref_var_name", "")
                if node_id not in (None, "node_start"):
                    assert node_id in node_ids, "dangling ref node: %r" % node_id
                if var_name.startswith("memory."):
                    name = var_name.split(".", 1)[1]
                    assert name in memory_names, "dangling memory ref: %r" % var_name
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(dsl)
    code_node = next(node for node in dsl["nodes"] if node["type"] == "Code")
    assert [item["name"] for item in code_node["outputs"]] == [
        row[0] for row in CODE_OUTPUTS
    ]
    input_names = {item["name"] for item in code_node["inputs"]}
    input_ref = next(item for item in code_node["inputs"] if item["name"] == "input")
    if mode == "test":
        assert "has_conflict" in input_names
        assert input_ref["value"]["content"]["ref_node_id"] == "node_start"
    else:
        assert "has_conflict" not in input_names
        llm_node = next(node for node in dsl["nodes"] if node["type"] == "LLM")
        assert input_ref["value"]["content"]["ref_node_id"] == llm_node["id"]
        assert input_ref["value"]["content"]["ref_var_name"] == "raw_output"
        assert llm_node["configs"].get("system_prompt")
    return True
```

把 `main` 替换为：

```python
def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--adapter", default=None)
    parser.add_argument("--mode", choices=("test", "llm"), default="test")
    parser.add_argument("--llm-prompt", default=str(DEFAULT_LLM_PROMPT))
    args = parser.parse_args(argv)

    source = Path(args.input)
    lines = [line for line in source.read_text(encoding="utf-8").splitlines() if line.strip()]
    resources = [json.loads(line) for line in lines]
    workflow = next(item for item in resources if item.get("resource_type") == "workflow")

    adapter_text = None
    if args.adapter:
        adapter_text = Path(args.adapter).read_text(encoding="utf-8")
    llm_prompt = Path(args.llm_prompt).read_text(encoding="utf-8")

    patch_workflow(workflow, adapter_text, llm_prompt, args.mode)
    validate(workflow, args.mode)

    output = Path(args.output)
    output.write_text(
        "\n".join(json.dumps(item, ensure_ascii=False, separators=(",", ":")) for item in resources)
        + "\n",
        encoding="utf-8",
    )
    print("wrote %s" % output)
    print("mode:", args.mode)
    print("memory:", [entry["name"] for entry in workflow["dsl"]["configs"]["memory"]])
    print(
        "code inputs:",
        [item["name"] for item in next(n for n in workflow["dsl"]["nodes"] if n["type"] == "Code")["inputs"]],
    )
    print(
        "code outputs:",
        [item["name"] for item in next(n for n in workflow["dsl"]["nodes"] if n["type"] == "Code")["outputs"]],
    )
```

- [ ] **Step 7: 生成两个工作流变体**

Run:

```bash
cd D:/github/College_Competitions/arbiter
python scripts/build_adapter.py
python scripts/patch_agentarts_workflow.py \
  --input integrations/agentarts/workflow_TEST_fixed_20261104.jsonl \
  --output integrations/agentarts/workflow_TEST_fixed_20261104.jsonl \
  --adapter arbiter/agentarts_adapter.py \
  --mode test
python scripts/patch_agentarts_workflow.py \
  --input integrations/agentarts/workflow_TEST_fixed_20261104.jsonl \
  --output integrations/agentarts/workflow_E2E_llm_20261105.jsonl \
  --adapter arbiter/agentarts_adapter.py \
  --mode llm
```

Expected: 两次都打印 `wrote ...`；test 变体 code inputs 含 `has_conflict`；llm 变体不含，且 `input` 指向 `node_llm`。

- [ ] **Step 8: 跑工作流与适配器测试**

Run:

```bash
python -m pytest -o addopts="" tests/test_workflow_patch.py tests/test_adapter.py -q
python3.9 scripts/check_adapter_py39.py
```

Expected: 全 PASS；3.9 对拍 `failures: []`。

- [ ] **Step 9: Commit**

```bash
git add scripts/build_adapter.py arbiter/agentarts_adapter.py integrations/agentarts/llm_conflict_prompt.txt integrations/agentarts/workflow_TEST_fixed_20261104.jsonl integrations/agentarts/workflow_E2E_llm_20261105.jsonl scripts/patch_agentarts_workflow.py tests/test_adapter.py tests/test_workflow_patch.py
git commit -m "feat: wire LLM conflict flag and emit two AgentArts workflow variants"
```

---

### Task 3: 六例对拍脚本与证据表

**Files:**
- Create: `scripts/m2_cases.py`
- Create: `scripts/m2_crosscheck.py`
- Create: `tests/test_m2_crosscheck.py`
- Generate: `docs/m2-evidence.md`、`docs/m2-evidence.json`

**Interfaces:**
- Consumes: Task 1 的四字段 `main`；`arbiter.rules.arbitrate`。
- Produces:
  - `M2_CASES: list[dict]`，每项含 `name`、`payload`、`verdict`、`rule_id`、`reason_contains`。
  - `collect(base_url=None, adapter=None, timeout=10.0) -> list[dict]`，每行含 `engine` / `nested` / `flat` / `http` / `match`。
  - `render_markdown(rows) -> str`；CLI `--base-url`、`--out`、`--json-out`，全匹配 exit 0。

**Dependencies:** Task 1
**Touches:** `scripts/m2_cases.py`、`scripts/m2_crosscheck.py`、`tests/test_m2_crosscheck.py`、`docs/m2-evidence.md`、`docs/m2-evidence.json`

- [ ] **Step 1: 写失败测试**

创建 `tests/test_m2_crosscheck.py`：

```python
# -*- coding: utf-8 -*-
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "scripts" / "m2_crosscheck.py"


def _load():
    spec = importlib.util.spec_from_file_location("m2_crosscheck_under_test", str(MODULE_PATH))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_six_cases_cover_required_rules():
    module = _load()
    assert [case["rule_id"] for case in module.M2_CASES] == [
        "R2",
        "R4",
        "R2/R4",
        "R0",
        "R0b",
        "R3",
    ]


def test_collect_matches_all_cases_locally():
    module = _load()
    rows = module.collect()
    assert len(rows) == 6
    assert [row["match"] for row in rows] == [True] * 6


def test_collect_flags_http_mismatch(monkeypatch):
    module = _load()

    def fake_post(base_url, payload, timeout=10.0):
        return {"verdict": 99, "rule_id": "R0", "reason": "wrong", "trace": []}

    monkeypatch.setattr(module, "_post_json", fake_post)
    rows = module.collect(base_url="http://stub")
    assert all(not row["match"] for row in rows)


def test_render_markdown_lists_all_rows():
    module = _load()
    text = module.render_markdown(module.collect())
    assert "R2/R4" in text
    assert "规则冲突" in text
    assert text.count("| 1 |") == 1


def test_main_writes_outputs(tmp_path):
    module = _load()
    md = tmp_path / "m2-evidence.md"
    js = tmp_path / "m2-evidence.json"
    code = module.main(["--out", str(md), "--json-out", str(js)])
    assert code == 0
    assert len(json.loads(js.read_text(encoding="utf-8"))) == 6
    assert "M2 六例对拍证据" in md.read_text(encoding="utf-8")
```

Run:

```bash
python -m pytest -o addopts="" tests/test_m2_crosscheck.py -q
```

Expected: FAIL（模块不存在）。

- [ ] **Step 2: 创建 `scripts/m2_cases.py`**

```python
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
```

- [ ] **Step 3: 创建 `scripts/m2_crosscheck.py`**

```python
# -*- coding: utf-8 -*-
"""M2 六例对拍：引擎 / 适配器（嵌套+扁平）/ 可选 HTTP，并写证据表。"""

import argparse
import importlib.util
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from arbiter.rules import arbitrate  # noqa: E402
from m2_cases import M2_CASES  # noqa: E402

ADAPTER_PATH = ROOT / "arbiter" / "agentarts_adapter.py"


def load_adapter():
    spec = importlib.util.spec_from_file_location("m2_crosscheck_adapter", str(ADAPTER_PATH))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def to_flat(payload):
    if not isinstance(payload, dict):
        return payload
    flat = {"has_conflict": payload.get("has_conflict")}
    for side in ("a", "b"):
        clause = payload.get("clause_" + side)
        if isinstance(clause, dict):
            if "level" in clause:
                flat[side + "_level"] = clause["level"]
            if "effective_date" in clause:
                flat[side + "_effective"] = clause["effective_date"]
            if "scope" in clause:
                flat[side + "_scope"] = clause["scope"]
    return flat


def _post_json(base_url, payload, timeout=10.0):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        base_url.rstrip("/") + "/arbitrate",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _matches(case, result):
    return (
        result.get("verdict") == case["verdict"]
        and result.get("rule_id") == case["rule_id"]
        and case["reason_contains"] in str(result.get("reason", ""))
    )


def collect(base_url=None, adapter=None, timeout=10.0):
    adapter = adapter or load_adapter()
    rows = []
    for case in M2_CASES:
        engine = arbitrate(case["payload"])
        nested = adapter.main(case["payload"])
        flat = adapter.main(to_flat(case["payload"]))
        http = _post_json(base_url, case["payload"], timeout) if base_url else None
        results = [engine, nested, flat]
        if http is not None:
            results.append(http)
        rows.append(
            {
                "name": case["name"],
                "expected": {"verdict": case["verdict"], "rule_id": case["rule_id"]},
                "engine": engine,
                "nested": nested,
                "flat": flat,
                "http": http,
                "match": all(_matches(case, result) for result in results),
            }
        )
    return rows


def render_markdown(rows):
    lines = [
        "# M2 六例对拍证据",
        "",
        "> 由 `scripts/m2_crosscheck.py` 生成；`--base-url` 为空时 HTTP 列为「未测」。",
        "",
        "| # | 用例 | 期望（verdict / rule） | 引擎 | 适配器·嵌套 | 适配器·扁平 | HTTP | 结论 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for index, row in enumerate(rows, 1):
        http_verdict = row["http"]["verdict"] if row["http"] else "未测"
        lines.append(
            "| %d | %s | %s / %s | %s | %s | %s | %s | %s |"
            % (
                index,
                row["name"],
                row["expected"]["verdict"],
                row["expected"]["rule_id"],
                row["engine"]["verdict"],
                row["nested"]["verdict"],
                row["flat"]["verdict"],
                http_verdict,
                "✅" if row["match"] else "❌",
            )
        )
    lines.extend(["", "## 判定依据（引擎 reason 与 trace）", ""])
    for row in rows:
        trace = " → ".join(entry["rule"] for entry in row["engine"]["trace"])
        lines.append(
            "- **%s**：`%s`；rule=`%s`；reason=%s"
            % (
                row["name"],
                trace,
                row["engine"]["rule_id"],
                row["engine"]["reason"],
            )
        )
    lines.append("")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default=None)
    parser.add_argument("--timeout", type=float, default=10.0)
    parser.add_argument("--out", default=str(ROOT / "docs" / "m2-evidence.md"))
    parser.add_argument("--json-out", default=str(ROOT / "docs" / "m2-evidence.json"))
    args = parser.parse_args(argv)

    rows = collect(args.base_url, timeout=args.timeout)
    Path(args.out).write_text(render_markdown(rows), encoding="utf-8", newline="\n")
    Path(args.json_out).write_text(
        json.dumps(rows, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    failures = [row for row in rows if not row["match"]]
    print(json.dumps({"cases": len(rows), "failures": len(failures), "http": bool(args.base_url)}, ensure_ascii=True))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: 跑测试并生成证据表**

Run:

```bash
cd D:/github/College_Competitions/arbiter
python -m pytest -o addopts="" tests/test_m2_crosscheck.py -q
python scripts/m2_crosscheck.py
```

Expected: 测试全 PASS；脚本输出 `{"cases": 6, "failures": 0, "http": false}`；`docs/m2-evidence.md` 与 `docs/m2-evidence.json` 生成。

- [ ] **Step 5: Commit**

```bash
git add scripts/m2_cases.py scripts/m2_crosscheck.py tests/test_m2_crosscheck.py docs/m2-evidence.md docs/m2-evidence.json
git commit -m "test: add six-case M2 cross-check with evidence table"
```

---

### Task 4: HTTP 交付件——Dockerfile、部署手册、冒烟脚本（本轮 cpolar 路线）

**Files:**
- Create: `Dockerfile`
- Create: `scripts/smoke_http.py`
- Create: `tests/test_smoke_http.py`
- Create: `docs/m2-http-deployment.md`

**Interfaces:**
- Consumes: 现有 `arbiter.api:create_app`、`scripts/seed.py`、`scripts/m2_cases.py`。
- Produces:
  - `run_checks(fetch) -> list[dict]`，`fetch(method, path, body_bytes) -> (status, body_bytes)`；13 项检查。
  - `main(argv=None) -> int`；CLI `--base-url` 必填，失败 exit 1。
  - Docker 镜像启动时先 `scripts/seed.py` 再 `uvicorn`，监听 8000。

**Dependencies:** Task 3
**Touches:** `Dockerfile`、`scripts/smoke_http.py`、`tests/test_smoke_http.py`、`docs/m2-http-deployment.md`

- [ ] **Step 1: 写失败测试**

创建 `tests/test_smoke_http.py`：

```python
# -*- coding: utf-8 -*-
import importlib.util
from pathlib import Path

from fastapi.testclient import TestClient

from arbiter.api import create_app
from arbiter.db import create_session_factory
from arbiter.seed_data import seed

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "scripts" / "smoke_http.py"


def _load():
    spec = importlib.util.spec_from_file_location("smoke_http_under_test", str(MODULE_PATH))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _make_client(tmp_path):
    app = create_app("sqlite:///%s" % (tmp_path / "smoke.db").as_posix())
    session = create_session_factory(app.state.engine)()
    try:
        seed(session)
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


def test_all_smoke_checks_pass(tmp_path):
    smoke = _load()
    with _make_client(tmp_path) as client:
        checks = smoke.run_checks(_client_fetch(client))
    failed = [check for check in checks if not check["ok"]]
    assert failed == []
    assert len(checks) == 13


def test_smoke_detects_health_failure(tmp_path):
    smoke = _load()
    with _make_client(tmp_path) as client:
        base_fetch = _client_fetch(client)

        def fetch(method, path, body_bytes=None):
            if path == "/health":
                return 500, b"{}"
            return base_fetch(method, path, body_bytes)

        checks = smoke.run_checks(fetch)
    assert any(check["name"] == "health" and not check["ok"] for check in checks)


def test_smoke_detects_timeout_without_crashing(tmp_path):
    smoke = _load()
    with _make_client(tmp_path) as client:
        base_fetch = _client_fetch(client)

        def fetch(method, path, body_bytes=None):
            if path == "/arbitrate" and body_bytes and b"2008-12-01" in body_bytes:
                raise TimeoutError("timed out")
            return base_fetch(method, path, body_bytes)

        checks = smoke.run_checks(fetch)
    assert any(not check["ok"] and "R2" in check["name"] for check in checks)
```

Run:

```bash
python -m pytest -o addopts="" tests/test_smoke_http.py -q
```

Expected: FAIL（模块不存在）。

- [ ] **Step 2: 创建 `scripts/smoke_http.py`**

```python
# -*- coding: utf-8 -*-
"""真实 HTTP 冒烟：health / 六例 / 错误处理 / by-ids。"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from m2_cases import M2_CASES  # noqa: E402


def _make_fetch(base_url, timeout):
    def fetch(method, path, body_bytes=None):
        request = urllib.request.Request(
            base_url.rstrip("/") + path,
            data=body_bytes,
            headers={"Content-Type": "application/json"},
            method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read()

    return fetch


def _json_body(body_bytes):
    return json.loads(body_bytes.decode("utf-8"))


def _safe_fetch(fetch, method, path, body_bytes=None):
    try:
        return fetch(method, path, body_bytes)
    except Exception as error:
        return 0, json.dumps({"error": str(error)}, ensure_ascii=False).encode("utf-8")


def _case_check(fetch, case):
    payload = json.dumps(case["payload"], ensure_ascii=False).encode("utf-8")
    started = time.time()
    status, body = _safe_fetch(fetch, "POST", "/arbitrate", payload)
    elapsed_ms = round((time.time() - started) * 1000, 1)
    try:
        result = _json_body(body)
    except Exception:
        result = {}
    ok = (
        status == 200
        and result.get("verdict") == case["verdict"]
        and result.get("rule_id") == case["rule_id"]
        and case["reason_contains"] in str(result.get("reason", ""))
    )
    return {
        "name": "arbitrate:%s" % case["name"],
        "ok": ok,
        "detail": {
            "status": status,
            "verdict": result.get("verdict"),
            "rule_id": result.get("rule_id"),
            "reason": result.get("reason"),
            "ms": elapsed_ms,
        },
    }


def _by_ids_check(fetch, name, payload, verdict, rule_id):
    started = time.time()
    status, body = _safe_fetch(
        fetch,
        "POST",
        "/arbitrate/by-ids",
        json.dumps(payload, ensure_ascii=False).encode("utf-8"),
    )
    elapsed_ms = round((time.time() - started) * 1000, 1)
    try:
        result = _json_body(body)
    except Exception:
        result = {}
    ok = status == 200 and result.get("verdict") == verdict and result.get("rule_id") == rule_id
    return {
        "name": name,
        "ok": ok,
        "detail": {
            "status": status,
            "verdict": result.get("verdict"),
            "rule_id": result.get("rule_id"),
            "ms": elapsed_ms,
        },
    }


def run_checks(fetch):
    checks = []

    status, body = _safe_fetch(fetch, "GET", "/health", None)
    try:
        health = _json_body(body)
    except Exception:
        health = {}
    checks.append(
        {
            "name": "health",
            "ok": status == 200 and health.get("status") == "ok",
            "detail": {"status": status},
        }
    )

    for case in M2_CASES:
        checks.append(_case_check(fetch, case))

    status, body = _safe_fetch(fetch, "POST", "/arbitrate", b"{not json")
    try:
        result = _json_body(body)
    except Exception:
        result = {}
    checks.append(
        {
            "name": "malformed-json",
            "ok": status == 200 and result.get("verdict") == 0,
            "detail": {"status": status, "verdict": result.get("verdict")},
        }
    )

    status, body = _safe_fetch(fetch, "POST", "/arbitrate", b"")
    try:
        result = _json_body(body)
    except Exception:
        result = {}
    checks.append(
        {
            "name": "empty-body",
            "ok": status == 200 and result.get("verdict") == 0,
            "detail": {"status": status, "verdict": result.get("verdict")},
        }
    )

    checks.append(
        _by_ids_check(
            fetch,
            "by-ids:R2",
            {"has_conflict": 1, "clause_a_id": "demo-c1", "clause_b_id": "demo-c2"},
            2,
            "R2",
        )
    )
    checks.append(
        _by_ids_check(
            fetch,
            "by-ids:R4",
            {"has_conflict": 1, "clause_a_id": "demo-c10", "clause_b_id": "demo-c11"},
            1,
            "R4",
        )
    )
    checks.append(
        _by_ids_check(
            fetch,
            "by-ids:R2/R4",
            {"has_conflict": 1, "clause_a_id": "demo-c8", "clause_b_id": "demo-c9"},
            0,
            "R2/R4",
        )
    )
    checks.append(
        _by_ids_check(
            fetch,
            "by-ids:missing",
            {"has_conflict": 1, "clause_a_id": "demo-c1", "clause_b_id": "missing-id"},
            0,
            "R0b",
        )
    )
    return checks


def main(argv=None):
    parser = argparse.ArgumentParser()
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

- [ ] **Step 3: 跑冒烟测试**

Run:

```bash
python -m pytest -o addopts="" tests/test_smoke_http.py -q
```

Expected: 两个测试 PASS（13 项全过；health 失败被识别）。

- [ ] **Step 4: 创建 `Dockerfile`**

```dockerfile
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    ARBITER_DATABASE_URL=sqlite:////data/arbiter.db

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY arbiter ./arbiter
COPY scripts ./scripts

RUN mkdir -p /data
VOLUME ["/data"]
EXPOSE 8000

CMD ["sh", "-c", "python scripts/seed.py \"$ARBITER_DATABASE_URL\" && exec python -m uvicorn --factory arbiter.api:create_app --host 0.0.0.0 --port 8000"]
```

- [ ] **Step 5: 创建 `docs/m2-http-deployment.md`**

````markdown
# M2 HTTP 部署手册

> 本轮（M2 证据）走 **cpolar 内网穿透**；**ECS 是演示前的硬门槛**，不阻塞本轮出口。
> 所有地址必须是 AgentArts 云端能访问的公网地址；`127.0.0.1:8000` 它访问不到。

## 1. 本机起服务（Windows）

```bash
cd D:/github/College_Competitions/arbiter
python scripts/seed.py
python -m uvicorn --factory arbiter.api:create_app --host 127.0.0.1 --port 8000
```

另开一个窗口冒烟：

```bash
python scripts/smoke_http.py --base-url http://127.0.0.1:8000
```

期望：`checks: 13, passed: 13, failures: []`。

## 2. cpolar 内网穿透（本轮）

1. 安装并登录 cpolar（Windows 客户端）。
2. 执行 `cpolar http 8000`，记录形如 `https://xxxx.cpolar.top` 的公网地址。
3. 冒烟：`python scripts/smoke_http.py --base-url https://xxxx.cpolar.top`。
4. 若返回 HTML / 警告页而不是 JSON，冒烟会失败；换隧道或改用 ECS，**不要**把警告页当成功。

## 3. 华为云 ECS（演示前硬门槛）

1. 购买按量计费小规格 ECS（Ubuntu 22.04），绑定弹性公网 IP。
2. 安全组入方向放行 TCP 8000。
3. 安装 Docker，拉取/上传仓库后：

```bash
docker build -t arbiter:0.1.0 .
docker run -d --name arbiter -p 8000:8000 -v arbiter-data:/data arbiter:0.1.0
curl http://<EIP>:8000/health
```

4. 用 `scripts/smoke_http.py --base-url http://<EIP>:8000` 复跑 13 项。
5. 在 `docs/M2-delivery-report.md` 记录 ECS 复跑日期与结果。

## 4. AgentArts HTTP 节点配置

- Method：`POST`
- URL：`{base}/arbitrate`（inline）或 `{base}/arbitrate/by-ids`（从库取元数据）
- Header：`Content-Type: application/json`
- Body（inline）：`{"has_conflict": ..., "clause_a": {...}, "clause_b": {...}}`
- Body（by-ids）：`{"has_conflict": 1, "clause_a_id": "...", "clause_b_id": "..."}`
- 超时：10 秒；服务端本地耗时应在毫秒级。
- 解析：`verdict`、`reason`、`rule_id`、`trace`（trace 是数组；代码节点路线里对应 `trace_json` 字符串）。

## 5. 错误处理验收

| 场景 | 期望 |
|---|---|
| 非 200 | 工作流应显示错误，不得把错误当裁决 |
| 空响应 / 非 JSON | 同上 |
| 超时 | 记录并重试一次；仍失败转人工 |
| 非法 metadata | HTTP 200 + `verdict=0`（业务弃权） |
````

- [ ] **Step 6: Commit**

```bash
git add Dockerfile scripts/smoke_http.py tests/test_smoke_http.py docs/m2-http-deployment.md
git commit -m "feat: add HTTP deployment kit and live smoke checks"
```

---

### Task 5: Manual Gate——平台六例、LLM 端到端、HTTP 节点

> **本任务不派 implementer。** 由 controller 把操作单交给用户执行，回收结果并写入证据文件。

**Files:**
- Create: `docs/m2-platform-runbook.md`
- Create: `docs/evidence/m2/README.md`

**Interfaces:**
- Consumes: Task 2 的两个工作流、Task 3 的 `docs/m2-evidence.md`、Task 4 的 HTTP 服务。
- Produces: 用户回报的 6 例平台输出、1 条 LLM 端到端输出、HTTP 节点输出与截图路径。

**Dependencies:** Task 1、Task 2、Task 3、Task 4
**Touches:** `docs/m2-platform-runbook.md`、`docs/evidence/m2/README.md`

- [ ] **Step 1: 创建操作单**

`docs/m2-platform-runbook.md` 必须包含：

1. **MG-1（A 路线，确定性 6 例）**
   - 导入 `integrations/agentarts/workflow_TEST_fixed_20261104.jsonl`。
   - 确认代码节点输出四个参数：`verdict`(Integer)、`reason`(String)、`rule_id`(String)、`trace_json`(String)。
   - 逐条设置 7 个记忆变量（`has_conflict` / `a_level` / `a_effective` / `a_scope` / `b_level` / `b_effective` / `b_scope`），运行并记录：`verdict`、`answer`（应等于引擎 reason）、`rule_id`、`trace_json`。
   - 六条输入与期望从 `scripts/m2_cases.py` 抄（`payload` 里的字段就是记忆变量的值），结果对照 `docs/m2-evidence.md` 的表格。
   - 六条用例覆盖 verdict **0/1/2/3** 四种取值；逐条确认 `answer` 是引擎 reason，不是分支硬编码文案。当前 DSL 只有两个物理分支（`verdict > 0` / `verdict == 0`），**不要**为凑“四个分支”加硬编码；验收看的是四种取值的 reason 是否正确。
   - 每条截图存 `docs/evidence/m2/mg1-<case>.png`。
2. **MG-2（LLM 端到端，1 条）**
   - 导入 `integrations/agentarts/workflow_E2E_llm_20261105.jsonl`。
   - 只设置 6 个元数据记忆变量（不要设 `has_conflict`）：R2 的 `a_level=4`、`a_effective=2008-12-01`、`a_scope=通用`、`b_level=4`、`b_effective=2018-06-01`、`b_scope=通用`。
   - `开始.query` 填：`条款A：某国家标准条款，2008-12-01 生效，规定动火作业由车间主任审批。条款B：同层级国家标准条款，2018-06-01 生效，规定动火作业由安全总监审批。两条条款是否冲突？`
   - 记录：LLM 节点 `raw_output`（应含 `{"has_conflict": 1}`）、代码节点 `verdict=2`、`rule_id=R2`、`answer`。
   - 截图存 `docs/evidence/m2/mg2-llm-e2e.png`。
3. **MG-3（B 路线，HTTP 节点）**
   - 按 `docs/m2-http-deployment.md` 起本机服务 + cpolar，先跑 `scripts/smoke_http.py` 13/13。
   - 在工作流里探测 HTTP 节点是否可用；可用则配置 `POST {base}/arbitrate`，用 R2 用例跑一次，记录 `verdict` / `reason` / `trace`。
   - **3b（元数据来自库）**：再配一个 HTTP 节点调 `POST {base}/arbitrate/by-ids`，body `{"has_conflict": 1, "clause_a_id": "demo-c1", "clause_b_id": "demo-c2"}`；记录 `verdict=2` / `rule_id=R2` / `trace`。这一步证明元数据由服务端从规程库读出，**不是 LLM 编的**；A 路线做不到（沙箱零 IO），只能用记忆变量替身。
   - 不可用则记录平台限制原文与截图，A 路线仍可作为 M2 出口，B 路线转入 ECS 前硬门槛。
   - 截图存 `docs/evidence/m2/mg3-http-node.png`、`docs/evidence/m2/mg3b-by-ids.png`。
4. **MG-4（演示前 ECS 复跑）**
   - 本轮不阻塞；在验收记录里标为“未完成（演示前必须）”。
5. **回报格式**
   - 每条：`case | verdict | rule_id | reason | trace_rules | 截图文件名`
   - 任何一项与 `docs/m2-evidence.md` 不一致，停下报告，不得改期望值迁就平台。

`docs/evidence/m2/README.md` 写明截图命名与“证据必须来自真实运行”。

- [ ] **Step 2: 用户执行并回报**

Controller 把操作单发给用户，暂停流水线，等待回报。**不得代填、不得推测。**

- [ ] **Step 3: 回收证据**

把用户回报写回 `docs/m2-platform-runbook.md` 的实测列；缺项标“未执行”，不标通过。

- [ ] **Step 4: Commit**

```bash
git add docs/m2-platform-runbook.md docs/evidence/m2/
git commit -m "docs: add M2 platform runbook and manual-gate evidence slots"
```

---

### Task 6: M2 验收记录与状态收尾

**Files:**
- Create: `docs/M2-delivery-report.md`
- Modify: `docs/m2-status.md`
- Modify: `docs/m2-handoff.md`
- Modify: `README.md`

**Interfaces:**
- Consumes: Task 5 的实测结果；Task 3 的证据表；Task 4 的 HTTP 冒烟。
- Produces: M2 出口判定、A/B 路线决策、演示前遗留硬门槛、下一里程碑（M3）入口。

**Dependencies:** Task 5
**Touches:** `docs/M2-delivery-report.md`、`docs/m2-status.md`、`docs/m2-handoff.md`、`README.md`

- [ ] **Step 1: 写验收记录**

`docs/M2-delivery-report.md` 必须包含：

1. **M2 出口对照表**（`docs/m2-plan.md` §3 五条）：
   - 6 条代表用例平台输出 vs M1（引用 runbook 实测列与截图）。
   - reason 来自引擎的证据（代码节点输出 + `answer` 截图）。
   - 输入链路说明：query → LLM（has_conflict）→ 记忆变量/检索（metadata）→ 引擎。
   - 证据清单：`docs/m2-evidence.md`、`docs/m2-evidence.json`、`docs/evidence/m2/*`（含 MG-0 预检、MG-1 六例、MG-2 LLM 端到端、MG-3/3b HTTP）。
   - 路线决策：A 可用作 fallback；B 本轮 cpolar 证据 + ECS 演示前硬门槛。
   - **元数据来源必须写清**：A 路线是记忆变量替身（沙箱零 IO）；B 路线 by-ids 由服务端从规程库（种子库）读出，LLM 只提供 `has_conflict`。这是回应“AI 一键整理”质疑的关键句。
2. **未完成项**：ECS 复跑、HTTP 节点（若平台不支持）、真实规程入库（M3）。
3. **规则边界重申**：1–6 层级是近似；元数据不由 LLM 生成；R2/R4 冲突弃权。

- [ ] **Step 2: 更新状态与交接**

`docs/m2-status.md`：六条用例逐条标 ✅/❌/未执行，附证据路径；三个口子（用例覆盖、LLM 输入、HTTP 路线）逐条给结论。

`docs/m2-handoff.md`：写下一会话钩子——先读 `docs/M2-delivery-report.md`；M3 入口；ECS 硬门槛日期；`/SDD 开始 M3` 的启动语。

`README.md`：补 M2 运行方式（test / llm 两个工作流、`m2_crosscheck.py`、`smoke_http.py`、Docker）。

- [ ] **Step 3: 全量回归**

Run:

```bash
python -m pytest -o addopts="" -q
python3.9 scripts/check_adapter_py39.py
python scripts/build_adapter.py --check
```

Expected: 全 PASS；3.9 对拍 `failures: []`；`--check` `up to date`。

- [ ] **Step 4: Commit**

```bash
git add docs/M2-delivery-report.md docs/m2-status.md docs/m2-handoff.md README.md
git commit -m "docs: record M2 acceptance and next-session handoff"
```

---

## Self-Review Checkpoints（写完计划后 controller 自查）

1. **Spec 覆盖**：M2 出口 5 条 → Task 3/5/6；M2-B HTTP → Task 4/5 MG-3；M2-C LLM → Task 2/5 MG-2；trace/rule_id → Task 1；验收记录 → Task 6。
2. **占位符扫描**：除 Manual Gate 的“待用户实测”外，无 TBD/TODO/悬空函数。
3. **类型一致**：`main` 四字段、`patch_workflow` 的 `mode`、`M2_CASES` 的 `rule_id`、`run_checks` 的 13 项前后一致。
4. **Review Focus 对应测试**：LLM 解析 → Task 2；trace 转义 → Task 1；ref 悬空 → Task 2；HTTP 非 JSON → Task 4 + MG-3；空库 → Task 4；平台类型 → MG-1。
5. **逃逸舱**：见下。

## 逃逸舱（Escape Hatch）

- 若断言数字、测试顺序或平台字段名与实现不符 → 按实际修正并**在报告中写明偏差**，无需请示。
- **若需求自相矛盾或无法同时满足 → 停下报告，不许挑一半照做。**
- 平台 UI 操作、cpolar 隧道、ECS 采购属于 Manual Gate：实现者不得声称“已通过”，只能记录“未执行/用户回报结果”。
