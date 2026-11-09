# M2 状态（2026-11-07）— 完成

> 交接入口：`docs/M2-delivery-report.md`（新会话先读）。

## 结论

M2 出口标准 1–5 全部满足：六例与 M1 一致、reason 来自引擎、输入链路可解释、证据落盘、路线决策记录。**223 passed**；适配器 3.9 对拍 40 例 × 2 形状 `failures: []`；**ECS 已完成（2026-11-09）**。

## 六例实测（A 路线）

| # | 用例 | 实测 verdict | 实测 rule_id | 截图 |
|---|---|---|---|---|
| 1 | R2 新法优先 | 2 | R2 | `mg1-r2.png` |
| 2 | R4 特别法 | 1 | R4 | `mg1-r4.png` |
| 3 | R2/R4 规则冲突 | 0 | R2/R4 | `mg1-r2r4.png` |
| 4 | R0 无冲突 | 3 | R0 | `mg1-r0.png` |
| 5 | R0b 元数据坏 | 0 | R0b | `mg1-r0b.png` |
| 6 | R3 规则用尽 | 0 | R3 | `mg1-r3.png` |

六条均为平台真实运行；answer 自带 `verdict / rule_id / reason / trace`。

## 三个口子已关闭

1. **用例覆盖**：六版 MG-1 工作流（`workflow_MG1_*.jsonl`）预填记忆变量，逐条通过。
2. **输入链路**：MG-2 证明 LLM 只输出 `has_conflict`；A 路线元数据为记忆变量替身；B 路线 by-ids 由服务端从种子库读元数据，LLM 不编元数据。
3. **HTTP 路线**：inline 200 / by-ids 200；证据版原始 JSON、演示版中文结论均跑通。临时隧道已关闭，域名过期后用 `scripts/build_http_workflow.py --endpoint <新地址>` 重新生成。

## 证据

- `docs/evidence/m2/mg1-*.png`（六例）
- `docs/evidence/m2/mg2-llm-e2e.png`
- `docs/evidence/m2/mg3-http-node.png`
- `docs/evidence/m2/mg3b-by-ids.png`
- `docs/m2-evidence.md` / `.json`（本地引擎/适配器对拍）
- `docs/m2-platform-runbook.md`（操作单 + 实测记录）

## 剩余

- **ECS（MG-4）已完成（2026-11-09）**：EIP `1.95.183.6`；13/13 冒烟；AgentArts HTTP 工作流已用 ECS 地址跑通；证据 `mg4-ecs-smoke.png` / `mg4-ecs-http.png`。
- **M3**：2 份真规程 + 5–10 组手搓冲突；当前仍是 M1 种子数据。
- **M4+**：寻址 / 工单 / 案例库回流。
- **竞赛材料**：报名 11-30、初赛 12 月；先冻结「六层全景 + M1/M2 demo」叙事。
