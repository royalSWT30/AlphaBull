---
name: s2-industry-panorama
description: S2 父层编排工作流「行业配置建议报告」——险资权益研究员的日常任务。回答一个具体问题：审视一个行业，当前值不值得险资配置？值得的话 Top N 标的是哪些？怎么配？s2 父 skill 是编排者：2.1 / 2.2 是独立个体（各自只管自己的子问题），父层负责信息提取、筛选指引构造、跨个体通信、配置建议生成、报告组装。5 步：任务设定 → 调 2.1 行业画像 → 信息提取构造筛选指引 → 调 2.2 标的初筛 → 配置建议生成 + 报告组装（memo-builder）。产出物是一份按目的组织的完整报告（4 章论证链），不是散件拼接。换行业 = 换 sector_name，无行业专属逻辑。
---

# S2 行业配置建议报告（父层编排工作流）

## 架构定位（关键）

**2.1 / 2.2 是独立个体，父层是编排者。**

- `s2-1-market-overview` = 独立个体，回答"这个行业值不值得配"——产出行业画像结构化 `overview`。
- `s2-2-stock-screening` = 独立个体，回答"按这些规则，谁入选"——产出候选池 `pool`。
- **s2 父 skill = 编排者**：信息提取、筛选指引构造、跨个体通信、配置建议生成、报告组装——全部是父层职责。

两个独立个体通过父层的"筛选指引"通信，服务一个大任务：**审视一个行业 → 给出选股配置建议**。

## 任务定义（Target）

> **一个日常任务，一个问题，一份答案：**
> **「审视一个行业（如银行），以当前市场数据为依据，给出选股配置建议——
> 配不配？配什么？怎么配？给出完整的分析依据、候选清单和配置方案。」**

- **任务形态**：险资权益研究员被投委会/投资经理问「XX 行业能不能配、配什么、怎么配」时的标准应答流程。
- **交付物形态**：**一份行业配置建议报告 Markdown**（4 章论证链，结论先行 + 一条线自洽），不再默认生成图表和 PPTX。
- **换行业 = 换 `sector_name`**：整个工作流只改行业关键词这一个参数，无行业专属逻辑。

## 工作流（5 步，固定顺序，禁止跳步）

```
Step 0  任务设定（行业 + 资金成本 + TopN，AskUserQuestion 确认）
   ↓
Step 1  调 2.1 行业画像（function call s2-1-market-overview）→ 产出 overview 结构化摘要
   ↓
Step 2  配置准入判断 + 信息提取构造筛选指引（父层动作）
   ├─ gate_signal=不通过 → 跳到 Step 4 降级报告（只出一/二/四章，结论=不建议配置）
   └─ 通过/有条件通过 → 从 overview 提取关键字段 → 构造 transmission_brief（筛选指引）
   ↓
Step 3  调 2.2 标的初筛（function call s2-2-stock-screening，输入含 transmission_brief）→ 产出候选池
   ↓
Step 4  配置建议生成（父层动作）+ 报告组装（function call memo-builder）
```

### Step 0 · 任务设定（人机交互）

**调用 AskUserQuestion 确认**（禁止替用户拍板）：
- Q1 目标行业关键词（如「银行」；可多选行业则逐个跑本工作流）
- Q2 保险资金成本 %（默认 1.48%，可改）
- Q3 目标标的数量 Top N（默认 12）

输出：`sector_name` / `insurance_cost` / `top_n`。

### Step 1 · 调用 2.1 行业画像（独立个体）

function call `name="s2-1-market-overview"`，arguments = `{"industry_keyword": "<sector_name>", "insurance_cost": <cost>, "coverage_threshold": 1.5, "pb_break_threshold": 50}`。

2.1 独立跑其内部 7 步固定序列（板块定位→规模→结构→估值→宏观→资金适配→配置准入判定），产出：
- `overview` 结构化摘要：`sector_code` / `index_name` / `pool_size` / `weighted_dividend_yield` / `break_net_ratio` / `dividend_coverage` / `coverage_level` / `weighted_pe` / `weighted_pb` / `top10_concentration` / `gate_signal` / `gate_reason` / `overview_points` / `risks` / `screening_constraints`

**父层不干预 2.1 内部流程**——2.1 Step 1 的板块定位人机交互由 2.1 自己触发，父层不越权。

### Step 2 · 配置准入判断 + 信息提取构造筛选指引（父层核心动作）

#### 2a 配置准入判断

| gate_signal | 行为 |
|---|---|
| **通过** | 进入 2b 信息提取 |
| **不通过** | **工作流跳到 Step 4**：memo-builder 输出降级报告（只出一/二/四章，结论=不建议配置，不调 2.2，不生成第三章） |
| **有条件通过** | AskUserQuestion 确认是否继续；继续则进入 2b，strictness 标"广覆盖" |
| **数据不足** | 结论降级「数据不足需人工确认」，报告照常组装（无候选池章） |

#### 2b 信息提取 → 构造 transmission_brief（筛选指引）

**这是 2.1 → 2.2 的缝合线**。父层从 overview 提取「对选股有传导意义」的字段，按启发式规则推导出个股筛选参数，构造 `transmission_brief`。

**提取与构造规则**（写在父 skill 指令里，主 agent 执行——不建新工具，因为涉及语义判断）：

| 从 overview 提取 | 构造为 | 启发式规则 |
|---|---|---|
| `weighted_dividend_yield` + `coverage_level` | `div_yield_floor` | 强覆盖（coverage≥1.5x）→ `0.9 × weighted_dividend_yield`；可覆盖（1.0-1.5x）→ `1.1 × weighted_dividend_yield`；数据不足 → 取 `insurance_cost`（保底） |
| `break_net_ratio` | `pb_policy` | ≥50% → `"破净优先"`（PB<1 加分不硬卡）；<50% → `"硬卡PB<1.2"` |
| `dividend_coverage` + `break_net_ratio` | `strictness` | coverage≥1.5x 且 break_net≥50% → `"精选"`；否则 → `"广覆盖"` |
| `risks` | `exclusion_hints` | 行业风险点转为排除建议（如"净息差收窄"→"排除净息差持续下行的中小城商行"） |
| `insurance_cost` + 用户约束 | 硬约束透传 | 资金成本、集中度上限等原样传给 2.2 |
| （行业惯例） | `roe_floor` | 默认 8%（银行/公用事业 6%），可由用户在 Step 0 覆盖 |

**规则表 `rules`**（每条带 source 和 rationale，写入报告第三章）：

主 agent 基于上述推导，逐条构造 RuleItem：
```
{rule: "股息率下限", threshold: "≥3.8%", source: "2.1传导建议(0.9×加权4.2%)", rationale: "覆盖强，个股可贴近行业中枢"}
{rule: "PB策略", threshold: "破净优先不硬卡", source: "2.1传导建议", rationale: "破净率100%，硬卡PB<1等于没得选"}
{rule: "ROE下限", threshold: "≥9%", source: "用户硬约束", rationale: "保险资金低风险容忍"}
{rule: "排除条件", threshold: "拨备覆盖率<150%城商行", source: "2.1风险点传导", rationale: "第二章识别的资产质量风险"}
```

**source 取值固定**：`用户硬约束` / `2.1传导建议` / `2.1风险点传导` / `行业惯例`——让读者一眼看清每条规则从哪来。

### Step 3 · 调用 2.2 标的初筛（独立个体，输入含筛选指引）

function call `name="s2-2-stock-screening"`，arguments = `{"sector_name": "<sector_name>", "sector_code": "<sector_code>", "insurance_cost": <cost>, "top_n": <top_n>, "screening_constraints": <Step 2 约束>, "transmission_brief": <Step 2b 构造的筛选指引>}`。

**关键**：2.2 收到的不是一句"筛选银行股"，而是一份结构化筛选指引（股息率门槛/PB策略/ROE下限/排除建议/严格度）+ 硬约束。2.2 按指引执行其内部流水线（行业池构建→池内补全→质量合规初检→评分→Top N）。

2.2 的筛选规则优先级：**父层指引 > 默认阈值**（见 s2-2 SKILL.md 的适配声明）。2.2 产出：
- `pool`（PoolRow 结构化列表，Top N）
- `rejected`（RejectedRow 列表，仅汇总用）

**若 Step 2a 不通过，本步不执行。**

### Step 4 · 配置建议生成 + 报告组装（父层动作 + memo-builder）

#### 4a 配置建议生成（父层主 agent 基于候选池 + 行业判断）

主 agent 基于 `pool` + `overview` + `transmission_brief.strictness` 生成 `allocation_advice`：

| 字段 | 生成规则 |
|---|---|
| `layering` | 分层策略：`strictness=精选` → "红利ETF/红利指数打底 50%" + "蓝筹档个股增强 35%" + "标准档卫星 15%"；`广覆盖` → 提高标准档占比 |
| `position_cap` | "单只首档 ≤5%，行业合计 ≤15%"（保险资管常规约束，可由用户覆盖） |
| `rebalance_trigger` | "按股息率季度重排，偏离±20% 触发" |
| `advice_points` | 其他建议（如"优先央企/汇金持股"、"关注净息差拐点"、"分批建仓降低择时风险"）——基于行业特征具体化，不写空话 |

**准入不通过场景**：不生成 allocation_advice，memo-builder 第四章配置建议显示"配置准入不通过，不建议配置"。

#### 4b 报告组装（function call memo-builder）

function call `name="memo-builder"`，arguments = `{"sector_name": "<sector_name>", "date": "<YYYY-MM-DD>", "insurance_cost": <cost>, "overview": <Step 1 overview>, "transmission_brief": <Step 2b 指引>, "pool": <Step 3 pool>, "rejected": <Step 3 rejected>, "allocation_advice": <Step 4a 建议>, "output_dir": "tools/outputs/"}`。

memo-builder 按 4 章论证链组装（详见 memo-builder SKILL/TOOL.yaml 契约）。

## 报告结构（4 章，按论证顺序）

```
# 行业配置建议报告：{行业}（保险资金视角）

一、结论先行      配不配 / 配什么 / 怎么配（一条论证线，不是要点罗列）
二、行业判断      配置准入结论 + 核心指标解读 + 结尾传导衔接（行业结论 → 筛选规则推导，缝合线）
三、选股方案      先规则后标的（规则表带来源 → 候选池表）
四、配置建议与风险跟踪  配置建议(分层/仓位/再平衡) + 风险跟踪点 + 后续衔接 + 证据链
```

**准入不通过场景**：只出一/二/四章（三章不生成），第四章配置建议显示"不建议配置"。

**关键**：章节顺序 = 论证顺序（结论→依据→传导→方案→风险），不是流程顺序（2.1→2.2）。读者从头读到尾就是一条线。

## 产出物（一套，解决一个任务）

| 产出 | 文件路径（相对 `tools/outputs/`） | 定位 |
|------|-----------------------------------|------|
| **主交付：行业配置建议报告** | `S2-行业配置建议报告-{行业}-{日期}.md` | 任务答案：4 章论证链，结论先行 |
| 中间产物：概览卡 | `2.1-市场概览-{行业}-{日期}.md` | 第二章素材，2.1 留痕 |
| 中间产物：候选池表 | `2.2-候选池-{行业}-{日期}.md` | 第三章素材，2.2 留痕 |
| ~~图表~~ | （暂不生成） | chart-render 保留为工具，后续按需启用 |
| ~~汇报 PPTX~~ | （不再默认生成） | export-pptx 保留为工具，仅用户显式要求时调用 |

**为什么不用 PPT**：险资投研的日常交付是**报告/研报文档**（可进 OA、可归档、可检索），不是汇报幻灯片。

## 子 skill 定位（独立个体，不是阶段）

- `s2-1-market-overview` = **独立个体·行业画像**（Step 1 调用，产出 overview）
- `s2-2-stock-screening` = **独立个体·标的初筛**（Step 3 调用，输入含 transmission_brief，产出 pool）
- `memo-builder` = **报告组装**（Step 4b 调用，按目的组装 4 章报告）
- `chart-render` / `export-pptx` = 可选输出工具（暂不默认调用）
- **子 skill 内部的人机交互节点**（2.1 Step 1 板块定位、2.2 Step 1 参数确认）由子 skill 触发，父层不越权；父层只在 Step 0 / Step 2a（有条件放行时）与用户交互。

## 信息提取契约（transmission_brief 字段）

父层 Step 2b 构造的 `transmission_brief`（与 memo-builder `TransmissionBrief` 契约一致）：

```
transmission_brief = {
  div_yield_floor: float,       # 个股股息率下限（%）
  pb_policy: str,               # "破净优先" / "硬卡PB<1.2"
  roe_floor: float,             # ROE 下限（%）
  strictness: str,              # "精选" / "广覆盖"
  exclusion_hints: [str],       # 排除建议
  rules: [                      # 规则表（带来源和推导理由）
    {rule, threshold, source, rationale}
  ],
}
```

这份指引同时用于：
1. 传给 2.2 作为输入上下文（Step 3）
2. 写入报告第二章结尾传导衔接 + 第三章规则表（memo-builder 渲染）

## 与 S1/S3/S4 的衔接

- **上游 S1**：行业定位输出行业名 → 本工作流输入 `sector_name`。
- **下游 S3**：报告第三章 Top N 的 `code`/`name` 作为 `peer universe` → S3 竞争格局。
- **下游 S4**：候选池作为估值对象清单 → S4 估值（DCF/相对估值/回报分析）。
- **风格约束**：全程不处理做空；保险资管权益仅 Long，风格底线价值×红利×质量——场景属性，非可选参数。
