# M1 交付报告 — 效力仲裁引擎 v0.1.0

> 状态：**M1 完成，AC-1 ~ AC-9 全部通过**
> 日期：2026-11-03
> M1 代码 HEAD：`17c14ef`；2026-11-03 审计修复 D4（`9408935`）与 R4 特别法（`ed923cc`）；2026-11-04 AgentArts 沙箱兼容修复（`da2a0b3`，当前 HEAD）
> Spec：`../../specs/arbitration-engine.md`
> 计划：`docs/superpowers/plans/2026-11-03-arbitration-engine-m1.md`

## 1. 交付内容

| 文件 | 作用 |
|---|---|
| `arbiter/rules.py` | 纯函数规则引擎：R0 → R0b → R1 → R2 → R3 严格短路，零 IO、零第三方依赖、Python 3.9 兼容 |
| `arbiter/models.py` | SQLAlchemy ORM：`documents` / `clauses`，字段与 spec §4 对齐 |
| `arbiter/db.py` | engine / session factory / `init_db`；内存 SQLite 走 `StaticPool` |
| `arbiter/resolution.py` | `doc_type → level` 映射 + 条款级覆盖文档级 |
| `arbiter/seed_data.py` + `scripts/seed.py` | M1 演示数据（全部标注“M1 种子数据，非真实规程”），幂等 |
| `arbiter/api.py` | FastAPI 应用工厂，5 个端点 |
| `arbiter/agentarts_adapter.py` | 生成物：单文件、标准库、Python 3.9，可整文件粘贴进 AgentArts 代码节点 |
| `scripts/build_adapter.py` | 从 `rules.py` 生成适配器；`--check` 防漂移 |
| `scripts/check_adapter_py39.py` | 用真实 3.9 解释器跑 27 个对拍用例 |
| `tests/` | 114 项测试：规则矩阵 / 纯度 / 持久化 / API / 适配器 |
| `README.md` | 安装、启动、接口、规则、适配器、M1 边界 |

## 2. 运行方式

```bash
python -m pip install -r requirements.txt
python scripts/seed.py
python -m uvicorn --factory arbiter.api:create_app --host 127.0.0.1 --port 8000
python -m pytest -q
```

AgentArts 适配器：

```bash
python scripts/build_adapter.py          # 重新生成
python scripts/build_adapter.py --check  # 校验是否最新
python3.9 scripts/check_adapter_py39.py  # 真实 3.9 对拍
```

## 3. 验收标准证据（spec §8）

| # | 标准 | 证据 | 结果 |
|---|---|---|---|
| AC-1 | §9 十个基础用例 + R4 用例全部返回预期 verdict | `tests/cases.py` 的 `SPEC_CASES`；`tests/test_rules.py` 与 `tests/test_api.py` 参数化跑全部 40 例（10 spec + 17 边界 + 13 R4）；冒烟 `AC-1 spec example`、`AC-1 level beats date` | ✅ |
| AC-2 | 每次返回 trace 非空且含全部已求值规则 | `test_trace_shape`、每个用例断言 `trace_rules` 序列；冒烟逐条检查 trace | ✅ |
| AC-3 | 规则用尽 `verdict=0`、`winner=null`，绝不返回 1/2 | 用例 5；冒烟 `AC-3 exhaustion abstains`（R3，winner null） | ✅ |
| AC-4 | 元数据缺失/越界/日期非法时 `verdict=0`，不抛异常 | 用例 7/8/9/10 + 17 个边界例；冒烟 `AC-4 invalid metadata abstains` | ✅ |
| AC-5 | 引擎可 import 且不触发 IO | `tests/test_engine_purity.py`：AST 断言零 import；调用期把 `builtins.open`/`socket`/`sqlite3.connect` 换成抛错桩，全部用例仍通过 | ✅ |
| AC-6 | 适配器与 API 对同一输入返回相同 verdict | `tests/test_adapter.py` 40 例对拍；嵌套 + 扁平两种入参形状各 40 例；终审独立验证 adapter = engine = 真实 HTTP API | ✅ |
| AC-7 | 适配器只用标准库，能在 Python 3.9 运行 | AST 断言零 import + 3.9 语法解析 + `PEP 604` 扫描；真实 CPython 3.9.25 跑 `{"cases": 40, "shapes": 2, "failures": []}` | ✅ |
| AC-8 | uvicorn 起在 8000，`/health` 返回 200 | 冒烟真实进程：`{"status":"ok","version":"0.1.0"}`，19/19 checks | ✅ |
| AC-9 | 全部 pytest 通过，无 xfail/skip | `python -m pytest -o addopts=""` → **148 passed**，无 skip/xfail | ✅ |
| AC-10 | R4 特别法：同层级且两侧 scope 可判包含时更具体者优先；R4 与 R2 相反时弃权 | 用例 28–40；by-ids demo-c10/c11 → R4、demo-c8/c9 → R2/R4；冒烟 `R4 special wins` / `R4 x R2 conflict abstains` | ✅ |

## 4. 测试与审查记录

- 全量测试：**148 passed**（1 条上游 Starlette 弃用告警，不影响结果）。
- 任务级审查：Task 1 / 2 / 3 / 4 均双裁决；Task 1、2、4 一次通过（Spec ✅ / Quality Approved）。
- Task 3 首轮发现 **1 Critical**：孤立的 Unicode 代理项（lone surrogate）经 `POST /arbitrate/by-ids` 触发 SQLite `UnicodeEncodeError` → HTTP 500，违反“仲裁接口永远 200”。修复 `a5c965c`：by-ids → 200/R0b，`POST /clauses` → 422；scoped re-review 判定 **ADDRESSED / 无新破坏**。
- 最终全分支 opus review：**Fix first**，发现 1 Important —— `POST /clauses` 的 `level` 被 Pydantic 宽松转换（`true`→1、`"4"`/`4.0`→4），导致 by-ids 给出自信裁决而 inline 正确弃权。修复 `17c14ef`：严格整数校验 + by-ids 坏 body 回归 + 嵌套文档 flush 竞态改 409；scoped re-review 三项全部 **ADDRESSED / 无新破坏**。
- 冒烟：`smoke-result.json`，17/17 checks，exit 0；真实 3.9.25 适配器 27/27。

## 5. 设计要点

1. **单一事实来源**：适配器不是手抄的第二份规则，而是 `scripts/build_adapter.py` 把 `arbiter/rules.py` 源码原样内联生成；`--check` + 字节比对防漂移。这样同时满足“单文件粘贴”和“不要两套逻辑”。
2. **仲裁接口永远 200**：`/arbitrate` 与 `/arbitrate/by-ids` 手动读 JSON，非法 body / 非法元数据 / 查不到 ID 一律降级为 `verdict=0`（或 R0 的 3），不让 HTTP 错误掩盖业务弃权。
3. **规则顺序硬约束**：层级先于日期，保证“新法优于旧法”不会越级适用（用例 4）。
4. **输入严格性**：`level` 必须是 1–6 的整数，`true` / `"4"` / `4.0` 在录入侧 422；inline 侧同样弃权。日期必须显式 `strptime` 解析，`2018-13-45`、`2018-2-30`、`2018-1-1`、`20180101` 均拒绝。
5. **边界防御**：孤立的 Unicode 代理项在 API 边界拒绝，避免 SQLite/JSON 序列化异常逃逸为 500。
6. **R4 特别法与规则冲突弃权**：`scope` 是逗号分隔标签集合，`通用` / `*` 为空集；真超集判定更具体。R4 与 R2 相反 → `R2/R4` 弃权，不猜「特别法 vs 新法」的优先顺序；一致 → `R2+R4`。

## 6. 已知限制与 M1 明确不做

- **效力层级 1–6 是刻意近似**。真实《立法法》体系里地方性法规与部门规章同位阶；标准强制力取决于强制性/推荐性；企业规程对外无约束力。答辩材料必须明说是近似，并说明扩展路径。
- 不做冲突检测（`has_conflict` 由上层 LLM 给出）。
- R4 的 `scope` 只做标签集合真超集判定，不做同义词/语义匹配；标签归一化必须在规程入库时完成。
- 不做寻址引擎、工单、回执、案例库回流、前端、认证、多租户。
- 并发写导致 SQLite 排他锁时，`/arbitrate/by-ids` 仍可能 500（终审 M-1，下一里程碑处理）；inline `/arbitrate` 不受影响。
- 默认数据库 URL 在 `api.py` 与 `scripts/seed.py` 各写一份且相对 CWD（终审 M-2）。
- R0b 响应构造在 `rules.py` 与 `api.py` 各有一份（终审 M-3）。
- `POST /clauses` 的 `effective_date` 经 Pydantic 归一化，datetime 字符串会被截断为日期；inline 原始字符串仍严格拒绝（下一里程碑统一）。

## 7. 提交记录

```
da2a0b3 fix: remove re.compile from engine for AgentArts sandbox compatibility
ed923cc feat: add R4 special-law rule with R4/R2 conflict abstention
9408935 fix: accept flat AgentArts args in adapter; docs: align oil & gas system framing
17c14ef fix: reject non-integer clause levels and harden by-ids/flush paths
a5c965c fix: reject lone surrogate strings at API boundary (no 500)
af378a0 feat: generate single-file AgentArts adapter from engine source
d50d226 feat: add HTTP arbitration API with by-ids lookup and clause CRUD
2493f7b feat: add clause data model, metadata resolution and demo seed
5bb987c feat: add pure arbitration rule engine with spec case matrix
b11dd32 docs: add M1 implementation plan for arbitration engine
```

## 8. 下一里程碑（M2）入口

1. 在 AgentArts 工作流里把代码节点换成 **HTTP 节点**，调 `POST /arbitrate`。
2. 或把 `arbiter/agentarts_adapter.py` 整文件粘进代码节点（输出参数 `verdict` 声明为 Integer，`reason` 为 String）。
3. 用同一组 10 个 spec 用例对拍 M2 工作流输出与 M1 HTTP 输出，必须逐条一致。
4. M2 出口：工作流跑通，且结果与 M1 一致。

## 9. 2026-11-03 领域对齐审计与处置

M1 完成后，用户质疑「大饼是面向油气的系统，spec 是否一开始就漂移」。审计结论与明细见 `docs/domain-alignment.md`（完整版在项目工作区 `specs/audit-20261103-domain-alignment.md`）。

- **不是第一行漂**：spec §1 明确油气，§4 明确「六层里的第 3 层」，非目标正确。
- **D4（高，M2 阻塞）已修**：spec 原称与 AgentArts 入参「同构」，实际是嵌套对象；上游工作流是扁平 `a_level/b_level/a_effective/b_effective`，适配器原只认嵌套，M2 会全部弃权。现 `main` 同时接受两种形状（嵌套优先，扁平补缺），27 例 × 2 形状对拍通过，3.9.25 实跑无 failure。
- **D1/D2 已补文档**：README 增加六层系统表与「首期切片 = M1+M2+M3」映射；新增 `docs/system-context.md`。
- **D3 已按 option 1 修复**：实现最小 R4（scope 标签真超集）；R4 与 R2 结论相反时弃权 `R2/R4`，一致时 `R2+R4`；R4 只在两侧 scope 可用时参与。法律上的优先顺序仍是开放问题，引擎不替立法者猜。
- **D5 留 M3**：真实规程（2 份 + 5–10 组手搓冲突）与油气符号仍未入库；README 只有场景示意。
- **D6 已管理**：1–6 层级是刻意近似，spec §6.1 要求答辩说明。
- **M2 平台踩坑（2026-11-04）**：AgentArts 代码节点报 `AgentArts.101595 Access to forbidden attribute is blocked: compile`，触发点是旧适配器的 `re.compile`。已改为**零 import** + 手写 `YYYY-MM-DD` 解析（含闰年）与 scope 逗号拆分；生成的 `agentarts_adapter.py` 不再包含任何 import/compile。148 tests、40×2 的 3.9 对拍、冒烟 19/19 均通过。
