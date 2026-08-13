---
name: s2-2-stock-screening
description: 标的初筛——保险资管权益「行业全景」的第二子环节（2.2）。在 2.1 市场概览通过配置准入后，对目标行业执行「行业池优先」流水线：先按行业关键词定位板块（内置脚本 sector_locate.py，自动推荐申万一级、无一级回退二级）并取板块成分股构建行业池（universe），再在池内做数据补全、质量合规初检（标准档+大盘蓝筹档）、深度验证（分红质量/盈利持续性/现金流覆盖/资本结构）、加权评分排序，产出候选标的池。筛选参数与评分权重通过人机交互确认（行业/阈值档位/权重方案），行业约束与风格底线按保险资管场景设定（仅多头、A股、价值红利质量、流动性门槛）。按白名单能力固定序列执行：保留工具走 function call（name=tool_id），内置脚本（scripts/）走 Bash `--json` CLI。流程：参数交互→行业池构建→池内数据补全→质量合规初检（含股息支付持续性、大盘蓝筹档）→深度验证→加权评分→候选池输出，供 S3 竞争格局与 S4 估值使用。设计原则：先筛行业再排序——换行业只换关键词，不依赖全市场精选池/排行拉深（strategy/ranking 仅作可选策略叠加，不作池来源）。重写自 fs-idea-generation（原版为美股多空通用，与保险资管场景不适配）。
---

# 标的初筛（2.2 子智能体）

## 业务定位

- **父流程**：行业全景 → S2「市场概览 + 标的初筛」
- **上游输入**：2.1 市场概览卡（`sector_name`、`insurance_cost`、配置准入结论；`sector_code` 可空——空则本环节自动定位）
- **下游输出**：候选标的池（8-12 只，含完整字段）→ S3 竞争格局 + S4 估值
- **业务本质**：在行业"值得配"前提下，用保险资管的价值红利标准，从目标行业内筛出值得进入深研流程的标的池。**筛出的是候选池，不是结论——每只票后续仍要过 S3 竞争格局、S4 估值和风控合规。**

## 与 fs-idea-generation 的差异（重写依据）

| 维度 | 原版 idea-generation | 保险资管版（本文件） |
|------|---------------------|---------------------|
| 方向 | Long + Short | **仅 Long**（保险资金基本不做空） |
| 风格 | Value/Growth/Quality/Short/Special 6 套菜单 | **价值×红利×质量 单一流水线**（风格底线按场景设定） |
| 市场 | 美股（EV/EBITDA、FCF yield、SPAC、Insider buying） | **A 股**（PE/PB/股息率/央企标签） |
| 池构建 | 全市场扫描 + idea 卡片 | **行业池优先**（板块定位→成分股→池内过滤排序），换行业只换关键词 |
| 参数来源 | Ask user 逐项问 | **人机交互一轮问清**（行业/阈值档位/权重方案） |
| 输出 | 多空 idea 卡片 + thesis | **候选池数据表 + 入选路径留痕** |

## 输入契约

| 字段 | 来源 | 默认 | 说明 |
|------|------|------|------|
| `sector_name` | 2.1 输出或用户指定 | 必填 | 行业名/关键词（如"银行""半导体""煤炭"） |
| `sector_code` | 2.1 输出（可空） | 空则自动定位 | 板块代码（如 pt01801780）；传入则跳过定位直接取成分 |
| `insurance_cost` | 2.1 输出 | 1.4% | 保险资金成本，用于股息覆盖率 |
| `transmission_brief` | **S2 父层 Step 2b 构造**（可空） | 空则用默认阈值 | 父层从 2.1 overview 提取并推导的筛选指引：`div_yield_floor` / `pb_policy` / `roe_floor` / `strictness` / `exclusion_hints` / `rules` |

- **准入复核**：若 2.1 配置准入结论为"不值得配"，本 skill 拒绝执行（除非用户显式覆盖）。
- **筛选规则优先级（适配声明）**：当父层传入 `transmission_brief` 时，**父层指引 > 本 skill Step 1 Q2 的默认阈值档位**——即 `div_yield_floor` 覆盖 Q2 的股息率阈值、`pb_policy` 覆盖 Q2 的 PB 阈值、`roe_floor` 覆盖 ROE 门槛。Q2 的阈值档位仅作为"未传指引时的默认值"。这是本 skill 作为独立个体与父层编排对接的唯一适配点，核心流水线逻辑不变。
- **场景约束（写死，不提供选项）**：仅 Long、A 股、价值×红利×质量风格、保险资金流动性底线——这些是场景属性而非用户参数。
- **换行业 = 换 `sector_name`**：同一流水线自动完成定位→取池→过滤→排序，无任何行业专属逻辑。

## 固定流程（严格顺序）

### Step 1 · 参数确认（人机交互）

**目的**：一轮问清筛选参数，避免执行中反复打断。使用 AskUserQuestion，**一次最多 4 问**：

| 问题 | 选项 | 说明 |
|------|------|------|
| Q1 行业关键词 | 使用 2.1 的 `sector_name`（推荐）/ 指定新行业 | 决定 Step 2 定位哪个行业；输入 `sector_code` 可跳过定位 |
| Q2 阈值档位 | 标准档（股息≥4% PE≤10 PB≤1.2 市值≥100亿）/ 保守档（股息≥5% PE≤8 市值≥200亿）/ 进取档（股息≥3% PE≤12 市值≥50亿）/ 自定义 | 每档含股息率/PE/PB/市值四阈值；大盘蓝筹档自动叠加（见 Step 4） |
| Q3 策略叠加 | 不叠加（推荐，行业池全量过滤）/ 叠加高股息精选 / 叠加 PB-ROE 精选 | 是否用 `strategy_scan.py` 精选池与行业池做交集收敛（可选层，默认关闭） |
| Q4 评分权重 | 标准（股息40/ROE25/PB20/市值15）/ 均衡（各25）/ 自定义 | 决定 Step 5 评分，也可留到 Step 5 再确认 |

- 用户可全选默认（2.1 行业 + 标准档 + 不叠加 + 标准权重）直接执行；任何一问可跳过，跳过即默认。
- **父层指引优先**：若 S2 父层传入了 `transmission_brief`，其 `div_yield_floor` / `pb_policy` / `roe_floor` 覆盖 Q2 档位的对应阈值——Q2 档位仅作"未传指引时的默认"。执行时以最终生效的阈值（指引 ∪ 档位，指引优先）为准。
- **输出**：`筛选参数包`（行业关键词、四阈值、叠加选项、权重向量）——后续步骤全部使用该参数包，中途不更改。

### Step 2 · 行业池构建（先筛行业，再排序）

**目的**：构建目标行业的完整候选池（universe）。这是流水线的唯一池来源——**不依赖全市场精选池/排行拉深**（那些接口的命中集有限且行业覆盖无保证，见「已知限制」）。

- 固定调用（数据类走 tool function call，见「工具白名单」；**阶段计算/扫描类走 skill 内置脚本**；**板块定位/取池走内置脚本 `scripts/`**，sector_locate/sector_constituents 为跨 skill 同款副本（2.1 也有），各自维护）：
  ```
  # 2a 行业定位：关键词 → 候选板块（自动推荐申万一级，无一级回退二级）
  bash scripts/sector_locate.py --json '{"keyword":"<sector_name>","limit":8}'

  # 2b 取池：板块代码 → 全部成分股（去重）＝ 行业池 universe
  bash scripts/sector_constituents.py --json '{"sector_code":"<recommended>","limit":500}'
  ```
- **人机确认**：`sector_locate.py` 返回候选列表 + recommended，Agent 用 AskUserQuestion 与用户确认板块（验证模式直接采纳 recommended）；若输入契约已带 `sector_code`，跳过 2a 直接 2b。
- **行业池语义**：池内全部股票进入后续补全/过滤/排序；池外股票一律不入选（Q3 选扩展范围时，可并集相关板块成分）。
- **输出**：行业池成分清单（银行实测 42 只全覆盖，含四大行/股份行/城商行/农商行）。

### Step 3 · 池内数据补全

**目的**：对行业池全部股票补全行情/分红/财务字段 + 蓝筹标记，为过滤排序准备。

- 固定调用：
  ```
  quote-batch           {"codes":<池内全部>,"batch_size":10}     # PE/PB/股息率TTM/市值/成交额
  dividend-history      {"codes":<池内全部>,"years":5,"min_pay_years":3}   # 分红持续性 + 年均每股分红
  financial-metrics     {"codes":<池内全部>,"num":1}             # ROE(TTM)/enterprise_type 等
  # 蓝筹标记（汇金/财政部持股 → is_bluechip）：skill 内置脚本（westock label 封装）
  python scripts/label_scan.py --json '{"labels":"shareholder_huijin,shareholder_mof","limit":400}'
  ```
- **5 年平均股息率口径（防 TTM 失真）**：`dividend-history` 计算 `avg_cash_dividend_per_share`（窗口内累计每股分红/年数），与 quote 现价换算为 `avg_dividend_ratio`；过滤与表格中**有效股息率 = max(TTM, 年均口径)**。数据源 TTM 股息率与分红侧口径不一致（如工行 TTM 3.81% vs 分红侧 4.13%），必须以双口径取高者避免误杀。
- **输出**：池内每只股票的补全字段 + 蓝筹标记。

### Step 4 · 质量与合规初检（保险资管刚需）

**目的**：把行业池按保险资金的硬约束过滤一遍。**注意：此处是初检，完整合规检查（集中度/仓位/流动性压力）属于风险合规环节，不在本环节重复实现。**

逐票检查（数据不足时按降级协议处理，不默认通过）：

| 检查项 | 标准 | 依据数据 | 来源工具 |
|--------|------|---------|---------|
| 股息覆盖率 | 有效股息率 / 保险资金成本 ≥ 1.5x | quote 股息率 + insurance_cost | `quote-batch`（覆盖率判定内置 `scripts/candidate_filter.py`） |
| **股息支付持续性** | 近 5 年分红年限 ≥3 年（payout ≤100% 依赖净利合并，本链未合并时标注"待验证"） | 历史分红记录 | `dividend-history`（防"高股息陷阱"：今年高分明年断） |
| 质量门槛 | ROE ≥ 8%（银行/公用事业放宽至 6% 并注明） | 财务指标 | `financial-metrics`（ROE 门槛内置 `scripts/candidate_filter.py`，按 enterprise_type 自动放宽） |
| 财务健康 | 资产负债率不异常（行业可比）、无经营性现金流连续为负 | 财务指标 | `financial-metrics` |
| 流动性门槛 | 市值 ≥ Q2 档位阈值 且 **日均成交额 ≥ 1 亿** | quote 市值/成交额 | `quote-batch`（判定内置 `scripts/candidate_filter.py`） |
| 估值上限 | PE/PB ≤ Q2 档位阈值（允许 PB 破净） | quote PE/PB | `quote-batch`（判定内置 `scripts/candidate_filter.py`） |
| 负面排除 | 非 ST、无退市风险警示、近 12 个月无重大监管处罚/财务造假指控 | 状态标签 + 公开检索（仅对存疑标的） | `scripts/label_scan.py` + `search-external` |

- **双档位机制（2026-08-12 修正，保险资管配置逻辑）**：超大盘央企（汇金/财政部持股且市值 ≥5000 亿，如四大行）按**大盘蓝筹档**执行放宽门槛（股息率线 3.5%、ROE 线 7.5%）——保险资管配四大行的逻辑是类固收稳定性/超大盘承接力/分红确定性，非股息率峰值，单一 TTM 股息率线会误杀。中小标的仍按标准档（股息≥4% ROE≥8%）。
- **执行方式**：硬约束由 `scripts/candidate_filter.py` 一次性逐票判定（纯本地计算，输入为行业池补全字段），输出通过/剔除清单（每只带原因留痕，含档位标注）。股息支付持续性为**独立硬指标**，由 `dividend-history` 判定（pay_years≥min_pay_years），不满足直接剔除留痕，不进入 candidate_filter。
- **输出**：通过初检的标的（预计 8-15 只）+ 每只被剔除原因留痕。

### Step 4.5 · 深度验证（2026-08-13 新增：选股不止跑门槛指标，还要验证质量与可持续性）

**目的**：门槛过滤只保证"当前达标"，深度验证回答"**这分红能不能持续、这盈利稳不稳、这钱从哪来**"——把只跑筛选指标的候选池升级为带质量证据的候选池。对 Step 4 通过标的逐票计算，数据可得性范围内的四个维度：

| 维度 | 计算 | 预警线 | 回答的问题 |
|------|------|--------|-----------|
| 分红率 payout | 5 年均每股分红 / EPS_TTM × 100 | >100% ⚠（分红透支盈利）；80-100% 提示偏高 | 分红是否超过当期盈利？ |
| ROE 持续性 | 近 4 期 ROE TTM 序列 | 任一 < 行业放宽线（6.0）⚠ | 单期达标不算稳，盈利是否持续？ |
| 现金流覆盖分红 | 经营现金流 TTM /（年均每股分红 × 股本） | <1 ⚠（分红无现金流支撑）；负数 ⚠ | 分红是否有真实现金流？还是账面利润？ |
| 资本结构代理 | 归母权益/总资产；贷款/总资产 | 无硬线，供行业可比判断 | 银行资本充足程度、信贷敞口（财报外的不良率/拨备/净息差见下） |

- **数据口径（实测修正 2026-08-13）**：EPS 必须用 **TTM 推算口径**（ROE_TTM × 每股净资产=归母权益/股本）。财报 BasicEPS 是报告期累计值（8 月时最新到 Q1，未年化），直接用会把 payout 算虚高（实测招行 BasicEPS 1.49 → payout 124% 假象；TTM 口径 EPS 5.13 → payout 31% 正常）。`financial-metrics` 已内置该推算（`eps` 字段），原始值留 `eps_basic` 核对。
- **财报外指标边界**：不良贷款率/拨备覆盖率/净息差，westock 三表**无结构化字段**——不编造，列为**待外部佐证项**，经 `search-external` 查年报/公告口径补证（银行候选池表固定附该章节）。
- **执行方式**：e2e 编排脚本内置（`tools/scripts/e2e_22_validation.py` Step 4.5），纯本地计算；flags 预警（⚠ 开头）写入候选池表「深度预警」列，结论进「深度验证明细」表。**预警不自动剔除**（如经营现金流为负的银行可能因会计处理/季节性），但必须留痕进表，供 S3/S4 与人工复核。
- **输出**：每只通过标的的 payout / ROE 近4期 / 现金流覆盖 / 权益占比 / 贷款占比 + 预警 flags + 待外部佐证项清单。

### Step 5 · 候选池排序（权重人机交互）

**目的**：按用户确认的权重对通过初检的池内标的评分排序。权重在 Step 1 Q4 确认过；若当时跳过，此处用 AskUserQuestion 补问 1 次（标准/均衡/自定义）。

- 综合评分（默认标准权重，可交互覆盖；由 `scripts/candidate_scorer.py` 计算，纯本地）：
  ```
  股息率 40% + ROE 25% + 估值吸引力(PB 越低分越高) 20% + 市值 15%
  国资背景 +5 分（保险资金偏好，is_central_ssoe 来自 scripts/label_scan.py：国资委央企 ∪ 汇金持股 ∪ 财政部持股）
  多路径命中 +3 分/条（上限 +9；行业池范式下 paths=行业池单路径，加分恒为 0——机制保留供策略叠加场景）
  ```
- **输出**：Top 8-12 只候选池，按评分降序。

### Step 6 · 输出契约（候选池表）

交付物为一张结构化候选池表（Markdown 表格 + JSON 双格式，供下游程序化消费）：

```
候选池 — 行业：<sector_name>（<sector_code>）  日期：YYYY-MM-DD
范式：行业池优先（sector_locate.py 定位 → sector_constituents.py 取池）→ 池内过滤（标准档+蓝筹档）→ 池内评分排序

| 排名 | 代码 | 名称 | 档位 | 现价 | PE_TTM | PB | 股息率% | 市值(亿) | 日均成交(亿) | 股息覆盖率 | 分红年限 | ROE% | 国资背景 | 入选路径 | 评分 | 深度预警 |
|------|------|------|------|------|--------|-----|---------|----------|--------------|-----------|---------|------|---------|----------|------|---------|
| 1 | 601398 | 工商银行 | 蓝筹 | ... | ... | ... | ... | ... | ... | ... | 5年 | ... | 是 | 行业池 | 88 | 通过 |

深度验证明细（Step 4.5）：| 名称 | 分红率% | ROE近4期% | 现金流覆盖 | 权益占比% | 贷款占比% | 深度验证结论 |
待外部佐证项：不良贷款率 / 拨备覆盖率 / 净息差（westock 无结构化字段，查年报/公告补证）。

附：被剔除标的清单（代码/原因）——供复核，不默认丢弃。
```

**数据契约**：候选池表一次性传递给 S3 竞争格局（peer universe 输入）与 S4 估值（估值对象清单），字段以本表为准。

### Step 7 · 输出层（候选池素材交付）

**目的**：本子 skill 的职责止于**结构化素材**（PoolRow + RejectedRow）——统一交付物「行业配置建议报告」由 S2 父工作流 Step 4b 调用 `memo-builder` 组装，本子 skill 不越权。

| # | 调用（tool_id + args） | 说明 |
|---|------------------------|------|
| 1 | `chart-render` `{"rows": <top_n_list>, "rejected": <rejected_list>, "sector_name": "<sector_name>", "date": "YYYY-MM-DD", "chart_types": ["dividend_bar","div_roe_scatter","pool_stats"]}` | 渲染 3 张 PNG：有效股息率对比 / 股息×ROE 散点 / 池统计。中文字体自动注册（macOS PingFang SC）。输出路径写入 `tools/outputs/charts/`。**不再默认执行**——由 S2 父层决定是否绘图（当前报告模板暂不嵌入图表，chart-render 保留为可选工具）。 |

**可选（仅用户显式要求生成汇报幻灯片时）**：`export-pptx` 生成保险资管风格 PPTX（5 页固定 + 可选可视化页，深蓝 1F3864 + 金 BF9000，股息率≥4% 红字）。险资日常交付是报告/研报文档，不是幻灯片——默认不生成。

**同步机制**：候选池 md 文件自动复制到 `examples/`（按 SKILL.md 样例约定，契约不变）。

## 数据缺口降级协议（信息不足时的处理机制）

**原则**：结构化权威数据（westock）优先；缺口不编造、不跳过，按类型降级并**必须标注来源与日期**。

| 缺口类型 | 典型场景 | 降级路径（按序尝试） | 标注要求 |
|----------|----------|----------------------|----------|
| 板块定位缺口 | sector_locate.py 无申万一级（如半导体） | ① 自动回退申万二级 → ② 概念板块 → ③ 指数成分（index constituent）近似 | 标注"降级板块层级" |
| 行业池空 | 板块成分股为空 | ① 换板块候选 → ② 指数成分近似 → ③ 人工补充名单 | 标注"成分来源" |
| 行情/估值缺口 | quote 空 | ① 重试 1 次 → ② 公开行情源 → ③ 剔除该标的 | 标注"数据缺、已剔除/待补" |
| 分红缺口 | dividend list 空 | ① 缩短窗口（5→3 年）→ ② 公开检索分红公告 → ③ 标注"分红记录待验证" | 标注"待验证" |
| 财务缺口 | financial-metrics 空 | ① 公开检索财报摘要 → ② 该检查项按"不通过"处理（从严） | 标注"非结构化" |
| 负面信息缺口 | 无明确负面/正面证据 | 只对存疑标的检索；无证据视为通过，不扩大检索范围 | 标注"未发现负面" |

- **初检纪律**：股息覆盖率、股息支付持续性两项为硬指标，必须来自结构化数据；无法取得时该标的**降级剔除或标注"待人工验证"**，不通过。

## 工具/脚本白名单（allowed_tools + 内置脚本）

**分类原则（2026-08-12 精简 + 08-13 两表化）**：`tools/` 只放「跨 skill 共用 **且** 有强业务含义」的模块（数据查询类 + 通用呈现类 + 强计算）；
本 skill 流水线专属的阶段计算/扫描逻辑下沉为 `scripts/` 内置脚本（Agent 用 Bash 执行，不注册为 tool）；
跨 skill 同款的定位/透传模块（sector_locate/sector_constituents）同样下沉 `scripts/` 内置脚本——各自在 2.1/2.2 下保留副本，不设共享目录。
工具用 function call（name=tool_id），脚本用 Bash `--json` CLI，统一输出标准结果包 status/data/evidence/warnings/error/trace_id。

### 数据/呈现类工具（tool function call，name=tool_id，args=JSON）

| tool_id | 含义 | 关键参数（args） | 状态 |
|---------|------|------------------|------|
| `quote-batch` | Step 3 行情补全：PE/PB/股息率TTM/市值/成交额——自动分批 ≤10、snake_case 口径统一、失败批次单独记录（与 2.1 共用） | `{"codes":["..."],"batch_size":10}` | ✅ 已建 |
| `dividend-history` | Step 3 分红持续性 + 5 年均每股分红：pay_years + sustainable + avg_cash_dividend_per_share——**股息支付持续性硬指标**来源 | `{"codes":["..."],"years":5,"min_pay_years":3}` | ✅ 已建 |
| `financial-metrics` | Step 3 财务指标：ROE(TTM)/近N期ROE历史/负债率/权益占比/贷款占比/经营现金流(TTM)/EPS(TTM推算)/股本/enterprise_type（三表合并）——ROE 硬指标来源，enterprise_type 供初检 ROE 自动放宽；`eps` 为 TTM 推算（ROE_TTM×每股净资产，供 Step 4.5 payout），原始 BasicEPS 在 `eps_basic` | `{"codes":["..."],"num":4}` | ✅ 已建 |
| `search-external` | Step 4 负面排除降级出口：检索契约 → 强制 title/url/date，缺来源剔除（**防编造**；与 2.1 共用） | `{"query":"...","max_results":5}` | ✅ 已建 |
| `chart-render` | Step 7 候选池可视化：股息率对比/散点/池统计 3 张 PNG（PingFang SC 中文字体，品牌深蓝金配色）——**不再默认执行**，由 S2 父层决定是否绘图 | `{"rows":[...],"rejected":[...],"sector_name":"银行","chart_types":["dividend_bar","div_roe_scatter","pool_stats"]}` | ✅ 已建（可选，父层决定） |
| `export-pptx` | 可选：候选池汇报 PPTX（封面/范式概览/TopN 表/图表/剔除留痕/风险提示，深蓝 1F3864 + 金 BF9000，涨红跌绿）——**仅用户显式要求时调用** | `{"rows":[...],"rejected":[...],"charts":[...],"sector_name":"银行","insurance_cost":1.4}` | ✅ 已建（可选，默认不调用） |
| `memo-builder` | 由 S2 父工作流 Step 4b 调用：overview+transmission_brief+pool+rejected+allocation_advice → 行业配置建议报告 md（4 章论证链；配置准入不通过场景自动降级「不建议配置」结论） | `{"sector_name":"银行","date":"...","overview":{...},"transmission_brief":{...},"pool":[...],"rejected":[...],"allocation_advice":{...}}` | ✅ 已建（父层调用，本子 skill 不直接调用） |

### 内置脚本（skill 专属阶段逻辑 / 跨 skill 同款副本，Bash 执行，不注册为 tool）

位于 `scripts/` 下，调用方式统一：`python scripts/<name>.py --json '<参数JSON>'`（或 stdin 传 JSON），
输出与工具一致的标准结果包 JSON（status/data/evidence/warnings/error/trace_id）。
sector_locate / sector_constituents 为跨 skill 同款脚本（2.1 也有副本，各自维护），证据统一标注「2.2 skill 脚本」。

| 脚本 | 含义 | 关键参数（--json） |
|------|------|--------------------|
| `sector_locate.py` | Step 2a 行业定位**执行壳**：关键词 → 候选板块（申万一级→二级→概念三级搜索 + 指数候选 + 合并去重），输出 `{sectors, indices, recommended}`。定位规则（优先申万一级、无一级回退二级）是策略见 Step 2 与 2.1 Step 1，本脚本只保证执行稳定、结构不漂移 | `{"keyword":"银行","limit":8}` |
| `sector_constituents.py` | Step 2b 行业池**执行壳**：板块代码 → 全部成分股（去重），透传型无业务判断 | `{"sector_code":"pt01801780","limit":500}` |
| `candidate_filter.py` | Step 4 初检：股息率/PE/PB/市值/流动性/覆盖率/ROE 七项硬约束逐票判定 + 原因留痕（纯本地；ROE 按 enterprise_type 自动放宽；含大盘蓝筹档参数）——**股息覆盖率硬指标判定处** | `{"candidates":[...],"insurance_cost":1.4,"min_dividend":4.0,"max_pe":10,"max_pb":1.2,"min_market_cap":100,"min_amount":100000000,"min_coverage":1.5,"min_roe":8.0,"roe_relaxed":6.0,"bluechip_market_cap":5000,"bluechip_min_dividend":3.5,"bluechip_min_roe":7.5}` |
| `candidate_scorer.py` | Step 5 评分：因子归一化加权 + 国资+5 + 多路径+3/条（仅第 2 条起，上限+9），输出 Top N（纯本地） | `{"candidates":[...],"top_n":12,"weights":{"dividend":0.4,"roe":0.25,"valuation":0.2,"market_cap":0.15}}` |
| `label_scan.py` | Step 3/5 标签：汇金/财政部持股→蓝筹标记；国资委央企∪汇金∪财政部→国资加分（westock label 封装；limit 上限 1000，汇金池 313 只） | `{"labels":"shareholder_huijin,shareholder_mof","limit":400}` |
| `strategy_scan.py` | 可选叠加（Q3）：预置策略选股（high_dividend/pb_roe）——**不作池来源，仅行业池×策略交集收敛用**（westock strategy 封装） | `{"strategy":"high_dividend","limit":25}` |
| `ranking_scan.py` | 可选叠加：全市场排行扫描（默认 fin_valuation），字段标准化为 quote 侧口径（westock ranking 封装） | `{"metric":"fin_valuation","asc":true,"limit":20}` |
| `intersect_with_sector.py` | 可选叠加（Q3）：多路径候选并集去重 ∩ 板块成分，输出入选路径标记（纯本地） | `{"paths":[{path,items}],"sector_stocks":[{code,name}],"min_hits":1}` |

**数据流依赖**：sector_locate.py（定位）→ sector_constituents.py（行业池）→ quote-batch + dividend-history + financial-metrics + label_scan.py（池内补全+蓝筹标记）→ dividend-history 持续性硬剔除 → candidate_filter.py（七项初检，标准+蓝筹档）→ label_scan.py（国资加分标注）→ candidate_scorer.py（评分）→ 候选池表。（Q3 叠加时：strategy_scan.py → intersect_with_sector.py 与行业池交集，其余不变。）

**字段名对照（易错点）**：`strategy/ranking` 侧源字段为 `PE_TTM / DIV_TTM / PB_LF`（中文列名+大写，ranking_scan.py 已映射）；`quote` 侧为 `pe_ratio / pb_ratio / dividend_ratio_ttm`。本 skill 内统一以 quote 侧为准做字段标准化（Step 3/4/5 全部用 quote 侧口径）；股息率用有效口径（TTM 与 5 年均值取较高者）。

**已知限制（实测 2026-08-12）**：
- 申万一级「银行」板块（pt01801780）成分 **42 只全覆盖**（四大行/股份行/城商行/农商行）——行业池范式的主路径；
- 「半导体」等细分行业**无申万一级**（属申万二级 pt01801081）→ sector_locate.py 自动回退申万二级；个别关键词匹配行为：如「电力」→SW1 电力设备、「白酒」→SW2 非白酒——**recommended 只是首候选，人机确认环节必须核对候选列表**（sector_locate.py 已返回全部 SW1/SW2/概念候选）；
- `sector search --scope` 输出中文列名（代码/名称/分类），westock_client.sector_search 已归一化为 code/name/category（sector_locate.py 内部处理，Agent 无需感知）；
- 预置 strategy 精选池不含银行（high_dividend 仅 10 只、pb_roe 仅 4 只且银行零命中）→ 不作池来源，仅可选叠加；
- ranking `--universe` 板块过滤未生效（返回全市场）→ 板块限定由行业池范式天然实现（先取池再过滤）；
- `label shareholder_central_state`（国资委央企）**不含四大行** → 蓝筹判定/国资加分必须用 shareholder_huijin（汇金，313 只）与 shareholder_mof（财政部，7 只）并集；
- `financial-metrics` 的 name 字段恒为空（finance 批量接口只返 symbol）→ 候选池表名称一律取自行业池成分清单，不依赖 finance 侧；
- **EPS 口径陷阱（实测 2026-08-13）**：财报 BasicEPS 是报告期累计值（8 月时最新为 Q1，未年化），直接用会把 payout 算虚高（招行 124% 假象）→ `financial-metrics.eps` 已改 **TTM 推算口径**（ROE_TTM × 每股净资产=归母权益/股本），原始 BasicEPS 在 `eps_basic` 仅供核对，勿用原始值做年化比率；
- `financial` CLI 命令实际为 `finance`（本表工具/脚本已按实际封装，SKILL.md 历史表述以工具为准）。

## 重要说明

- **候选池 ≠ 投资建议**——本环节只做初筛，每只标的的竞争格局（S3）、估值（S4）、合规硬约束（风险环节）均未完成。
- 原版 idea-generation 的 Short/Growth/Special Situation/主题扫描四条线**整体弃用**，如后续需要主题型机会，另立场景，不混入本流水线。
- 数据源为 westock-tool + westock-data（腾讯自选股接口）；命令返回空或字段缺失（`---`）时按降级协议处理，不编造。
