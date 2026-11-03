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
