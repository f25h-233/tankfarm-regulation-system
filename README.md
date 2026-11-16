# 储罐区规程治理系统（Tankfarm Regulation System）

面向**油气管网 / 储罐**现场的六层规程治理系统：

> 感知 → 规程 → **判定** → 派发 → 执行 → 回流

本仓库当前实现**第 3 层「判定」中的确定性效力仲裁引擎**（R1 层级 / R2 时间 / R4 特别法 + 弃权）：给定两条冲突条款的元数据，判定哪一条优先适用；判不了就明确弃权（`verdict=0`）转人工。第 4–6 层在后续里程碑；AgentArts 编排（M2）已完成，见 [`docs/M2-delivery-report.md`](docs/M2-delivery-report.md)。

> **首期 demo 切片 = M1（引擎）+ M2（AgentArts 编排）+ M3（3 份标准 + 7 组冲突）。**
> M1 单独只是引擎层，不是完整 demo；真实规程数据在 M3 入库。

## 为什么是油气

油气管网和储罐现场同时生效着四套规程：国家法规、行业标准、企业制度、本厂作业票细则。它们经常对同一个动作写得不一样（层级冲突、时差冲突、范围冲突、人事冲突），一线只能凭老师傅经验挑一条。挑对了叫经验，挑错了叫责任事故。

这个仓库不做「文档结构化」「知识库问答」「智能巡检」这些行业标配；它只做那件没人接的事：**两条同时有效的规程打架时，哪条优先**——以及判不了时明确交回给人。

## 六层与本仓库的位置

| 层 | 内容 | 本仓库 |
|---|---|---|
| 1 感知 | 传感器参数接入、异常触发 | 不在本仓库 |
| 2 规程 | 文档 / SOP / 录音拆原子条款 + 元数据 | 只定义元数据表结构（`documents` / `clauses`） |
| **3 判定** | **冲突检测 + 效力仲裁 + 弃权** | **本仓库主体**：接收 `has_conflict`，做确定性仲裁 |
| 4 派发 | 位置 + 职能 + 片区寻址 | 后续里程碑 |
| 5 执行 | 工单 + 操作建议 + 引用条款 | 后续里程碑 |
| 6 回流 | 回执进案例库 | 后续里程碑 |

第 3 层的结论如何向下游传导，见 [`docs/system-context.md`](docs/system-context.md)。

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

M3 真数据变体（演示库与种子库分离）：

```bash
python scripts/import_m3.py --reset sqlite:///./m3.db
ARBITER_DATABASE_URL=sqlite:///./m3.db python -m uvicorn --factory arbiter.api:create_app --host 127.0.0.1 --port 8000
```

## 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/health` | `{"status":"ok","version":"0.1.0"}` |
| POST | `/arbitrate` | 内联两条条款元数据，返回裁决 |
| POST | `/arbitrate/by-ids` | 传 `clause_a_id` / `clause_b_id`，服务端查库后走同一套规则 |
| GET | `/clauses/{id}` | 条款全字段；不存在 404 |
| POST | `/clauses` | 录入条款；可带 `document_id` 或嵌套 `document`；返回 `{"id": ...}` |

仲裁接口**永远返回 HTTP 200**：弃权是业务结论，不是 HTTP 错误。

响应固定五字段：`verdict`（0 弃权 / 1 A 优先 / 2 B 优先 / 3 无冲突）、`winner`（`null`/`"a"`/`"b"`）、`rule_id`、`reason`、`trace`。`rule_id` 可能是 `R2+R4`（新法与特别法一致）或 `R2/R4`（两者结论相反，弃权）。

## 规则（严格短路）

| 规则 | 条件 | 结果 |
|---|---|---|
| R0 | `has_conflict == 0` | `verdict=3` |
| R0b | 层级缺失/非整数/越界，或日期缺失/不可解析，或条款整体缺失 | `verdict=0` |
| R1 | `level_a < level_b` / `level_b < level_a` | A / B 优先 |
| R2 | 同层级，日期不同 | 生效更晚者优先 |
| R4 | 同层级，两侧 `scope` 都可用，且一方范围是另一方的真超集 | 范围更具体者优先 |
| R3 | 以上均不命中 | `verdict=0`，转人工 |

> **三条确定性规则 + 弃权**：R1 层级、R2 时间、R4 特别法。R4 只在两侧 `scope` 都可用时参与；如果 R4 与 R2 指向不同一方，说明「特别法 vs 新法」本身存在规则冲突，引擎**弃权转人工**（`rule_id="R2/R4"`），不替立法者猜优先顺序。两者一致时 `rule_id="R2+R4"`。R4 未参与（scope 缺失/非法）时，trace 里不会出现 R4。

效力层级按 1–6 单调近似：法律 1、行政法规 2、部门规章 3、国家标准 4、行业标准 5、企业规程 6。**这是刻意简化**，答辩材料必须说明；真实《立法法》体系里地方性法规与部门规章同位阶、标准强制力取决于强制性/推荐性。

### 油气场景示意（非真实条文）

> 储罐区动火作业：国家标准（level 4）要求由车间主任审批；企业制度（level 6）要求由安全总监审批。两条同日生效 → R1 层级优先，国家标准胜。若两条同层级、同日期 → R3 弃权，转安全总监人工裁决。
>
> 同级情形：一条 `scope` 为「石油化工,动火作业」但更旧，另一条 `scope` 为「通用」但更新 → R2 指向新法、R4 指向特别法，二者相反 → 弃权（`R2/R4`），转人工；如果特别法同时也更新，则 `R2+R4` 共同支撑同一结论。

## 数据

`documents` 存规程文档，`clauses` 存条款。条款的 `level` / `effective_date` 为空时继承文档；非空时**覆盖**文档级（局部修订场景）。`doc_type → level` 映射在 `arbiter/resolution.py`。

`scope` 是逗号分隔的适用范围标签（中英文逗号均可），例如 `石油化工,动火作业`；`通用` 或 `*` 表示通用范围。R4 用「标签集合真超集」判定更具体的一方；任一侧缺失/非法时不参与 R4 求值。标签应在规程入库时归一化，引擎不做同义词匹配。

演示数据（`arbiter/seed_data.py`）全部标注“M1 种子数据，非真实规程”，只用于跑通机制。M3 再换真实规程（3 份标准 + 7 组冲突）。

M3 真数据在 `docs/m3-*.csv`（3 份标准 / 12 条款 / 7 对冲突），导入命令 `python scripts/import_m3.py --reset sqlite:///./m3.db`；演示库与种子库分离（`m3.db` vs `arbiter.db`）仅本地成立——Docker 部署下 demo / m3 共用 `/data/arbiter.db`，回滚必须清卷，详见 [`docs/m3-ecs-deployment.md`](docs/m3-ecs-deployment.md)。对拍证据见 `docs/m3-evidence.md`，证据包见 `docs/evidence/m3/`。

## AgentArts 适配器

`arbiter/agentarts_adapter.py` 是**生成物**，由 `scripts/build_adapter.py` 从 `arbiter/rules.py` 拼接而来：

```bash
python scripts/build_adapter.py          # 重新生成
python scripts/build_adapter.py --check  # 校验生成物是否最新
```

生成物单文件、只用标准库、Python 3.9 语法。整个文件粘进 AgentArts「代码」节点的代码区；入口 `main(args: dict) -> dict` **同时接受两种入参形状**：

```python
# 嵌套（与 POST /arbitrate 同构）
{"has_conflict": 1,
 "clause_a": {"level": 4, "effective_date": "2008-12-01"},
 "clause_b": {"level": 4, "effective_date": "2018-06-01"}}

# 扁平（AgentArts 测试工作流 §4.1 的形状）
{"has_conflict": 1,
 "a_level": 4, "a_effective": "2008-12-01", "a_scope": "通用",
 "b_level": 4, "b_effective": "2018-06-01", "b_scope": "石油化工,动火作业"}
```

嵌套字段优先；扁平参数只补缺失字段。`scope` 对应扁平参数 `a_scope` / `b_scope`。两种形状有参数化对拍测试。

在 AgentArts 侧把输出参数 `verdict` 声明为 **Integer**、`reason` / `rule_id` / `trace_json` 声明为 String，并把名字与 `main` 返回的 key 保持逐字一致。

用真实 3.9 解释器对拍（嵌套 + 扁平两种形状）：

```bash
python3.9 scripts/check_adapter_py39.py
```

## M2：AgentArts 对接

M2 已完成（223 passed）。平台截图证据在 `docs/evidence/m2/`，验收报告见 [`docs/M2-delivery-report.md`](docs/M2-delivery-report.md)。

| 文件 | 用途 |
|---|---|
| `integrations/agentarts/workflow_MG1_*.jsonl`（六版） | A 路线六例；记忆变量已预填，answer 自带 `verdict / rule_id / reason / trace` |
| `integrations/agentarts/workflow_E2E_llm_20261105.jsonl` | LLM 端到端；LLM 只输出 `has_conflict` |
| `integrations/agentarts/workflow_HTTP_by_ids_20261107.jsonl` | B 路线证据版；answer = 原始 JSON |
| `integrations/agentarts/workflow_HTTP_by_ids_fmt_20261107.jsonl` | B 路线演示版；answer = 中文结论 |
| `integrations/agentarts/workflow_HTTP_by_ids_ecs_20261107.jsonl` | B 路线 ECS 地址版（已跑通） |
| `integrations/agentarts/workflow_HTTP_by_ids_ecs_r2r4_20261109.jsonl` | ECS R2/R4 弃权演示版（待导入验证） |
| `integrations/agentarts/workflow_HTTP_by_ids_ecs_r4_20261109.jsonl` | ECS R4 特别法演示版（待导入验证） |
| `docs/m2-platform-runbook.md` | 平台 Manual Gate 操作单 + 实测记录 |
| `docs/m2-http-deployment.md` / `docs/m2-ecs-deployment.md` | cpolar/pinggy 临时隧道 / **ECS 完整部署操作单** |
| `docs/ecs-ssh-green-channel.md` | Windows Git Bash 用 `.pem` 登录 ECS 的最短路径 + 报错对照 |

生成与验证：

```bash
# 六版 MG-1（记忆变量预填 + 调试输出）
python scripts/build_mg1_workflows.py \
  --input integrations/agentarts/workflow_TEST_fixed_20261104.jsonl \
  --out-dir integrations/agentarts

# HTTP 工作流（换域名后重跑；--format 生成中文结论版）
python scripts/build_http_workflow.py \
  --input integrations/agentarts/workflow_TEST_20261107154823.jsonl \
  --output integrations/agentarts/workflow_HTTP_by_ids_fmt_20261107.jsonl \
  --endpoint http://<host>:8000 --format

# 13 项真实 HTTP 冒烟
python scripts/smoke_http.py --base-url http://<host>:8000
```

## 测试

```bash
python -m pytest -q
```

- `tests/test_rules.py`：spec §9 十例 + R4 案例 + 边界输入 + trace/reason 契约
- `tests/test_engine_purity.py`：引擎零 import、调用期无 IO
- `tests/test_persistence.py`：条款级覆盖/文档级继承、scope 透传、seed 幂等
- `tests/test_api.py`：五个端点、非法 body 仍 200、by-ids 与 inline 同源、R4 冲突弃权
- `tests/test_adapter.py`：生成物最新、3.9 语法、仅标准库、40 例 × 嵌套/扁平双形状对拍
- `tests/test_workflow_patch.py`：test / llm 两个工作流变体的 memory/input/output/ref 检查
- `tests/test_m2_crosscheck.py`：六例引擎/适配器/HTTP 对拍
- `tests/test_smoke_http.py`：13 项冒烟（含超时 / 空库 / 警告页）
- `tests/test_http_workflow.py`：HTTP raw / formatted 工作流生成器
- `tests/test_mg1_workflows.py`：六版 MG-1 工作流生成器与引擎对拍

## 里程碑

| 里程碑 | 内容 | 状态 |
|---|---|---|
| M1 | 引擎 + 数据模型 + API + 测试 + 适配器；R1/R2/R4 | ✅ 完成（148 项测试；40 例 × 2 入参形状；含 R4/R2 冲突弃权） |
| M2 | AgentArts 对接：代码节点 / LLM 端到端 / HTTP 节点 | ✅ 完成（223 项测试；六例 + LLM + HTTP inline/by-ids；ECS 已部署 13/13） |
| M3 | 真实规程入库（3 份标准 + 7 组冲突 + 对拍证据） | ✅ 数据侧完成（ECS 切换见 docs/m3-ecs-deployment.md） |
| M4+ | 派发 / 执行 / 回流（第 4–6 层） | 待做 |

## M1 边界

- 不做冲突检测（`has_conflict` 由上层 LLM 给出）
- 不做寻址引擎（位置 + 职能 + 片区）
- 不做工单/回执/案例库回流
- 无前端、无认证、无多租户
- SQLite + SQLAlchemy；换 Postgres 只改连接串
- 元数据由规程入库时的形式化产物给出，不由 LLM 生成

## 领域对齐审计

M1 spec 与「油气系统」大饼的对齐审计（含 D1–D6 发现与处置）见 [`docs/domain-alignment.md`](docs/domain-alignment.md)。
