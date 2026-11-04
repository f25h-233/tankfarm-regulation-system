# M3 · 真实规程数据入库模板

> 目标：2 份**同时有效**的真规程 + 5–10 组手搓冲突，灌进 arbiter，跑出可演示的「裁决 / 弃权」。
> 原则：**不要用「旧版 vs 新版」当冲突**——旧版发布即废止，那是过期，不是冲突。

## A. 文档（documents）

| 列 | 说明 |
|---|---|
| `id` | 短 id，如 `gb50160_2008` |
| `title` | 规程标题（原文） |
| `doc_type` | `law` / `admin_regulation` / `dept_rule` / `national_std` / `industry_std` / `enterprise` |
| `issuing_authority` | 发布机关 |
| `issue_date` | 发布日期 `YYYY-MM-DD` |
| `effective_date` | 生效日期 `YYYY-MM-DD` |
| `status` | `active` / `repealed` |

## B. 条款（clauses）

| 列 | 说明 |
|---|---|
| `id` | 短 id，如 `c_gb_5_3_2` |
| `document_id` | 对应文档 id |
| `clause_no` | 条款号，如 `5.3.2` |
| `text` | 条款原文（不要改写；演示文本另存） |
| `level` | 1–6 或空；空 = 按 `doc_type` 继承 |
| `effective_date` | `YYYY-MM-DD` 或空；空 = 继承文档 |
| `topic` | 主题标签，如 `动火作业审批` |
| `scope` | 逗号分隔标签；**通用写 `通用`**；例 `石油化工,动火作业` |

> `scope` 只做标签集合真超集判定，不做同义词匹配。入库前先把标签归一化（例如统一用「石油化工」而不是「石化/炼化」混用）。

## C. 冲突对（conflict pairs）

| 列 | 说明 |
|---|---|
| `pair_id` | 短 id，如 `p01` |
| `clause_a_id` / `clause_b_id` | 两条条款 id |
| `expected_verdict` | 0 弃权 / 1 A 优先 / 2 B 优先 / 3 无冲突 |
| `expected_rule` | `R1` / `R2` / `R4` / `R2+R4` / `R2/R4` / `R3` / `R0b` |
| `note` | 一句话说明为什么 |

**至少覆盖**：R1 一条、R2 一条、R4 一条、R2/R4 冲突一条、R3 一条。预期先按规则手算；入库后我用脚本对拍，不一致先查数据，不改预期。

## D. 选材标准

1. 两份规程在比较日期上**同时有效**（`status=active`，且生效日期都 ≤ 比较日期）。
2. 同一动作/同一主题，要求不同；层级冲突、时差冲突、范围冲突至少各一组。
3. 记录原文条款号；**不要编造**条款原文、日期、发布机关。不确定的字段留空并在备注写「待核」。
4. 公开标准全文优先；SY/T 可能需要常州大学图书馆万方标准平台登录（需你本人操作）。

## E. 交付方式

- 按 `docs/m3-documents.csv`、`docs/m3-clauses.csv`、`docs/m3-conflicts.csv` 三张表填（列名别改）。
- **先交 1 组**（1 文档 + 2 条款 + 1 冲突对）做格式校验，再批量到 5–10 组。
- CSV 用 UTF-8；日期统一 `YYYY-MM-DD`。
- 填完发我，我负责导入 `arbiter` 并跑全量对拍。
