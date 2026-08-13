"""dividend-history：历史分红查询工具（2.2 Step 4 股息支付持续性检查）。

封装 westock-data `dividend list <codes> --years N`，输出：
- 每股现金分红序列（元/股，由 cashDiviRMB 每10股派现折算）
- 分红年数（reportEndDate 去重年份，同年多期合并）
- 合计现金分红（元）
- 年均每股现金分红（窗口内累计每股分红 / 窗口年数，用于 5 年平均股息率口径）
- 分红可持续性结论：`pay_years >= min_pay_years` 判"可持续"，否则 warning

用途：防"高股息陷阱"（今年高分明年断）——股息支付持续性检查；
avg_cash_dividend_per_share 供 2.2 skill 内置脚本 candidate_filter.py 计算 5 年平均股息率（÷ quote price × 100）。
"""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from pydantic import BaseModel, Field

from common.result_package import BaseTool, Evidence, ResultPackage
from common import westock_client as wc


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


class DividendHistoryTool(BaseTool):
    name = "dividend-history"
    version = "1.0.0"
    description = (
        "历史分红查询：近 N 年分红记录（每股派现/分红总额/方案）、分红年数统计、年均每股分红"
        "（供 5 年平均股息率口径）与可持续判定（防高股息陷阱）。数据源 westock-data dividend list。"
    )
    parameters = [
        {"name": "codes", "type": "array", "required": True, "description": "证券代码列表，如 ['sh601398']"},
        {"name": "years", "type": "integer", "required": False, "description": "回溯窗口（年），默认 5"},
        {"name": "min_pay_years", "type": "integer", "required": False, "description": "可持续判定下限，默认 3"},
    ]
    permission_scope = ["data:market:read"]
    network_policy = {"mode": "deny_by_default", "allow": ["westock"]}

    def call(self, params: str | dict, **kwargs) -> str:
        try:
            query = DividendHistoryQuery.model_validate_json(params) if isinstance(params, str) else DividendHistoryQuery.model_validate(params)
        except Exception as e:
            return ResultPackage.err(f"参数校验失败: {e}").model_dump_json()

        warnings = []
        locator = f"dividend list {','.join(query.codes)} --years {query.years}"
        try:
            sections = wc.dividend_list(",".join(query.codes), query.years)
        except wc.WestockError as e:
            return ResultPackage.err(f"dividend list 调用失败: {e}").model_dump_json()

        rows = []
        for sec in sections:
            code, name = sec["code"], sec["name"]
            records = []
            years_seen = set()
            for r in sec["records"]:
                report_end = str(r.get("reportEndDate", ""))
                year_str = report_end[:4]
                if not year_str.isdigit():
                    continue
                year = int(year_str)
                cash_per_share = None
                cash_divi_rmb = r.get("cashDiviRMB")
                if cash_divi_rmb is not None:
                    try:
                        cash_per_share = round(float(cash_divi_rmb) / 10.0, 4)
                    except (TypeError, ValueError):
                        cash_per_share = None
                records.append(DividendRecord(
                    report_end=report_end,
                    year=year,
                    cash_dividend_per_share=cash_per_share,
                    total_cash_dividend=r.get("totalCashDiviComRMB"),
                    plan=r.get("dividendPlan", ""),
                ))
                years_seen.add(year)

            pay_years = len(years_seen)
            total_dividend = None
            if records:
                totals = [r.total_cash_dividend for r in records if r.total_cash_dividend is not None]
                if totals:
                    total_dividend = sum(totals)
            cash_values = [r.cash_dividend_per_share for r in records if r.cash_dividend_per_share is not None]
            avg_cash_per_share = round(sum(cash_values) / query.years, 4) if cash_values else None
            sustainable = pay_years >= query.min_pay_years
            if records and not sustainable:
                warnings.append(
                    f"{code} {name}: 近 {query.years} 年仅分红 {pay_years} 年（<{query.min_pay_years}），"
                    f"股息支付持续性不足，需标记'待人工验证'"
                )
            rows.append(DividendHistoryRow(
                code=code, name=name, records=records,
                pay_years=pay_years, total_dividend=total_dividend,
                avg_cash_dividend_per_share=avg_cash_per_share,
                sustainable=sustainable,
            ))

        if not rows:
            warnings.append(f"代码无返回（可能代码无效或数据源无分红记录）：{','.join(query.codes)}")

        evidence = [
            Evidence(
                source_id="WESTOCK_DATA", source_type="external_api",
                locator=locator,
                query_or_method=f"{self.name}@{self.version}",
            )
        ]
        result = DividendHistoryResult(codes=rows, years=query.years, min_pay_years=query.min_pay_years)
        return ResultPackage.ok(result.model_dump(), evidence, warnings).model_dump_json()


if __name__ == "__main__":
    print(DividendHistoryTool().call({"codes": ["sh600036", "sh601398"], "years": 5}))
