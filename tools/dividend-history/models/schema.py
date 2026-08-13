"""dividend-history 契约副本（与 src/dividend_history.py 保持一致，供框架注册用）。"""

from pydantic import BaseModel, Field


class DividendHistoryQuery(BaseModel):
    codes: list[str] = Field(..., min_length=1, description="证券代码列表（sh/sz/hk/us 前缀），如 ['sh601398','sh600036']")
    years: int = Field(5, ge=1, le=10, description="回溯窗口（年），默认 5")
    min_pay_years: int = Field(3, ge=1, le=10, description="可持续判定下限：窗口内分红年数 ≥ 此值判可持续，默认 3")


class DividendRecord(BaseModel):
    report_end: str = Field(..., description="报告期（如 20251231）")
    year: int = Field(..., description="年份（reportEndDate 前 4 位）")
    cash_dividend_per_share: float | None = Field(None, description="每股现金分红（元/股，= cashDiviRMB/10）")
    total_cash_dividend: float | None = Field(None, description="本期现金分红总额（元）")
    plan: str = Field("", description="分红方案文字（如 10派10.030元）")


class DividendHistoryRow(BaseModel):
    code: str = Field(..., description="证券代码")
    name: str = Field("", description="证券名称")
    records: list[DividendRecord] = Field(default_factory=list, description="分红记录（按报告期倒序，最新在前）")
    pay_years: int = Field(0, description="窗口内实际分红年数（同年多次合并去重）")
    total_dividend: float | None = Field(None, description="窗口内现金分红合计（元）")
    avg_cash_dividend_per_share: float | None = Field(None, description="年均每股现金分红（元/股）= 窗口内有效每股分红之和 / years；用于 5 年平均股息率（÷现价×100）")
    sustainable: bool = Field(False, description="股息支付是否可持续（pay_years ≥ min_pay_years）")


class DividendHistoryResult(BaseModel):
    codes: list[DividendHistoryRow] = Field(..., description="各代码的分红历史")
    years: int = Field(..., description="回溯窗口（年）")
    min_pay_years: int = Field(..., description="可持续判定下限")
