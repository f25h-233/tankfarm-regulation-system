# M2 · AgentArts 对接清单（给人做）

> 目标：工作流跑通，且同一组用例的输出与 M1 引擎/HTTP 一致。
> 前置：M1 已 148 tests 全过；适配器 `arbiter/agentarts_adapter.py` 同时支持嵌套与扁平两种入参。

## 0. 先做一个决定：代码节点还是 HTTP 节点

| 路径 | 做法 | 前提 | 建议 |
|---|---|---|---|
| **A. 代码节点** | 把 `arbiter/agentarts_adapter.py` 整文件粘进代码节点；输入参数按平台支持的类型配 | 平台代码节点支持 Python 3.9、单文件 | **先走这条**，10 分钟能验证 |
| B. HTTP 节点 | 工作流 HTTP 节点调 `POST /arbitrate` | 服务必须**公网可达** | 要展示「自己的系统」时再做；需部署或内网穿透 |

> ⚠️ AgentArts 在云上，`127.0.0.1:8000` 它访问不到。HTTP 节点必须先有公网地址，否则会超时。

## 1. 10 分钟平台探测（请回报结果）

1. 登录 AgentArts，打开测试工作流。
2. 新建/打开代码节点，看「输入参数」的类型下拉：
   - 有没有 **Object / JSON / Array**？
   - 还是只有 String / Integer / Number / Boolean？
3. 按平台能力二选一建参数：
   - **嵌套**（如果支持 Object）：`clause_a`、`clause_b`
   - **扁平**（如果只支持标量）：`has_conflict`(Integer)、`a_level`(Integer)、`a_effective`(String)、`a_scope`(String)、`b_level`、`b_effective`、`b_scope`
4. 把 `arbiter/agentarts_adapter.py` **整文件**粘进代码节点。
5. 输出参数声明：`verdict` = **Integer**，`reason` = String（名字逐字一致）。
6. 用三条输入各跑一次，记录实际输出：
   - **R2**：a_level=4, a_effective=2008-12-01；b_level=4, b_effective=2018-06-01 → 期望 `verdict=2`
   - **R4**：a_level=4, a_effective=2018-01-01, a_scope=`石油化工,动火作业`；b 同层级同日期, b_scope=`通用` → 期望 `verdict=1`
   - **R2/R4 冲突**：a 特别但更旧（2015-01-01）；b 通用但更新（2018-01-01）→ 期望 `verdict=0`，reason 含「规则冲突」
7. 回报给我：平台是否支持 Object 参数；你走的是代码节点还是 HTTP 节点；三条实际输出；报错截图（如有）。

## 2. 通过标准

- 三条输出与 `docs/M1-delivery-report.md` 的 AC-1/AC-10 一致。
- 输出参数名逐字一致：`verdict` / `reason`。
- 若走 HTTP：记录延迟、超时、错误处理；服务地址必须是公网可访问的。

## 3. 需要你顺手定的两件事

- AgentArts 体验版只有 **2 个席位**：第二个给谁？（建议你 + 领域学姐 A，M2 平台操作以你们为主）
- 私有仓库要不要拉队友/指导教师？给我 GitHub 用户名，我加 collaborator。
