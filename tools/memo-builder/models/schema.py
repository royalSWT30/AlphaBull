"""行业配置建议报告组装工具的输入/输出契约。

输入 = 2.1 概览结构化摘要 + 父层提取的筛选指引(transmission_brief) + 2.2 候选池 + 父层生成的配置建议(allocation_advice)，
输出 = 一份按目的组织的完整行业配置建议报告 Markdown（回答「审视一个行业 → 给出选股配置建议」）。

架构定位：2.1 / 2.2 是独立个体（各自只管自己的子问题）；信息提取、筛选指引构造、配置建议生成、
报告组装全部是 S2 父层的编排职责。memo-builder 只负责按目的把父层各步产物组装成一份完整报告。
"""

from pydantic import BaseModel, Field

from common.pool_schema import PoolRow, RejectedRow


class RuleItem(BaseModel):
    """筛选规则表一行（第三章「先规则后标的」的规则行）。"""

    rule: str = Field(..., description="规则名（如 股息率下限）")
    threshold: str = Field(..., description="阈值（如 ≥3.8%）")
    source: str = Field(..., description="来源：用户硬约束 / 2.1传导建议 / 行业惯例")
    rationale: str = Field("", description="推导理由（一句话）")


class TransmissionBrief(BaseModel):
    """父层从 2.1 overview 提取并构造的筛选指引。

    由父层（不是 2.1）基于行业结论按启发式规则推导，作为 2.2 的输入上下文，
    同时写入报告第三章「选股规则」。这条缝合线让 2.1 行业判断与 2.2 个股筛选形成因果联动。
    """

    div_yield_floor: float | None = Field(None, description="个股股息率下限（%），锚定行业加权股息率")
    pb_policy: str = Field("", description="PB 策略：破净优先（PB<1 加分不硬卡）/ 硬卡PB<1.2")
    roe_floor: float | None = Field(None, description="ROE 下限（%）")
    strictness: str = Field("", description="严格度：精选（覆盖强）/ 广覆盖（边缘）")
    exclusion_hints: list[str] = Field(default_factory=list, description="排除建议（来自行业风险点）")
    rules: list[RuleItem] = Field(default_factory=list, description="规则表（带来源和推导理由，供报告渲染）")


class AllocationAdvice(BaseModel):
    """父层生成的配置建议（报告第四章核心内容）。

    基于候选池 + 行业判断，由父层主 agent 生成——memo-builder 只负责渲染。
    """

    layering: list[str] = Field(default_factory=list, description="分层策略（如 红利ETF打底 + 蓝筹个股增强）")
    position_cap: str = Field("", description="单只/行业仓位上限")
    rebalance_trigger: str = Field("", description="再平衡触发条件")
    advice_points: list[str] = Field(default_factory=list, description="其他配置建议点")


class OverviewInput(BaseModel):
    """2.1 市场概览的结构化摘要（报告第二章数据来源）。"""

    sector_code: str = Field("", description="板块代码（如 pt01801780）")
    index_name: str = Field("", description="基准指数名（如 中证银行）")
    pool_size: int = Field(0, ge=0, description="行业池成分数量（申万一级/二级）")
    weighted_dividend_yield: float | None = Field(None, description="市值加权股息率（%）")
    break_net_ratio: float | None = Field(None, description="破净比例（%）")
    dividend_coverage: float | None = Field(None, description="红利覆盖率（倍）= 加权股息率/资金成本")
    coverage_level: str = Field("数据不足", description="强覆盖/可覆盖/不足/数据不足")
    weighted_pe: float | None = Field(None, description="板块加权 PE（倍）")
    weighted_pb: float | None = Field(None, description="板块加权 PB（倍）")
    top10_concentration: float | None = Field(None, description="top10 市值集中度（%）")
    gate_signal: str = Field("数据不足", description="配置准入结论：通过/不通过/有条件通过/数据不足")
    gate_reason: str = Field("", description="配置准入结论一句话依据")
    overview_points: list[str] = Field(default_factory=list, description="核心指标解读要点（3-6 条，来自 2.1 概览卡）")
    risks: list[str] = Field(default_factory=list, description="行业层面风险提示")
    screening_constraints: list[str] = Field(default_factory=list, description="2.1 配置准入附带的筛选约束（父层提取时参考）")


class MemoQuery(BaseModel):
    """组装报告的完整输入。"""

    sector_name: str = Field(..., min_length=1, description="行业名（如 银行）")
    date: str = Field(..., description="生成日期 YYYY-MM-DD")
    insurance_cost: float | None = Field(None, description="保险资金成本（%）")
    overview: OverviewInput = Field(..., description="2.1 概览结构化摘要")
    transmission_brief: TransmissionBrief | None = Field(None, description="父层提取的筛选指引（报告第三章规则 + 2.2 输入）")
    pool: list[PoolRow] = Field(default_factory=list, description="候选池 Top N（2.2 输出）")
    rejected: list[RejectedRow] = Field(default_factory=list, description="被剔除标的（仅汇总，不渲染明细）")
    allocation_advice: AllocationAdvice | None = Field(None, description="父层生成的配置建议（报告第四章）")
    output_dir: str = Field("", description="输出目录（默认 tools/outputs/）")


class MemoResult(BaseModel):
    """报告组装结果。"""

    file: str = Field(..., description="报告 Markdown 绝对路径")
    sections: list[str] = Field(..., description="章节标题列表")
    conclusion: str = Field(..., description="结论（值得配/不建议配/数据不足需人工确认）")
    pool_count: int = Field(0, ge=0, description="候选池行数")
