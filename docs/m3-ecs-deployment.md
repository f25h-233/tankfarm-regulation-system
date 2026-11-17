# M3 ECS 部署操作单（真规程数据切换）

> 目标：把 M3 真规程数据（3 份标准 / 12 条款 / 7 对冲突）部署到华为云 ECS 上的 `arbiter` 服务，给 AgentArts HTTP 节点提供真实数据的 `/arbitrate/by-ids`。
> 基础部署（购买 ECS、安装 Docker、打包上传、密码/密钥登录）与 M2 相同，见 [`m2-ecs-deployment.md`](m2-ecs-deployment.md)；本文只补 M3 差异（真数据切换、验收、AgentArts Manual Gate）。
>
> 当前 EIP：`1.95.183.6`。任务 4 已把 Dockerfile 默认数据源切到 M3（`ARBITER_DATA_SOURCE=m3`，启动时 `scripts/import_m3.py` 导入 `docs/m3-*.csv`）。
>
> **2026-11-16 实测：`curl -m 8 http://1.95.183.6:8000/health` 超时（历史记录）。** **2026-11-17 已执行**：ECS 开机、密钥登录（`arbiter-m3.pem`）、M3 镜像构建、`--reset` 写入 3 文档/12 条款、服务容器重建；公网 `http://1.95.183.6:8000` 冒烟 **11/11**、7 组 HTTP 对拍 **7/7**。AgentArts 平台导入仍待执行（§6）。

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

> 2026-11-17 复测：`curl -s http://1.95.183.6:8000/health` → `{"status":"ok","version":"0.1.0"}`；容器 `arbiter`（`arbiter:0.1.0`）Up；启动日志 `{"documents": 3, "clauses": 12}`。

> 本操作单最初截至 2026-11-16 将 ECS 切换标为 manual gate；**2026-11-17 已实际执行并通过验收**（见 §5 执行记录）。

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

### 本地真实 HTTP 冒烟记录（2026-11-16，端口 8766）

以下是用**独立 M3 库 + 真实 uvicorn（TCP）**跑过的一轮，不是 TestClient。复跑示例（库文件不入库，勿与种子库 `arbiter.db` 混用）：

```bash
python scripts/import_m3.py --reset sqlite:///./smoke-m3.db
# → {"documents": 3, "clauses": 12}
ARBITER_DATABASE_URL=sqlite:///./smoke-m3.db python -m uvicorn --factory arbiter.api:create_app --host 127.0.0.1 --port 8766
# 另开终端：
python scripts/smoke_http_m3.py --base-url http://127.0.0.1:8766
# → {"base_url": "http://127.0.0.1:8766", "checks": 11, "passed": 11, "failures": []}
python scripts/m3_crosscheck.py --base-url http://127.0.0.1:8766
# → {"pairs": 7, "failures": 0, "http": true}
```

原始输出已归档：`docs/evidence/m3/smoke-local-http.txt`（冒烟计数与对拍汇总）、`docs/evidence/m3/smoke-local-crosscheck.md` / `.json`（7 组逐条，HTTP 列全为期望值）。

> 区别：`TestClient` 是进程内 ASGI 传输，不经过真实 socket/端口，也不覆盖 uvicorn 绑定与 JSON 序列化链路；上面的记录走真实 uvicorn + TCP。仍未验证的是 ECS 公网侧（见 §1）。

## 3. 上传与构建（Windows Git Bash）

```bash
cd D:/github/College_Competitions
tar -czf arbiter-m3-deploy.tar.gz \
  --exclude='arbiter/.git' --exclude='arbiter/.superpowers' \
  --exclude='arbiter/docs/evidence' --exclude='*/__pycache__' \
  --exclude='arbiter/*.db' --exclude='arbiter/docs/*.docx' --exclude='arbiter/docs/*.xlsx' \
  arbiter
scp -i ~/.ssh/arbiter-m3.pem -o StrictHostKeyChecking=accept-new arbiter-m3-deploy.tar.gz root@1.95.183.6:/root/
# 服务器：
mkdir -p /root/arbiter-m3 && tar -xzf /root/arbiter-m3-deploy.tar.gz -C /root/arbiter-m3 --strip-components=1
cd /root/arbiter-m3
sudo docker build --build-arg PIP_INDEX_URL=https://mirrors.huaweicloud.com/repository/pypi/simple -t arbiter:0.1.0 .
```

> `docs/m3-*.csv` 在 Dockerfile 的 `COPY docs/m3-*.csv ./docs/` 里，构建时进镜像；`docs/evidence/` 被 tar 排除，避免 7 MB 截图进部署包。
> 首次构建若卡在 `FROM python:3.11-slim`，先按 `m2-ecs-deployment.md` §4 换国内基础镜像 tag。

## 4. 切换真数据（两种路径，二选一）

```bash
# 路径 A：用新镜像的一次性容器重置现有 volume（保留卷、清空旧数据）
sudo docker run --rm -v arbiter-data:/data arbiter:0.1.0 \
  python scripts/import_m3.py --reset sqlite:////data/arbiter.db

# 再用新镜像重建服务容器（重建镜像不会更新运行中的旧容器）
sudo docker rm -f arbiter
sudo docker run -d --name arbiter --restart unless-stopped -p 8000:8000 \
  -v arbiter-data:/data -e ARBITER_DATA_SOURCE=m3 arbiter:0.1.0

# 路径 B：全新 volume（旧库随之丢弃）
sudo docker rm -f arbiter
sudo docker volume rm arbiter-data
sudo docker run -d --name arbiter --restart unless-stopped -p 8000:8000 -v arbiter-data:/data -e ARBITER_DATA_SOURCE=m3 arbiter:0.1.0
```

> 路径 A 不用 `docker exec` 进旧容器：运行中的容器仍跑旧镜像，里面的 `scripts/import_m3.py` 也是旧版；而且 `docker build` 重建镜像不会更新已运行的容器。改为用**新镜像的一次性容器**挂同一个 volume 执行 `--reset`，再用新镜像重建服务容器。
> 备份现有库：`sudo docker cp arbiter:/data/arbiter.db ./arbiter.db.bak`（或 `sudo docker run --rm -v arbiter-data:/data -v "$PWD":/backup alpine tar czf /backup/arbiter-data.tgz -C /data .`）。**不要**把 `docker volume create` 当备份——新建的是空卷，不含任何数据。
> Dockerfile 默认 `ARBITER_DATA_SOURCE=m3`，路径 B 的 `-e` 只是显式写明；路径 A 用 `--reset` 清空 clauses/documents 后重新导入。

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

### 执行记录（2026-11-17）

- 备份旧库：`docker cp arbiter:/data/arbiter.db /root/arbiter-m2-backup-20261117.db`（20 KB，M2 种子库）。
- 停旧容器 → 一次性容器重置：`docker run --rm -v arbiter-data:/data arbiter:0.1.0 python scripts/import_m3.py --reset sqlite:////data/arbiter.db` → `{"documents": 3, "clauses": 12}`。
- 重建服务容器：`docker run -d --name arbiter --restart unless-stopped -p 8000:8000 -v arbiter-data:/data -e ARBITER_DATA_SOURCE=m3 arbiter:0.1.0`；日志 `{"documents": 3, "clauses": 12}` + uvicorn 启动。
- 公网验收：`smoke_http_m3.py` → 11/11；`m3_crosscheck.py --base-url` → 7/7（http=true）；p05 `0/R2/R4`、p03 `1/R1`。
- 证据：`docs/evidence/m3/smoke-ecs-http.txt`、`smoke-ecs-crosscheck.md` / `.json`。

## 6. AgentArts 平台 Manual Gate（已完成，2026-11-17）

1. 导入两条 M3 工作流（本地已生成、`validate(format_output=True)=True`）：
   - `integrations/agentarts/workflow_HTTP_by_ids_m3_r2r4_20261116.jsonl`（body = p05：`c_syt6444_5_6_1` / `c_sy6303_6_1`）；
   - `integrations/agentarts/workflow_HTTP_by_ids_m3_r1_20261116.jsonl`（body = p03：`c_gb_5_2_7` / `c_syt6444_5_6_4_b`）。
2. 各自试运行，期望 End answer：
   - R2/R4 版：以 `弃权，转人工（规则 R2/R4）` 开头；
   - R1 版：以 `A 优先（规则 R1）` 开头。
3. 保存截图到 `docs/evidence/m3/agentarts-*.png`。
4. 截图落盘后提交（已随 2026-11-17 证据提交）。

### 实测记录（2026-11-17）

| 工作流 | 结果 | End answer | 用时 | 截图 |
|---|---|---|---|---|
| `TEST_HTTP_by_ids_m3_r2r4` | 成功 | 弃权，转人工（规则 R2/R4）：规则冲突：特别法指向 B，新法指向 A，现行法未规定二者优先顺序，转人工 | 76 ms | `docs/evidence/m3/agentarts-r2r4.png` |
| `TEST_HTTP_by_ids_m3_r1` | 成功 | A 优先（规则 R1）：上位法优先：A 效力层级（4）高于 B（5） | 74 ms | `docs/evidence/m3/agentarts-r1.png` |

> 两条工作流的 endpoint 均为 `http://1.95.183.6:8000`；平台导入后直接试运行，无需改记忆变量。

## 7. 回滚（真正清库）

```bash
sudo docker rm -f arbiter
sudo docker volume rm arbiter-data
sudo docker run -d --name arbiter --restart unless-stopped -p 8000:8000 \
  -v arbiter-data:/data -e ARBITER_DATA_SOURCE=demo arbiter:0.1.0
```

> **只改 `ARBITER_DATA_SOURCE=demo` 不是回滚。** demo 数据源是 merge seed：容器启动时把 M2 种子数据写入同一个 `/data/arbiter.db`，**M3 行仍留在库里**，得到的是混合库。混合库下 `smoke_http_m3` 11/11、`smoke_http` 13/13 都可能全过——**不能用冒烟全绿判断回滚成功**。应以 `demo-c1` 是否存在 / `clauses` 计数判断（回滚后应只有 demo 种子条款，无 `c_gb_*` / `c_sy*` 条款）。
> **Docker 下 demo 与 m3 共用 `/data/arbiter.db`**（入口脚本只认这一个文件）；README 里 `m3.db` vs `arbiter.db` 的分离只在本地成立。所以要回到纯 demo，必须删卷重建（上面的命令）；若之前用 `docker cp` 备份过库，也可以先删卷、重建容器后再把备份拷回 `/data/arbiter.db`。

## 8. 费用与安全

- 按需计费 ECS + EIP 持续计费；演示结束后在控制台**关机 / 释放 EIP**。
- 8000 端口无鉴权（`/clauses` 可写）；演示后收紧安全组 8000，只留必要来源。
- M3 真规程数据为 B 级证据（学姐提供的原文页翻拍），部署包内含 `docs/m3-*.csv` 条款文本；对外分发镜像前确认数据口径。
