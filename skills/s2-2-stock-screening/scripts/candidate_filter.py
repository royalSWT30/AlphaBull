#!/usr/bin/env python3
"""候选初检过滤（2.2 skill 内部脚本，原 candidate-filter 下沉版）。

按保险资管场景的硬约束逐票过滤候选池，输出通过/剔除清单（每只带原因留痕）。
检查项（全部可配置，默认值按 SKILL.md 标准档）：
- 股息率门槛：有效股息率（TTM 与 5 年均值取较高者，防单期口径失真）>= 档位股息率线
- 大盘蓝筹档（is_bluechip 且市值>=bluechip_market_cap）：股息率线降为
  bluechip_min_dividend（默认 3.5%）、ROE 线降为 bluechip_min_roe（默认 7.5%）——
  覆盖四大行类超大盘央国企（TTM 股息率因股价上涨被压至 4% 以下，但分红绝对确定）
- 估值上限：pe_ratio <= max_pe（倍，允许 None=不检查）、pb_ratio <= max_pb（倍）
- 市值门槛：total_market_cap >= min_market_cap（亿）
- 流动性门槛：日均成交额 amount >= min_amount（元），默认 1 亿 = 1e8
- 股息覆盖率：有效股息率 / insurance_cost >= min_coverage（倍），默认 1.5
- 质量门槛 ROE：roe_ttm_pct >= 档位 ROE 线（蓝筹档 7.5 → 行业放宽 6.0 → 标准 8.0）

数据不足（字段为 None）时按 SKILL.md 初检纪律处理：硬指标（股息/流动性）→ 剔除或
标"待人工验证"（默认剔除并注明），不默认通过。

调用方式（Agent 在 2.2 内用 Bash 执行，不注册为 tool）：
    python scripts/candidate_filter.py --json '{"candidates": [...], "insurance_cost": 1.4}'
或 stdin 传入 JSON。输出标准结果包 JSON（status/data/evidence/warnings/error）。

证据策略：纯本地计算，LOCAL_CALC 透传，事实来源见上游 quote-batch evidence。
"""

import json
import os
import sys

TOOLS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "tools"))
sys.path.insert(0, TOOLS)  # 让 common 包可被找到

from pydantic import BaseModel, Field  # noqa: E402

from common.result_package import Evidence, ResultPackage  # noqa: E402

TOOL_ID = "candidate-filter"
VERSION = "1.0.0"


class CandidateInput(BaseModel):
    code: str = Field(..., description="证券代码，如 sh601398")
    name: str = Field("", description="证券名称")
    dividend_ratio_ttm: float | None = Field(None, description="股息率 TTM（%），来自 quote-batch")
    avg_dividend_ratio: float | None = Field(None, description="5 年平均股息率（%，年均每股分红/现价），来自 dividend-history + quote price；与 TTM 取较高者")
    pe_ratio: float | None = Field(None, description="市盈率 TTM（倍），来自 quote-batch")
    pb_ratio: float | None = Field(None, description="市净率（倍），来自 quote-batch")
    total_market_cap: float | None = Field(None, description="总市值（亿），来自 quote-batch")
    amount: float | None = Field(None, description="当日成交额（元），来自 quote-batch（流动性代理）")
    roe_ttm_pct: float | None = Field(None, description="ROE TTM（%），来自 financial-metrics")
    enterprise_type: str = Field("", description="企业类型（如 商业银行），用于 ROE 门槛行业放宽判断，来自 financial-metrics")
    is_bluechip: bool = Field(False, description="大盘蓝筹标记（汇金/财政部/央企标签命中，如四大行），来自 label-scan shareholder_huijin/shareholder_mof；需市值>=bluechip_market_cap 才生效")
    paths: list[str] = Field(default_factory=list, description="入选路径，来自 intersect-with-sector")


class CandidateFilterQuery(BaseModel):
    candidates: list[CandidateInput] = Field(..., min_length=1, description="待初检候选（来自交集收敛后 quote-batch 补全）")
    insurance_cost: float = Field(..., gt=0, description="保险资金成本（%），用于股息覆盖率检查")
    min_dividend: float = Field(4.0, ge=0, description="股息率门槛（%），默认 4.0（标准档）")
    max_pe: float | None = Field(10.0, gt=0, description="PE 上限（倍），默认 10；None=不检查")
    max_pb: float | None = Field(1.2, gt=0, description="PB 上限（倍），默认 1.2；None=不检查")
    min_market_cap: float = Field(100.0, ge=0, description="市值门槛（亿），默认 100")
    min_amount: float = Field(1e8, ge=0, description="流动性门槛：当日成交额（元），默认 1 亿")
    min_coverage: float = Field(1.5, ge=0, description="股息覆盖率门槛（有效股息率/资金成本），默认 1.5")
    min_roe: float | None = Field(8.0, gt=0, description="ROE 门槛（%），默认 8.0；None=不检查")
    roe_relaxed: float = Field(6.0, gt=0, description="ROE 放宽线（%），enterprise_type 命中放宽名单时用，默认 6.0")
    roe_relax_keywords: list[str] = Field(
        default_factory=lambda: ["银行", "保险", "公用"],
        description="ROE 放宽行业关键字（enterprise_type 含任一即放宽），默认 银行/保险/公用",
    )
    bluechip_market_cap: float = Field(5000.0, ge=0, description="大盘蓝筹档市值门槛（亿），默认 5000；is_bluechip 且市值达标才启用蓝筹档")
    bluechip_min_dividend: float = Field(3.5, ge=0, description="大盘蓝筹档股息率线（%），默认 3.5")
    bluechip_min_roe: float = Field(7.5, ge=0, description="大盘蓝筹档 ROE 线（%），默认 7.5")


class FilteredRow(BaseModel):
    code: str = Field(..., description="证券代码")
    name: str = Field("", description="证券名称")
    passed: bool = Field(..., description="是否通过初检")
    reasons: list[str] = Field(default_factory=list, description="通过：可读的通过依据；剔除：失败原因")


class CandidateFilterResult(BaseModel):
    passed: list[FilteredRow] = Field(..., description="通过初检的标的")
    rejected: list[FilteredRow] = Field(..., description="被剔除的标的（含原因留痕，供复核）")
    n_passed: int = Field(..., description="通过数")
    n_rejected: int = Field(..., description="剔除数")


def run(params: dict) -> dict:
    """纯本地初检，返回标准结果包 dict。"""
    try:
        query = CandidateFilterQuery.model_validate(params)
    except Exception as e:
        return ResultPackage.err(f"参数校验失败: {e}").model_dump()

    warnings = []
    passed, rejected = [], []

    for c in query.candidates:
        reasons = []
        tier_tag = ""

        # 大盘蓝筹档激活：标签命中（汇金/财政部/央企）且市值达标
        bluechip_active = c.is_bluechip and (c.total_market_cap or 0) >= query.bluechip_market_cap
        if bluechip_active:
            tier_tag = "蓝筹档"

        # 有效股息率（TTM 与 5 年均值取较高者，防单期口径失真；两者皆无 → None）
        ttm_div, avg_div = c.dividend_ratio_ttm, c.avg_dividend_ratio
        div_eff = None
        if ttm_div is not None and avg_div is not None:
            div_eff = max(ttm_div, avg_div)
        elif ttm_div is not None:
            div_eff = ttm_div
        elif avg_div is not None:
            div_eff = avg_div

        # 股息率（硬指标，缺失 → 剔除；档位线：蓝筹档 3.5% / 标准档 4.0%）
        div_line = query.bluechip_min_dividend if bluechip_active else query.min_dividend
        if div_eff is None:
            reasons.append("股息率数据缺失（初检纪律：不通过）")
        elif div_eff < div_line:
            tag = f"（{tier_tag}线）" if bluechip_active else ""
            reasons.append(f"有效股息率 {div_eff:.2f}% < {div_line}%{tag}")

        # PE（缺失 → 不判，标注）
        if c.pe_ratio is not None and query.max_pe is not None and c.pe_ratio > query.max_pe:
            reasons.append(f"PE {c.pe_ratio:.2f} > {query.max_pe}")

        # PB（缺失 → 不判；PB 允许破净，只设上限）
        if c.pb_ratio is not None and query.max_pb is not None and c.pb_ratio > query.max_pb:
            reasons.append(f"PB {c.pb_ratio:.2f} > {query.max_pb}")

        # 市值（硬指标）
        if c.total_market_cap is None:
            reasons.append("市值数据缺失（不通过）")
        elif c.total_market_cap < query.min_market_cap:
            reasons.append(f"市值 {c.total_market_cap:.0f} 亿 < {query.min_market_cap:.0f} 亿")

        # 流动性（硬指标）
        if c.amount is None:
            reasons.append("成交额数据缺失（流动性无法确认，不通过）")
        elif c.amount < query.min_amount:
            reasons.append(f"当日成交额 {c.amount/1e8:.2f} 亿 < {query.min_amount/1e8:.0f} 亿")

        # 股息覆盖率（硬指标，用有效股息率）
        if div_eff is not None:
            coverage = div_eff / query.insurance_cost
            if coverage < query.min_coverage:
                reasons.append(f"股息覆盖率 {coverage:.2f}x < {query.min_coverage}x（股息 {div_eff:.2f}% / 成本 {query.insurance_cost}%）")

        # ROE 质量门槛（缺失 → 按降级协议从严剔除；线序：蓝筹档 7.5 → 行业放宽 6.0 → 标准 8.0）
        if query.min_roe is not None:
            roe = c.roe_ttm_pct
            if roe is None:
                reasons.append("ROE 数据缺失（降级协议：检查项不通过，不通过）")
            else:
                if bluechip_active:
                    roe_line = query.bluechip_min_roe
                    roe_tag = "（蓝筹档线）"
                elif any(k in c.enterprise_type for k in query.roe_relax_keywords):
                    roe_line = query.roe_relaxed
                    roe_tag = "（行业放宽线）"
                else:
                    roe_line = query.min_roe
                    roe_tag = ""
                if roe < roe_line:
                    reasons.append(f"ROE {roe:.1f}% < {roe_line}%{roe_tag}")

        if reasons:
            rejected.append(FilteredRow(code=c.code, name=c.name, passed=False, reasons=reasons))
        else:
            div_desc = f"有效股息率 {div_eff:.2f}%" if div_eff is not None else "股息率-"
            tier_desc = f"（{tier_tag}：股息率线{div_line}%）" if bluechip_active else ""
            passed.append(FilteredRow(
                code=c.code, name=c.name, passed=True,
                reasons=[f"{div_desc}≥{div_line}%{tier_desc}", "PE/PB 达标", f"市值≥{query.min_market_cap:.0f}亿",
                         f"成交额≥{query.min_amount/1e8:.0f}亿", f"股息覆盖率≥{query.min_coverage}x", "ROE 达标"],
            ))

    if not passed:
        warnings.append("全部候选未通过初检（阈值过严或数据缺口），建议按 SKILL.md 降级协议放宽一档或人工复核")

    evidence = [Evidence(
        source_id="LOCAL_CALC",
        source_type="local_calc",
        locator=f"输入候选 {len(query.candidates)} 只（来源见上游 quote-batch/dividend-history evidence）+ 资金成本 {query.insurance_cost}%",
        query_or_method=f"{TOOL_ID}@{VERSION}（2.2 skill 脚本）",
    )]

    result = CandidateFilterResult(passed=passed, rejected=rejected, n_passed=len(passed), n_rejected=len(rejected))
    return ResultPackage.ok(result.model_dump(), evidence, warnings).model_dump()


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--json":
        payload = json.loads(sys.argv[2])
    else:
        payload = json.load(sys.stdin)
    print(json.dumps(run(payload), ensure_ascii=False))


if __name__ == "__main__":
    main()
