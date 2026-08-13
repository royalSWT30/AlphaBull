"""financial-metrics 契约副本（与 src/financial_metrics.py 保持一致，供框架注册用）。"""

from pydantic import BaseModel, Field


class FinancialMetricsQuery(BaseModel):
    codes: list[str] = Field(..., min_length=1, description="证券代码列表（sh/sz/hk/us 前缀），如 ['sh600036','sh601398']")
    num: int = Field(1, ge=1, le=8, description="报告期数（每表取最新 N 期），默认 1")


class FinancialMetricsRow(BaseModel):
    code: str = Field(..., description="证券代码")
    name: str = Field("", description="证券名称")
    report_date: str = Field("", description="报告期（如 2026-03-31）")
    roe_ttm_pct: float | None = Field(None, description="ROE TTM（%）= 归母净利TTM/归母权益×100")
    debt_ratio_pct: float | None = Field(None, description="资产负债率（%），银行等金融行业天然>90%，须按行业判断")
    net_operate_cashflow_ttm: float | None = Field(None, description="经营现金流净额 TTM（元）")
    net_operate_cashflow: float | None = Field(None, description="经营现金流净额 单期（元）")
    eps: float | None = Field(None, description="基本每股收益（元/股）")
    enterprise_type: str = Field("", description="企业类型（如 商业银行），用于 ROE 门槛行业放宽判断")


class FinancialMetricsResult(BaseModel):
    rows: list[FinancialMetricsRow] = Field(..., description="各代码的财务指标")
    num: int = Field(..., description="报告期数")
