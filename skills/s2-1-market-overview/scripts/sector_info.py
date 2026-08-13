#!/usr/bin/env python3
"""板块元信息脚本（2.1 skill 内部脚本，原 sector-info 工具下沉版）。

数据源 sector info 子命令当前不可用（"无法提取数据列"），本脚本统一走降级路径：
quote <板块代码> 获取板块总市值/PE/PB/成交额 + sector constituent 统计成分股数量。
返回中携带来源说明（data_path=sector_quote_fallback），不冒充原始 sector info。
仅 2.1（Step 2 行业规模）调用，故放本 skill 的 scripts/，不注册为 tool。

调用方式（Agent 在 2.1 内用 Bash 执行）：
    python scripts/sector_info.py --json '{"sector_code": "pt01801780"}'
或 stdin 传入 JSON。输出标准结果包 JSON（status/data/evidence/warnings/error）。

证据策略：westock 行情/成分证据透传，query_or_method 标注「2.1 skill 脚本」；
板块股息率 dividend_ratio_ttm 通常为 0，须由成分股（quote-batch）另行计算。
"""

import json
import os
import sys

TOOLS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "tools"))
sys.path.insert(0, TOOLS)  # 让 common 包可被找到

from pydantic import BaseModel, Field  # noqa: E402

from common.result_package import Evidence, ResultPackage  # noqa: E402
from common import westock_client as wc  # noqa: E402

TOOL_ID = "sector-info"
VERSION = "1.0.0"


class SectorInfoQuery(BaseModel):
    sector_code: str = Field(..., pattern=r"^pt\d+$", description="板块代码，pt 开头，如 pt01801780")
    with_constituent_count: bool = Field(True, description="是否统计成分股数量（多一次调用）")


class SectorInfoResult(BaseModel):
    code: str = Field(..., description="板块代码，pt 开头")
    name: str = Field("", description="板块名称")
    total_market_cap: float | None = Field(None, description="板块总市值（亿）")
    pe_ratio: float | None = Field(None, description="板块加权市盈率 PE（倍）")
    pb_ratio: float | None = Field(None, description="板块加权市净率 PB（倍）")
    amount: float | None = Field(None, description="板块当日成交额（元）")
    change_percent: float | None = Field(None, description="当日涨跌幅（%）")
    chg_ytd: float | None = Field(None, description="年初至今涨跌幅（%）")
    component_count: int | None = Field(None, description="成分股数量（只）")
    data_path: str = Field("sector_quote_fallback", description="数据路径：sector_quote_fallback / sector_info")
    note: str = Field("板块行情经 quote(板块代码) 获取（sector info 数据源端不可用）", description="说明")


def run(params: dict) -> dict:
    try:
        query = SectorInfoQuery.model_validate(params)
    except Exception as e:
        return ResultPackage.err(f"参数校验失败: {e}").model_dump()

    evidence, warnings = [], []
    try:
        row = wc.sector_quote(query.sector_code)
    except wc.WestockError as e:
        return ResultPackage.err(f"数据源调用失败: {e}").model_dump()

    if not row:
        return ResultPackage.ok(
            SectorInfoResult(code=query.sector_code).model_dump(),
            evidence, ["板块行情无返回，数据不足"],
        ).model_dump()

    evidence.append(Evidence(
        source_id="WESTOCK_DATA", source_type="external_api",
        locator=f"quote {query.sector_code}",
        query_or_method=f"{TOOL_ID}@{VERSION}（2.1 skill 脚本）",
    ))
    warnings.append("板块行情经 quote(板块代码) 降级获取；板块股息率 dividend_ratio_ttm 通常为 0，须由成分股计算")

    component_count = None
    if query.with_constituent_count:
        try:
            members = wc.sector_constituents(query.sector_code)
            component_count = len(members)
            evidence.append(Evidence(
                source_id="WESTOCK_DATA", source_type="external_api",
                locator=f"sector constituent {query.sector_code}",
                query_or_method=f"{TOOL_ID}@{VERSION}（2.1 skill 脚本）",
            ))
        except wc.WestockError as e:
            warnings.append(f"成分股计数失败: {e}")

    result = SectorInfoResult(
        code=row.get("code", query.sector_code),
        name=row.get("name", ""),
        total_market_cap=row.get("total_market_cap"),
        pe_ratio=row.get("pe_ratio"),
        pb_ratio=row.get("pb_ratio"),
        amount=row.get("amount"),
        change_percent=row.get("change_percent"),
        chg_ytd=row.get("chg_ytd"),
        component_count=component_count,
    )
    return ResultPackage.ok(result.model_dump(), evidence, warnings).model_dump()


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--json":
        payload = json.loads(sys.argv[2])
    else:
        payload = json.load(sys.stdin)
    print(json.dumps(run(payload), ensure_ascii=False))


if __name__ == "__main__":
    main()
