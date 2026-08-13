"""quote-batch 输入输出模型。"""

from pydantic import BaseModel, Field


class QuoteBatchQuery(BaseModel):
    codes: list[str] = Field(..., min_length=1, description="证券代码列表")
    batch_size: int = Field(10, ge=1, le=10)


class QuoteRow(BaseModel):
    code: str = Field(..., description="证券代码，如 sh601398 / sz399986")
    name: str = Field("", description="证券名称")
    price: float | None = Field(None, description="最新价（元）")
    change_percent: float | None = Field(None, description="当日涨跌幅（%）")
    chg_ytd: float | None = Field(None, description="年初至今涨跌幅（%）")
    pe_ratio: float | None = Field(None, description="市盈率 TTM（倍）")
    pb_ratio: float | None = Field(None, description="市净率（倍），<1 即破净")
    dividend_ratio_ttm: float | None = Field(None, description="股息率 TTM（%）")
    total_market_cap: float | None = Field(None, description="总市值（亿元）")
    amount: float | None = Field(None, description="当日成交额（元）")
    time: str = Field("", description="行情时间")


class QuoteBatchResult(BaseModel):
    quotes: list[QuoteRow]
    failed: list[str] = []
