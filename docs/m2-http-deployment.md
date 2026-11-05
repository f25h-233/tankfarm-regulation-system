# M2 HTTP 部署手册

> 本轮（M2 证据）走 **cpolar 内网穿透**；**ECS 是演示前的硬门槛**，不阻塞本轮出口。
> 所有地址必须是 AgentArts 云端能访问的公网地址；`127.0.0.1:8000` 它访问不到。

## 1. 本机起服务（Windows）

```bash
cd D:/github/College_Competitions/arbiter
python scripts/seed.py
python -m uvicorn --factory arbiter.api:create_app --host 127.0.0.1 --port 8000
```

另开一个窗口冒烟：

```bash
python scripts/smoke_http.py --base-url http://127.0.0.1:8000
```

期望：`checks: 13, passed: 13, failures: []`。

## 2. cpolar 内网穿透（本轮）

1. 安装并登录 cpolar（Windows 客户端）。
2. 执行 `cpolar http 8000`，记录形如 `https://xxxx.cpolar.top` 的公网地址。
3. 冒烟：`python scripts/smoke_http.py --base-url https://xxxx.cpolar.top`。
4. 若返回 HTML / 警告页而不是 JSON，冒烟会失败；换隧道或改用 ECS，**不要**把警告页当成功。

## 3. 华为云 ECS（演示前硬门槛）

1. 购买按量计费小规格 ECS（Ubuntu 22.04），绑定弹性公网 IP。
2. 安全组入方向放行 TCP 8000。
3. 安装 Docker，拉取/上传仓库后：

```bash
docker build -t arbiter:0.1.0 .
docker run -d --name arbiter -p 8000:8000 -v arbiter-data:/data arbiter:0.1.0
curl http://<EIP>:8000/health
```

4. 用 `scripts/smoke_http.py --base-url http://<EIP>:8000` 复跑 13 项。
5. 在 `docs/M2-delivery-report.md` 记录 ECS 复跑日期与结果。

## 4. AgentArts HTTP 节点配置

- Method：`POST`
- URL：`{base}/arbitrate`（inline）或 `{base}/arbitrate/by-ids`（从库取元数据）
- Header：`Content-Type: application/json`
- Body（inline）：`{"has_conflict": ..., "clause_a": {...}, "clause_b": {...}}`
- Body（by-ids）：`{"has_conflict": 1, "clause_a_id": "...", "clause_b_id": "..."}`
- 超时：10 秒；服务端本地耗时应在毫秒级。
- 解析：`verdict`、`reason`、`rule_id`、`trace`（trace 是数组；代码节点路线里对应 `trace_json` 字符串）。

## 5. 错误处理验收

| 场景 | 期望 |
|---|---|
| 非 200 | 工作流应显示错误，不得把错误当裁决 |
| 空响应 / 非 JSON | 同上 |
| 超时 | 记录并重试一次；仍失败转人工 |
| 非法 metadata | HTTP 200 + `verdict=0`（业务弃权） |
