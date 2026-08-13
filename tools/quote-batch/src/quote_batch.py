"""quote-batch：批量行情查询工具（2.1/2.2 共用核心工具）。

自动把代码列表按 ≤10 只/批 分批调用 westock quote，合并返回。
字段统一为 quote 侧 snake_case：pe_ratio / pb_ratio / dividend_ratio_ttm /
total_market_cap / amount(当日成交额) / change_percent / chg_ytd。
"""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from pydantic import BaseModel, Field

from common.result_package import BaseTool, Evidence, ResultPackage
from common import westock_client as wc


class QuoteBatchQuery(BaseModel):
    codes: list[str] = Field(..., min_length=1, description="证券代码列表（sh/sz/hk 前缀），如 ['sh601398','sh601939']")
    batch_size: int = Field(10, ge=1, le=10, description="每批代码数量上限（westock 限制）")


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
    failed: list[str] = []                          # 查询失败的代码


class QuoteBatchTool(BaseTool):
    name = "quote-batch"
    version = "1.0.0"
    description = (
        "批量查询行情：PE/PB/股息率(TTM)/总市值/当日成交额/涨跌幅。自动分批（≤10只/批）。"
        "字段为 quote 侧口径 snake_case；不支持时返回 None 不编造。"
    )
    parameters = [
        {"name": "codes", "type": "array", "required": True, "description": "证券代码列表，如 ['sh601398']"},
        {"name": "batch_size", "type": "integer", "required": False, "description": "每批上限，默认 10"},
    ]
    permission_scope = ["data:market:read"]
    network_policy = {"mode": "deny_by_default", "allow": ["westock"]}

    def call(self, params: str | dict, **kwargs) -> str:
        try:
            query = QuoteBatchQuery.model_validate_json(params) if isinstance(params, str) else QuoteBatchQuery.model_validate(params)
        except Exception as e:
            return ResultPackage.err(f"参数校验失败: {e}").model_dump_json()

        all_rows, failed, warnings = [], [], []
        codes = query.codes
        for i in range(0, len(codes), query.batch_size):
            batch = codes[i:i + query.batch_size]
            locator = f"quote {','.join(batch)}"
            try:
                rows = wc.quote(",".join(batch))
                for r in rows:
                    all_rows.append(QuoteRow(
                        code=r.get("code", ""),
                        name=r.get("name", ""),
                        price=r.get("price"),
                        change_percent=r.get("change_percent"),
                        chg_ytd=r.get("chg_ytd"),
                        pe_ratio=r.get("pe_ratio"),
                        pb_ratio=r.get("pb_ratio"),
                        dividend_ratio_ttm=r.get("dividend_ratio_ttm"),
                        total_market_cap=r.get("total_market_cap"),
                        amount=r.get("amount"),
                        time=r.get("time", ""),
                    ))
            except wc.WestockError as e:
                failed.extend(batch)
                warnings.append(f"批次 {locator} 失败: {e}")

        evidence = [
            Evidence(
                source_id="WESTOCK_DATA", source_type="external_api",
                locator=f"quote {','.join(codes)}",
                query_or_method=f"{self.name}@{self.version}",
            )
        ]
        if not all_rows and not failed:
            warnings.append("所有代码均无返回（可能代码无效）")
        if failed:
            warnings.append(f"{len(failed)} 只代码查询失败: {','.join(failed[:5])}")

        result = QuoteBatchResult(quotes=all_rows, failed=failed)
        return ResultPackage.ok(result.model_dump(), evidence, warnings).model_dump_json()


if __name__ == "__main__":
    print(QuoteBatchTool().call({"codes": ["sh601398", "sh601939", "sz399986"]}))
