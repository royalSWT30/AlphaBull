"""
候选池行共享契约（chart-render / export-pptx 等输出类工具共用）。

字段与 2.2 候选池表（e2e_22_validation.py 产出的 md 表列）一一对应，
两个输出工具消费同一份 PoolRow，保证「图表 / PPT 与表格口径一致」。
"""

from pydantic import BaseModel, Field


class PoolRow(BaseModel):
    """候选池一行（Top N）。"""

    rank: int = Field(..., ge=1, description="排名（1 起）")
    code: str = Field(..., description="证券代码（如 600036）")
    name: str = Field("", description="证券名称")
    tier: str = Field("standard", description="档位：standard=标准档 / bluechip=大盘蓝筹档")
    price: float | None = Field(None, description="现价（元）")
    pe_ttm: float | None = Field(None, description="PE_TTM（倍）")
    pb_ratio: float | None = Field(None, description="PB（倍）")
    dividend_ratio_ttm: float | None = Field(None, description="有效股息率（%），TTM 与 5 年均值取较高者")
    market_cap: float | None = Field(None, description="总市值（亿元）")
    amount: float | None = Field(None, description="日均成交额（亿元）")
    dividend_coverage: float | None = Field(None, description="股息覆盖率（倍）= 股息率/资金成本")
    dividend_years: int | None = Field(None, description="连续分红年数")
    roe_ttm_pct: float | None = Field(None, description="ROE_TTM（%）")
    central_ssoe: bool | None = Field(None, description="是否央企/汇金/财政部持股")
    path: str = Field("行业池", description="入选路径（行业池范式下恒为行业池）")
    score: float | None = Field(None, description="综合评分")
    deep_validation: dict | None = Field(
        None,
        description="深度验证结果（2.2 Step 4.5）：payout_pct(分红率%)/roe_history(近4期%)/roe_stable/"
        "cashflow_cover(现金流覆盖)/equity_ratio_pct(权益占比%)/loan_ratio_pct(贷款占比%)/flags(预警列表，空=通过)",
    )


class RejectedRow(BaseModel):
    """被剔除标的（原因留痕，供复核展示）。"""

    name: str = Field(..., description="证券名称")
    code: str = Field("", description="证券代码")
    reason: str = Field(..., description="剔除原因（可多项，分号分隔）")
