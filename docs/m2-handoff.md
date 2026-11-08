# M2 交接（2026-11-07）— M2 完成

> **钩子：新会话先读 `docs/M2-delivery-report.md`。M2 已完成；下一步 M3 + ECS。**
> 不要重做 M1/M2；代码侧已冻结（223 passed）。

## 仓库

- 本地：`D:\github\College_Competitions\arbiter`
- GitHub 私有：`https://github.com/f25h-233/tankfarm-regulation-system`
- 分支 `master`；M2 代码 HEAD `fe98ab5`；本文档的 docs 提交紧随其后
- 工作区干净；证据已提交

## M2 状态

- 六例 A 路线全过（R2=2/R2、R4=1/R4、R2/R4=0/R2/R4、R0=3/R0、R0b=0/R0b、R3=0/R3），截图 `docs/evidence/m2/mg1-*.png`
- LLM 端到端通过（LLM 只输出 `has_conflict`），截图 `mg2-llm-e2e.png`
- HTTP inline + by-ids 通过（原始 JSON / 中文结论两版），截图 `mg3-http-node.png`、`mg3b-by-ids.png`
- 全量 223 passed；3.9 对拍 40×2 `failures: []`
- **未完成**：ECS（MG-4，演示前硬门槛）

## 下一步（按顺序）

1. **ECS 部署（演示前硬门槛）**
   - 完整操作单：`docs/m2-ecs-deployment.md`（购买/SSH/Docker/构建/启动/冒烟/重启持久化/排错）
   - 摘要：`docker build` + `docker run`（先 seed 再 uvicorn）
   - 首启 / 重启 / volume 持久化各验一次
   - `python scripts/smoke_http.py --base-url http://1.95.183.6:8000` → 13/13
   - 用新地址重新生成 HTTP 工作流：
     `python scripts/build_http_workflow.py --input integrations/agentarts/workflow_TEST_20261107154823.jsonl --output integrations/agentarts/workflow_HTTP_by_ids_fmt_20261107.jsonl --endpoint http://1.95.183.6:8000 --format`
   - 记录日期与结果到 `docs/M2-delivery-report.md`
2. **M3：真实规程入库**
   - 2 份真规程 + 5–10 组手搓冲突；按 `docs/m3-*` 模板
   - 先和领域学姐确认选材；再写 M3 spec/plan
   - 启动语：`/SDD 开始 M3`
3. **竞赛材料**
   - 报名 11-30、初赛 12 月；先冻结「六层全景 + M1/M2 demo」叙事
   - 队友负责非技术材料，你只做技术答疑与 demo 录制

## 关键文件

| 文件 | 用途 |
|---|---|
| `docs/M2-delivery-report.md` | M2 验收、六例实测、路线决策、限制 |
| `docs/m2-platform-runbook.md` | 平台操作单 + 实测记录 |
| `docs/m2-http-deployment.md` | cpolar/pinggy 临时隧道 |
| `docs/m2-ecs-deployment.md` | **ECS 完整部署操作单** |
| `docs/ecs-ssh-green-channel.md` | SSH 登录最短路径 + 报错对照（Windows Git Bash） |
| `docs/evidence/m2/` | 平台截图证据 |
| `integrations/agentarts/workflow_MG1_*.jsonl` | 六版 MG-1（记忆变量预填 + 调试输出） |
| `integrations/agentarts/workflow_HTTP_by_ids*.jsonl` | B 路线证据版 / 演示版 |
| `scripts/build_http_workflow.py` | HTTP 工作流生成器（换域名重跑） |
| `scripts/build_mg1_workflows.py` | 六版 MG-1 生成器 |
| `scripts/smoke_http.py` | 13 项真实 HTTP 冒烟 |

## 开放决策

- AgentArts 体验版第二席位给谁（只有 2 个）
- GitHub collaborator：队友/指导教师用户名
- 报名 11-30、初赛 12 月：先冻结叙事，不等 M3 全做完

## 注意

- 临时 pinggy 隧道已关闭；committed HTTP 工作流里的域名已过期，测试前用生成器换新地址。
- 平台导入注意：不同工作流已用独立 `resource_id`，不会再覆盖 `TEST`。
- 不要重跑 M1/M2；不要改 `rules.py` 规则语义，除非 spec 变更。
