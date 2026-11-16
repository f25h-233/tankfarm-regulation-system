# M3 交付报告 — 真实规程入库与对拍

> 状态：**M3 数据侧完成（2026-11-16）**；ECS 真数据切换**待执行**（截至 2026-11-16 `http://1.95.183.6:8000/health` 超时，见 [`m3-ecs-deployment.md`](m3-ecs-deployment.md)）。
> 范围：Task 1（CSV 契约）→ Task 2（导入器）→ Task 3（7 组对拍）→ Task 4（Docker 数据源开关）→ Task 5（工作流 / 证据包 / 本报告）。
> 数据源：`docs/m3-documents.csv` / `docs/m3-clauses.csv` / `docs/m3-conflicts.csv`；复核：[`m3-data-review-20261116.md`](m3-data-review-20261116.md)。

## 1. 结论

- **M3 数据侧完成**：3 份标准、12 条条款、7 对冲突的 CSV 与导入器已入库；Dockerfile 提供自动导入路径，但镜像构建/容器启动尚未验证（见 [`m3-ecs-deployment.md`](m3-ecs-deployment.md)）。本地 7 组对拍 **7/7** 与学姐现场判断一致；本地真实 HTTP（uvicorn + TCP，端口 8766）冒烟 **11/11**、对拍 **7/7**。
- **AgentArts 真数据工作流已生成**：两条 JSONL（R2/R4 版、R1 版），body 为真实 clause id，endpoint 指向 ECS；`validate(format_output=True)=True`。
- **ECS 切换待执行**：2026-11-16 实测 `curl -m 8 http://1.95.183.6:8000/health` 超时；需先在华为云控制台开机 / 检查 EIP 与安全组，再按操作单执行 manual gate。
- 证据包自包含（docx + 提取 txt + 7 图 + 哈希 + 来源说明），按 **B 级**证据口径归档。

## 2. 交付内容

| 文件/目录 | 作用 |
|---|---|
| `docs/m3-documents.csv` / `m3-clauses.csv` / `m3-conflicts.csv` | 真规程数据库（3 文档 / 12 条款 / 7 对冲突，含期望 verdict/rule 与学姐判断） |
| `arbiter/m3_import.py` / `scripts/import_m3.py` | CSV 校验与导入（幂等；`--reset` 清空重导） |
| `scripts/m3_crosscheck.py` | 7 组对拍（引擎 by-ids，可选 `--base-url` 走 HTTP），生成 `m3-evidence.md/.json` |
| `scripts/smoke_http_m3.py` | 真数据 HTTP 冒烟 11 项（health + 7 对 + 缺 ID + 2 内联规则） |
| `Dockerfile` | 默认 `ARBITER_DATA_SOURCE=m3`，启动时自动导入 `docs/m3-*.csv`；`demo` 回退种子库 |
| `integrations/agentarts/workflow_HTTP_by_ids_m3_r2r4_20261116.jsonl` | AgentArts 工作流：body = p05（`c_syt6444_5_6_1` / `c_sy6303_6_1`），期望弃权 |
| `integrations/agentarts/workflow_HTTP_by_ids_m3_r1_20261116.jsonl` | AgentArts 工作流：body = p03（`c_gb_5_2_7` / `c_syt6444_5_6_4_b`），期望 A 优先 |
| `docs/evidence/m3/` | 证据包：更新版 docx + 提取 txt + img1–7 + README（哈希表 + 图-组对应） |
| `docs/m3-ecs-deployment.md` | ECS 真数据切换操作单（含 Manual Gate、回滚、费用） |
| `tests/test_m3_workflows.py` / `tests/test_m3_evidence.py` | 工作流真实 id/endpoint 校验；证据文件哈希与 README 校验 |

## 3. 数据清单（3 文档 / 12 条款 / 7 对）

| 文档 id | 标准 | 类型 | 发布 | 生效 | 入库条款 |
|---|---|---|---|---|---|
| `gb30871_2022` | GB 30871-2022 危险化学品企业特殊作业安全规范 | national_std | 2022-03-15 | 2022-10-01 | 4 条（5.1.1 / 5.1.5 / 5.2.7 / 5.3.1 d)） |
| `sy6303_2016` | SY 6303-2016 海洋石油设施热工（动火）作业安全规程 | industry_std | 2016-01-07 | 2016-06-01 | 4 条（5.1 / 5.3 / 6.1 / 6.2） |
| `syt6444_2018` | SY/T 6444-2018 石油工程建设施工安全规范 | industry_std | 2018-10-29 | 2019-03-01 | 4 条（5.6.1 / 5.6.3 / 5.6.4 b) / 5.6.6） |

7 对冲突（`docs/m3-conflicts.csv`）：

| 组 | 甲 · 条款 | 乙 · 条款 | 期望 | 学姐判断 | 口径 |
|---|---|---|---|---|---|
| p01 (#1) | GB 5.1.5 作业票有效期 | SY 6303 6.2 方案有效期 | 1 / R1 | 甲 | 执行衔接型 |
| p02 (#2) | GB 5.1.1 分级 | SY 6303 5.1 分级 | 1 / R1 | 甲 | 分级体系差异 |
| p03 (#3) | GB 5.2.7 氧含量 23.5% | SY/T 6444 5.6.4 b) 23.4% | 1 / R1 | 甲 | 国标 vs 行标 |
| p04 (#4) | GB 5.3.1 d) 中断复测 | SY/T 6444 5.6.4 b) 30min | 1 / R1 | 甲 | 国标 vs 行标 |
| p05 (#5) | SY/T 6444 5.6.1 许可制 | SY 6303 6.1 分级审批 | 0 / R2/R4 | 说不清 | 新法 vs 特别法冲突 → 弃权 |
| p06 (#6) | SY 6303 6.1 分级审批 | SY/T 6444 5.6.6 带压动火 | 2 / R2 | 乙 | 新法加严型 |
| p07 (#7) | SY 6303 5.3 危险区域划分 | SY/T 6444 5.6.3 周边管控距离 | 2 / R2 | 乙 | 定性存疑（待确认） |

## 4. 覆盖矩阵与对拍

| 规则 | 对数 | 组 |
|---|---|---|
| R1（层级） | 4 | p01 / p02 / p03 / p04（verdict=1） |
| R2（新法） | 2 | p06 / p07（verdict=2） |
| R2/R4（规则冲突弃权） | 1 | p05（verdict=0） |

三类必达规则（R1 / R2 / R2/R4）均有真数据覆盖。7 行引擎对拍表（期望 vs 引擎 vs 学姐判断，全部 ✅）见 [`m3-evidence.md`](m3-evidence.md)；机器可读版见 [`m3-evidence.json`](m3-evidence.json)。复跑：`python scripts/m3_crosscheck.py` → `{"pairs": 7, "failures": 0}`。

## 5. 核验

- **原文逐字核验**：14 条引用与 7 张原文页截图逐字核对，**14/14 零差异**，无抄错、无改写；见复核报告 [`m3-data-review-20261116.md`](m3-data-review-20261116.md) §2。
- **证据包**：`docs/evidence/m3/` 含更新版 docx（3.66 MB）、提取 txt、img1–7 与 README；9 个文件 SHA-256 与证据包 README / `tests/test_m3_evidence.py` 固化值一致，哈希与图-组对应均由 `tests/test_m3_evidence.py` 固化校验（图号映射已于 2026-11-16 按 OCR 实测修正）。
- **工作流**：两条 JSONL 各 3 个 resource；Http 节点 body 分别为 p05 / p03 的真实 clause id；endpoint `http://1.95.183.6:8000`；`validate(format_output=True)=True`；由 `tests/test_m3_workflows.py` 固化校验，并断言两对 id 均存在于 `docs/m3-conflicts.csv`。
- **数据契约**：条款长文本逐字入库（Task 2 测试逐字断言）；`--reset` 幂等；#5 的 scope 编码（R2/R4 弃权）由 Task 1 + Task 3 测试锁定。
- **真实 HTTP 冒烟（2026-11-16，本地端口 8766）**：独立 M3 库 + 真实 uvicorn（非 TestClient）下 `smoke_http_m3.py` → `{"checks": 11, "passed": 11, "failures": []}`，`m3_crosscheck.py --base-url` → `{"pairs": 7, "failures": 0, "http": true}`；import 计数 `{"documents": 3, "clauses": 12}`。原始输出：`docs/evidence/m3/smoke-local-http.txt`、`smoke-local-crosscheck.md` / `.json`。TestClient 走进程内 ASGI 传输，真实 HTTP 覆盖 socket/端口与 uvicorn 绑定链路。

## 6. 口径与限制

1. **#7 定性存疑**：SY 6303 5.3（危险区域划分）与 SY/T 6444 5.6.3（动火点周边管控距离）疑非同一事项，更接近「一般 vs 具体」而非相反要求；先按学姐标签入库（note 标「定性存疑」），待学姐确认后可降为负样本（`has_conflict=0`）或换一对。
2. **#1 属执行衔接型**：SY 6303 6.2 管作业方案（12h），GB 5.1.5 管安全作业票（8h/72h），是两层文件之间的衔接歧义，不是同一条要求的两种说法。
3. **#6 属新法加严型**：旧标仅分级审批放行，新标对带压动火提出禁止 + 前置条件；答辩口径写「新法加严」，不要写成「两条直接矛盾」。
4. **适用性判定在下一层**：引擎只做效力裁决，前提是两条都适用；「两条是否同时适用于该现场」属于寻址/适用性层（第 4 层）的问题，是系统边界，不回避。
5. **标准性质与查询日期缺失（P2）**：GB 30871-2022 / SY 6303-2016 / SY/T 6444-2018 的强制/推荐性质未逐条核实，7 张图为屏幕翻拍、无官方查询页 URL 与核查日期。对外材料写「B 级副本 + 领域专家转录」，**不写「官方核验」**；升级 A 级需补查询结果页 URL + 核查日期。
6. **ECS 未切换**：截至 2026-11-16 `http://1.95.183.6:8000/health` 超时，ECS 侧切换与 AgentArts 平台试运行（Manual Gate）未执行，操作步骤与验收标准见 [`m3-ecs-deployment.md`](m3-ecs-deployment.md)。
7. **效力层级 1–6 是刻意近似**（沿用 M1/M2 口径），答辩必须说明。

## 7. 复现命令

```bash
# 导入 M3 真数据到独立演示库
python scripts/import_m3.py --reset sqlite:///./m3.db

# 7 组本地对拍（引擎 by-ids）
python scripts/m3_crosscheck.py

# 全量测试
python -m pytest -q
```

## 8. 测试计数

- 全量：**260 passed**（M1 基线 148 → M2 223 → M3 255 → Task 5 新增 4 项 = 259 → 图号修正加固新增 1 项 = 260）。
- 其中 Task 5 新增：`tests/test_m3_workflows.py` 2 项、`tests/test_m3_evidence.py` 3 项（含 2026-11-16 图号映射钉死测试）。
- 注：`pytest.ini` 的 `addopts = -q` 与命令行 `-q` 叠加会抑制汇总行；`python -m pytest -o addopts="" -q` 显示 `260 passed, 1 warning`（warning 为 starlette TestClient 的第三方弃用提示）。

## 9. 未完成 / 下一步

1. **ECS 开机与 M3 切换**：控制台检查 ECS/EIP/安全组 → 按操作单第 3–5 节部署与验收（`smoke_http_m3.py` 11/11、`m3_crosscheck.py --base-url` 7/7）。
2. **AgentArts Manual Gate**：导入两条 M3 工作流试运行，截图存 `docs/evidence/m3/agentarts-*.png`。
3. **学姐确认 #7 定性**：确认后改 `docs/m3-conflicts.csv` 一行（降为负样本）或换一对。
4. **标准性质补核**：P2-1/P2-2（强制/推荐性质、官方查询页 URL + 核查日期），可选升级证据等级。
