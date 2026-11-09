# M2 交付报告 — AgentArts 对接

> 状态：**M2 完成（2026-11-09，含 ECS 部署）**
> 范围：`docs/m2-plan.md`；引擎 spec：`../../specs/arbitration-engine.md` §10
> 代码 HEAD：`fe98ab5`（六版 MG-1 工作流）；本文档的 docs 提交紧随其后
> 验收：六例 A 路线 + LLM 端到端 + HTTP inline/by-ids 全部通过；**223 passed**

## 1. 交付内容

| 文件/目录 | 作用 |
|---|---|
| `arbiter/agentarts_adapter.py` | 生成物：零 import、Python 3.9；输出 `verdict / reason / rule_id / trace_json`；从 LLM 文本提取 `has_conflict`（完整 token 判定，`0.5` / `1e3` / `10` 一律拒绝） |
| `scripts/build_adapter.py` | 适配器唯一生成器 |
| `scripts/patch_agentarts_workflow.py` | 生成 test / llm 两个 AgentArts 工作流变体，补 4 个输出参数 |
| `scripts/build_http_workflow.py` | 从导出的 HTTP 节点生成 raw / formatted 两个 HTTP 工作流 |
| `scripts/build_mg1_workflows.py` | 生成六版 MG-1 工作流（记忆变量预填 + 调试输出） |
| `scripts/m2_crosscheck.py` | 六例对拍：引擎 / 适配器嵌套 / 扁平 / 可选 HTTP |
| `scripts/smoke_http.py` | 真实 HTTP 冒烟 13 项（health / 六例 / 错误处理 / by-ids） |
| `Dockerfile` | 容器化 FastAPI（先 seed 再 uvicorn） |
| `docs/m2-http-deployment.md` | cpolar/pinggy/ECS 部署手册 |
| `docs/m2-platform-runbook.md` | 平台 Manual Gate 操作单 + 实测记录 |
| `integrations/agentarts/workflow_TEST_fixed_20261104.jsonl` | A 路线确定性六例 |
| `integrations/agentarts/workflow_E2E_llm_20261105.jsonl` | LLM 端到端（LLM 只输出 has_conflict） |
| `integrations/agentarts/workflow_MG1_*.jsonl`（六版） | 六例各一版，记忆变量预填 + 调试输出 |
| `integrations/agentarts/workflow_HTTP_by_ids_20261107.jsonl` | B 路线证据版（原始 JSON） |
| `integrations/agentarts/workflow_HTTP_by_ids_fmt_20261107.jsonl` | B 路线演示版（中文结论） |
| `integrations/agentarts/workflow_HTTP_by_ids_ecs_20261107.jsonl` | B 路线 ECS 地址版（已导入跑通） |
| `integrations/agentarts/workflow_HTTP_by_ids_ecs_r2r4_20261109.jsonl` | R2/R4 弃权演示版（已生成，待平台导入） |
| `integrations/agentarts/workflow_HTTP_by_ids_ecs_r4_20261109.jsonl` | R4 特别法演示版（已生成，待平台导入） |
| `docs/evidence/m2/` | 平台截图证据 |
| `docs/m2-evidence.md` / `.json` | 本地对拍证据 |

## 2. M2 出口标准对照

| # | `docs/m2-plan.md` §3 标准 | 结果 | 证据 |
|---|---|---|---|
| 1 | 6 条代表用例工作流输出与 M1 一致 | ✅ R2=2/R2、R4=1/R4、R2/R4=0/R2/R4、R0=3/R0、R0b=0/R0b、R3=0/R3 | `docs/evidence/m2/mg1-*.png` |
| 2 | reason 来自引擎，不是硬编码文案 | ✅ 六条 answer 显示引擎 reason；代码节点输出 `rule_id` / `trace_json` | `mg1-*.png`；`task-1`/`task-2` 测试 |
| 3 | 输入链路可解释：query/条款 → 冲突检测 → 元数据 → 引擎 | ✅ LLM 只输出 `has_conflict`（MG-2）；A 路线元数据为记忆变量替身；B 路线 by-ids 由服务端从种子库读元数据，LLM 不编元数据 | `mg2-llm-e2e.png`；`mg3b-by-ids.png` |
| 4 | 证据落盘（截图、日志、对拍表） | ✅ | `docs/evidence/m2/`；`docs/m2-evidence.md/json`；runbook 实测记录 |
| 5 | 路线决策记录：A 还是 B；若选 A，写清 B 的计划和时间点 | ✅ A 作为确定性 fallback；B 已跑通（临时隧道）；演示用 formatted 版；**ECS 为演示前硬门槛** | 本文 §4/§6 |

## 3. 六例实测（MG-1，A 路线）

| # | 用例 | 记忆变量（has_conflict / a / b） | 实测 verdict | 实测 rule_id | 实测 reason | 截图 |
|---|---|---|---|---|---|---|
| 1 | R2 新法优先 | 1 / 4·2008-12-01·通用 / 4·2018-06-01·通用 | **2** | R2 | 同层级，新法优于旧法：B 生效更晚（2018-06-01 > 2008-12-01） | `mg1-r2.png` |
| 2 | R4 特别法 | 1 / 4·2018-01-01·石油化工,动火作业 / 4·2018-01-01·通用 | **1** | R4 | 特别法优于一般法：A 的适用范围（石油化工,动火作业）包含 B（通用） | `mg1-r4.png` |
| 3 | R2/R4 冲突 | 1 / 4·2015-01-01·石油化工,动火作业 / 4·2018-01-01·通用 | **0** | R2/R4 | 规则冲突：特别法指向 A，新法指向 B，现行法未规定二者优先顺序，转人工 | `mg1-r2r4.png` |
| 4 | R0 无冲突 | 0 / 4·2018-01-01·通用 / 4·2008-01-01·通用 | **3** | R0 | 无冲突，不触发仲裁（has_conflict=0） | `mg1-r0.png` |
| 5 | R0b 元数据坏 | 1 / 99·2018-01-01·通用 / 4·2018-01-01·通用 | **0** | R0b | 元数据不可用，无法仲裁：clause_a.level 不可用（99），应为 1-6 的整数 | `mg1-r0b.png` |
| 6 | R3 规则用尽 | 1 / 4·2018-01-01·通用 / 4·2018-01-01·通用 | **0** | R3 | 规则用尽：层级相同且生效日期相同，无法判定，转人工 | `mg1-r3.png` |

六条覆盖 verdict 0/1/2/3 四种取值；均为平台真实运行截图，非本地模拟。

### MG-4 ECS 实测（2026-11-09）

- 华为云 ECS，EIP `1.95.183.6`；容器 `arbiter:0.1.0` 运行中。
- Windows 侧 `curl http://1.95.183.6:8000/health` → ok；`smoke_http.py` → **13/13，failures []**。
- AgentArts HTTP 工作流 `TEST_HTTP_by_ids_fmt`（`workflow_HTTP_by_ids_ecs_20261107.jsonl`）用 ECS 地址跑通；End answer = `B 优先（规则 R2）：同层级，新法优于旧法：B 生效更晚（2018-06-01 > 2008-12-01）`。
- 证据：`docs/evidence/m2/mg4-ecs-smoke.png`、`mg4-ecs-http.png`。

## 4. 两条路线与输入链路

### A. 代码节点（确定性 fallback）

```
Start → 代码（仲裁适配器）→ 调试输出 → 判断 → 变量赋值/聚合 → End
```

- 代码节点 = `arbiter/agentarts_adapter.py`，零 import；四输出 `verdict/reason/rule_id/trace_json`。
- 六版 MG-1 工作流已预填记忆变量，answer 自带 `verdict / rule_id / reason / trace`。
- 元数据来源：记忆变量（替身）；沙箱零 IO，代码节点不可能查库。

### B. HTTP 节点（“平台是宿主，领域服务在自己系统”）

```
Start → HTTP请求(/arbitrate/by-ids) → [格式化 Code] → 变量赋值/聚合 → End
```

- 证据版 End answer = 原始 JSON（含 `verdict` / `rule_id` / `trace`）。
- 演示版 End answer = `B 优先（规则 R2）：同层级，新法优于旧法：B 生效更晚（2018-06-01 > 2008-12-01）`。
- 元数据来源：服务端按 `clause_a_id` / `clause_b_id` 从规程库（M1 种子库）读出；**LLM 不参与元数据生成**。
- 实际跑通使用临时 pinggy 隧道（60 分钟）；域名过期后需用 `scripts/build_http_workflow.py --endpoint <新地址>` 重新生成。

### LLM 端到端（MG-2）

```
Start → 大模型（只输出 has_conflict）→ 代码（仲裁）→ 变量赋值/聚合 → End
```

- 提示词：`integrations/agentarts/llm_conflict_prompt.txt`；只回答是否冲突，不回答谁优先。
- 实测：query 含两条条款文本，`raw_output` 含 `{"has_conflict": 1}`，最终 answer 为 R2 reason。

## 5. 测试与审查记录

- 全量：**223 passed**（无 skip/xfail）。
- Python 3.9 真实解释器：适配器 40 例 × 嵌套/扁平双形状 `failures: []`；`build_adapter.py --check` up to date。
- 任务级审查：T1 / T2 / T3 / T4 均 Spec ✅ + Quality Approved，无 Critical/Important。
- 最终全分支 opus review：**Fix first**（1 Important：`_extract_conflict_flag` 把 `0.5` / `1e3` 当 0/1）→ fix `5576a8e` → scoped re-review **ADDRESSED，无新破坏**。
- 后续新增 HTTP / MG-1 生成器：`tests/test_http_workflow.py`、`tests/test_mg1_workflows.py` 覆盖，逐条与引擎对拍。

## 6. 已知限制与未完成

1. **ECS（MG-4）已完成（2026-11-09）**：华为云 ECS，EIP `1.95.183.6`；容器运行中，13/13 冒烟；AgentArts HTTP 工作流已用 ECS 地址跑通（`workflow_HTTP_by_ids_ecs_20261107.jsonl`）。临时 pinggy 隧道已关闭，仅保留为早期证据。
2. **M2 数据仍是种子数据**：`arbiter/seed_data.py` 全部标注“M1 种子数据，非真实规程”；真实规程入库是 M3。
3. **效力层级 1–6 是刻意近似**：答辩必须说明；真实《立法法》体系中地方性法规与部门规章同位阶等。
4. **B 路线元数据选择**：by-ids 的 clause id 目前是人工替身；真实检索/寻址是 M3/M4。
5. **A 路线 trace 在代码节点输出**：End answer 已带 `trace`（MG-1 调试版）；HTTP 路线 trace 在响应 JSON 中。

## 7. 提交记录（M2 关键）

```
fe98ab5 feat: generate six MG-1 workflows with debug answers baked in
2429cb7 feat: add formatted HTTP answer variant for AgentArts demo
3eb5ac0 docs: record M2 HTTP manual-gate evidence
5576a8e fix: reject malformed numeric prefixes in LLM conflict flag parsing
78a5e77 feat: add HTTP deployment kit and live smoke checks
8a7cd10 test: add six-case M2 cross-check with evidence table
61177a3 feat: wire LLM conflict flag and emit two AgentArts workflow variants
ea43149 feat: expose rule_id and trace_json from AgentArts adapter
207fd7f docs: add M2 AgentArts integration plan
```

## 8. 下一里程碑入口

1. **M3**：2 份真规程 + 5–10 组手搓冲突；用 `docs/m3-*` 模板；学姐选材。
2. **竞赛材料**：报名 11-30、初赛 12 月；先冻结「六层系统 + M1/M2 demo」叙事。

> 结论：**M2 出口标准 1–5 全部满足，ECS 已于 2026-11-09 完成**；剩余为 M3 真实规程与竞赛材料。
