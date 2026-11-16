# M3 ECS 部署操作单（真规程数据切换）

> 目标：把 M3 真规程数据（3 份标准 / 12 条款 / 7 对冲突）部署到华为云 ECS 上的 `arbiter` 服务，给 AgentArts HTTP 节点提供真实数据的 `/arbitrate/by-ids`。
> 基础部署（购买 ECS、安装 Docker、打包上传、密码/密钥登录）与 M2 相同，见 [`m2-ecs-deployment.md`](m2-ecs-deployment.md)；本文只补 M3 差异（真数据切换、验收、AgentArts Manual Gate）。
>
> 当前 EIP：`1.95.183.6`。任务 4 已把 Dockerfile 默认数据源切到 M3（`ARBITER_DATA_SOURCE=m3`，启动时 `scripts/import_m3.py` 导入 `docs/m3-*.csv`）。
>
> **2026-11-16 实测：`curl -m 8 http://1.95.183.6:8000/health` 超时（不可达）。** 在执行本文第 3 步之前，先在华为云控制台确认 ECS 处于「运行中」、EIP 仍绑定该实例、安全组放行 TCP 22/8000；控制台开机 / 重新绑定 EIP 后再继续。

## 1. 前置检查

```bash
# Windows 本机：8 秒超时，快速判断公网可达性
curl -m 8 http://1.95.183.6:8000/health
```

期望：`{"status":"ok","version":"0.1.0"}`。

2026-11-16 实测结果：**超时**。按顺序排查：

1. 华为云控制台 → ECS 实例是否「运行中」（按需计费实例关机后公网不可达）；
2. EIP `1.95.183.6` 是否仍绑定这台 ECS（释放/解绑后需重新绑定）；
3. 安全组入方向是否放行 TCP 22（你的公网 IP）与 TCP 8000（0.0.0.0/0）；
4. 服务器上 `sudo docker ps` 容器是否 Up、`curl http://127.0.0.1:8000/health` 是否正常。

> 本操作单不包含 SSH 登录、部署或远端构建的任何已执行记录：截至 2026-11-16，ECS 侧 M3 切换**未执行**，属于 manual gate。

## 2. 本地已验证部分（无需 ECS）

```bash
python scripts/m3_crosscheck.py
# 期望：{"pairs": 7, "failures": 0, "http": false} → 7/7

python scripts/import_m3.py --reset sqlite:///./m3.db
ARBITER_DATABASE_URL=sqlite:///./m3.db python -m uvicorn --factory arbiter.api:create_app --host 127.0.0.1 --port 8000
# 另开终端：
python scripts/smoke_http_m3.py --base-url http://127.0.0.1:8000
# 期望：{"checks": 11, "passed": 11, "failures": []}
```

`smoke_http_m3.py` 的 11 项 = health + 7 组真规程 by-ids + 缺 ID（R0b）+ 2 个内联规则（R1 / R2/R4）。

## 3. 上传与构建（Windows Git Bash）

```bash
cd D:/github/College_Competitions
tar --exclude=.git --exclude=.superpowers --exclude=docs/evidence --exclude=__pycache__ -czf arbiter.tar.gz arbiter
scp -o StrictHostKeyChecking=accept-new arbiter.tar.gz root@1.95.183.6:/root/
# 服务器：
cd /root && tar -xzf arbiter.tar.gz && cd arbiter
sudo docker build --build-arg PIP_INDEX_URL=https://mirrors.huaweicloud.com/repository/pypi/simple -t arbiter:0.1.0 .
```

> `docs/m3-*.csv` 在 Dockerfile 的 `COPY docs/m3-*.csv ./docs/` 里，构建时进镜像；`docs/evidence/` 被 tar 排除，避免 7 MB 截图进部署包。
> 首次构建若卡在 `FROM python:3.11-slim`，先按 `m2-ecs-deployment.md` §4 换国内基础镜像 tag。

## 4. 切换真数据（两种等价路径，二选一）

```bash
# 路径 A：复用现有容器，清空后导入 M3（保留 volume）
sudo docker exec arbiter python scripts/import_m3.py --reset sqlite:////data/arbiter.db
sudo docker restart arbiter

# 路径 B：全新 volume
sudo docker rm -f arbiter
sudo docker volume rm arbiter-data
sudo docker run -d --name arbiter --restart unless-stopped -p 8000:8000 -v arbiter-data:/data -e ARBITER_DATA_SOURCE=m3 arbiter:0.1.0
```

> Dockerfile 默认 `ARBITER_DATA_SOURCE=m3`，路径 B 的 `-e` 只是显式写明；路径 A 保留旧 volume，靠 `--reset` 清空 clauses/documents 后重新导入。
> 路径 B 会删除旧 volume（M2 种子库）；如需保留演示回滚能力，先 `docker volume create` 一个备份 volume 或用路径 A。

## 5. 验收

```bash
# 服务器
curl -s http://127.0.0.1:8000/health
curl -s -X POST http://127.0.0.1:8000/arbitrate/by-ids -H "Content-Type: application/json" -d '{"has_conflict":1,"clause_a_id":"c_syt6444_5_6_1","clause_b_id":"c_sy6303_6_1"}'
# 期望 verdict=0 rule_id=R2/R4
# Windows
python scripts/smoke_http_m3.py --base-url http://1.95.183.6:8000
python scripts/m3_crosscheck.py --base-url http://1.95.183.6:8000 --out docs/m3-evidence-ecs.md --json-out docs/m3-evidence-ecs.json
```

期望结果：

- `smoke_http_m3.py` → `{"checks": 11, "passed": 11, "failures": []}`；
- `m3_crosscheck.py --base-url ...` → `{"pairs": 7, "failures": 0, "http": true}`，HTTP 列全部为期望值；
- p05（`c_syt6444_5_6_1` vs `c_sy6303_6_1`）→ `verdict=0`、`rule_id="R2/R4"`（弃权转人工）；
- p03（`c_gb_5_2_7` vs `c_syt6444_5_6_4_b`）→ `verdict=1`、`rule_id="R1"`。

> `--out/--json-out` 显式指向 `*-ecs.md/json`，避免覆盖本地对拍证据 `docs/m3-evidence.md` / `.json`。

## 6. AgentArts 平台 Manual Gate

1. 导入两条 M3 工作流（本地已生成、`validate(format_output=True)=True`）：
   - `integrations/agentarts/workflow_HTTP_by_ids_m3_r2r4_20261116.jsonl`（body = p05：`c_syt6444_5_6_1` / `c_sy6303_6_1`）；
   - `integrations/agentarts/workflow_HTTP_by_ids_m3_r1_20261116.jsonl`（body = p03：`c_gb_5_2_7` / `c_syt6444_5_6_4_b`）。
2. 各自试运行，期望 End answer：
   - R2/R4 版：以 `弃权，转人工（规则 R2/R4）` 开头；
   - R1 版：以 `A 优先（规则 R1）` 开头。
3. 保存截图到 `docs/evidence/m3/agentarts-*.png`（如 `agentarts-r2r4.png` / `agentarts-r1.png`）。
4. 截图落盘后单独提交（不与本次 Task 5 提交混在一起）。

> 两条工作流的 endpoint 均为 `http://1.95.183.6:8000`；平台侧试运行依赖第 1 节的前置检查通过。

## 7. 回滚

```bash
# 回到 M2 种子库：重建容器并显式指定 demo 数据源
sudo docker rm -f arbiter
sudo docker run -d --name arbiter --restart unless-stopped -p 8000:8000 -v arbiter-data:/data -e ARBITER_DATA_SOURCE=demo arbiter:0.1.0
```

或恢复旧镜像/旧 volume（路径 B 删掉的 volume 不可恢复，只能重新 seed）。回滚后 `smoke_http.py`（M2 版 13 项）应恢复通过；`smoke_http_m3.py` 会因 by-ids 查不到 M3 条款而出现 R0b，属预期。

## 8. 费用与安全

- 按需计费 ECS + EIP 持续计费；演示结束后在控制台**关机 / 释放 EIP**。
- 8000 端口无鉴权（`/clauses` 可写）；演示后收紧安全组 8000，只留必要来源。
- M3 真规程数据为 B 级证据（学姐提供的原文页翻拍），部署包内含 `docs/m3-*.csv` 条款文本；对外分发镜像前确认数据口径。
