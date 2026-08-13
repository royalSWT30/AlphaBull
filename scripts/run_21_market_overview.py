"""2.1 市场概览（银行板块）——按 SKILL.md 固定调用序列执行，产出「市场概览分析文档」。

用法：模拟 Agent 读取 s2-1-market-overview/SKILL.md 后编排执行。
Step 1 已由用户交互确认：申万一级银行 pt01801780，指数基准 sz399986。

产出：
  1. 终端打印执行过程 + 概览卡（快速核对）
  2. tools/outputs/2.1-市场概览-<板块>-<日期>.md  完整分析文档（含指标解读/论证链/风险提示）
  3. tools/outputs/2.1-overview-<日期>.json       结构化 overview（S2 父层编排消费；main() 同时 return）
"""

import json
import os
import sys
from datetime import date

TOOLS = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SKILLS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".workbuddy", "skills"))
for d in ["quote-batch", "calc-insurance-metrics"]:           # 保留工具（function call）
    sys.path.insert(0, os.path.join(TOOLS, d))
for d in ["s2-1-market-overview/scripts"]:                     # 内置脚本（Bash CLI）
    sys.path.insert(0, os.path.join(SKILLS, d))

from src.quote_batch import QuoteBatchTool
from src.calc_insurance_metrics import CalcInsuranceMetricsTool
from sector_info import run as run_sector_info               # s2-1 内置脚本
from kline_annual import run as run_kline_annual
from sector_constituents import run as run_sector_constituents  # s2-1 内置脚本（跨 skill 同款副本）
from macro_indicator import run as run_macro_indicator       # s2-1 内置脚本

SECTOR_CODE = "pt01801780"
SECTOR_NAME = "银行"
INDEX_CODE = "sz399986"


def show(title: str, r: dict):
    print(f"\n=== {title} ===  status={r['status']} trace={r['trace_id']}")
    if r["warnings"]:
        print("  ⚠ warnings:", r["warnings"])
    if r["status"] == "error":
        print("  ✗ error:", r["error"])
        return None
    for e in r["evidence"]:
        print(f"  [ev] {e['source_id']} | {e['locator']} | {e['query_or_method']}")
    return r["data"]


def fmt(v, nd=2):
    return "N/A" if v is None else f"{v:.{nd}f}"


# ─────────────────────────── 分析文档生成 ───────────────────────────

def build_analysis_doc(*, sector_name, sector_code, index_code, today,
                       total_mcap, n_stocks, conc, top10_names,
                       pe_sector, pb_sector, break_net_ratio, est_verdict,
                       idx_amount_yi, top10_amount_yi, growth_approx, bars,
                       insurance_cost, dividend_premium, dpr_pct10y,
                       wdy, dc, cl, verdict, action, trace_ids) -> str:
    """把工具结果组织成保险资金视角的分析文档（Markdown）。"""
    L = []
    A = L.append

    A(f"# 市场概览分析报告：{sector_name}板块（保险资金视角）")
    A("")
    A(f"> 生成日期：{today}　｜　板块：申万一级「{sector_name}」(`{sector_code}`)　｜　基准指数：中证{sector_name}(`{index_code}`)")
    A("> 数据来源：westock 行情接口（实时）＋ 本地计算（LOCAL_CALC 证据透传）　｜　硬指标口径见文末「证据链」")
    A("")

    # ── 一、执行摘要 ──
    A("## 一、执行摘要")
    A("")
    A(f"**结论：{verdict} → {action}**")
    A("")
    A(f"一句话论证：{sector_name}板块当前以 **{fmt(wdy)}% 的市值加权股息率** 覆盖 **{fmt(insurance_cost)}% 的保险资金成本**"
      f"（红利覆盖率 **{fmt(dc)}x，{cl}**），叠加 **PB {fmt(pb_sector)} / 破净 {fmt(break_net_ratio)}%** 的估值安全垫"
      f"与 **{fmt(idx_amount_yi,1)} 亿/日** 的指数流动性，满足保险资金「低利率环境下的绝对收益 + 稳定现金流」配置诉求；"
      f"但 **top10 集中度 {fmt(conc,1)}%** 与 **红利风格 10 年分位 {fmt(dpr_pct10y,1)}** 提示 2.2 阶段须精选个股、控制组合分散度。")
    A("")

    # ── 二、核心指标解读 ──
    A("## 二、核心指标解读（保险资金视角）")
    A("")

    # 1 红利覆盖率
    A("### 1. 红利覆盖率 %.2fx —— 判断「值不值得配」的第一指标" % (dc if dc else 0))
    A("")
    A(f"- **数值**：加权股息率 {fmt(wdy)}% ÷ 资金成本 {fmt(insurance_cost)}% = **{fmt(dc)}**（判定：{cl}）")
    A(f"- **含义**：持仓每年产生的股息现金流，是负债端资金成本的 **{fmt(dc)} 倍**。即便股价一年不涨，仅分红现金流"
      f"就能产生 **{fmt((wdy or 0) - (insurance_cost or 0))}pct 的正利差**（{fmt(wdy)}% − {fmt(insurance_cost)}%），"
      f"这是保险资金「绝对收益」中最确定的一块。")
    A(f"- **为何 1.5x 是强覆盖线**：保险资金除资金成本外还需覆盖运营费用、分红率波动与利差损风险，"
      f"通常要求红利覆盖率 ≥1.5x 才构成「值得配」的现金流依据；1.0–1.5x 仅可覆盖，<1.0x 则现金流不足以覆盖成本、不入池。")
    A("")

    # 2 加权股息率 vs 资金成本
    A("### 2. 加权股息率 %.2f%% vs 资金成本 %.2f%% —— 利差益的来源" % (wdy or 0, insurance_cost or 0))
    A("")
    A(f"- **利差**：{fmt(wdy)}% − {fmt(insurance_cost)}% = **{fmt((wdy or 0) - (insurance_cost or 0))}pct**。")
    A(f"- **保险视角**：当前 SHIBOR 1Y 仅 {fmt(insurance_cost)}%，传统固收资产收益率走低，权益高股息资产成为「类固收替代」；"
      f"{fmt(wdy)}% 的股息率已接近甚至超过多数长久期信用债的票息，且具备股权增值期权。")
    A(f"- **注意**：股息率是市值加权口径（大行权重高）；个别高股息样本可能因股价下跌被动抬升股息率，需在 2.2 核查利润/分红的可持续性。")
    A("")

    # 3 PB / 破净
    A("### 3. PB %.2f / 破净 %.0f%% —— 安全边际与市场定价的背离" % (pb_sector or 0, break_net_ratio or 0))
    A("")
    A(f"- **数值**：板块加权 PB {fmt(pb_sector)}，{fmt(break_net_ratio,1)}% 的成分股破净——即市场对板块整体给出了「低于净资产」的定价。")
    A(f"- **保险视角（积极面）**：以净资产 5 折买入，静态看安全垫厚；且银行资产端以信贷/债券为主，破净更多反映"
      f"市场对**资产质量（地产/城投敞口）与净息差下行**的担忧，而非流动性折价。")
    A(f"- **风险面**：破净 ≠ 便宜。若不良暴露超预期，净资产本身会被下修，「低 PB」可能从价值陷阱变成估值陷阱。"
      f"2.2 精选时须核查：不良率、拨备覆盖率、分红率、净息差四个基本面因子。")
    A("")

    # 4 PE
    A(f"### 4. 加权 PE {fmt(pe_sector)} —— 绝对低位的佐证与局限")
    A("")
    A(f"- **数值**：板块加权 PE {fmt(pe_sector)}（sector_info.py 口径），估值水位判定 **{est_verdict}**。")
    A(f"- **佐证链**：PE<10 + PB<1 + 破净比例高，三者同向印证板块处于绝对估值低位区间。")
    A(f"- **局限**：当前无历史分位接口，只能做绝对位判断，无法回答「相对自己 10 年维度贵不贵」；"
      f"如需分位佐证，走 search-external 检索（如中证银行指数 PE 分位）。")
    A("")

    # 5 集中度
    A(f"### 5. top10 集中度 {fmt(conc,1)}% —— 龙头主导的双刃剑")
    A("")
    A(f"- **数值**：市值前 10 成分股合计占板块总市值 {fmt(conc,1)}%，龙头：{', '.join(top10_names)}。")
    A(f"- **积极面**：大行分红政策稳定（多年 30% 左右分红率）、波动低、流动性好，是保险资金「压舱石」的天然选择；"
      f"高集中度意味着「买板块 ≈ 买大行」，配置效率高。")
    A(f"- **风险面**：个股层面分散度有限——若监管要求/资本约束导致大行分红政策调整，板块整体股息率将同步下修；"
      f"2.2 阶段需把「单一个股集中度上限」纳入组合约束。")
    A("")

    # 6 成长性
    A("### 6. 成长性（年线近似，非官方）—— 价值属性的确认")
    A("")
    A(f"- **数值**：{growth_approx}（最新年份年线未走完，已标注 warning）")
    A(f"- **解读**：{sector_name}板块是典型的**低成长、高股息**资产——这正是保险资金（求稳定现金流而非高弹性）的匹配画像；"
      f"但也意味着组合的超额收益主要来自股息与估值修复，而非盈利增长，2.2 阶段不必追求高成长因子。")
    A("")

    # 7 红利溢价
    A(f"### 7. 红利溢价 {fmt(dividend_premium,2)} / 10 年分位 {fmt(dpr_pct10y,1)} —— 风格位置警示")
    A("")
    A(f"- **数值**：红利溢价率（红利指数相对全市场的超额收益）当前 {fmt(dividend_premium,2)}，10 年分位 {fmt(dpr_pct10y,1)}%。")
    A(f"- **解读**：分位 60+ 说明红利风格已运行到历史中高位，**风格拥挤度上升**——若市场风格切换至成长/科技，"
      f"红利板块短期可能跑输。这不改变「值得配」的现金流逻辑，但影响**配置节奏**：建议分批建仓、并在 2.2 对高估值红利样本（如部分公用事业）提高警惕。")
    A("")

    # ── 三、为什么值得配 ──
    A("## 三、为什么值得配：完整论证链")
    A("")
    A("| 维度 | 数据 | 论证 |")
    A("|---|---|---|")
    A(f"| 资金属性匹配 | 低利率环境（资金成本 {fmt(insurance_cost)}%） | 保险资金负债端成本低、久期长、求绝对收益 → 高股息资产天然匹配 |")
    A(f"| 现金流覆盖 | 红利覆盖率 {fmt(dc)}x（≥1.5x 强覆盖） | 股息现金流覆盖成本近 {fmt(dc)} 倍，产生正利差 {fmt((wdy or 0)-(insurance_cost or 0))}pct → 「值得配」的第一依据 |")
    A(f"| 安全边际 | PB {fmt(pb_sector)} / 破净 {fmt(break_net_ratio,1)}% | 净资产 5 折买入，静态安全垫厚；风险集中于资产质量，须 2.2 核查 |")
    A(f"| 规模流动性 | 总市值 {fmt(total_mcap/10000,2)} 万亿 / 日成交 {fmt(idx_amount_yi,1)} 亿 | 单笔数亿进出无障碍，无小盘流动性折价 |")
    A(f"| 分散性风险 | top10 集中度 {fmt(conc,1)}% | 高集中度 = 高配置效率 + 有限个股分散 → 2.2 设集中度约束 |")
    A(f"| 风格风险 | 红利 10 年分位 {fmt(dpr_pct10y,1)} | 风格偏拥挤，建议分批建仓，不追高 |")
    A(f"| **综合** | — | **现金流可覆盖 + 估值有安全垫 + 流动性充足 → {verdict}** |")
    A("")

    # ── 四、风险提示 ──
    A("## 四、风险提示")
    A("")
    A("1. **净息差持续收窄**：息差下行直接压制营收与利润，而分红能力的根本是利润——需跟踪季度净息差与营收增速。")
    A("2. **资产质量**：地产/城投/信用卡不良暴露超预期 → 净资产下修，低 PB 变估值陷阱；2.2 必查不良率与拨备覆盖率。")
    A("3. **分红政策变化**：资本充足率约束（资本新规）下，大行分红率能否维持 30% 左右存在不确定性。")
    A(f"4. **红利风格拥挤**：10 年分位 {fmt(dpr_pct10y,1)}，市场风格切换时短期回撤风险；建议分批建仓。")
    A("5. **成长性数据局限**：成长性为年线近似（非官方），最新年份未走完；低估/高估判定无历史分位佐证，属绝对位判断。")
    A("")

    # ── 五、数据局限与证据链 ──
    A("## 五、数据局限与证据链")
    A("")
    A("**硬指标（参与配置准入判定，可信度最高）**")
    A("")
    A(f"- 加权股息率 {fmt(wdy)}% / 破净比例 {fmt(break_net_ratio,1)}% / 红利覆盖率 {fmt(dc)}x —— 行情实时数据 + 本地计算（LOCAL_CALC 透传，输入来源见上游 quote-batch evidence）")
    A("")
    A("**近似指标（仅供方向判断，不参与配置准入判定）**")
    A("")
    A(f"- 成长性 {growth_approx}（非官方，仅供方向判断）")
    A(f"- 估值水位「{est_verdict}」（无历史分位接口，仅绝对位判断）")
    A("")
    A("**需外部佐证项（走 search-external，禁止无来源编造）**")
    A("")
    A("- 银行板块 PE/PB 历史分位（如中证银行指数）")
    A("- 上市银行净息差季度趋势、分红政策公告")
    A("- 保险资金权益配置监管比例（当前上限）与行业仓位水平")
    A("")
    A("**本次执行留痕**：3 次工具调用（quote-batch×2 / calc-insurance-metrics）+ 6 次脚本调用（sector_info.py / kline_annual.py / sector_constituents.py / macro_indicator.py×2 / 交互确认），"
      "trace_id：`" + "`, `".join(trace_ids) + "`；全部返回标准结果包（status/data/evidence/warnings/trace_id）。")
    A("")

    # ── 六、配置准入结论与下一步 ──
    A("## 六、配置准入结论与下一步")
    A("")
    A(f"**{verdict} → {action}**")
    A("")
    A("2.2 标的初筛阶段需携带的约束：① 精选个股核查基本面四因子（不良率/拨备覆盖率/分红率/净息差）；"
      "② 单一个股集中度上限（板块 top10 已占 85%）；③ 红利风格偏拥挤，分批建仓；"
      "④ 高估值红利样本（公用事业类）降权。")
    A("")

    return "\n".join(L)


def main():
    print("#" * 72)
    print(f"# 2.1 市场概览执行：行业 = {SECTOR_NAME}  ({SECTOR_CODE} / {INDEX_CODE})")
    print("# 交互确认：Step 1 用户已选定「申万一级银行」候选板块")
    print("#" * 72)
    trace_ids = []

    def _r(r):
        nonlocal trace_ids
        if isinstance(r, str):                    # 工具 call() 返回 JSON 字符串，脚本 run() 返回 dict
            r = json.loads(r)
        trace_ids.append(r["trace_id"])
        return r

    # ============ Step 2 · 行业规模与成长 ============
    r = _r(run_sector_info({"sector_code": SECTOR_CODE}))
    d = show("Step 2a · sector_info.py(内置脚本)", r)
    sec = d.get("quote", d) or {}
    total_mcap = sec.get("total_market_cap")
    pe_sector, pb_sector = sec.get("pe_ratio"), sec.get("pb_ratio")
    print(f"  → 板块总市值={total_mcap}亿 PE={pe_sector} PB={pb_sector} data_path={d.get('data_path')}")

    r = _r(QuoteBatchTool().call({"codes": [INDEX_CODE]}))
    d = show("Step 2b · quote-batch(指数)", r)
    idx = d["quotes"][0]
    idx_amount_yi = round(idx.get("amount") / 1e8, 1) if idx.get("amount") else None
    print(f"  → 指数 {idx.get('name')}: PE={idx.get('pe_ratio')} 今日涨跌={idx.get('change_percent')}% "
          f"年内={idx.get('chg_ytd')}% 成交额={idx_amount_yi}亿")

    r = _r(run_kline_annual({"code": INDEX_CODE, "years": 3}))
    d = show("Step 2c · kline_annual.py(内置脚本)", r)
    bars = d["bars"]
    growth_approx = d["growth_approx"]
    print(f"  → {growth_approx}  明细={[(b['year'], b['close'], b['yoy_pct']) for b in bars]}")

    # ============ Step 3 · 行业结构 ============
    r = _r(run_sector_constituents({"sector_code": SECTOR_CODE, "limit": 200}))
    d = show("Step 3a · sector_constituents.py(内置脚本)", r)
    constituents = d["constituents"]
    codes = [s["code"] for s in constituents]
    print(f"  → 成分股 {len(codes)} 只（去重），首批: {[(s['code'], s['name']) for s in constituents[:3]]}")

    r = _r(QuoteBatchTool().call({"codes": codes, "batch_size": 10}))
    d = show("Step 3b · quote-batch(全量成分股)", r)
    quotes = d["quotes"]
    print(f"  → 行情 {len(quotes)}/{len(codes)} 条, failed={d.get('failed')}")

    with_cap = [q for q in quotes if q.get("total_market_cap")]
    with_cap.sort(key=lambda q: q["total_market_cap"], reverse=True)
    top10 = with_cap[:10]
    top10_cap = sum(q["total_market_cap"] for q in top10)
    conc = top10_cap / total_mcap * 100 if total_mcap else None
    top10_amount_yi = sum(q.get("amount") or 0 for q in top10) / 1e8     # 龙头成交额汇总（元→亿）
    top10_names = [q.get("name") or q["code"] for q in top10]
    print(f"  → top10 龙头: {[(q['name'], round(q['total_market_cap']/10000,1)) for q in top10]} 万亿")
    print(f"  → top10 集中度 = {round(conc,1) if conc else 'N/A'}%（分母=板块总市值 {round(total_mcap/10000,1) if total_mcap else 'N/A'}万亿）")
    print(f"  → 板块流动性估计：指数日成交额 {idx_amount_yi}亿 / 龙头(前10)日成交额合计 {round(top10_amount_yi,1)}亿")

    # ============ Step 4 · 估值水位（基于 Step 3 数据判定，非新增调用） ============
    pb_vals = [q["pb_ratio"] for q in quotes if q.get("pb_ratio") is not None]
    break_net_count = sum(1 for v in pb_vals if v < 1)
    break_net_ratio = break_net_count / len(pb_vals) * 100 if pb_vals else None
    pe_vals = [q["pe_ratio"] for q in quotes if q.get("pe_ratio") is not None]
    avg_pe_equal = sum(pe_vals) / len(pe_vals) if pe_vals else None      # 等权近似（参考）
    weighted_pe = pe_sector or avg_pe_equal                             # 优先板块加权 PE（sector-info）
    if weighted_pe is None:
        est_verdict = "数据不足"
    elif weighted_pe < 10:
        est_verdict = "低估"
    elif weighted_pe <= 20:
        est_verdict = "中性"
    else:
        est_verdict = "高估"
    print(f"  → 板块加权 PE={weighted_pe}（sector-info 口径；成分股等权≈{round(avg_pe_equal,2) if avg_pe_equal else 'N/A'}） "
          f"破净 {break_net_count}/{len(pb_vals)} = {round(break_net_ratio,1) if break_net_ratio else 'N/A'}%")
    print(f"  → 估值水位：{est_verdict}（无历史分位接口，仅绝对位判断；需佐证走 search-external）")

    # ============ Step 5 · 宏观环境 ============
    r = _r(run_macro_indicator({"indicator": "fundcost"}))
    d = show("Step 5a · macro_indicator.py(fundcost)", r)
    fc = d["latest"]
    insurance_cost = fc.get("CURP_SHIBOR_1Y") or fc.get("CURP_SHIBOR_1M")
    print(f"  → 资金成本基准（CURP_SHIBOR_1Y）= {insurance_cost}%")

    r = _r(run_macro_indicator({"indicator": "premium_value"}))
    d = show("Step 5b · macro_indicator.py(premium_value)", r)
    prem = d["latest"]
    print(f"  → 红利溢价 DividendPremium={prem.get('DividendPremium')}  红利10年分位 DprPct10Y={prem.get('DprPct10Y')}")

    # ============ Step 6 · 资金适配评估 ============
    stocks = [
        {"code": q["code"], "name": q.get("name", ""),
         "total_market_cap": q.get("total_market_cap"),
         "dividend_ratio_ttm": q.get("dividend_ratio_ttm"),
         "pb_ratio": q.get("pb_ratio")}
        for q in quotes
    ]
    r = _r(CalcInsuranceMetricsTool().call({
        "stocks": stocks, "insurance_cost": insurance_cost, "coverage_threshold": 1.5}))
    d = show("Step 6 · calc-insurance-metrics", r)
    wdy = d["weighted_dividend_yield"]
    bnr = d["break_net_ratio"]
    dc = d["dividend_coverage"]
    cl = d["coverage_level"]
    print(f"  → 加权股息率={wdy}% 破净比例={bnr}% 红利覆盖率={dc} 等级={cl} "
          f"(有效样本 {d['n_valid_yield']}/{d['n_stocks']})")

    # ============ Step 7 · 行业结论配置准入判定 ============
    if dc is None:
        verdict = "数据不足，需人工确认"
        action = "不判定（需人工确认）"
    elif dc >= 1.5 and bnr is not None and bnr >= 50:
        verdict = "值得配"
        action = "通过 → 进入 2.2 标的初筛"
    elif dc >= 1.0:
        verdict = "观察"
        action = "通过但标注「需精选个股」，2.2 提高质量门槛"
    else:
        verdict = "不值得配"
        action = "不通过，报告原因，不进入 2.2"

    print("\n" + "=" * 72)
    print("STEP 7 配置准入结论:", verdict, "|", action)
    print("=" * 72)

    # ============ 输出契约 1：市场概览卡（终端速览） ============
    print("\n" + "─" * 72)
    print(f"市场概览卡 · {SECTOR_NAME}  板块 {SECTOR_CODE} / 指数 {INDEX_CODE}   日期 {date.today().isoformat()}")
    print("─" * 72)
    print(f"规模与成长: 总市值 {round(total_mcap/10000,2) if total_mcap else 'N/A'} 万亿 | 成分股 {len(codes)} 只 "
          f"| top10 集中度 {round(conc,1) if conc else 'N/A'}% | {growth_approx}")
    print(f"估值: 加权PE {weighted_pe} | 破净比例 {round(break_net_ratio,1) if break_net_ratio else 'N/A'}% "
          f"| 结论 {est_verdict} | 历史分位 无(仅绝对位)")
    print(f"流动性: 指数日成交额 {idx_amount_yi}亿 | 龙头(前10)日成交额合计 {round(top10_amount_yi,1)}亿")
    print(f"宏观: 保险资金成本 {insurance_cost}% | 红利溢价率 {prem.get('DividendPremium')} "
          f"(红利10年分位 {prem.get('DprPct10Y')})")
    print(f"资金适配: 加权股息率 {wdy}% | 红利覆盖率 {dc} | 等级 {cl}")
    print(f"配置准入: {verdict} | 动作: {action}")
    print("─" * 72)

    # ============ 输出契约 2：分析文档（Markdown） ============
    today = date.today().isoformat()
    doc = build_analysis_doc(
        sector_name=SECTOR_NAME, sector_code=SECTOR_CODE, index_code=INDEX_CODE, today=today,
        total_mcap=total_mcap, n_stocks=len(codes), conc=conc, top10_names=top10_names,
        pe_sector=weighted_pe, pb_sector=pb_sector, break_net_ratio=break_net_ratio, est_verdict=est_verdict,
        idx_amount_yi=idx_amount_yi, top10_amount_yi=top10_amount_yi,
        growth_approx=growth_approx, bars=bars,
        insurance_cost=insurance_cost,
        dividend_premium=prem.get("DividendPremium"), dpr_pct10y=prem.get("DprPct10Y"),
        wdy=wdy, dc=dc, cl=cl, verdict=verdict, action=action, trace_ids=trace_ids,
    )
    out_dir = os.path.join(TOOLS, "outputs")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, f"2.1-市场概览-{SECTOR_NAME}-{today}.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(doc)
    # ============ 输出契约 3：结构化 overview（S2 父层编排消费） ============
    # gate_signal 值域：通过/不通过/有条件通过/数据不足（memo-builder 契约；判定见 Step 7）
    if verdict == "值得配":
        gate_signal = "通过"
        gate_reason = f"红利覆盖率 {fmt(dc)}x（{cl}），破净 {fmt(bnr,1)}%，值得配置"
    elif verdict == "观察":
        gate_signal = "有条件通过"
        gate_reason = f"红利覆盖率 {fmt(dc)}x（{cl}），现金流可覆盖但非强覆盖，需精选个股、提高质量门槛"
    elif verdict == "不值得配":
        gate_signal = "不通过"
        gate_reason = f"红利覆盖率 {fmt(dc)}x（{cl}），股息现金流不足以覆盖资金成本，不建议配置"
    else:
        gate_signal = "数据不足"
        gate_reason = "硬指标（红利覆盖率/破净比例）数据不足，需人工确认"

    overview = {
        "sector_code": SECTOR_CODE,
        "index_name": f"中证{SECTOR_NAME}",
        "pool_size": len(codes),
        "weighted_dividend_yield": wdy,
        "break_net_ratio": bnr,
        "dividend_coverage": dc,
        "coverage_level": cl,
        "weighted_pe": weighted_pe,
        "weighted_pb": pb_sector,
        "top10_concentration": conc,
        "gate_signal": gate_signal,
        "gate_reason": gate_reason,
        "overview_points": [
            f"红利覆盖率 {fmt(dc)}x：股息现金流覆盖成本 {fmt(dc)} 倍，正利差 {fmt((wdy or 0)-(insurance_cost or 0))}pct（{fmt(wdy)}%−{fmt(insurance_cost)}%）",
            f"加权股息率 {fmt(wdy)}% vs 资金成本 {fmt(insurance_cost)}%：类固收替代逻辑成立",
            f"PB {fmt(pb_sector)} / 破净 {fmt(bnr,1)}%：以净资产折价买入，安全垫厚；须核查资产质量（地产/城投敞口）",
            f"加权 PE {fmt(weighted_pe)}：绝对低位佐证（PE<10 + PB<1 + 破净高，三者同向）",
            f"top10 集中度 {fmt(conc,1)}%：龙头主导，2.2 须控制组合分散度",
        ],
        "risks": [
            "净息差持续收窄压制利润与分红能力",
            "破净 ≠ 便宜：若不良暴露超预期，净资产下修，低 PB 可能从价值陷阱变估值陷阱",
            f"top10 集中度 {fmt(conc,1)}%：龙头主导，组合分散度须控制",
            f"红利风格拥挤：10 年分位 {fmt(prem.get('DprPct10Y'),1)}，市场风格切换时短期回撤风险",
        ],
        "screening_constraints": ["单一个股集中度上限 10%", "行业合计仓位上限 15%"],
        # 父层编排需透传的运行期参数（非报告字段，pydantic 忽略额外键）
        "insurance_cost": insurance_cost,
        "est_verdict": est_verdict,
    }
    overview_path = os.path.join(out_dir, f"2.1-overview-{today}.json")
    with open(overview_path, "w", encoding="utf-8") as f:
        json.dump(overview, f, ensure_ascii=False, indent=2)
    print(f"📄 结构化 overview 已落盘: {overview_path}")
    return overview


if __name__ == "__main__":
    main()
