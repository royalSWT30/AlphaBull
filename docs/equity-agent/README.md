# 保险资管权益 · S2 行业配置工作流（equity-agent）

> 版本：v2026-08-13 ｜ 形态：Skill 包（3 个）+ 工具集（8 个）+ 编排脚本（4 个）
> 适用场景：保险资管权益基金——绝对收益导向、长期资金、低风险容忍、高股息/红利/价值风格、强合规约束

---

## 1. 这是什么

一套自上而下的**行业配置决策流水线**，输入一个行业关键词，输出一份可交付的配置建议报告：

```
行业关键词 ──► [2.1 市场概览] ──► [父层信息提取] ──► [2.2 标的初筛] ──► [父层配置建议] ──► [4 章报告]
                值得配吗？            筛选指引            配哪些？            怎么配？          结论+证据
```

- **2.1 市场概览**：板块定位 → 行业规模 → 行业结构 → 估值水位 → 宏观 → 资金适配 → **配置准入判定**（通过 / 不通过 / 有条件通过 / 数据不足）
- **2.2 标的初筛**：行业池 → 规则过滤 → 评分排序 → **深度验证四维度**（分红质量 / 盈利持续性 / 现金流覆盖 / 资本结构）
- **父层**：组装筛选指引与配置建议，驱动 memo-builder 生成 4 章报告（结论先行 → 行业判断 → 选股方案 → 配置建议与风险跟踪）

## 2. 目录结构

```
skills/
├── s2-industry-panorama/      父 skill（编排者：信息提取 + 配置建议 + 报告组装）
├── s2-1-market-overview/      子 skill 2.1：市场概览（SKILL.md + scripts/ + tests/）
└── s2-2-stock-screening/      子 skill 2.2：标的初筛（SKILL.md + scripts/ + tests/ + examples/）
tools/
├── common/                    共享库（result_package 标准结果包 / pool_schema 契约 / westock_client）
├── scripts/                   编排脚本（run_21 / e2e_22 / e2e_s2_report / e2e_21_validation）
├── outputs/                   运行产物落盘处（含 08-13 示例产物）
└── <tool_id>/                 8 个工具，每个 = TOOL.yaml + src/ + models/ + tests/ + README.md
```

### 工具清单（8 个）

| tool_id | 职责 | 关键点 |
|---|---|---|
| quote-batch | 批量行情 | 自动分批 ≤10 只；字段 snake_case；`---` → None |
| calc-insurance-metrics | 保险口径指标 | 加权股息率 / 破净比例 / 红利覆盖率（≥1.5x 强覆盖） |
| search-external | 外部检索 | 强制 title/url/date 契约，数据缺口降级 |
| dividend-history | 分红持续性 | 年均每股分红 / 连续派现年数 |
| financial-metrics | ROE/三表 | `eps`=EPS_TTM 推算（见 §7 口径），`eps_basic`=报告期 BasicEPS |
| chart-render | 图表 | 非默认执行，由父层决定 |
| export-pptx | PPT 导出 | 仅显式要求时调用 |
| memo-builder | 报告组装 | 4 章论证链 + 指标解释库 + 风险跟踪库 |

## 3. 依赖环境

| 依赖 | 说明 |
|---|---|
| WorkBuddy / Qwen-Agent | 工具基类框架（`tools/common/result_package.py` 的 BaseTool）；接入其他框架只换基类，业务代码零改动 |
| westock-data / westock-tool | 腾讯自选股数据接口（node CLI 封装），行情/板块/财务/分红/宏观数据源 |
| Python ≥ 3.11 | 运行脚本与工具；pydantic 2.x（models/ 契约） |

> 本包**不含** westock 数据源本体——需已装 WorkBuddy 并配置 westock-data/westock-tool。也可对接本仓库 `data_service` 的证据层数据源。

## 4. 安装部署

**保持 `skills/` 与 `tools/` 同级**（skill 内部脚本与编排脚本按相对路径引用，勿打散）：

```bash
# 1) Skill 包 → 用户级 skills 目录
cp -R skills/s2-industry-panorama  ~/.workbuddy/skills/
cp -R skills/s2-1-market-overview  ~/.workbuddy/skills/
cp -R skills/s2-2-stock-screening  ~/.workbuddy/skills/

# 2) 工具集 → 项目根目录下
cp -R tools  <你的项目根目录>/tools
```

## 5. 运行方式（三步）

```bash
# ① 2.1 市场概览（产出概览卡 + 准入结论 + 结构化 overview JSON）
python tools/scripts/run_21_market_overview.py

# ② 2.2 标的初筛（默认以银行行业池演示；industry/insurance_cost 在脚本顶部可配）
python tools/scripts/e2e_22_validation.py

# ③ S2 完整链路（真实编排：run21 → 筛选指引 → run22 → 配置建议 → 4 章报告）
python tools/scripts/e2e_s2_report.py
```

产物统一落盘 `tools/outputs/`：`2.1-市场概览-<行业>-<日期>.md`、`2.1-overview-<日期>.json`、`2.2-候选池-<行业>-<日期>.md`、`2.2-result-<行业>-<日期>.json`、`S2-行业配置建议报告-<行业>-<日期>.md`。

> 2.1 的板块定位是**人机交互**步骤（候选板块/相关板块/指数成分近似/其他需人工确认）；编排脚本内固化行业关键词以便自动化演示。

## 6. 测试

pytest 按目录分别运行（避免各工具 models/src 模块名冲突）：

```bash
cd tools && for d in quote-batch calc-insurance-metrics search-external dividend-history \
  financial-metrics chart-render export-pptx memo-builder; do python -m pytest $d/tests/ -q; done
cd skills && python -m pytest s2-1-market-overview/scripts/tests/ -q
cd skills && python -m pytest s2-2-stock-screening/scripts/tests/ -q
```

当前基线：**8 工具 39 + s2-1 15 + s2-2 49 = 103 项全通过**。

## 7. 关键口径与设计约定（务必阅读）

1. **术语体系**：配置准入结论用 **通过 / 不通过 / 有条件通过 / 数据不足**（不用「闸门放行」类黑话）。`gate_signal` 值域与判定函数 `_is_blocked()` 与此一致。
2. **EPS_TTM 推算口径**：8 月中报未出时，财报 BasicEPS 为 Q1 累计值、未年化，直接算分红率会虚高（实测招行 124% 假象）。`financial-metrics` 的 `eps` = **ROE_TTM × 每股净资产（归母权益/股本）** 推算；原始 BasicEPS 保留在 `eps_basic` 仅作核对。分红率落在 15-35% 为正常区间，>100% 预警。
3. **深度验证四维度**（2.2 对通过初筛的标的）：分红率（年均每股分红/EPS_TTM）、ROE 近 4 期持续性、经营现金流覆盖分红（<1 预警）、资本结构代理（归母权益/总资产、贷款/总资产）。预警结果内嵌 `PoolRow.deep_validation`，传导进父层报告第三章。
4. **证据链纪律**：每个工具返回标准结果包 `status|data|evidence|warnings|error|trace_id`，`evidence` 必带 `source_id/source_type/as_of/locator/query_or_method`；计算类证据透传 `LOCAL_CALC`；无来源事实不写入报告。
5. **数据边界**：不良率 / 拨备覆盖率 / 净息差前瞻 / 分红政策变化等 **westock 数据源不可得**，走 search-external 降级并标注来源，或列入报告「待外部佐证项」——**不编造**。

## 8. 已知限制

- westock 部分子命令不可用（sector info 子命令、strategy/ranking 的 --universe 参数）；kline `period=year` 返回**最新在前**（倒序陷阱，脚本已固化先正序再算 yoy）。
- 深度验证的资本结构维度用「贷款/总资产」作**代理**（贷款额可得性优先），非标准杠杆指标。
- 报告解释层（第二章指标解读 / 第四章风险论证）来自 memo-builder 内置知识库，按文本最先出现的指标名匹配；新增指标需同步扩充 `_METRIC_EXPLAINER` / `_RISK_TRACKER`。

---
*本工作流为 AlphaBull 仓库 equity-agent 部分；运行示例见 `tools/outputs/`（银行 08-13 全链路产物）。*
