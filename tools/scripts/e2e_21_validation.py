"""2.1 市场概览端到端验证（银行板块）——按 SKILL.md 固定调用序列串起全部能力。

验证目标：
1. 能力链衔接：sector_locate.py（内置）→ (人机交互) → sector_info.py（内置）→ quote-batch（工具）
   → sector_constituents.py（内置）→ kline_annual.py（内置）→ macro_indicator.py（内置）→ calc-insurance-metrics（工具）
2. evidence 追溯：每步都带 source_id/locator；calc 为 LOCAL_CALC 透传；脚本标注「2.1 skill 脚本」
3. 配置准入结论：能产出明确通过/不通过信号

Step 1 人机交互：本脚本以「验证模式」模拟用户确认——采用 sector_locate.py 推荐候选
（申万一级「银行」pt01801780）。真实运行中此处为 AskUserQuestion 交互。
"""

import json
import os
import sys

TOOLS = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SKILLS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".workbuddy", "skills"))
for d in ["quote-batch", "calc-insurance-metrics"]:          # 保留工具（function call）
    sys.path.insert(0, os.path.join(TOOLS, d))
for d in ["s2-1-market-overview/scripts"]:                    # 内置脚本（Bash CLI）
    sys.path.insert(0, os.path.join(SKILLS, d))

from src.quote_batch import QuoteBatchTool
from src.calc_insurance_metrics import CalcInsuranceMetricsTool
from sector_locate import run as run_sector_locate           # s2-1 内置脚本
from sector_constituents import run as run_sector_constituents
from sector_info import run as run_sector_info               # s2-1 内置脚本
from kline_annual import run as run_kline_annual
from macro_indicator import run as run_macro_indicator

def show(title: str, r: dict):
    print(f"\n=== {title} ===  status={r['status']} trace={r['trace_id']}")
    if r["warnings"]:
        print("  warnings:", r["warnings"])
    if r["status"] == "error":
        print("  error:", r["error"])
        return None
    for e in r["evidence"]:
        print(f"  [evidence] {e['source_id']} | {e['locator']} | {e['query_or_method']} | as_of={e['as_of']}")
    return r["data"]

def main():
    industry = "银行"
    print("#" * 70)
    print(f"# 2.1 市场概览端到端验证：行业 = {industry}")
    print("#" * 70)

    # ---- Step 1 板块定位（人机交互）----
    r = run_sector_locate({"keyword": industry})
    d = show("Step 1 · sector_locate.py(内置脚本)", r)
    sector_code, index_code = d["recommended"], "sz399986"   # 推荐申万一级银行；指数用中证银行
    sector_name = d["recommended_name"]
    print(f"  → 交互确认：候选板块（推荐）= {sector_code} {sector_name}；指数 = {index_code}")

    # ---- Step 2 行业规模与成长 ----
    r = run_sector_info({"sector_code": sector_code})
    d = show("Step 2a · sector_info.py(内置脚本)", r)
    sec = d.get("quote", d)                       # data_path=sector_quote_fallback
    print(f"  → 板块总市值={sec.get('total_market_cap')}亿 PE={sec.get('pe_ratio')} PB={sec.get('pb_ratio')}  data_path={d.get('data_path')}")

    r = json.loads(QuoteBatchTool().call({"codes": [index_code]}))
    d = show("Step 2b · quote-batch(指数)", r)
    idx = d["quotes"][0]
    print(f"  → 指数 {idx.get('name')}: PE={idx.get('pe_ratio')} 今日涨跌={idx.get('change_percent')} 年内={idx.get('chg_ytd')} 成交额={idx.get('amount')}")

    r = run_kline_annual({"code": index_code, "years": 3})
    d = show("Step 2c · kline_annual.py(内置脚本)", r)
    print(f"  → {d['growth_approx']}  明细={[(b['year'], b['close'], b['yoy_pct']) for b in d['bars']]}")

    # ---- Step 3 行业结构 ----
    r = run_sector_constituents({"sector_code": sector_code, "limit": 200})
    d = show("Step 3a · sector_constituents.py(内置脚本)", r)
    constituents = d["constituents"]
    codes = [s["code"] for s in constituents]
    print(f"  → 成分股 {len(codes)} 只（去重），首批: {[(s['code'], s['name']) for s in constituents[:3]]}")

    r = json.loads(QuoteBatchTool().call({"codes": codes, "batch_size": 10}))
    d = show("Step 3b · quote-batch(全量成分股，自动分批)", r)
    quotes = d["quotes"]
    print(f"  → 行情 {len(quotes)}/{len(codes)} 条，failed={d.get('failed')}")
    with_cap = [q for q in quotes if q.get("total_market_cap")]
    with_cap.sort(key=lambda q: q["total_market_cap"], reverse=True)
    top10 = with_cap[:10]
    print(f"  → top10 龙头: {[(q['name'], round(q['total_market_cap']/10000, 1)) for q in top10]}(万亿)")
    top10_cap_sum = sum(q["total_market_cap"] for q in top10)
    idx_cap = sec.get("total_market_cap")          # 分母用板块总市值（sector_info.py），而非指数市值（指数成分≠板块成分）
    conc = top10_cap_sum / idx_cap * 100 if idx_cap else None
    print(f"  → top10 市值集中度 = {round(conc, 1) if conc else 'N/A'}%")

    # ---- Step 5 宏观环境（在 Step 6 之前取资金成本）----
    r = run_macro_indicator({"indicator": "fundcost"})
    d = show("Step 5a · macro_indicator.py(fundcost)", r)
    fundcost_row = d["latest"]
    insurance_cost = fundcost_row.get("CURP_SHIBOR_1Y") or fundcost_row.get("CURP_SHIBOR_1M")
    print(f"  → 资金成本基准（CURP_SHIBOR_1Y）= {insurance_cost}%")

    r = run_macro_indicator({"indicator": "premium_value"})
    d = show("Step 5b · macro_indicator.py(premium_value)", r)
    print(f"  → 红利溢价 DividendPremium={d['latest'].get('DividendPremium')}  DprPct10Y={d['latest'].get('DprPct10Y')}")

    # ---- Step 6 资金适配评估（纯计算）----
    stocks = [
        {"code": q["code"], "name": q.get("name", ""),
         "total_market_cap": q.get("total_market_cap"),
         "dividend_ratio_ttm": q.get("dividend_ratio_ttm"),
         "pb_ratio": q.get("pb_ratio")}
        for q in quotes
    ]
    r = json.loads(CalcInsuranceMetricsTool().call({
        "stocks": stocks, "insurance_cost": insurance_cost, "coverage_threshold": 1.5}))
    d = show("Step 6 · calc-insurance-metrics", r)
    print(f"  → 加权股息率={d['weighted_dividend_yield']}% 破净比例={d['break_net_ratio']}% "
          f"红利覆盖率={d['dividend_coverage']} 等级={d['coverage_level']} "
          f"(有效股息率样本 {d['n_valid_yield']}/{d['n_stocks']})")

    # ---- Step 7 配置准入结论 ----
    cov, brk = d["dividend_coverage"], d["break_net_ratio"]
    print("\n=== Step 7 · 行业结论配置准入判定 ===")
    if cov is None:
        verdict = "数据不足，需人工确认"
    elif cov >= 1.5 and brk >= 50:
        verdict = "值得配 → 通过，进入 2.2"
    elif cov >= 1.0:
        verdict = "观察 → 通过但提高 2.2 质量门槛"
    else:
        verdict = "不值得配 → 不通过"
    print(f"  红利覆盖率={cov}，破净比例={brk}% → 结论：{verdict}")
    print(f"\n留痕：共 3 个工具调用（quote-batch×2 + calc-insurance-metrics×1）+ 6 次脚本调用（内置×6），全部带 evidence 与 trace_id，可追溯。")

if __name__ == "__main__":
    main()
