"""行业配置建议报告组装工具：把 2.1 概览 + 父层筛选指引 + 2.2 候选池 + 父层配置建议
合成一份按目的组织的完整报告。

这是 S2 父层编排的统一交付终点——回答「审视一个行业 → 给出选股配置建议」。

架构定位（关键）：
- 2.1 / 2.2 是独立个体，各自只管自己的子问题；
- 信息提取、筛选指引构造、配置建议生成、报告组装全部是父层职责；
- memo-builder 只负责按目的把父层各步产物组装成一份完整报告，不做业务判断。

报告 4 章（按论证顺序，不是按流程顺序）：
  一、结论先行    配不配 / 配什么 / 怎么配（一条论证线）
  二、行业判断    为什么值得/不值得 + 每个指标「在说什么/怎么看」+ 结尾传导衔接
  三、选股方案    先规则后标的（规则表带来源与推导理由 → 候选池表）
  四、配置建议与风险跟踪  分层/仓位/再平衡 + 风险（含为什么是风险/跟踪信号）+ 后续跟踪

配置准入不通过场景自动降级：只出一/二/四章（结论=不建议配置），不生成三章。

解释层设计（2026-08-13）：报告不满足于「只给数值」，每个关键指标附「在说什么」（指标含义）
与「怎么看」（保险资金视角的解读方法），每条风险附「为什么是风险/跟踪什么信号」——
这部分专业解释来自模板内置知识库（_METRIC_EXPLAINER / _RISK_TRACKER），不依赖外部数据。
"""

# ─────────────── LLM 内置知识 → 模板预置解释库（不依赖外部数据） ───────────────
# 第二章「核心指标解读」：指标 → 这个指标在说什么 / 保险资金视角怎么看
_METRIC_EXPLAINER = {
    "红利覆盖率": {
        "what": "行业每年产生的股息现金流，是负债端资金成本的几倍。它是判断「值不值得配」的第一指标——回答「即便股价一年不涨，光靠分红能不能覆盖我的钱成本」。",
        "how": "≥1.5x 为强覆盖：仅分红即产生正利差，是绝对收益中最确定的一块；1.0–1.5x 仅可覆盖，须精选个股；<1.0x 则股息现金流不足以覆盖成本，不符合保险资金底线。",
    },
    "加权股息率": {
        "what": "以市值为权重加权的行业平均股息率，代表买入行业一篮子股票后每年能拿到的现金分红收益率。",
        "how": "与资金成本对比看利差——股息率高于成本的部分即「类固收替代」的确定性收益。注意市值加权下大行权重高，个别样本可能因股价下跌被动抬升股息率，须在 2.2 核查分红可持续性。",
    },
    "破净": {
        "what": "股价低于每股净资产（PB<1）的股票占比，衡量市场对行业资产定价是否低于账面价值。",
        "how": "破净比例高通常反映市场担忧资产质量（如银行的地产/城投敞口）而非单纯折价。破净≠便宜：若不良暴露超预期，净资产被下修，低 PB 会从价值陷阱变估值陷阱。",
    },
    "PE": {
        "what": "行业加权市盈率，衡量为每 1 元盈利支付的价格，是估值绝对水平的核心刻度。",
        "how": "PE<10 + PB<1 + 破净比例高三者同向，通常指向估值绝对低位；但无历史分位佐证时只能做绝对位判断，无法回答「相对自身历史贵不贵」，需外部检索补分位。",
    },
    "集中度": {
        "what": "市值前 10 成分股占行业总市值的比例，衡量行业龙头主导程度。",
        "how": "集中度高 = 买板块≈买龙头：配置效率高、龙头分红政策稳定（多年 30% 左右分红率）；但个股分散度有限，若大行调整分红政策，板块股息率整体下修——须设单一个股集中度上限。",
    },
    "红利溢价": {
        "what": "红利风格相对全市场的超额收益及其历史分位，衡量红利风格的拥挤程度。",
        "how": "分位 60+ 说明红利风格已运行到历史中高位，市场风格切换至成长/科技时红利板块短期可能跑输——不改变「值得配」的现金流逻辑，但影响配置节奏：分批建仓、不追高。",
    },
    "成长性": {
        "what": "行业近年年线涨跌的近似增速，用于确认资产风格（低成长高股息 vs 高成长）。",
        "how": "低成长高股息正是保险资金（求稳定现金流而非高弹性）的匹配画像；组合超额收益主要来自股息与估值修复而非盈利增长，2.2 阶段不必追求高成长因子。",
    },
}

# 第四章「风险跟踪点」：风险 → 为什么是风险 / 跟踪什么信号
_RISK_TRACKER = {
    "净息差": {
        "why": "净息差是银行利润的根本来源，持续收窄直接压制营收与分红能力——而分红能力的根基是利润。",
        "track": "跟踪季度净息差与营收增速：息差企稳→加仓信号；持续收窄→减仓信号。",
    },
    "破净": {
        "why": "破净反映市场对资产质量的担忧；若不良暴露超预期，净资产被下修，低 PB 从价值陷阱变估值陷阱。",
        "track": "跟踪不良贷款率、拨备覆盖率：不良抬头或拨备下滑即预警。",
    },
    "集中度": {
        "why": "高集中度意味着组合分散度有限，单一大行的分红政策调整会拖累板块整体股息率。",
        "track": "跟踪大行分红率政策（资本新规约束）与监管要求变化。",
    },
    "风格": {
        "why": "红利风格拥挤度高时，市场风格切换会带来短期回撤，虽不改现金流逻辑但影响持有体验。",
        "track": "跟踪红利指数相对全市场的超额收益分位与风格动量。",
    },
}

# 通用兜底（未命中关键词时）
_DEFAULT_RISK_TRACK = {"why": "该风险若兑现将直接影响股息现金流或净资产，属于保险资金低风险容忍度下不可忽视的尾部因素。",
                       "track": "跟踪相关行业数据与公告，出现拐点信号时及时复核配置。"}


import os
from datetime import date as _date

from common.result_package import BaseTool, ResultPackage, Evidence
from common.pool_schema import PoolRow, RejectedRow

from models.schema import MemoQuery, MemoResult, OverviewInput, TransmissionBrief, AllocationAdvice

# 配置准入结论 → 报告结论映射
_GATE_TO_CONCLUSION = {
    "通过": "值得配置",
    "有条件通过": "值得配置（有条件）",
    "不通过": "不建议配置",
    "数据不足": "数据不足，需人工确认",
}

# 章节标题（固定顺序，按论证链而非流程）
_SECTIONS = [
    "结论先行",
    "行业判断",
    "选股方案",
    "配置建议与风险跟踪",
]


def _fmt(v: float | None, suffix: str = "", digits: int = 2, dash: str = "—") -> str:
    """数值格式化：None → 破折号。"""
    if v is None:
        return dash
    return f"{v:.{digits}f}{suffix}"


def _explain_point(point: str) -> str:
    """命中指标名 → 返回「在说什么 / 怎么看」解释块（模板内置知识，不依赖外部数据）。

    同一句可能含多个指标词（如「加权 PE 6.03 …破净高…」），取文本中**最先出现**的指标，
    避免「破净」抢在「PE」之前命中。
    """
    hits = [(point.find(k), k) for k in _METRIC_EXPLAINER if k in point]
    if not hits:
        return ""
    _, k = min(hits)
    v = _METRIC_EXPLAINER[k]
    return (
        f"\n\n  > **{k}在说什么**：{v['what']}\n"
        f"  > **怎么看**：{v['how']}"
    )


def _explain_risk(risk: str) -> str:
    """命中风险关键词 → 返回「为什么是风险 / 跟踪什么信号」解释块。"""
    for k, v in _RISK_TRACKER.items():
        if k in risk:
            return f"\n  - *为什么是风险*：{v['why']}\n  - *跟踪信号*：{v['track']}"
    return f"\n  - *为什么是风险*：{_DEFAULT_RISK_TRACK['why']}\n  - *跟踪信号*：{_DEFAULT_RISK_TRACK['track']}"


def _is_blocked(q: MemoQuery) -> bool:
    """配置准入不通过判定（不通过 → 报告只出一/二/四章）。"""
    return q.overview.gate_signal == "不通过"


def _build_summary(q: MemoQuery) -> tuple[str, str]:
    """生成结论先行：返回 (结论, 一条论证线)。

    论证线 = 行业判断 → 传导 → 选股 → 配置，一条串起来，不是要点罗列。
    """
    gate = q.overview.gate_signal
    conclusion = _GATE_TO_CONCLUSION.get(gate, "数据不足，需人工确认")
    ov = q.overview

    if _is_blocked(q):
        reason = (
            f"配置准入结论为「不通过」：{ov.gate_reason or '红利覆盖率或估值硬指标不达标，不满足保险资金绝对收益底线'}。"
            "建议暂缓配置，待行业数据改善后重评。"
        )
        return conclusion, reason

    # 行业判断部分
    parts = []
    if ov.dividend_coverage is not None:
        parts.append(f"红利覆盖率 {ov.dividend_coverage:.2f}x（{ov.coverage_level}）")
    if ov.break_net_ratio is not None:
        parts.append(f"破净比例 {ov.break_net_ratio:.1f}%")
    if ov.weighted_dividend_yield is not None:
        parts.append(f"加权股息率 {ov.weighted_dividend_yield:.2f}%")
    industry_part = "、".join(parts) if parts else (ov.gate_reason or "关键指标通过配置准入")

    # 传导衔接部分
    brief = q.transmission_brief
    transmission_part = ""
    if brief and brief.div_yield_floor is not None:
        transmission_part = f"；据此将股息率门槛锚定 {brief.div_yield_floor:.1f}%"

    # 选股部分
    stock_part = ""
    if q.pool:
        top_names = "、".join(r.name for r in q.pool[:3])
        stock_part = f"；从 {ov.pool_size} 只中筛出 Top {len(q.pool)}（前三：{top_names}）"

    # 配置部分
    advice_part = ""
    if q.allocation_advice and q.allocation_advice.layering:
        advice_part = f"；建议 {q.allocation_advice.layering[0]}"

    reason = f"{industry_part}{transmission_part}{stock_part}{advice_part}。"
    return conclusion, reason


def _section_1(q: MemoQuery) -> str:
    """一、结论先行——结论 + 一条论证线 + 关键数字表。"""
    conclusion, reason = _build_summary(q)
    ov = q.overview
    cost = _fmt(q.insurance_cost, "%") if q.insurance_cost is not None else "—"
    rows = [
        "## 一、结论先行",
        "",
        f"**结论：{conclusion}**",
        "",
        f"> {reason}",
        "",
        "| 关键数字 | 数值 |",
        "|---|---|",
        f"| 行业池规模 | {ov.pool_size} 只 |",
        f"| 市值加权股息率 | {_fmt(ov.weighted_dividend_yield, '%')} |",
        f"| 破净比例 | {_fmt(ov.break_net_ratio, '%', digits=1)} |",
        f"| 红利覆盖率 | {_fmt(ov.dividend_coverage, 'x')}（{ov.coverage_level}） |",
        f"| 保险资金成本 | {cost} |",
    ]
    if ov.weighted_pe is not None:
        rows.append(f"| 板块加权 PE | {_fmt(ov.weighted_pe, 'x')} |")
    if ov.weighted_pb is not None:
        rows.append(f"| 板块加权 PB | {_fmt(ov.weighted_pb, 'x')} |")
    if ov.top10_concentration is not None:
        rows.append(f"| top10 集中度 | {_fmt(ov.top10_concentration, '%', digits=1)} |")
    rows.extend([
        "",
        f"> 生成日期 {q.date}　｜　板块 {q.sector_name}（`{ov.sector_code}`）　｜　基准指数 {ov.index_name or '—'}",
        "> 数据来源：westock 行情接口（实时）＋ 本地计算（LOCAL_CALC）",
        "",
    ])
    return "\n".join(rows)


def _section_2(q: MemoQuery) -> str:
    """二、行业判断——行业数据 + 核心解读 + 结尾传导衔接（缝合线）。"""
    ov = q.overview
    rows = [
        "## 二、行业判断",
        "",
        f"**配置准入结论：{ov.gate_signal}**　｜　{ov.gate_reason or '—'}",
        "",
    ]
    if ov.overview_points:
        rows.append("### 核心指标解读（保险资金视角）")
        rows.append("")
        rows.append("每个指标先给数值，再解释「这个指标在说什么、保险资金怎么看」——不只给结论，给出判断依据：")
        rows.append("")
        for i, p in enumerate(ov.overview_points, 1):
            rows.append(f"{i}. {p}{_explain_point(p)}")
        rows.append("")

    # 传导衔接（融合在第二章结尾，衔接第三章）——这是 2.1→2.2 的缝合线
    brief = q.transmission_brief
    if brief and not _is_blocked(q):
        rows.append("### 从行业结论到筛选规则")
        rows.append("")
        rows.append("基于上述行业判断，将行业结论传导为个股筛选参数（作为 2.2 标的初筛的输入）：")
        rows.append("")
        if brief.rules:
            rows.append("| 规则 | 阈值 | 来源 | 推导理由 |")
            rows.append("|---|---|---|---|")
            for r in brief.rules:
                rows.append(f"| {r.rule} | {r.threshold} | {r.source} | {r.rationale} |")
            rows.append("")
        if brief.strictness:
            strictness_note = "覆盖强 → 精选个股" if brief.strictness == "精选" else "覆盖边缘 → 广覆盖保数量"
            rows.append(f"严格度：**{brief.strictness}**（{strictness_note}）")
            rows.append("")
        rows.append("> 以上筛选指引由父层从 2.1 行业判断中提取并构造，作为 2.2 的输入上下文，进入第三章选股方案。")
        rows.append("")
    return "\n".join(rows)


def _tier_cn(tier: str) -> str:
    """档位显示中文：standard=标准档 / bluechip=大盘蓝筹档。"""
    return {"standard": "标准档", "bluechip": "蓝筹档"}.get(tier, tier)


def _section_3(q: MemoQuery) -> str:
    """三、选股方案——先规则后标的。"""
    if not q.pool:
        return "## 三、选股方案\n\n（配置准入未通过或无候选，本章不生成。）\n"

    rows = [
        "## 三、选股方案",
        "",
        "### 1. 选股规则",
        "",
    ]

    # 规则表（来自 transmission_brief）
    brief = q.transmission_brief
    if brief and brief.rules:
        rows.append("| 规则 | 阈值 | 来源 |")
        rows.append("|---|---|---|")
        for r in brief.rules:
            rows.append(f"| {r.rule} | {r.threshold} | {r.source} |")
        rows.append("")
    else:
        rows.append("> 筛选规则详见第二章结尾「从行业结论到筛选规则」。")
        rows.append("")

    # 剔除汇总（一句，不下沉明细）
    if q.rejected:
        rows.append(
            f"> 行业池 {q.overview.pool_size} 只中，{len(q.rejected)} 只未通过初筛（明细见审计 JSON），"
            f"通过 {len(q.pool)} 只进入候选池。"
        )
        rows.append("")

    # 选出的标的
    rows.append("### 2. 选出的标的")
    rows.append("")
    rows.append(
        "| 排名 | 代码 | 名称 | 档位 | 有效股息率 | PE_TTM | PB | ROE_TTM | 总市值(亿) | 覆盖率(x) | 评分 | 深度预警 |"
    )
    rows.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in q.pool:
        deep = r.deep_validation or {}
        flags = deep.get("flags") or []
        warn = "；".join(flags) if flags else ("通过" if deep else "—")
        rows.append(
            f"| {r.rank} | {r.code} | {r.name} | {_tier_cn(r.tier)} | "
            f"{_fmt(r.dividend_ratio_ttm, '%')} | {_fmt(r.pe_ttm, 'x')} | {_fmt(r.pb_ratio, 'x')} | "
            f"{_fmt(r.roe_ttm_pct, '%')} | {_fmt(r.market_cap)} | {_fmt(r.dividend_coverage, 'x')} | "
            f"{_fmt(r.score, '', digits=1)} | {warn} |"
        )
    rows.append("")
    rows.append("> 评分 = 股息率/ROE/覆盖率/央企/连续分红等多因子加权，仅作初筛排序，**不构成投资建议**。")
    rows.append("")

    # 深度验证明细（2.2 Step 4.5：分红质量/盈利持续性/现金流覆盖/资本结构）
    deep_rows = [r for r in q.pool if r.deep_validation]
    if deep_rows:
        rows.append("### 3. 深度验证明细（分红质量 / 盈利持续性 / 现金流覆盖 / 资本结构）")
        rows.append("")
        rows.append("初筛通过不代表可投——以下四项回答「高股息是否可持续」：分红是否透支盈利、盈利是否持续、")
        rows.append("经营现金流能否覆盖分红、资本结构是否稳健。⚠ 项为预警，须在配置前人工复核。")
        rows.append("")
        rows.append("| 名称 | 分红率%(5年均分红/EPS_TTM) | ROE近4期%(持续线≥6.0) | 现金流覆盖(经营CF_TTM/分红总额) | 权益占比% | 贷款占比% | 深度验证结论 |")
        rows.append("|---|---|---|---|---|---|---|")
        for r in deep_rows:
            d = r.deep_validation
            hist = d.get("roe_history") or []
            hist_s = "/".join(f"{h:g}" for h in hist) if hist else "待验证"
            flags = d.get("flags") or []
            rows.append(
                f"| {r.name} | {_fmt(d.get('payout_pct'), '%')} | {hist_s} "
                f"| {_fmt(d.get('cashflow_cover'), '')} "
                f"| {_fmt(d.get('equity_ratio_pct'), '%')} | {_fmt(d.get('loan_ratio_pct'), '%')} "
                f"| {'；'.join(flags) if flags else '通过'} |"
            )
        rows.append("")
        rows.append("> 口径：payout = 5 年均每股分红 / EPS_TTM（ROE_TTM×每股净资产推算）。8 月中报未出、BasicEPS 仅到 Q1 未年化，")
        rows.append("> 直接用会把分红率算虚高（如招行 124% 假象）→ 已统一 TTM 推算口径；原始 BasicEPS 留 eps_basic 字段核对。")
        rows.append("")
        rows.append("**待外部佐证项**（westock 三表无结构化字段，须查年报/公告补证，不编造）：不良贷款率 / 拨备覆盖率 / 净息差（财报外指标）、")
        rows.append("分红政策前瞻（资本新规约束下的派息率规划）——建议经外部检索补证后进入最终决策。")
        rows.append("")
    return "\n".join(rows)


def _section_4(q: MemoQuery) -> str:
    """四、配置建议与风险跟踪——配置建议 + 风险 + 后续 + 证据链。"""
    rows = [
        "## 四、配置建议与风险跟踪",
        "",
    ]

    # 配置建议（父层生成）
    advice = q.allocation_advice
    if advice and not _is_blocked(q):
        rows.append("### 1. 配置建议")
        rows.append("")
        if advice.layering:
            rows.append("**分层策略**：")
            for layer in advice.layering:
                rows.append(f"- {layer}")
            rows.append("")
        if advice.position_cap:
            rows.append(f"**仓位上限**：{advice.position_cap}")
            rows.append("")
        if advice.rebalance_trigger:
            rows.append(f"**再平衡**：{advice.rebalance_trigger}")
            rows.append("")
        if advice.advice_points:
            for p in advice.advice_points:
                rows.append(f"- {p}")
            rows.append("")
    elif _is_blocked(q):
        rows.append("### 1. 配置建议")
        rows.append("")
        rows.append("> 配置准入不通过，不建议配置，无配置建议。")
        rows.append("")

    # 风险跟踪（每条附「为什么是风险/跟踪什么信号」，不只列风险名）
    rows.append("### 2. 风险跟踪点")
    rows.append("")
    risks = q.overview.risks or ["候选池为初筛结果，不构成投资建议。"]
    for i, r in enumerate(risks, 1):
        rows.append(f"{i}. {r}")
        if not r.startswith("候选池为初筛结果"):  # 行业风险才附解释，通用免责句不解释
            rows.append(_explain_risk(r))
    rows.append("")

    # 后续跟踪与衔接
    rows.append("### 3. 后续跟踪与衔接")
    rows.append("")
    rows.append("- **S3 竞争格局**：Top N 的 `code`/`name` 作为 peer universe，做龙头质地/集中度对比；")
    rows.append("- **S4 估值**：候选池作为估值对象清单（DCF / 相对估值 / 回报分析）；")
    rows.append("- **组合层约束**：沿用 2.1 配置准入附带的集中度/流动性/风格约束。")
    rows.append("")

    # 证据链
    rows.append("### 4. 证据链")
    rows.append("")
    rows.append("- 硬指标（参与配置准入判定）：加权股息率/破净比例/红利覆盖率——行情实时数据 + LOCAL_CALC 透传；")
    rows.append("- 近似指标：估值水位（绝对位判断）、成长性（年线近似）——仅供方向判断，不参与配置准入判定；")
    rows.append("- 缺口项走外部检索并标注来源，禁止无来源编造。")
    rows.append("")
    rows.append("---")
    rows.append(
        "*本报告由 S2 行业配置工作流自动生成：2.1 行业画像 → 父层信息提取与筛选指引构造 → "
        "2.2 标的初筛 → 父层配置建议生成 → 报告组装。*"
    )
    rows.append("")
    return "\n".join(rows)


def _build_memo(q: MemoQuery) -> tuple[list[str], str, int, str]:
    """按固定顺序组装各章，返回 (章节标题列表, 结论, 池行数, 正文)。"""
    conclusion, _ = _build_summary(q)
    parts = [
        f"# 行业配置建议报告：{q.sector_name}（保险资金视角）",
        "",
        _section_1(q),
        "",
        _section_2(q),
        "",
    ]
    if not _is_blocked(q):
        parts.append(_section_3(q))
        parts.append("")
    parts.append(_section_4(q))
    return _SECTIONS, conclusion, len(q.pool), "\n".join(parts)


class MemoBuilderTool(BaseTool):
    name = "memo-builder"
    description = (
        "行业配置建议报告组装：把 2.1 概览 + 父层筛选指引(transmission_brief) + 2.2 候选池 + "
        "父层配置建议(allocation_advice) 合成一份按目的组织的完整报告（S2 父层编排的统一交付物）。"
        "4 章：结论先行 / 行业判断(含传导衔接) / 选股方案(先规则后标的) / 配置建议与风险跟踪。"
    )
    version = "2.0.0"
    timeout_ms = 15000
    permission_scope = ["local"]
    network_policy = {"mode": "deny_by_default"}
    evidence_policy = {"required": True}

    parameters = [
        {"name": "sector_name", "type": "string", "required": True, "description": "行业名（如 银行）"},
        {"name": "date", "type": "string", "required": True, "description": "生成日期 YYYY-MM-DD"},
        {"name": "insurance_cost", "type": "number", "required": False, "description": "保险资金成本（%）"},
        {"name": "overview", "type": "object", "required": True, "description": "2.1 概览结构化摘要（OverviewInput）"},
        {
            "name": "transmission_brief",
            "type": "object",
            "required": False,
            "description": "父层提取的筛选指引（TransmissionBrief：div_yield_floor/pb_policy/roe_floor/strictness/rules 等）",
        },
        {"name": "pool", "type": "array", "required": False, "description": "候选池 Top N（PoolRow）"},
        {"name": "rejected", "type": "array", "required": False, "description": "被剔除标的（仅汇总，不渲染明细）"},
        {
            "name": "allocation_advice",
            "type": "object",
            "required": False,
            "description": "父层生成的配置建议（AllocationAdvice：layering/position_cap/rebalance_trigger/advice_points）",
        },
        {"name": "output_dir", "type": "string", "required": False, "description": "输出目录（默认 tools/outputs/）"},
    ]

    def call(self, params: str | dict, **kwargs) -> str:
        try:
            query = MemoQuery.model_validate_json(params) if isinstance(params, str) else MemoQuery.model_validate(params)
        except Exception as e:
            return ResultPackage.err(f"参数校验失败: {e}").model_dump_json()

        try:
            out_dir = query.output_dir or os.path.abspath(
                os.path.join(os.path.dirname(__file__), "..", "..", "outputs")
            )
            os.makedirs(out_dir, exist_ok=True)
            date_s = query.date or _date.today().isoformat()
            fname = f"S2-行业配置建议报告-{query.sector_name}-{date_s}.md"
            memo_path = os.path.join(out_dir, fname)

            sections, conclusion, pool_count, body = _build_memo(query)
            with open(memo_path, "w", encoding="utf-8") as f:
                f.write(body)
        except Exception as e:
            return ResultPackage.err(f"报告组装失败: {e}").model_dump_json()

        warnings = []
        if pool_count == 0 and not _is_blocked(query):
            warnings.append("候选池为空但配置准入已通过——请核查 2.2 是否产出 Top N")
        if query.transmission_brief is None and not _is_blocked(query):
            warnings.append("未提供筛选指引(transmission_brief)——第二章传导衔接与第三章规则表将为空")
        if query.allocation_advice is None and not _is_blocked(query):
            warnings.append("未提供配置建议(allocation_advice)——第四章配置建议章节将为空")

        result = MemoResult(
            file=memo_path, sections=sections, conclusion=conclusion, pool_count=pool_count,
        )
        evidence = [
            Evidence(
                source_id="LOCAL_CALC",
                source_type="local_calc",
                locator=f"memo-builder 组装报告 {fname}",
                query_or_method=f"{self.name}@{self.version}",
            )
        ]
        return ResultPackage.ok(result.model_dump(), evidence, warnings).model_dump_json()
