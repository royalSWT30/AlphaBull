"""calc-insurance-metrics 输入输出模型。"""

from pydantic import BaseModel, Field


class StockInput(BaseModel):
    code: str = Field(..., description="股票代码，如 sh601398")
    name: str = Field("", description="股票名称")
    total_market_cap: float | None = Field(None, description="总市值（亿），来自 quote-batch")
    dividend_ratio_ttm: float | None = Field(None, description="股息率 TTM（%），来自 quote-batch")
    pb_ratio: float | None = Field(None, description="市净率 PB（倍），来自 quote-batch")


class CalcInsuranceMetricsQuery(BaseModel):
    stocks: list[StockInput] = Field(..., min_length=1, description="行情列表（来自 quote-batch，含 code/name/total_market_cap/dividend_ratio_ttm/pb_ratio）")
    insurance_cost: float = Field(..., gt=0, description="保险资金成本（%），如 1.4，来自 macro-indicator 资金成本")
    coverage_threshold: float = Field(1.5, gt=0, description="强覆盖达标线（红利覆盖率 >= 该值判强覆盖），默认 1.5")


class CalcInsuranceMetricsResult(BaseModel):
    weighted_dividend_yield: float | None = Field(None, description="市值加权股息率（%）")
    break_net_ratio: float | None = Field(None, description="破净比例：PB<1 的样本占比（%）")
    dividend_coverage: float | None = Field(None, description="红利覆盖率：加权股息率 / 保险资金成本（倍）")
    coverage_level: str = Field(..., description="强覆盖（>=阈值）/ 可覆盖（>=1.0）/ 不足（<1.0）/ 数据不足")
    n_stocks: int = Field(..., description="输入股票总数")
    n_valid_yield: int = Field(..., description="股息率有效样本数")
    n_valid_pb: int = Field(..., description="PB 有效样本数")
    breakdown: dict = Field(default_factory=dict, description="判定参数回显 {coverage_threshold, insurance_cost}")
