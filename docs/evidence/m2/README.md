# M2 证据目录

只放**真实运行**的截图/日志，不得用生成的 `docs/m2-evidence.md` 冒充平台截图。

命名：

- `mg0-<case>.png`：开工前预检（本轮后延，未执行则留空）
- `mg1-<case>.png`：确定性六例（R2 / R4 / R2-R4 / R0 / R0b / R3）
- `mg2-llm-e2e.png`：LLM 端到端
- `mg3-http-node.png`：HTTP 节点 inline
- `mg3b-by-ids.png`：HTTP 节点 by-ids（元数据来自库）
- `mg4-ecs-smoke.txt`：ECS 复跑日志（演示前）

每张截图/日志旁边在平台操作单的实测列写清：日期、verdict、rule_id、reason、trace。
