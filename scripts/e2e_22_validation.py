"""2.2 标的初筛端到端验证（行业池优先范式）——按 SKILL.md 固定调用序列串起 2.2 全链能力。

范式（通用，换行业只改 KEYWORD）：
    Step 2 行业池构建：sector_locate.py(内置脚本) → 定位申万一级板块 → sector_constituents.py(内置脚本) → 行业池 universe
    Step 3 池内数据补全：quote-batch / dividend-history / financial-metrics / label_scan.py(蓝筹标记)
    Step 4 池内质量过滤：candidate_filter.py（标准档 + 大盘蓝筹档）
    Step 4.5 深度验证：分红质量/盈利持续性/现金流覆盖/资本结构（2026-08-13 新增）
    Step 5 池内评分排序：label_scan.py(国资加分) + candidate_scorer.py
    Step 6 候选池表落盘 + 样例同步 skill examples/ + 结构化 pool/rejected（父层消费）

main() 接受可选参数（S2 父层真实编排时传入，单跑时用默认）：
    insurance_cost: 资金成本 %（默认 1.4；父层传 2.1 实时值）
    sector_code: 板块代码（默认 None → 自动定位；父层传 2.1 定位结果）

设计原则（2026-08-12 修正）：
- 先筛行业、再排序——行业池是唯一池来源，不依赖全市场精选池/排行拉深（strategy/ranking 仅作可选策略叠加，不作池构建来源）
- 换行业零成本：银行 → 半导体 → 煤炭…只改 KEYWORD（sector_locate.py 自动推荐申万一级，无一级时回退二级）

数据源实测结论（2026-08-12，已记入 SKILL.md 已知限制）：
- 申万一级「银行」板块 pt01801780 成分 42 只全覆盖（四大行/股份行/城商行/农商行）
- 「半导体」无申万一级（属申万二级 pt01801081）→ sector_locate.py 自动回退申万二级
- label shareholder_central_state（国资委央企）不含四大行 → 蓝筹判定用 shareholder_huijin/shareholder_mof
"""

import json
import os
import shutil
import sys
from datetime import date

TOOLS = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
for d in ["quote-batch", "dividend-history", "financial-metrics"]:
    sys.path.insert(0, os.path.join(TOOLS, d))

# 2.2 skill 内置脚本（2026-08-12 下沉：单 skill 流水线专属的阶段计算/扫描逻辑不注册为 tool；
# 2026-08-13 两表化：sector_locate/sector_constituents 跨 skill 同款副本也放这里，不设共享目录）
SCRIPTS = os.path.abspath(os.path.join(TOOLS, "..", ".workbuddy", "skills", "s2-2-stock-screening", "scripts"))
sys.path.insert(0, SCRIPTS)

from src.quote_batch import QuoteBatchTool
from src.dividend_history import DividendHistoryTool
from src.financial_metrics import FinancialMetricsTool
from candidate_filter import run as run_candidate_filter
from candidate_scorer import run as run_candidate_scorer
from label_scan import run as run_label_scan
from sector_locate import run as run_sector_locate        # 2.2 内置脚本
from sector_constituents import run as run_sector_constituents

KEYWORD = "银行"              # 行业关键词：换行业只改这里（如 半导体 / 煤炭 / 电力）
SECTOR_NAME = KEYWORD         # 展示名（板块定位后以 recommended_name 覆盖）
SECTOR_CODE = ""              # 由 sector_locate.py 自动定位（2.1 验证结论：银行=pt01801780）
INSURANCE_COST = 1.4          # %，2.1 输入契约默认（真实编排时由 S2 父层传 2.1 实时值覆盖）
ROE_RELAXED = 6.0             # ROE 行业放宽线（与 candidate_filter.py 的 roe_relaxed 参数一致），深度验证 ROE 持续性用
TODAY = date.today().strftime("%Y-%m-%d")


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


def main(insurance_cost: float | None = None, sector_code: str | None = None) -> dict:
    global SECTOR_CODE, SECTOR_NAME, INSURANCE_COST
    if insurance_cost is not None:
        INSURANCE_COST = insurance_cost  # 父层真实编排传入 2.1 实时资金成本
    cost = INSURANCE_COST
    print("#" * 72)
    print(f"# 2.2 标的初筛端到端验证（行业池优先范式）：关键词={KEYWORD}  资金成本={cost}%  {TODAY}")
    print("# 参数包：行业池=自动定位 | 标准档+蓝筹档 | 标准权重")
    print("#" * 72)

    # ---- Step 1 参数确认（验证模式：模拟人机交互全选默认）----
    print("\n=== Step 1 · 参数确认（验证模式，模拟 AskUserQuestion 全选默认）===")
    print(f"  → 行业关键词、标准档+蓝筹档、标准权重；insurance_cost={cost}%（2.1 输入契约）")

    # ---- Step 2 行业池构建（先筛行业，再排序）----
    if sector_code:  # 父层传入 2.1 定位结果 → 跳过定位
        SECTOR_CODE = sector_code
        SECTOR_NAME = KEYWORD
        print(f"  → 使用 2.1 传入板块: {SECTOR_NAME}({SECTOR_CODE})（跳过自动定位）")
        r = None
        d = {"sectors": []}
    else:
        r = run_sector_locate({"keyword": KEYWORD, "limit": 8})
        d = show("Step 2a · sector_locate.py(内置脚本)", r)
        SECTOR_CODE = d["recommended"]
        SECTOR_NAME = d.get("recommended_name") or KEYWORD
        print(f"  → 推荐板块: {SECTOR_NAME}({SECTOR_CODE})；候选: "
              f"{[(c['name'], c['code']) for c in d['sectors'][:3]]}")
        print("  → 注：真实运行此处为 AskUserQuestion 人机确认；验证模式直接采纳 recommended")

    r = run_sector_constituents({"sector_code": SECTOR_CODE, "limit": 500})
    d = show("Step 2b · sector_constituents.py(内置脚本)", r)
    constituents = d["constituents"]
    print(f"  → 行业池 {len(constituents)} 只（去重）——池内过滤排序，不依赖全市场精选/排行")

    # ---- Step 3 池内数据补全 + 质量合规初检准备 ----
    codes = [c["code"] for c in constituents]

    r = json.loads(QuoteBatchTool().call({"codes": codes, "batch_size": 10}))
    d = show("Step 3a · quote-batch(池内行情补全)", r)
    quotes = {q["code"]: q for q in d["quotes"]}
    print(f"  → 行情 {len(quotes)}/{len(codes)} 条, failed={d.get('failed')}")

    r = json.loads(DividendHistoryTool().call({"codes": codes, "years": 5, "min_pay_years": 3}))
    d = show("Step 3b · dividend-history(分红持续性+年均每股分红)", r)
    div_by_code = {x["code"]: x for x in d["codes"]}
    un_sustainable = [x for x in div_by_code.values() if not x["sustainable"]]
    uns = [f"{x['name']}({x['pay_years']}年)" for x in un_sustainable]
    print(f"  → 可持续分红 {len(div_by_code) - len(un_sustainable)}/{len(div_by_code)}；待人工验证: {uns}")

    r = json.loads(FinancialMetricsTool().call({"codes": codes, "num": 4}))
    d = show("Step 3c · financial-metrics(池内ROE/财务，num=4 取近4期ROE序列)", r)
    fin_by_code = {x["code"]: x for x in d["rows"]}
    print(f"  → 财务 {len(fin_by_code)}/{len(codes)} 条，样例 ROE 近4期: "
          f"{[(x['name'], x['roe_history_pct']) for x in d['rows'][:3]]}")

    # 大盘蓝筹标记：汇金持股/财政部持股（四大行全命中；注意 shareholder_central_state 国资委央企不含四大行）
    r = run_label_scan({"labels": "shareholder_huijin,shareholder_mof", "limit": 400})
    d = show("Step 3d · label_scan.py(汇金/财政部持股 → 蓝筹标记)", r)
    bluechip_codes = {c["code"] for c in d["candidates"]}
    print(f"  → 汇金/财政部持股 {len(bluechip_codes)} 只（用于 is_bluechip 蓝筹档判定）")

    # 合并：行业池 + 行情 + 分红(含年均每股分红) + 财务 + 蓝筹标记
    # （入选路径固定为行业池单路径——行业池范式下 multi_path 加分恒为 0）
    merged = []
    for c in constituents:
        code = c["code"]
        q = quotes.get(code, {})
        dv = div_by_code.get(code, {})
        fi = fin_by_code.get(code, {})
        price = q.get("price")
        avg_cash = dv.get("avg_cash_dividend_per_share")
        avg_div = round(avg_cash / price * 100, 4) if avg_cash is not None and price else None
        merged.append({
            "code": code, "name": c["name"], "paths": ["行业池"],
            "dividend_ratio_ttm": q.get("dividend_ratio_ttm"),
            "avg_dividend_ratio": avg_div,
            "pe_ratio": q.get("pe_ratio"), "pb_ratio": q.get("pb_ratio"),
            "total_market_cap": q.get("total_market_cap"), "amount": q.get("amount"),
            "pay_years": dv.get("pay_years"), "sustainable": dv.get("sustainable"),
            "roe_ttm_pct": fi.get("roe_ttm_pct"), "enterprise_type": fi.get("enterprise_type", ""),
            "is_bluechip": code in bluechip_codes,
        })

    # 初检纪律：股息支付持续性为硬指标 → 不满足直接剔除留痕（payout≤100% 数据缺 → 标待验证）
    pre_rejected = [m for m in merged if not m["sustainable"]]
    for m in pre_rejected:
        print(f"  → [初检纪律] {m['name']} 分红持续性不足（{m['pay_years']}年<3年）→ 剔除留痕，不进入 filter")
    to_filter = [m for m in merged if m["sustainable"]]

    # ---- Step 4 池内质量过滤（标准档 + 大盘蓝筹档）----
    r = run_candidate_filter({
        "candidates": to_filter, "insurance_cost": cost,
        "min_dividend": 4.0, "max_pe": 10, "max_pb": 1.2,
        "min_market_cap": 100, "min_amount": 1e8, "min_coverage": 1.5,
        "min_roe": 8.0, "roe_relaxed": 6.0,
        "bluechip_market_cap": 5000, "bluechip_min_dividend": 3.5, "bluechip_min_roe": 7.5,
    })
    d = show("Step 4 · candidate_filter.py(七项硬约束初检, 含蓝筹档)", r)
    filter_data = d
    print(f"  → 通过 {filter_data['n_passed']} 只 / 剔除 {filter_data['n_rejected']} 只")
    for x in filter_data["rejected"]:
        print(f"    ✗ {x['name']}: {'; '.join(x['reasons'])}")

    # ---- Step 4.5 深度验证（选股不只跑门槛指标，还要验证质量与可持续性）----
    # 验证维度（数据可得性内）：
    #   1. 分红率 payout = 年均每股分红/EPS —— 分红是否透支盈利（>100% 预警）
    #   2. ROE 持续性 = 近 4 期 ROE 是否全部 ≥ 行业放宽线（单期达标不算稳）
    #   3. 现金流覆盖分红 = 经营现金流TTM/(年均每股分红×股本) —— 分红是否有真实现金流支撑（<1 预警）
    #   4. 资本结构代理 = 归母权益/总资产（银行资本充足约 6-10%）与贷款占比（信贷敞口）
    #   财报外指标（不良率/拨备覆盖率/净息差）westock 无结构化字段 → 列为待外部佐证项，不编造。
    print("\n=== Step 4.5 · 深度验证（分红质量/盈利持续性/现金流覆盖/资本结构）===")
    deep_rows = {}
    for x in filter_data["passed"]:
        code = x["code"]
        dv = div_by_code.get(code, {})
        fi = fin_by_code.get(code, {})
        avg_cash = dv.get("avg_cash_dividend_per_share")
        eps = fi.get("eps")
        payout = round(avg_cash / eps * 100, 1) if avg_cash is not None and eps else None

        hist = fi.get("roe_history_pct") or []
        valid_hist = [h for h in hist if h is not None]
        roe_stable = None
        if len(valid_hist) >= 4:
            roe_stable = all(h >= ROE_RELAXED for h in valid_hist[:4])
        elif valid_hist:
            roe_stable = None  # 期数不足 → 待验证

        cashflow_cover = None
        pic = fi.get("paid_in_capital")
        if avg_cash is not None and pic:
            cashflow_ttm = fi.get("net_operate_cashflow_ttm")
            if cashflow_ttm is not None:
                try:
                    cashflow_cover = round(cashflow_ttm / (avg_cash * pic), 2)
                except (TypeError, ValueError, ZeroDivisionError):
                    cashflow_cover = None

        flags = []
        if payout is not None:
            if payout > 100:
                flags.append("⚠ 分红率>100%，分红透支盈利")
            elif payout > 80:
                flags.append("分红率偏高(80-100%)")
        if roe_stable is False:
            flags.append("⚠ 近4期ROE未持续达标")
        if cashflow_cover is not None and cashflow_cover < 1:
            flags.append("⚠ 经营现金流<分红总额")
        if avg_cash is None or eps is None:
            flags.append("待验证(分红/EPS数据缺)")
        deep_rows[code] = {
            "code": code, "name": x.get("name", ""),
            "payout_pct": payout, "roe_history": valid_hist[:4] or None,
            "roe_stable": roe_stable, "cashflow_cover": cashflow_cover,
            "equity_ratio_pct": fi.get("equity_ratio_pct"),
            "loan_ratio_pct": fi.get("loan_ratio_pct"),
            "flags": flags,
        }
        print(f"  → {x['name']}: 分红率={payout if payout is not None else '待验证'}% | "
              f"ROE近4期={valid_hist[:4] if valid_hist else '待验证'} | "
              f"现金流覆盖={cashflow_cover if cashflow_cover is not None else '待验证'} | "
              f"权益占比={fi.get('equity_ratio_pct')}% | 贷款占比={fi.get('loan_ratio_pct')}% "
              f"{('| ' + '; '.join(flags)) if flags else ''}")

    # ---- Step 5 池内评分排序 ----
    # 国资背景加分：国资委央企 ∪ 汇金持股 ∪ 财政部持股
    # （实测 shareholder_central_state 不含四大行——四大行是汇金系，需并集才不漏）
    r = run_label_scan({"labels": "shareholder_central_state,shareholder_huijin,shareholder_mof", "limit": 500})
    d = show("Step 5a · label_scan.py(央企/汇金/财政部并集 → +5加分)", r)
    central_codes = {c["code"] for c in d["candidates"]}
    print(f"  → 国资背景并集命中 {len(central_codes)} 只（用于 +5 加分）")

    scorer_in = []
    by_code = {x["code"]: x for x in merged}
    for x in filter_data["passed"]:
        code = x["code"]
        q = quotes.get(code, {})
        fi = fin_by_code.get(code, {})
        scorer_in.append({
            "code": code, "name": x.get("name", ""),
            "dividend_ratio_ttm": q.get("dividend_ratio_ttm"),
            "roe_ttm_pct": fi.get("roe_ttm_pct"),
            "pb_ratio": q.get("pb_ratio"),
            "total_market_cap": q.get("total_market_cap"),
            "is_central_ssoe": code in central_codes,
            "paths": by_code[code]["paths"],
        })

    r = run_candidate_scorer({
        "candidates": scorer_in, "top_n": 12,
        "weights": {"dividend": 0.40, "roe": 0.25, "valuation": 0.20, "market_cap": 0.15},
    })
    d = show("Step 5b · candidate_scorer.py(池内评分排序)", r)
    ranked = d["ranked"]
    print(f"  → 参与评分 {d['total_scored']} 只，输出 Top {len(ranked)}")
    for i, x in enumerate(ranked, 1):
        bonus = "+".join([f"{k}:{v:g}" for k, v in x["bonuses"].items()]) or "-"
        print(f"    {i}. {x['name']} {x['score']}（因子{x['factor_scores']} 加分[{bonus}]）")

    # ---- Step 6 候选池表 + 结构化 pool（父层消费） ----
    pool_rows = []  # PoolRow 契约字段（tools/common/pool_schema.py），供 S2 父层编排直用
    lines = []
    lines.append(f"候选池 — 行业：{SECTOR_NAME}（{SECTOR_CODE}）  日期：{TODAY}")
    lines.append("范式：行业池优先（sector_locate.py 定位 → sector_constituents.py 取池）→ 池内过滤（标准档+蓝筹档）→ 池内评分排序 → 深度验证")
    lines.append("")
    lines.append("| 排名 | 代码 | 名称 | 档位 | 现价 | PE_TTM | PB | 股息率% | 市值(亿) | 日均成交(亿) | 股息覆盖率 | 分红年限 | ROE% | 国资背景 | 入选路径 | 评分 | 深度预警 |")
    lines.append("|------|------|------|------|------|--------|-----|---------|----------|--------------|-----------|---------|------|---------|----------|------|---------|")
    for i, x in enumerate(ranked, 1):
        code = x["code"]
        q = quotes.get(code, {})
        fi = fin_by_code.get(code, {})
        dv = div_by_code.get(code, {})
        m = by_code[code]
        div_yield, avg_div = m.get("dividend_ratio_ttm"), m.get("avg_dividend_ratio")
        if div_yield is not None and avg_div is not None:
            div_eff = max(div_yield, avg_div)
        else:
            div_eff = div_yield if div_yield is not None else avg_div
        tier_cn = "蓝筹" if m.get("is_bluechip") and (m.get("total_market_cap") or 0) >= 5000 else "标准"
        tier = "bluechip" if tier_cn == "蓝筹" else "standard"
        coverage_num = round(div_eff / cost, 2) if div_eff is not None else None
        coverage = f"{coverage_num:.2f}x" if coverage_num is not None else "数据缺"
        roe = fi.get("roe_ttm_pct")
        deep = deep_rows.get(code, {})
        warn = "；".join(deep.get("flags") or []) or "通过"
        lines.append(
            f"| {i} | {code[2:]} | {x['name']} | {tier_cn} | {q.get('price') or '-'} | {q.get('pe_ratio') or '-'} "
            f"| {q.get('pb_ratio') or '-'} | {round(div_eff, 2) if div_eff is not None else '-'} | {q.get('total_market_cap') or '-'} "
            f"| {round(q['amount'] / 1e8, 2) if q.get('amount') else '-'} | {coverage} "
            f"| {dv.get('pay_years') or '-'}年 | {round(roe, 1) if roe else '-'} "
            f"| {'是' if x['bonuses'].get('central_ssoe') else '否'} "
            f"| {_paths_of(x, by_code)} | {x['score']} | {warn} |"
        )
        pool_rows.append({
            "rank": i, "code": code[2:], "name": x["name"], "tier": tier,
            "price": q.get("price"), "pe_ttm": q.get("pe_ratio"), "pb_ratio": q.get("pb_ratio"),
            "dividend_ratio_ttm": round(div_eff, 2) if div_eff is not None else None,
            "market_cap": q.get("total_market_cap"),
            "amount": round(q["amount"] / 1e8, 2) if q.get("amount") else None,
            "dividend_coverage": coverage_num, "dividend_years": dv.get("pay_years"),
            "roe_ttm_pct": roe, "central_ssoe": bool(x["bonuses"].get("central_ssoe")),
            "path": _paths_of(x, by_code), "score": x["score"],
            # 深度验证结果内嵌进 pool 行，父层报告/图表/PPT 直接消费（Step 4.5 产出）
            "deep_validation": deep or None,
        })
    lines.append("")
    lines.append("口径说明：股息率为有效股息率（TTM 与 5 年均值取较高者）；蓝筹档=汇金/财政部持股且市值≥5000亿（股息率线 3.5%/ROE 线 7.5%）；")
    lines.append("行业池范式下入选路径恒为行业池（multi_path 加分不适用）；strategy/ranking 精选池不含银行，不作池来源。")
    lines.append("深度预警列=Step 4.5 深度验证 flags（⚠ 分红率>100% 分红透支盈利 / ⚠ 近4期ROE未持续达标 / ⚠ 经营现金流<分红总额 / 待验证）。")
    lines.append("")
    lines.append("### 深度验证明细（Step 4.5：分红质量 / 盈利持续性 / 现金流覆盖 / 资本结构）")
    lines.append("")
    lines.append("| 名称 | 分红率%(5年均分红/EPS_TTM) | ROE近4期%(持续线≥6.0) | 现金流覆盖(经营CF_TTM/分红总额) | 权益占比% | 贷款占比% | 深度验证结论 |")
    lines.append("|------|---------------------------|---------------------|-------------------------------|-----------|-----------|-------------|")
    for code, dd in deep_rows.items():
        hist = dd["roe_history"] or []
        hist_s = "/".join(f"{h:g}" for h in hist) if hist else "待验证"
        lines.append(
            f"| {dd['name']} | {dd['payout_pct'] if dd['payout_pct'] is not None else '待验证'} | {hist_s} "
            f"| {dd['cashflow_cover'] if dd['cashflow_cover'] is not None else '待验证'} "
            f"| {dd['equity_ratio_pct'] if dd['equity_ratio_pct'] is not None else '-'} "
            f"| {dd['loan_ratio_pct'] if dd['loan_ratio_pct'] is not None else '-'} "
            f"| {'；'.join(dd['flags']) if dd['flags'] else '通过'} |"
        )
    lines.append("")
    lines.append("### 待外部佐证项（westock 三表无结构化字段，须查年报/公告补证，不编造）")
    lines.append("")
    lines.append("- 不良贷款率 / 拨备覆盖率 / 净息差：财报外指标，westock 三表未提供 → 建议经 search-external 查年报口径补证")
    lines.append("- 分红率口径说明：payout = 5 年均每股分红 / EPS_TTM（ROE_TTM×每股净资产推算），反映当前盈利对历史分红水平的支撑度；")
    lines.append("  银行 8 月中报未出，BasicEPS 仅到 Q1 未年化，直接用会把 payout 算虚高（如招行 124%）→ 已改 TTM 推算口径。")
    lines.append("")
    lines.append("附：被剔除标的清单（含原因留痕，供复核，不默认丢弃）：")
    for x in pre_rejected:
        lines.append(f"- {x['name']}（{x['code']}）：分红持续性不足（{x['pay_years']}年<3年）")
    for x in filter_data["rejected"]:
        lines.append(f"- {x['name']}（{x['code']}）：{'；'.join(x['reasons'])}")

    md = "\n".join(lines)
    print("\n" + "=" * 72)
    print(md)
    print("=" * 72)

    out_dir = os.path.join(TOOLS, "outputs")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, f"2.2-候选池-{SECTOR_NAME}-{TODAY}.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(md + "\n")
    print(f"\n候选池表已落盘：{out_path}")

    # 同步最新样例到 skill 目录（约定：e2e 每次运行后自动复制最新，SKILL.md 指路该副本）
    workspace = os.path.abspath(os.path.join(TOOLS, ".."))
    skill_examples = os.path.join(workspace, ".workbuddy", "skills", "s2-2-stock-screening", "examples")
    os.makedirs(skill_examples, exist_ok=True)
    skill_path = os.path.join(skill_examples, os.path.basename(out_path))
    shutil.copy2(out_path, skill_path)
    print(f"样例已同步到 skill 目录：{skill_path}")

    # ---- 输出契约 2：结构化 pool/rejected（S2 父层编排消费，落盘 JSON） ----
    rejected_rows = [{"name": m["name"], "code": m["code"],
                      "reason": f"分红持续性不足（{m['pay_years']}年<3年）"} for m in pre_rejected]
    rejected_rows += [{"name": x["name"], "code": x["code"], "reason": "；".join(x["reasons"])}
                      for x in filter_data["rejected"]]
    structured = {
        "sector_name": SECTOR_NAME, "sector_code": SECTOR_CODE,
        "date": TODAY, "insurance_cost": cost,
        "pool": pool_rows, "rejected": rejected_rows,
        "deep_validation": deep_rows,
    }
    struct_path = os.path.join(out_dir, f"2.2-result-{SECTOR_NAME}-{TODAY}.json")
    with open(struct_path, "w", encoding="utf-8") as f:
        json.dump(structured, f, ensure_ascii=False, indent=2)
    print(f"📄 结构化 pool/rejected 已落盘: {struct_path}")

    print(f"\n留痕：共 5 个工具调用 + 4 次内置脚本调用（candidate_filter / candidate_scorer / label_scan×2），全部带 evidence 与 trace_id，可追溯。")
    return structured


def _paths_of(x: dict, by_code: dict) -> str:
    """取该候选的入选路径（scorer 输出的 paths 在 bonuses 内，回退查 merged）。"""
    p = x.get("paths") or by_code.get(x["code"], {}).get("paths", [])
    return ",".join(p) if p else "-"


if __name__ == "__main__":
    main()
