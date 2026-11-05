# M2 交接（2026-11-05）

> **下一会话入口：先 `cd D:\github\College_Competitions\arbiter`，再发送 `/SDD 开始 M2`；先读本文件，再读 `docs/m2-plan.md`、`docs/m2-status.md`、`docs/m2-agentarts-checklist.md`。**
> 不要重做 M1；M1/R4 已完成（148 tests，40 cases × 2 shapes，smoke 19/19）。

## 仓库

- 本地：`D:\github\College_Competitions\arbiter`
- GitHub 私有：`https://github.com/f25h-233/tankfarm-regulation-system`
- 分支 `master`，HEAD `23922aa`；M1/R4 代码 HEAD `da2a0b3`
- 工作区干净，已推送

## 当前 M2 状态

- **A 路线（代码节点）已通 R2**：修复版工作流已在平台导入并试运行，输出
  `verdict=2`，reason = `同层级，新法优于旧法：B 生效更晚（2018-06-01 > 2008-12-01）`。
- **剩余 5 条用例未跑**：R4、R2/R4、R0、R0b、R3；表在 `docs/m2-status.md`。
- **LLM 节点未接入**：前面的 `大模型` 节点输出 `raw_output` 没接到代码节点；输入仍是人工记忆变量。
- **HTTP 节点未做**：spec M2 原意是 HTTP 节点调 `/arbitrate`；当前是代码节点路线。
- **trace/rule_id 未输出**：适配器只返回 `verdict`/`reason`；依据链要补输出参数或走 HTTP。

## 已修复的坑（不要重踩）

1. **AgentArts 沙箱禁 `compile`（101595）**：适配器已改为零 import、手写日期解析。
2. **Object 型记忆变量 schema 被压成 `{"clause_a": ""}`**：修复版工作流改用扁平标量
   `has_conflict / a_level / a_effective / a_scope / b_level / b_effective / b_scope`。
3. **代码节点输入是「引用」不是「声明」**：试运行时记忆变量要手填，正常。
4. **判断分支输出已接 `代码.reason`**：不再显示硬编码「弃权/仲裁」文案。

## 关键文件

| 文件 | 用途 |
|---|---|
| `docs/m2-plan.md` | M2 范围、A/B 路线、任务清单、出口标准 |
| `docs/m2-status.md` | 6 条用例矩阵 + 当前状态 + M2 三个口子 |
| `docs/m2-agentarts-checklist.md` | 平台操作、参数类型、排错、Object 绑定诊断 |
| `integrations/agentarts/workflow_TEST_fixed_20261104.jsonl` | 可导入的修复版工作流 |
| `integrations/agentarts/README.md` | 导入说明、默认值、验证记录 |
| `scripts/patch_agentarts_workflow.py` | 换新导出后重跑，生成修复版 |
| `arbiter/agentarts_adapter.py` | 零 import 适配器（代码节点 body） |
| `arbiter/rules.py` | R0/R0b/R1/R2/R4/R3 引擎 |

## 下一步（按顺序）

1. **跑完 A 的 5 条用例**（用户平台操作，约 0.5 天）：
   R4、R2/R4、R0、R0b、R3；结果写回 `docs/m2-status.md`。
2. **接 LLM/冲突检测**：
   query/两条条款 → `has_conflict` + clause 元数据；元数据来自规程库/检索，**不由 LLM 编**。
   平台若支持结构化输出，直接改 DSL；否则加解析节点或改走 HTTP。
3. **选 HTTP 路线**：华为云 ECS / FunctionGraph / 内网穿透；部署 FastAPI；
   AgentArts HTTP 节点；6 条用例对拍；超时/非 200/空响应处理。
4. **补 trace/rule_id 输出**：代码节点加输出参数（String/JSON），或 HTTP 返回完整响应。
5. **写 M2 验收记录**，更新 `docs/m2-status.md`。

## 开放决策

- **A vs B**：A 可做 fallback；B 是最终 demo 的正解（六层叙事）。
- **AgentArts 第二席位给谁**（体验版只有 2 个）。
- **GitHub collaborators**：给用户名，加队友/指导教师。
- **竞赛时间**：报名 11-30、初赛 12 月；先冻结「六层系统 + M1/M2 demo」叙事，不要等 M3 全做完。

## 给下一会话的 SDD 提示

- `docs/m2-plan.md` 是范围/任务清单，**不是含完整代码的 SDD 计划**。
- 按 SDD 阶段①写 M2 计划时，可代码化的任务：workflow DSL 补丁、部署脚本、对拍脚本、adapter 输出扩展；
  平台 UI 操作标为 **manual gate**，由用户执行并回报。
- 建议任务拆分：T1 5 例验证与证据；T2 LLM/冲突检测节点；T3 HTTP 部署 + HTTP 节点；T4 trace/rule_id；T5 验收记录。
- 不要重跑 M1；不要改 `rules.py` 的规则语义，除非 spec 变更。

## 相关记忆

- `m1-arbitration-engine-progress`（M1/R4 完成、仓库/测试）
- `agentarts-code-node-sandbox`（compile 101595、Object 绑定坑、输入引用模型）
- `ict-spec-domain-alignment-audit`（六层叙事、D1–D6）
- `project-is-a-system-not-an-algorithm`（别把第 3 层当整个项目）
