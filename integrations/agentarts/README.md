# AgentArts 工作流（TEST）· 修复版

## 文件

- `workflow_TEST_fixed_20261104.jsonl`：可导入的修复版工作流（基于 2026-11-04 23:54 导出的 `workflow_TEST_20261104235424.jsonl`）。
- `../../scripts/patch_agentarts_workflow.py`：生成脚本；换一份导出后可重跑。

## 修了什么

1. **Object 绑定坏了**：原 `clause_a` / `clause_b` 记忆变量的 schema 只有一个 `clause_a: string` 字段，平台把对象压成 `{"clause_a": ""}`，代码节点拿到 `level=None` → 走 R0b 弃权。
2. **改成六个扁平标量记忆变量**：`has_conflict`、`a_level`、`a_effective`、`a_scope`、`b_level`、`b_effective`、`b_scope`；代码节点用扁平入参（适配器原生支持），绕开 Object 映射。
3. **判断分支输出真实 reason**：两个 `变量赋值` 节点的 `right` 改为引用 `代码.reason`，不再硬编码「弃权/仲裁」文案。
4. **代码节点 body 同步**为当前 `arbiter/agentarts_adapter.py`（零 import，绕开 AgentArts 沙箱的 `compile` 拦截）。

## 导入

AgentArts → 工作流 → 导入 → 选择 `integrations/agentarts/workflow_TEST_fixed_20261104.jsonl`。

## 试运行默认值（R2 用例）

| 变量 | 类型 | 默认值 |
|---|---|---|
| `has_conflict` | Integer | `1` |
| `a_level` | Integer | `4` |
| `a_effective` | String | `2008-12-01` |
| `a_scope` | String | `通用` |
| `b_level` | Integer | `4` |
| `b_effective` | String | `2018-06-01` |
| `b_scope` | String | `通用` |

预期：`verdict=2`，`reason="同层级，新法优于旧法：B 生效更晚（2018-06-01 > 2008-12-01）"`。

改这三组可覆盖 R4 / 冲突：

- **R4**：`a_effective` 与 `b_effective` 同为 `2018-01-01`；`a_scope=石油化工,动火作业`，`b_scope=通用` → `verdict=1`。
- **R2/R4 冲突**：`a_effective=2015-01-01`、`a_scope=石油化工,动火作业`；`b_effective=2018-01-01`、`b_scope=通用` → `verdict=0`，reason 含「规则冲突」。

## 验证

- 代码节点 body = 当前 `arbiter/agentarts_adapter.py`；
- 用扁平参数跑 `tests/cases.py` 全部 **40 例**，verdict 全对（0 failure）；
- 工作流 JSONL 三行均可解析，所有 ref 指向存在的 node/memory。

## 注意

- 若平台导入不接受带类型的 `default`，手动填六个标量即可；关键是绑定路径 `memory.a_level` 等。
- 前面的 `大模型` 节点目前没有接入代码节点。M2 收尾时应由「冲突检测」节点产出 `has_conflict` 与 clause 元数据，而不是人工记忆变量。
- 本工作流是 AgentArts 导出格式；换平台版本后请重跑 `patch_agentarts_workflow.py`。
