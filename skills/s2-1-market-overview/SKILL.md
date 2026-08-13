---
name: s2-1-market-overview
description: 市场概览——保险资管权益「行业全景」第一子环节（2.1）。自上而下评估目标行业是否值得配置：板块定位（人机交互）→规模→结构→估值→宏观→资金适配→配置准入判定。按固定序列调用白名单能力：保留工具用 function call（name=tool_id，args=JSON），内置脚本（scripts/）用 Bash `--json` CLI，结果按标准结果包解析，数据缺口走降级协议。输出「市场概览卡」+ 配置准入结论，作为 2.2 标的初筛的进入条件。
---

# 市场概览（2.1 子智能体）

**业务本质**：回答先决问题——"这个行业，以保险资金的约束（绝对收益、低风险容忍、红利覆盖成本），值不值得配"。**先自上而下看行业，再决定要不要自下而上筛个股。**

## 输入契约

| 字段 | 必填 | 默认 | 说明 |
|------|------|------|------|
| `industry_keyword` | 是 | — | 行业关键词，如"银行""煤炭""电力""高速公路" |
| `insurance_cost` | 否 | 取 Step 5 fundcost | 保险资金成本（%），用于红利覆盖率 |
| `coverage_threshold` | 否 | 1.5x | 红利覆盖达标线（加权股息率/资金成本） |
| `pb_break_threshold` | 否 | 50% | 破净占比达标线（PB<1 成分股占比） |

## 固定调用序列（严格顺序，禁止跳步）

**调用方式**：每次调用 = function call，`name` = 下表 tool_id，`arguments` = 下表 args 列 JSON。`<...>` 为流程变量，取自上一步输出。
**结果解析**：先看 `status`——`success` 才读 `data`；`error` 按降级协议处理；`warnings` 必须标注进结论；`evidence` 只读不伪造；`trace_id` 计入概览卡留痕。
**参数纪律**：板块/指数/个股代码一律取上游工具返回，禁止凭记忆猜测。

### Step 1 · 板块定位（**人机交互节点**）

**目的**：锁定行业对应的板块代码与基准指数代码。**必须经用户确认，禁止替用户拍板。** 交互期间 Agent 暂停，候选列表保留在上下文。

| # | 调用（tool_id + args） | 成功读 data | 失败/警告处理 |
|---|------------------------|-------------|--------------|
| 1 | `bash scripts/sector_locate.py --json '{"keyword": "<industry_keyword>"}'` | `sectors`（候选板块，category 含"申万一级"优先）、`indexes`（候选指数）、`recommended`/`recommended_name`（首选） | 板块与指数都为空 → 降级协议·板块定位缺口 |

**人机交互确认**：候选生成后用 AskUserQuestion 确认行业范围，选项固定：
- **候选板块（推荐）**：采用 `recommended` 首选（申万一级优先）
- **相关板块**：从候选列表指定其他板块
- **指数成分近似**：板块为空/不置信时，用指数成分股近似板块
- **其他**：用户直接指定代码

确认后写死 `sector_code`（pt 开头）与 `index_code`（sz/sh 开头），进入 Step 2。

### Step 2 · 行业规模与成长

**目的**：行业总盘子（总市值）、整体估值水位、成长性线索。

| # | 调用（tool_id + args） | 成功读 data | 失败/警告处理 |
|---|------------------------|-------------|--------------|
| 1 | `bash scripts/sector_info.py --json '{"sector_code": "<sector_code>"}'` | `total_market_cap`、`pe_ratio`、`pb_ratio`；`data_path=sector_quote_fallback` 时板块股息率通常为 0，须由成分股计算 | `error` → 降级协议·行情缺口（重试 1 次 → 指数成分近似） |
| 2 | `quote-batch` `{"codes": ["<index_code>"], "batch_size": 5}` | `quotes[0]`：`pe_ratio`、`total_market_cap`、`change_percent`、`amount`（当日成交额） | 空 → 重试 1 次 → 指数成分近似 |
| 3 | `bash scripts/kline_annual.py --json '{"code": "<index_code>", "years": 3}'` | `bars`（year/close/yoy_pct）、`growth_approx`（近 N 年年线平均，非官方增速）；当年年线未走完带 warning | 无返回 → 标注"成长性数据不足" |

**输出**：`板块总市值`、`加权 PE`、`年内表现`、`近 3 年走势（成长近似）`。
**口径**：行业 TAM/增速预测为非结构化数据 → 按降级协议经 search-external 补齐并标注"非结构化、仅供参考"，不参与配置准入判定。

### Step 3 · 行业结构

**目的**：判断行业集中度——top 10 龙头占比与质地，是"格局稳不稳"的第一证据。

| # | 调用（tool_id + args） | 成功读 data | 失败/警告处理 |
|---|------------------------|-------------|--------------|
| 1 | `bash scripts/sector_constituents.py --json '{"sector_code": "<sector_code>", "limit": 200}'` | `constituents`（code/name，已去重）——全量清单留档供 2.2 交集 | 空 → 降级协议·行情成分缺口（指数成分近似） |
| 2 | `quote-batch` `{"codes": ["<按市值 top10 成分股代码>"], "batch_size": 10}` | 每只 `pe_ratio`/`pb_ratio`/`dividend_ratio_ttm`/`total_market_cap`/`amount`；失败批次在 `failed` | 部分失败 → 对 `failed` 重试 1 次，仍失败则标注缺失 |

**输出**：`龙头估值表`（代码/名称/PE/PB/股息率/市值/成交额）+ `top10 市值集中度`（sum top10 市值 / **板块总市值**，分母用 sector-info 的 total_market_cap）+ `板块流动性估计`（指数成交额与龙头成交额汇总）。
**数据量规范**：成分股 > 10 只时只取 top 10 进龙头表，全量清单留档。

### Step 4 · 估值水位

**目的**：判断估值绝对位与结构性特征（是否整体破净、是否高估）。**基于 Step 2/3 数据计算，非新增调用**（破净比例由 Step 6 的 calc-insurance-metrics 计算）。

- 判定：`破净比例` = PB<1 成分股占比（≥50% 深度低估区）；`PE 绝对位`：<10x 低估 / 10-20x 中性 / >20x 警惕（红利行业低 PE 属常态，重点看 PB 与股息率）；`历史分位`：需时经 `search-external` 检索估值历史并标注来源，无法获取注明"仅绝对位判断"
- **输出**：`估值水位结论`（低估/中性/高估 + 一句话证据 + 是否有历史分位佐证）

### Step 5 · 宏观环境

**目的**：保险资金的决策锚——无风险利率与红利溢价率，判断"股息收入相对资金成本是否划算"。

| # | 调用（tool_id + args） | 成功读 data | 失败/警告处理 |
|---|------------------------|-------------|--------------|
| 1 | `bash scripts/macro_indicator.py --json '{"indicator": "fundcost"}'` | `latest` → 取 `CURP_SHIBOR_1Y` 等利率列作资金成本基准 | `n_rows=0` → 降级协议·宏观缺口（search-external 检索 10Y 国债） |
| 2 | `bash scripts/macro_indicator.py --json '{"indicator": "premium_value"}'` | `latest` → `DividendPremium`（红利资产相对无风险利率溢价，>1 有超额吸引力）、`DprPct10Y`（红利 10 年分位） | 同上 |

**口径**：工具不做语义映射，取哪列由本 skill 写死（上表已指定）。**输出**：`资金成本`、`红利溢价率`。

### Step 6 · 资金适配评估（保险资金约束视角）

**目的**：把前序数据翻译成保险资管决策语言——"这个行业的现金回报，能否覆盖资金成本且留出安全垫"。基于已有数据计算。

| # | 调用（tool_id + args） | 成功读 data | 失败/警告处理 |
|---|------------------------|-------------|--------------|
| 1 | `calc-insurance-metrics` `{"stocks": [<Step 3 全量成分股行情，元素含 code/name/total_market_cap/dividend_ratio_ttm/pb_ratio>], "insurance_cost": <Step 5 资金成本>, "coverage_threshold": 1.5}` | `weighted_dividend_yield`（市值加权股息率）、`break_net_ratio`（破净比例）、`dividend_coverage`（红利覆盖率）、`coverage_level`（强覆盖/可覆盖/不足/数据不足）、`n_valid_yield`/`n_valid_pb`（剔除计数） | 无样本 → `coverage_level=数据不足`，配置准入按"数据不足"处理 |

**判定参考**：央企占比（可选，成分股实控人为国务院国资委/央企者，信用与股息确定性加分）。**输出**：`资金适配评估结论`（强覆盖/可覆盖/不足 + 一句话依据）。**证据纪律**：evidence 为 `LOCAL_CALC` 透传，输入来源见上游 quote-batch evidence，不伪造来源。

### Step 7 · 行业结论配置准入判定

**目的**：唯一出口，决定是否进入 2.2。**必须给出明确结论，禁止"看起来还行"类模糊输出。**

| 配置准入条件 | 结论 | 动作 |
|----------|------|------|
| 红利覆盖率 ≥ 1.5x 且 破净比例 ≥ 50% | **值得配** | 通过 → 进入 2.2 标的初筛 |
| 红利覆盖率 1.0-1.5x | **观察** | 通过但标注"需精选个股"，2.2 提高质量门槛 |
| 红利覆盖率 < 1.0x | **不值得配** | 不通过，报告原因，不进入 2.2 |

- 例外修正：行业处于强成长周期时，允许以"股息率低于成本但成长性补偿"为由上调一档，但必须在概览卡写明修正依据。
- **补充信号**：将 Step 2 成长性近似、Step 3 流动性估计纳入理由陈述。

## 输出契约（市场概览卡）

```
行业：<名称>（板块 <sector_code> / 指数 <index_code>）    日期：YYYY-MM-DD
── 规模与成长 ──
总市值：X 万亿 | 成分股：N 只 | top10 集中度：X% | 近3年走势（近似）：±X%/年
── 估值 ──
加权 PE：X | 破净比例：X% | 估值结论：低估/中性/高估 | 历史分位：有(来源)/无
── 宏观 ──
保险资金成本：X% | 红利溢价率：X
── 资金适配 ──
板块加权股息率：X% | 红利覆盖率：X | 央企占比：X% | 适配结论：强覆盖/可覆盖/不足
── 配置准入 ──
结论：值得配 / 观察 / 不值得配
理由：<2-3 句数据证据，含成长性与流动性补充信号>
下一步动作：进入 2.2 / 提高门槛进入 / 停止
── 数据留痕 ──
本次使用的全部工具 trace_id 与 evidence 摘要；所有降级数据标注来源+日期
```

**分析文档书写纪律（防幻觉，硬性）**：
1. 文档中**所有数字必须来自工具结果包 `data` 字段**，禁止自行估算或凭记忆补数；
2. 引用关键指标（红利覆盖率/加权股息率/破净比例/PE/PB/资金成本）时**标注来源 trace_id**，格式如 `（数据源: quote-batch, trace: a1b2c3d4e5f6）`；
3. 论证性文字（"为什么值得配"的解读、风险分析）由 Agent 基于数据撰写，属分析而非事实，不标注证据；
4. 数据不足的指标**标注"数据缺"**，不得用假设值填充。

**参考样例（写法起点，非强制结构）**：`tools/outputs/2.1-市场概览-银行-2026-08-12.md`——六章结构（执行摘要/核心指标解读/为什么值得配/风险提示/数据局限与证据链/配置准入结论）供模仿，允许按行业特征调整章节与详略，但上一条数字纪律不受影响。

**产出定位（父层编排工作流下）**：本 skill 是 S2「行业配置建议报告」的**独立个体·行业画像**——产出物是报告第二章（行业判断）的素材，不是独立交付报告。除概览卡 md 外，**必须同时交付结构化 `overview` 摘要**（供 S2 父层提取筛选指引 + memo-builder 组装报告，字段契约见下）：

```
overview = {
  sector_code, index_name, pool_size,
  weighted_dividend_yield, break_net_ratio, dividend_coverage, coverage_level,
  weighted_pe, weighted_pb, top10_concentration,
  gate_signal（通过/不通过/有条件通过/数据不足）, gate_reason,
  overview_points: [核心解读要点 3-6 条],
  risks: [行业风险提示],
  screening_constraints: [传给 2.2 的筛选约束],
}
```

配置准入结论的取值与行为：`通过` → 父工作流进入 2.2；`不通过` → 父工作流终止，memo-builder 输出「不建议配置」结论文档；`有条件通过` → 父工作流 AskUserQuestion 确认；`数据不足` → 结论降级「需人工确认」。

## 工具/脚本白名单（allowed_tools + 内置脚本）

**分类原则（2026-08-13 两表化）**：`tools/` 只放「跨 skill 共用 **且** 有强业务含义（容易做错/后果严重/需可复现可审计）」的模块；
其余定位/透传/阶段计算逻辑一律下沉本 skill `scripts/` 内置脚本——含 sector_locate / sector_constituents（跨 skill 同款脚本各自在 2.1/2.2 下保留副本，不设共享目录）。
工具用 function call（name=tool_id），脚本用 Bash `--json` CLI，两者都输出标准结果包（status/data/evidence/warnings/error/trace_id）。

### 保留工具（tool function call，name=tool_id，args=JSON）

| tool_id | 含义 | 关键参数（args） | 状态 |
|---------|------|------------------|------|
| `quote-batch` | 批量行情：PE/PB/股息率/市值/成交额——自动分批 ≤10、snake_case 口径统一、失败批次单独记录不整批丢（2.1/2.2 共用） | `{"codes": ["..."], "batch_size": 10}` | ✅ 已建 |
| `calc-insurance-metrics` | 市值加权股息率/破净比例/红利覆盖率/覆盖等级——**配置准入硬指标**，纯本地计算（不联网），口径可复现可测试，证据透传 LOCAL_CALC | `{"stocks": [{"code","name","total_market_cap","dividend_ratio_ttm","pb_ratio"}], "insurance_cost": 0.0, "coverage_threshold": 1.5}` | ✅ 已建 |
| `search-external` | 数据缺口降级统一出口：检索契约 → Agent WebSearch 执行 → `build_result()` 封装（强制 title/url/date，缺来源剔除，**防编造**） | `{"query": "...", "max_results": 5}` | ✅ 已建 |
| `chart-render` | 概览卡配图（A 股红涨绿跌） | 概览卡字段 | ⏳ 待建 |
| `export-pptx` | 概览卡 PPT 交付 | 概览卡+PNG | ⏳ 待建（暂复用 `fs-pptx-author`） |

### 内置脚本（`scripts/`，Bash 执行，本 skill 专属/跨 skill 同款副本）

位于 `scripts/` 下，调用方式统一：`bash scripts/<name>.py --json '<参数JSON>'`（或 stdin 传 JSON），
输出与工具一致的标准结果包 JSON（status/data/evidence/warnings/error/trace_id）。
sector_locate / sector_constituents 为跨 skill 同款脚本（2.2 也有副本，各自维护），evidence 标注「2.1 skill 脚本」。

| 脚本 | 含义 | 关键参数（--json） |
|------|------|--------------------|
| `sector_locate.py` | Step 1 板块三级定位的**执行壳**：申万一级→二级→概念三级搜索 + 指数候选 + 候选合并去重，输出固定结构 `{sectors, indices, recommended}`。**定位规则**（三级回退顺序、推荐优先申万一级）是本 skill 策略见 Step 1，本脚本只保证执行稳定、结构不漂移 | `{"keyword": "银行", "limit": 8}` |
| `sector_constituents.py` | Step 3 板块成分股清单的**执行壳**：sector_constituents 调用 + 去重，透传型无业务判断 | `{"sector_code": "pt01801780", "limit": 200}` |
| `sector_info.py` | 板块规模：总市值/PE/PB/成分数。**踩坑固化**：`sector info` 数据源端不可用 → 自动走板块行情降级路径并声明 `data_path`，每次运行不再重试坏 API | `{"sector_code": "pt01801780"}` |
| `kline_annual.py` | 近 N 年年线成长性近似。**数据陷阱固化**：westock 年线倒序返回（最新在前），脚本内先正序再算相邻 yoy，避免方向算反 | `{"code": "sz399986", "years": 3}` |
| `macro_indicator.py` | 宏观指标透传：fundcost 利率宽表 / premium_value 红利溢价+10年分位。**明确不做语义映射**，取哪列由本 SKILL.md 写死 | `{"indicator": "fundcost"}` |

执行示例（本 skill 目录）：`bash scripts/sector_info.py --json '{"sector_code": "pt01801780"}'`；`bash scripts/sector_locate.py --json '{"keyword": "银行"}'`。

## 数据缺口降级协议（信息不足时的处理机制）

**原则**：结构化权威数据优先；缺口不编造、不跳过，按类型降级并**必须标注来源与日期**。公开检索统一走 `search-external`（取契约 → Agent WebSearch → `build_result()` 封装，强制 title/url/date，缺来源即剔除）。

| 缺口类型 | 典型触发 | 降级路径（按序尝试） | 标注要求 |
|----------|----------|----------------------|----------|
| 板块定位缺口 | sector_locate.py 无板块候选 | ① 交互中推荐指数成分近似 → ② search-external 行业覆盖检索 → 定性描述 | 标注"近似/待补" |
| 行情/成分缺口 | quote-batch 空、sector_constituents.py 空 | ① 重试 1 次 → ② 换指数成分近似 → ③ 人工补充 | 标注"近似/待补" |
| 宏观缺口 | macro_indicator.py `n_rows=0` | search-external 检索 10Y 国债（中债登/央行口径） | 标注来源+日期，不进硬指标 |
| 基本面缺口 | financial 空 | search-external 财报摘要 → 人工补充 | 标注"非结构化" |
| 行业覆盖缺口 | search 无板块/指数 | search-external 行业研究报告 → 定性描述 | 标注"非结构化、不进硬指标" |
| 历史分位缺口 | 无 PE/PB 历史接口 | search-external 估值历史 → 人工补充 | 标注来源+日期 |

**配置准入纪律**：降级数据只作参考信号，**红利覆盖率、破净比例两项硬指标必须来自结构化数据**；无法取得时配置准入结论降级为"数据不足，需人工确认"，不做通过/不通过判定。

## 与父层 / 2.2 的数据契约

- 本 skill 产出 `overview` 给 **S2 父层**（不是直接给 2.2）。
- 父层从 overview 提取关键字段（加权股息率/破净率/覆盖率/风险点）构造 `transmission_brief`（筛选指引），再连同 `sector_code`/`sector_name`/`insurance_cost`/`配置准入结论` 传给 2.2。
- 2.2 必须复核配置准入结论，结论为"不值得配"时直接拒绝执行（除非用户显式覆盖）。
- **screening_constraints** 是 2.1 配置准入附带的笼统约束（如集中度上限），父层提取时参考但以 `transmission_brief` 为准。

## 备注（框架兼容说明，不影响执行）

- **Skill 不直接执行工具**：本 skill 只是声明（白名单 + 步骤契约），不含代码/命令；保留工具执行逻辑在 `tools/<tool_id>/src/`，由框架 function-call 机制调用；内置脚本在 `scripts/`，由 Agent 用 Bash 执行。SubAgent 按本表白名单生成受限 function_list，无法调用表外能力。
- **工具实现契约**：每个工具遵循 Qwen-Agent BaseTool 四件套（name/description/parameters/call），name=tool_id；接入正式框架时仅替换 `tools/common/result_package.py` 的 BaseTool 基类，业务代码与 TOOL.yaml 零改动。脚本统一 `run(params:dict)->dict` + `--json` CLI，复用 `tools/common/`，接入框架时改 import 即可。
- **两种执行形态**：默认 Agent 编排（function-calling 循环按序列调用）；已验证流程也可由编排脚本直调（参考 `tools/scripts/e2e_21_validation.py`），减少 token。
- **本 skill 是配置准入判定不是报告**——产出是决策卡；深度报告交给父流程后续环节。
- 数据源为 westock（腾讯自选股），字段缺失（`---`）由工具解析为 `None`，按降级协议处理，不编造数据。
