# M2 平台操作单（Manual Gate）

> 目标：在 AgentArts 上按真实运行拿到 M2 证据。**不改代码、不改期望值**；结果与下表不一致就停下报告。
>
> 当前代码：`5576a8e`（Fix-1 后）；本地 207 passed；本机真实 HTTP smoke 13/13。
> 证据目录：`docs/evidence/m2/`。模板见文末。

## 0. 准备

- 工作流文件（仓库内）：
  - 确定性六例：`integrations/agentarts/workflow_TEST_fixed_20261104.jsonl`
  - LLM 端到端：`integrations/agentarts/workflow_E2E_llm_20261105.jsonl`
- 记忆变量是 7 个扁平标量：`has_conflict / a_level / a_effective / a_scope / b_level / b_effective / b_scope`
- 输出看三处：
  - End 的 `answer`：应等于引擎 `reason`
  - 代码节点输出面板/日志：`verdict` / `rule_id` / `trace_json`
  - 截图：优先截代码节点输出；只截 answer 也可以，但要能对上 reason

## MG-1 确定性六例（A 路线，约 0.5–1 小时）

### 导入

1. AgentArts → 工作流 → 导入 → 选 `workflow_TEST_fixed_20261104.jsonl`（同名会覆盖旧版，确认覆盖）。
2. 打开代码节点，确认输出参数为：
   - `verdict` = **Integer**
   - `reason` = **String**
   - `rule_id` = **String**
   - `trace_json` = **String**
3. 确认代码节点 `input` 绑定的是 `开始.query`；`has_conflict` 绑定 `memory.has_conflict`。
4. 若 LLM 节点报错：本变体的代码节点不依赖 LLM 输出，可临时禁用/旁路 LLM 节点再跑（记录这一点）。

### 六条用例

**预构建六版（推荐）**：`workflow_MG1_R2_20261107.jsonl`、`workflow_MG1_R4_20261107.jsonl`、`workflow_MG1_R2R4_20261107.jsonl`、`workflow_MG1_R0_20261107.jsonl`、`workflow_MG1_R0b_20261107.jsonl`、`workflow_MG1_R3_20261107.jsonl`。

每个文件已经：

- 把该用例的 7 个记忆变量写成默认值（导入后不用手改）
- 去掉装饰性 LLM 节点（`Start → 代码 → 调试输出 → 判断 → 变量赋值/聚合 → 结束`）
- 在代码节点后加了一个零 import 的「调试输出」节点；End 的 answer 直接显示：

```text
verdict=2 | rule_id=R2
理由：同层级，新法优于旧法：B 生效更晚（2018-06-01 > 2008-12-01）
依据链：[{"rule":"R0",...}]
```

逐条导入、运行、截图即可，不需要手工填记忆变量或复制调试信息。

逐条把 7 个记忆变量改成下表值，运行一次。

| # | 用例 | has_conflict | a_level | a_effective | a_scope | b_level | b_effective | b_scope | 期望 verdict | 期望 rule_id | reason 关键词 | trace 规则序列 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | R2 新法优先 | 1 | 4 | 2008-12-01 | 通用 | 4 | 2018-06-01 | 通用 | **2** | R2 | 新法优于旧法 | R0→R0b→R1→R2 |
| 2 | R4 特别法 | 1 | 4 | 2018-01-01 | 石油化工,动火作业 | 4 | 2018-01-01 | 通用 | **1** | R4 | 特别法优于一般法 | R0→R0b→R1→R2→R4 |
| 3 | R2/R4 冲突 | 1 | 4 | 2015-01-01 | 石油化工,动火作业 | 4 | 2018-01-01 | 通用 | **0** | R2/R4 | 规则冲突 | R0→R0b→R1→R2→R4 |
| 4 | R0 无冲突 | **0** | 4 | 2018-01-01 | 通用 | 4 | 2008-01-01 | 通用 | **3** | R0 | 无冲突 | R0 |
| 5 | R0b 元数据坏 | 1 | **99** | 2018-01-01 | 通用 | 4 | 2018-01-01 | 通用 | **0** | R0b | 元数据不可用 | R0→R0b |
| 6 | R3 规则用尽 | 1 | 4 | 2018-01-01 | 通用 | 4 | 2018-01-01 | 通用 | **0** | R3 | 规则用尽 | R0→R0b→R1→R2→R3 |

### 通过标准

- 六条 `verdict` / `rule_id` 与表一致；`answer` 是引擎 reason，不是硬编码文案。
- `trace_json` 解析出的规则序列与表一致（看不到 trace 就截代码节点输出面板）。
- 六条覆盖 verdict **0/1/2/3** 四种取值。当前 DSL 只有两个物理分支（`verdict > 0` / `verdict == 0`），不要求四个分支节点。
- 每条截图存 `docs/evidence/m2/mg1-<用例>.png`。

> **F4 注意**：两个变体共享平台 `resource_id`。**先做完 MG-1 并留证，再导入 llm 变体**；若平台覆盖了 test 变体，需要时重新导入。

## MG-2 LLM 端到端（C 路线，约 15 分钟）

### 导入与检查

1. 导入 `workflow_E2E_llm_20261105.jsonl`。
2. 确认代码节点输入里**没有** `has_conflict`；`input` 绑定的是 `大模型.raw_output`。
3. 确认记忆变量只剩 6 个元数据变量（没有 `has_conflict`）。

### 设置

- 6 个记忆变量按 R2 填：`a_level=4`、`a_effective=2008-12-01`、`a_scope=通用`、`b_level=4`、`b_effective=2018-06-01`、`b_scope=通用`
- `开始.query` 填：

```text
条款A：某国家标准条款，2008-12-01 生效，规定动火作业由车间主任审批。条款B：同层级国家标准条款，2018-06-01 生效，规定动火作业由安全总监审批。两条条款是否冲突？
```

### 记录

- `大模型.raw_output` 原文（应包含 `{"has_conflict": 1}`）
- 代码节点 `verdict=2`、`rule_id=R2`、`answer` 为 reason
- 截图 `docs/evidence/m2/mg2-llm-e2e.png`

### 通过标准

- LLM 只回答“是否冲突”，不回答“谁优先”；`has_conflict` 来自 LLM 文本，不是人工记忆变量。
- 若 `raw_output` 是分块/对象/带大量解释导致解析失败：记录原文，把 LLM 节点 `stream` 关掉（false）再跑一次；仍失败就停下报告。

> **F5 注意**：当前 LLM 节点 `stream: true`。`raw_output` 形状以实测为准，**不要**按推测写“已通过”。

## MG-3 HTTP 节点（B 路线，约 30 分钟）

### 1. 本机服务 + cpolar

```bash
cd D:/github/College_Competitions/arbiter
python scripts/seed.py
python -m uvicorn --factory arbiter.api:create_app --host 127.0.0.1 --port 8000
```

另开窗口：

```bash
python scripts/smoke_http.py --base-url http://127.0.0.1:8000
```

期望：`checks: 13, passed: 13, failures: []`。

然后：

```bash
cpolar http 8000
```

记下 `https://xxxx.cpolar.top`，再跑：

```bash
python scripts/smoke_http.py --base-url https://xxxx.cpolar.top
```

期望仍是 13/13。**若返回 HTML/警告页，冒烟会失败；换隧道或改用 ECS，不得把警告页当成功。**

### 2. AgentArts HTTP 节点（inline）

**预构建文件**：

- 证据版（原始 JSON）：`integrations/agentarts/workflow_HTTP_by_ids_20261107.jsonl`
- 演示版（中文结论）：`integrations/agentarts/workflow_HTTP_by_ids_fmt_20261107.jsonl`

- 结构：Start → HTTP请求 → [格式化 Code] → 变量赋值 → 变量聚合 → End
- HTTP 节点已填：POST、域名（当前 pinggy 隧道）、路径 `/arbitrate/by-ids`、body `{"has_conflict":1,"clause_a_id":"demo-c1","clause_b_id":"demo-c2"}`、JSON、无需鉴权
- 证据版 End 的 `answer` 是完整 JSON，含 `"verdict":2`、`"rule_id":"R2"`、`"trace":[...]`
- 演示版 End 的 `answer` 是中文结论：`B 优先（规则 R2）：同层级，新法优于旧法：B 生效更晚（2018-06-01 > 2008-12-01）`
- 原始 JSON 仍保留在 HTTP 节点调用详情里，证据版可直接截图
- 域名是临时隧道，60 分钟过期；过期后用 `python scripts/build_http_workflow.py --endpoint <新地址> ...` 重新生成

- 探测平台是否有 HTTP 节点。
- 可用的配置：`POST {base}/arbitrate`，Header `Content-Type: application/json`，body 用 R2 的 JSON。
- 记录 `verdict=2` / `reason` / `trace`；截图 `docs/evidence/m2/mg3-http-node.png`。

### 3. MG-3b：元数据来自库（by-ids）

再配一个 HTTP 节点：

- `POST {base}/arbitrate/by-ids`
- body：`{"has_conflict": 1, "clause_a_id": "demo-c1", "clause_b_id": "demo-c2"}`
- 期望：`verdict=2`、`rule_id=R2`，`trace` 完整。
- 截图 `docs/evidence/m2/mg3b-by-ids.png`。

这一步证明**元数据由服务端从规程库（种子库）读出，不是 LLM 编的**。A 路线做不到（沙箱零 IO），只能用记忆变量替身。

### 4. 若 HTTP 节点不可用

记录平台限制原文与截图。A 路线仍可作为 M2 出口；B 路线转入 ECS 演示前硬门槛，并在验收记录中写明。

## MG-4 ECS 复跑（演示前硬门槛，本轮不做）

按 `docs/m2-http-deployment.md`：

1. ECS 上 `docker build` + `docker run`（先 seed 再 uvicorn）。
2. 首次启动、重启、volume 持久化各验一次。
3. `python scripts/smoke_http.py --base-url http://1.95.183.6:8000` → 13/13。
4. 把日期与结果写进 `docs/M2-delivery-report.md`。

> 本轮 M2 出口不依赖 MG-4；但在提交/答辩前必须完成并留证。

## 实测记录（2026-11-07）

| Gate | 结果 | 证据 |
|---|---|---|
| MG-2 LLM 端到端 | 通过；最终 answer 为 R2 reason | `mg2-llm-e2e.png` |
| MG-3 HTTP inline | 通过；HTTP 200，body 含 `verdict=2` / `rule_id=R2` / `trace` | `mg3-http-node.png` |
| MG-3b by-ids | 通过；格式化 answer = `B 优先（规则 R2）：同层级，新法优于旧法：B 生效更晚（2018-06-01 > 2008-12-01）` | `mg3b-by-ids.png` |
| MG-1 六例 | 通过；六条 verdict / rule_id 全部与期望一致 | `mg1-r2.png` / `mg1-r4.png` / `mg1-r2r4.png` / `mg1-r0.png` / `mg1-r0b.png` / `mg1-r3.png` |
| MG-4 ECS | 通过（EIP `1.95.183.6`；13/13；AgentArts answer 正确） | `mg4-ecs-smoke.png` / `mg4-ecs-http.png` |

## 回报模板

```text
MG-1:
1 | verdict= | rule_id= | reason= | trace= | 截图=
2 | ...
...
MG-2: raw_output=... | verdict= | rule_id= | 截图=
MG-3: http_node_available=是/否 | verdict= | reason= | 截图=
MG-3b: verdict= | rule_id= | 截图=
差异/异常：
```

任何一项与表不一致：停下报告，**不要**改期望值迁就平台。
