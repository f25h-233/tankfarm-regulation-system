# M2 ECS 部署操作单（演示前硬门槛）

> 目标：把 `arbiter` FastAPI 服务部署到华为云 ECS，给 AgentArts HTTP 节点一个**稳定、公网可达**的地址。
> 本轮 M2 证据用的是临时 pinggy 隧道（60 分钟过期）；**答辩前必须换成 ECS**。
>
> 当前 EIP：`1.95.183.6`（2026-11-08；如果释放/换绑 EIP，替换本文中的该地址）。`<KEY>` = SSH 私钥（仅密钥对登录用）。
> 2026-11-08 实测：**没有 .pem 也能用密码登录**（`ssh -o PubkeyAuthentication=no root@1.95.183.6`）；本文默认走密码，密钥对作为可选路径。
> 2026-11-09 实测完成：EIP `1.95.183.6`，`smoke_http.py` 13/13，AgentArts HTTP 节点已用该地址跑通。

## 0. 准备清单

- 华为云账号（AgentArts 已在用，通常已实名）
- 一台按量计费 ECS：Ubuntu 22.04 64 位，2 vCPU / 4 GB 左右，系统盘 40 GB
- 弹性公网 IP（EIP），按带宽 5 Mbit/s 左右即可
- 安全组入方向：TCP 22（你的公网 IP）、TCP 8000（0.0.0.0/0，AgentArts 出口 IP 未知）
- 登录方式：**密码**（推荐，省事；本文默认）或密钥对（`.pem` 只在创建时下载一次）

## 1. 购买并登录 ECS

1. 控制台 → 计算 → **弹性云服务器 ECS** → 购买。
2. 计费模式：**按需计费**；区域选离你近的（如华北-北京四 / 华东-上海一）。
3. 规格：2 vCPU / 4 GB 左右（如 `s6.large.2` 一类；1 vCPU / 2 GB 也能跑）。
4. 镜像：**Ubuntu 22.04 64 位**。
5. 系统盘：40 GB。
6. 网络：默认 VPC；**弹性公网 IP 选“现在购买”**，按带宽 5 Mbit/s。
7. 安全组：新建，入方向加两条：
   - TCP 22，源 = 你的公网 IP（不要 0.0.0.0/0）
   - TCP 8000，源 = 0.0.0.0/0（AgentArts 云端要访问；演示后可收紧）
8. 登录凭证：想省事直接选 **密码**；选 **密钥对** 就必须在创建时把 `.pem` 下载下来（只给一次）。
9. 购买后等状态变为“运行中”，记下 **EIP**。

Windows Git Bash 登录（华为云 Ubuntu 默认用户名 `root`）：

**方式 A：密码登录（推荐，当前已实测）**

```bash
ssh -o PubkeyAuthentication=no root@1.95.183.6
```

输入重置密码时设置的密码。

**方式 B：密钥对登录（可选）**

```bash
chmod 600 /c/Users/qwe13/Downloads/<KEY>.pem
ssh -o StrictHostKeyChecking=accept-new -i /c/Users/qwe13/Downloads/<KEY>.pem root@1.95.183.6
```

> 没有 `.pem` / SSH 报错先看专页：[`ecs-ssh-green-channel.md`](ecs-ssh-green-channel.md)（**没有 .pem 的三条出路**、权限、用户名、安全组、CloudShell 兜底、报错对照表）。

## 2. 安装 Docker（服务器上）

```bash
sudo apt-get update
sudo apt-get install -y docker.io
sudo systemctl enable --now docker
sudo docker --version
```

> 如果 `docker.io` 版本太旧或安装失败，可改用官方脚本：
> `curl -fsSL https://get.docker.com | sudo sh`（国内网络可能较慢）。

## 3. 把代码传到服务器

### 方案 A：从 Windows 打包上传（推荐，不依赖 GitHub 登录）

Windows Git Bash：

```bash
cd D:/github/College_Competitions
tar --exclude=.git --exclude=.superpowers --exclude=docs/evidence --exclude=__pycache__ \
  -czf arbiter.tar.gz arbiter
scp -o StrictHostKeyChecking=accept-new arbiter.tar.gz root@1.95.183.6:/root/
```

> 密码登录会在 `scp` 时提示输入密码；密钥对登录则在 `scp` 加 `-i /c/Users/qwe13/Downloads/<KEY>.pem`。

服务器：

```bash
cd /root
tar -xzf arbiter.tar.gz
cd /root/arbiter
```

### 方案 B：私有 GitHub 仓库

```bash
sudo apt-get install -y git
git clone https://github.com/f25h-233/tankfarm-regulation-system.git
cd tankfarm-regulation-system
```

用户名填 GitHub 用户名，密码填 **Personal Access Token**（不是登录密码）。

## 4. 构建镜像

```bash
cd /root/arbiter
sudo docker build -t arbiter:0.1.0 .
```

国内 pip 慢时用华为云镜像：

```bash
sudo docker build \
  --build-arg PIP_INDEX_URL=https://mirrors.huaweicloud.com/repository/pypi/simple \
  -t arbiter:0.1.0 .
```

> **卡在 `Step 1/12 : FROM python:3.11-slim`**：这是 Docker Hub 拉基础镜像慢/被墙，不是构建卡死。Ctrl-C 后先拉国内镜像并打 tag：
>
> ```bash
> sudo docker pull docker.m.daocloud.io/library/python:3.11-slim
> sudo docker tag docker.m.daocloud.io/library/python:3.11-slim python:3.11-slim
> sudo docker build --build-arg PIP_INDEX_URL=https://mirrors.huaweicloud.com/repository/pypi/simple -t arbiter:0.1.0 .
> ```
>
> 如果 daocloud 也慢，可换 `docker.1panel.live/library/python:3.11-slim` 等镜像源，或直接：
>
> ```bash
> sudo docker build \
>   --build-arg BASE_IMAGE=docker.m.daocloud.io/library/python:3.11-slim \
>   --build-arg PIP_INDEX_URL=https://mirrors.huaweicloud.com/repository/pypi/simple \
>   -t arbiter:0.1.0 .
> ```

> Dockerfile 默认 `PIP_INDEX_URL=https://pypi.org/simple`；上面的 build-arg 只影响构建，不改代码。

## 5. 启动容器

```bash
sudo docker run -d \
  --name arbiter \
  --restart unless-stopped \
  -p 8000:8000 \
  -v arbiter-data:/data \
  arbiter:0.1.0
```

看日志：

```bash
sudo docker logs -f arbiter
```

应看到：

1. `seeded clauses: demo-c1, ...`（首次启动自动 seed）
2. `Uvicorn running on http://0.0.0.0:8000`

`Ctrl-C` 只退出日志，不会停容器。

## 6. 验证（服务器 + 本机）

服务器上：

```bash
curl http://127.0.0.1:8000/health
```

期望：`{"status":"ok","version":"0.1.0"}`。

Windows 本机：

```bash
cd D:/github/College_Competitions/arbiter
curl http://1.95.183.6:8000/health
python scripts/smoke_http.py --base-url http://1.95.183.6:8000
```

期望：`checks: 13, passed: 13, failures: []`。

若失败，按顺序查：

1. 安全组是否放行 TCP 8000；
2. EIP 是否绑定到这台 ECS；
3. `sudo docker ps` 容器是否 Up；
4. `sudo docker logs arbiter` 是否有异常；
5. 服务器 `curl 127.0.0.1:8000/health` 是否正常（排除 Docker 外的网络问题）。

## 7. 重启与持久化

```bash
sudo docker restart arbiter
sleep 3
curl http://127.0.0.1:8000/health
```

再验一次 by-ids（证明 volume 里的数据还在）：

```bash
curl -X POST http://1.95.183.6:8000/arbitrate/by-ids \
  -H "Content-Type: application/json" \
  -d '{"has_conflict":1,"clause_a_id":"demo-c1","clause_b_id":"demo-c2"}'
```

期望：`verdict=2`、`rule_id=R2`。

数据在 Docker volume `arbiter-data` 的 `/data/arbiter.db`；`docker rm` 不会删 volume。

## 8. 用 ECS 地址重新生成 AgentArts HTTP 工作流

> **本节命令在 Windows Git Bash 运行，不要在 ECS 服务器上运行。**
> ECS 上是 `/root/arbiter`、Python 叫 `python3`，没有 `D:/` 路径；生成出来的 JSONL 要导入你浏览器里的 AgentArts，所以应在 Windows 本地生成。

```bash
cd D:/github/College_Competitions/arbiter
python scripts/build_http_workflow.py \
  --input integrations/agentarts/workflow_TEST_20261107154823.jsonl \
  --output integrations/agentarts/workflow_HTTP_by_ids_ecs_20261107.jsonl \
  --endpoint http://1.95.183.6:8000 \
  --id 5d2e7a1c-9b4f-4c6d-8a3e-1f7b9c2d4e6a \
  --format
```

导入 `workflow_HTTP_by_ids_ecs_20261107.jsonl`，试运行；End answer 应为：

```text
B 优先（规则 R2）：同层级，新法优于旧法：B 生效更晚（2018-06-01 > 2008-12-01）
```

> 如果 AgentArts HTTP 节点拒绝 `http://`：需要 HTTPS。可选方案：
> 1. 华为云 ELB / API Gateway 配证书；
> 2. 域名 + Nginx + Let's Encrypt；
> 3. 临时隧道仅用于演示（不推荐）。
> 先测 HTTP；多数 HTTP 节点允许 http。

## 9. 验收记录

1. 保存 `scripts/smoke_http.py` 的 13/13 截图到 `docs/evidence/m2/mg4-ecs-smoke.png`（或文本 `mg4-ecs-smoke.txt`）。
2. 截图 AgentArts 用 ECS 地址跑通的 answer，存 `docs/evidence/m2/mg4-ecs-http.png`。
3. 更新 `docs/M2-delivery-report.md` §6 与 `docs/m2-status.md`：ECS 完成日期、EIP（可打码）、13/13。
4. 提交：

```bash
git add docs/M2-delivery-report.md docs/m2-status.md docs/evidence/m2/mg4-ecs-*
git commit -m "docs: record ECS deployment verification"
```

## 10. 清理与费用

- 按需计费 ECS + EIP 会持续计费；演示结束后在控制台 **关机/删除 ECS、释放 EIP**。
- 服务无鉴权（`/clauses` 可写）；演示期临时开放 8000，结束后关闭安全组 8000。
- 不要把真实敏感规程放进 M2 种子库；真实数据在 M3 再评估。

## 11. 一页命令（复制用）

```bash
# 服务器
sudo apt-get update && sudo apt-get install -y docker.io
sudo systemctl enable --now docker
cd /root/arbiter
sudo docker build -t arbiter:0.1.0 .
sudo docker run -d --name arbiter --restart unless-stopped -p 8000:8000 -v arbiter-data:/data arbiter:0.1.0
sudo docker logs -f arbiter
curl http://127.0.0.1:8000/health

# Windows
python scripts/smoke_http.py --base-url http://1.95.183.6:8000
```

## 12. 排错速查

| 现象 | 先查 |
|---|---|
| `curl: (7) Failed to connect` | 安全组 8000、EIP 绑定、容器 `Up` |
| 容器启动即退出 | `docker logs arbiter`；requirements 安装失败 / 端口占用 |
| by-ids 全 R0b | volume 未 seed；日志里是否有 `seeded clauses` |
| 本机 127.0.0.1 通、外网不通 | 安全组 / EIP / 云防火墙 |
| AgentArts HTTP 节点超时 | 地址是否公网、8000 是否放行、是否要求 HTTPS |
| 重启后数据没了 | 是否误删 volume；`docker volume ls` 查 `arbiter-data` |
