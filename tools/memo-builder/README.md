# memo-builder 行业配置建议报告组装

## 用途

S2 父层编排工作流的**统一交付终点**：把上游散件——
2.1 行业画像（结构化摘要）、父层提取的筛选指引（transmission_brief）、
2.2 候选池（PoolRow）、父层生成的配置建议（allocation_advice）——
组装成**一份完整的行业配置建议报告**，回答险资研究员的日常问题：

> **给定行业（如银行），当前值不值得配置？值得的话 Top N 标的是哪些？怎么配？**

这不是 2.1/2.2 的简单拼接——报告是单一任务答案，4 章论证链自洽成文：
结论先行 → 行业判断（含传导衔接）→ 选股方案（先规则后标的）→ 配置建议与风险跟踪。

## 输入（MemoQuery）

| 字段 | 类型 | 说明 |
|---|---|---|
| `sector_name` | string | 行业名（如 银行） |
| `date` | string | 生成日期 YYYY-MM-DD |
| `insurance_cost` | number? | 保险资金成本（%） |
| `overview` | OverviewInput | 2.1 概览结构化摘要（见下） |
| `transmission_brief` | TransmissionBrief? | 父层从 2.1 提取的筛选指引（div_yield_floor/pb_policy/roe_floor/strictness/exclusion_hints/rules） |
| `pool` | PoolRow[] | 候选池 Top N（共享契约 common/pool_schema.py） |
| `rejected` | RejectedRow[] | 被剔除标的（name/code/reason） |
| `allocation_advice` | AllocationAdvice? | 父层生成的配置建议（layering/position_cap/rebalance_trigger/advice_points） |
| `output_dir` | string? | 输出目录（默认 tools/outputs/） |

**OverviewInput 关键字段**：`gate_signal`（通过/不通过/有条件通过/数据不足）、
`gate_reason`、`weighted_dividend_yield`、`break_net_ratio`、`dividend_coverage`、
`coverage_level`、`weighted_pe`、`weighted_pb`、`top10_concentration`、
`overview_points`（解读要点）、`risks`。

## 输出（MemoResult）

- `file`：报告 Markdown 绝对路径（`S2-行业配置建议报告-{行业}-{日期}.md`）
- `sections`：章节标题列表
- `conclusion`：值得配置 / 值得配置（有条件）/ 不建议配置 / 数据不足，需人工确认
- `pool_count`：候选池行数

## 报告结构（4 章论证链，固定顺序）

1. **结论先行**：结论 + 一句话论证线 + 关键数字表（池规模/股息率/破净/覆盖率/资金成本）
2. **行业判断**：配置准入结论 + 核心指标解读 + **传导衔接**（从行业结论推导筛选规则，规则表带 source 和 rationale）
3. **选股方案**：**先规则后标的**（选股规则表 → 候选池 Top N 全字段表）；剔除只一句汇总
4. **配置建议与风险跟踪**：分层策略/仓位上限/再平衡 + 风险跟踪点 + 后续衔接 + 证据链

**准入不通过自动降级**：gate_signal=不通过 → 只输出第 1/2/4 章，结论「不建议配置」，
不生成选股方案章节——报告本身就是「不值得配」的完整答案文档。

## 数据来源与证据

纯本地组装（LOCAL_CALC），不访问网络；evidence 固定 `LOCAL_CALC` 透传，
输入来源见上游（quote-batch / calc-insurance-metrics / candidate-scorer）evidence。

## 测试

`tests/test_memo_builder.py` 6 项：完整通过 / 准入不通过降级 / 数据不足 /
空池警告 / 缺 transmission_brief 警告 / 参数错误。

## 版本

- v2.0.0（2026-08-12）：从 6 章拼盘改为 4 章论证链；去掉 charts/ChartRef；
  新增 transmission_brief 和 allocation_advice 输入；文件名改为「行业配置建议报告」
- v1.0.0：初版 6 章备忘录（执行摘要/行业画像/候选标的/图表/剔除留痕/风险提示）
