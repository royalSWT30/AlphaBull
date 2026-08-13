"""calc-insurance-metrics：资金适配指标计算工具（2.1 Step 6，纯本地计算）。

输入龙头/成分股行情（来自 quote-batch）与保险资金成本，计算：
- 板块加权股息率（市值加权）
- 破净比例（PB<1 占比）
- 红利覆盖率（加权股息率 / 资金成本）
- 覆盖等级判定

证据策略：本地计算不产生新来源，evidence 声明 LOCAL_CALC + 输入来源说明，
事实真实性由上游工具 evidence 保证（透传原则）。
"""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from pydantic import BaseModel, Field

from common.result_package import BaseTool, Evidence, ResultPackage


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


class CalcInsuranceMetricsTool(BaseTool):
    name = "calc-insurance-metrics"
    version = "1.0.0"
    description = (
        "资金适配指标计算（纯本地）：市值加权股息率、破净比例、红利覆盖率与覆盖等级判定。"
        "输入为 quote-batch 行情 + 保险资金成本；不访问网络，事实来源见输入数据的 evidence。"
    )
    parameters = [
        {"name": "stocks", "type": "array", "required": True, "description": "行情列表：code/name/total_market_cap/dividend_ratio_ttm/pb_ratio"},
        {"name": "insurance_cost", "type": "number", "required": True, "description": "保险资金成本（%）"},
        {"name": "coverage_threshold", "type": "number", "required": False, "description": "强覆盖线，默认 1.5"},
    ]
    permission_scope = ["compute:local"]
    network_policy = {"mode": "deny_by_default"}

    def call(self, params: str | dict, **kwargs) -> str:
        try:
            query = CalcInsuranceMetricsQuery.model_validate_json(params) if isinstance(params, str) else CalcInsuranceMetricsQuery.model_validate(params)
        except Exception as e:
            return ResultPackage.err(f"参数校验失败: {e}").model_dump_json()

        warnings = []
        n = len(query.stocks)

        # 加权股息率（市值加权，无市值或股息率缺失的样本剔除并计数）
        cap_sum, wsum = 0.0, 0.0
        n_valid_yield = 0
        for s in query.stocks:
            cap, div = s.total_market_cap, s.dividend_ratio_ttm
            if cap is None or div is None or cap <= 0:
                continue
            cap_sum += cap
            wsum += cap * div
            n_valid_yield += 1
        weighted_yield = (wsum / cap_sum) if cap_sum > 0 else None
        if weighted_yield is None:
            warnings.append("无有效市值/股息率样本，加权股息率无法计算")

        # 破净比例
        pb_vals = [s.pb_ratio for s in query.stocks if s.pb_ratio is not None]
        n_valid_pb = len(pb_vals)
        break_ratio = (sum(1 for p in pb_vals if p < 1) / n_valid_pb * 100) if n_valid_pb else None
        if not n_valid_pb:
            warnings.append("无有效 PB 样本，破净比例无法计算")

        # 红利覆盖率
        coverage = (weighted_yield / query.insurance_cost) if weighted_yield is not None else None

        if coverage is None:
            level = "数据不足"
        elif coverage >= query.coverage_threshold:
            level = "强覆盖"
        elif coverage >= 1.0:
            level = "可覆盖"
        else:
            level = "不足"

        evidence = [Evidence(
            source_id="LOCAL_CALC",
            source_type="local_calc",
            locator=f"输入行情 {n} 条（来源见上游 quote-batch evidence）+ 资金成本 {query.insurance_cost}%",
            query_or_method=f"{self.name}@{self.version}",
        )]

        result = CalcInsuranceMetricsResult(
            weighted_dividend_yield=round(weighted_yield, 3) if weighted_yield is not None else None,
            break_net_ratio=round(break_ratio, 1) if break_ratio is not None else None,
            dividend_coverage=round(coverage, 2) if coverage is not None else None,
            coverage_level=level,
            n_stocks=n,
            n_valid_yield=n_valid_yield,
            n_valid_pb=n_valid_pb,
            breakdown={"coverage_threshold": query.coverage_threshold, "insurance_cost": query.insurance_cost},
        )
        return ResultPackage.ok(result.model_dump(), evidence, warnings).model_dump_json()


if __name__ == "__main__":
    demo = {
        "insurance_cost": 1.4,
        "stocks": [
            {"code": "sh601398", "name": "工商银行", "total_market_cap": 22000, "dividend_ratio_ttm": 5.2, "pb_ratio": 0.6},
            {"code": "sh601939", "name": "建设银行", "total_market_cap": 18000, "dividend_ratio_ttm": 5.5, "pb_ratio": 0.55},
            {"code": "sh600036", "name": "招商银行", "total_market_cap": 11000, "dividend_ratio_ttm": 4.1, "pb_ratio": 0.95},
            {"code": "sh601166", "name": "兴业银行", "total_market_cap": 4000, "dividend_ratio_ttm": 5.0, "pb_ratio": 0.5},
        ],
    }
    print(CalcInsuranceMetricsTool().call(demo))
