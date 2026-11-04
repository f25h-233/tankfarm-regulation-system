# M2 · AgentArts 对接清单（给人做）

> 目标：工作流跑通，且同一组用例的输出与 M1 引擎/HTTP 一致。
> 前置：M1 已 148 tests 全过；适配器 `arbiter/agentarts_adapter.py` 同时支持嵌套与扁平两种入参。
>
> **2026-11-04 更新：已确认 AgentArts 参数类型支持 `Object` / `Array<Object>`。走嵌套路径；扁平仍是后备。**
>
> **修复版工作流（可直接导入）：`integrations/agentarts/workflow_TEST_fixed_20261104.jsonl`**，说明见 `integrations/agentarts/README.md`。原 Object 绑定被平台压成 `{"clause_a": ""}`，修复版改用扁平标量 `a_level/a_effective/a_scope/b_*`，并把分支输出接到 `代码.reason`。

## 0. 先做一个决定：代码节点还是 HTTP 节点

| 路径 | 做法 | 前提 | 建议 |
|---|---|---|---|
| **A. 代码节点** | 把 `arbiter/agentarts_adapter.py` 整文件粘进代码节点；输入参数按平台支持的类型配 | 平台代码节点支持 Python 3.9、单文件 | **先走这条**，10 分钟能验证 |
| B. HTTP 节点 | 工作流 HTTP 节点调 `POST /arbitrate` | 服务必须**公网可达** | 要展示「自己的系统」时再做；需部署或内网穿透 |

> ⚠️ AgentArts 在云上，`127.0.0.1:8000` 它访问不到。HTTP 节点必须先有公网地址，否则会超时。

## 1. 10 分钟平台探测（请回报结果）

1. 登录 AgentArts，打开测试工作流。
2. 新建/打开代码节点，参数类型已确认支持：String / Integer / Number / Boolean / `Object` / Array<String> / Array<Number> / Array<Integer> / Array<Boolean> / `Array<Object>`。**用 Object 建嵌套参数。**
3. 建参数（嵌套路径）：
   - `has_conflict` → **Integer**
   - `clause_a` → **Object**
   - `clause_b` → **Object**
4. 把 `arbiter/agentarts_adapter.py` **整文件**粘进代码节点。
5. 输出参数声明：`verdict` = **Integer**，`reason` = String（名字逐字一致）。
6. 用三条输入各跑一次，记录实际输出：

**R2（期望 2）**
```json
{"has_conflict": 1,
 "clause_a": {"level": 4, "effective_date": "2008-12-01"},
 "clause_b": {"level": 4, "effective_date": "2018-06-01"}}
```

**R4（期望 1）**
```json
{"has_conflict": 1,
 "clause_a": {"level": 4, "effective_date": "2018-01-01", "scope": "石油化工,动火作业"},
 "clause_b": {"level": 4, "effective_date": "2018-01-01", "scope": "通用"}}
```

**R2/R4 冲突（期望 0，reason 含「规则冲突」）**
```json
{"has_conflict": 1,
 "clause_a": {"level": 4, "effective_date": "2015-01-01", "scope": "石油化工,动火作业"},
 "clause_b": {"level": 4, "effective_date": "2018-01-01", "scope": "通用"}}
```

7. 回报给我：三条实际输出；`clause_a` 在代码节点里拿到的是 dict 还是 JSON 字符串；报错截图（如有）。

## 1.4 为什么输入参数是「记忆变量」

AgentArts 代码节点的「输入参数」不是**声明**，而是**引用上游变量**；类型栏显示「引用」，实际类型由被引用变量决定。

- `开始.query` 是 String → 只能引用出 String。
- 要 Integer / Object，就必须先有一个带类型的变量；记忆变量就是这种变量。
- 试运行时记忆变量没有上游节点生产它，所以平台要求你手动填初始值——**这是正常的，不是配置错误**。
- 真实工作流里，`has_conflict` 应由冲突检测节点输出，`clause_a` / `clause_b` 应由规程检索/LLM 节点输出；记忆变量只是今天的替身，M2 跑通后应删掉。

**今天的最小填法（记忆变量）**

| 变量 | 类型 | 值 |
|---|---|---|
| `has_conflict` | Integer | `1` |
| `clause_a` | Object | `{"level":4,"effective_date":"2008-12-01"}` |
| `clause_b` | Object | `{"level":4,"effective_date":"2018-06-01"}` |

`input`（引用 `开始.query`）可以留着不用，适配器会忽略它。

跑通第一条（期望 `verdict=2`）后，把记忆变量换成 R4 / 冲突两组再跑，确认三种路径都通。

## 1.5 实测：Object 被绑成 `{"clause_a": ""}`（2026-11-04）

日志证据：

- 开始节点 `memory.clause_a` = `{"level":4,"effective_date":"2008-12-01"}`（正确）；
- 代码节点实际入参：`{"clause_a":{"clause_a":""},"clause_b":{"clause_b":""},"has_conflict":1}`；
- 代码节点输出：`verdict=0`，`reason="clause_a.level 不可用（None）"`。

结论：`has_conflict` 绑定正确；**Object 型 `clause_a` / `clause_b` 的绑定没有把整个对象传进代码节点**（常见于绑到 `session_vars.clause_a` 或对象 schema 的默认属性，而不是 `memory.clause_a`）。引擎行为正确，问题在平台输入映射。

**推荐修复：改用扁平参数**，让平台绑定对象的标量属性（适配器原生支持）：

| 代码节点参数 | 类型 | 绑定 |
|---|---|---|
| `has_conflict` | Integer | `memory.has_conflict` |
| `a_level` | Integer | `memory.clause_a.level` |
| `a_effective` | String | `memory.clause_a.effective_date` |
| `a_scope` | String | `memory.clause_a.scope`（没有就省略） |
| `b_level` | Integer | `memory.clause_b.level` |
| `b_effective` | String | `memory.clause_b.effective_date` |
| `b_scope` | String | `memory.clause_b.scope`（没有就省略） |

- 如果变量选择器不能直接选 `memory.clause_a.level`：先加一个「变量赋值」节点把字段抽成 `a_level` 等变量，再引用。
- 如果平台只能传字符串：把整个请求 JSON 放进开始 `query`，告诉我，我给适配器加 `json.loads` 兜底。
- 判断/变量赋值节点里的 `answer` 目前是硬编码的「弃权：规则无法裁决，转人工」；M2 验收要输出代码节点的 `reason`（或按 0/1/2/3 分四支），否则无法证明引擎算对了。

## 1.6 排错

- **AgentArts.101595 / `Access to forbidden attribute is blocked: compile`**：平台沙箱禁止 `compile` 属性，旧版适配器里的 `re.compile` 会触发。**2026-11-04 已修复**：引擎改为零 import、手写日期解析，适配器不再包含任何 `import` 或 `compile`。请重新粘贴最新 `arbiter/agentarts_adapter.py`。
- **三条都返回 0 / R0b**：先看 `clause_a` 在 `main(args)` 里是 dict 还是 str。如果是 JSON 字符串，告诉我，我 5 分钟给适配器加 `json.loads` 兜底。
- **报「输出参数类型不匹配」**：检查 `verdict` 是否声明为 Integer，而不是 Number/String。
- **Object 参数没法从上游绑定**：先用扁平参数（`a_level`/`a_effective`/`a_scope`/`b_*`），适配器同样支持；或加一个「变量赋值」节点构造 Object。

## 2. 通过标准

- 三条输出与 `docs/M1-delivery-report.md` 的 AC-1/AC-10 一致。
- 输出参数名逐字一致：`verdict` / `reason`。
- 若走 HTTP：记录延迟、超时、错误处理；服务地址必须是公网可访问的。

## 3. 需要你顺手定的两件事

- AgentArts 体验版只有 **2 个席位**：第二个给谁？（建议你 + 领域学姐 A，M2 平台操作以你们为主）
- 私有仓库要不要拉队友/指导教师？给我 GitHub 用户名，我加 collaborator。
