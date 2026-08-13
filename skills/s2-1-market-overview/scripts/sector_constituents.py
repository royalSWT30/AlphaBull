#!/usr/bin/env python3
"""板块成分股清单脚本（2.1 skill 脚本，原 sector-constituents 工具下沉版）。

返回去重后的成分股列表（数据源存在重复行）。全量清单供 2.2 做板块交集；
本副本供 s2-1-market-overview 使用（同款脚本同时存在于 2.1/2.2 各自 scripts/ 下），
故放本 skill 内置脚本目录（scripts/），不注册为 tool。

调用方式（Agent 在 skill 内用 Bash 执行）：
    python scripts/sector_constituents.py --json '{"sector_code": "pt01801780", "limit": 200}'
或 stdin 传入 JSON。输出标准结果包 JSON（status/data/evidence/warnings/error）。

证据策略：westock 成分股证据透传，query_or_method 标注「2.1 skill 脚本」。
"""

import json
import os
import sys

TOOLS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "tools"))
sys.path.insert(0, TOOLS)  # 让 common 包可被找到

from pydantic import BaseModel, Field  # noqa: E402

from common.result_package import Evidence, ResultPackage  # noqa: E402
from common import westock_client as wc  # noqa: E402

TOOL_ID = "sector-constituents"
VERSION = "1.0.0"


class SectorConstituentsQuery(BaseModel):
    sector_code: str = Field(..., pattern=r"^pt\d+$", description="板块代码，pt 开头")
    limit: int = Field(200, ge=1, le=500, description="成分股最多返回条数")


class ConstituentRow(BaseModel):
    code: str = Field(..., description="成分股代码，如 sh601398")
    name: str = Field(..., description="成分股名称")


class SectorConstituentsResult(BaseModel):
    sector_code: str = Field(..., description="板块代码")
    constituents: list[ConstituentRow] = Field(..., description="成分股清单（去重）")
    count: int = Field(..., description="成分股数量（只）")


def run(params: dict) -> dict:
    try:
        query = SectorConstituentsQuery.model_validate(params)
    except Exception as e:
        return ResultPackage.err(f"参数校验失败: {e}").model_dump()

    try:
        rows = wc.sector_constituents(query.sector_code, query.limit)
    except wc.WestockError as e:
        return ResultPackage.err(f"数据源调用失败: {e}").model_dump()

    warnings = []
    if not rows:
        warnings.append("成分股为空，可按降级协议改用指数成分股近似")

    evidence = [Evidence(
        source_id="WESTOCK_DATA", source_type="external_api",
        locator=f"sector constituent {query.sector_code} --limit {query.limit}",
        query_or_method=f"{TOOL_ID}@{VERSION}（2.1 skill 脚本）",
    )]

    members = [ConstituentRow(code=r.get("StockCode", ""), name=r.get("StockName", "")) for r in rows]
    result = SectorConstituentsResult(
        sector_code=query.sector_code,
        constituents=members,
        count=len(members),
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
