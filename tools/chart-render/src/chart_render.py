"""候选池可视化渲染工具：把候选池结构化数据渲染为多张 PNG 图表。

- 纯本地计算（LOCAL_CALC），不访问网络；
- 中文字体自动注册（macOS Arial Unicode / PingFang 优先）；
- 输出供 export-pptx 嵌入与人工复核使用。
"""

import os
import math
from datetime import date as _date

from common.result_package import BaseTool, ResultPackage, Evidence
from common.pool_schema import PoolRow, RejectedRow

from models.schema import ChartQuery, ChartResult, ChartFile

# ── 中文字体注册（macOS 实测可用） ─────────────────────────────
_FONT_CANDIDATES = [
    "/Library/Fonts/Arial Unicode.ttf",       # ttf 单文件，最稳
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Light.ttc",
]

# 品牌色（保险资管稳重风）
C_NAVY = "#1F3864"     # 深蓝（主色）
C_GOLD = "#BF9000"     # 金（蓝筹档/强调）
C_RED = "#C0392B"      # 红（高股息正面信号，中国习惯）
C_GRAY = "#B8B8B8"     # 灰（未达标）
C_LIGHT = "#EEF1F6"    # 浅灰蓝（背景）
C_TEXT = "#333333"


def _setup_font():
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import font_manager

    rc = matplotlib.rcParams
    # macOS 系统字体（matplotlib 启动时已扫描 /System/Library/Fonts）：PingFang SC 含 bold 字重
    rc["font.sans-serif"] = ["PingFang SC", "Hiragino Sans GB", "Arial Unicode MS", "STHeiti", "SimHei"]
    rc["font.family"] = "sans-serif"
    rc["axes.unicode_minus"] = False
    rc["figure.facecolor"] = "white"
    rc["savefig.facecolor"] = "white"

    # 兜底：PingFang SC 未命中（非 macOS）时，尝试注册常见中文字体文件
    try:
        font_manager.findfont(font_manager.FontProperties(family="PingFang SC"), fallback_to_default=False)
    except Exception:
        for fp in _FONT_CANDIDATES:
            if os.path.exists(fp):
                try:
                    font_manager.fontManager.addfont(fp)
                    rc["font.sans-serif"] = [font_manager.FontProperties(fname=fp).get_name()] + list(rc["font.sans-serif"])
                    break
                except Exception:
                    continue


def _color_for(div: float | None, line: float) -> str:
    return C_RED if (div is not None and div >= line) else C_GRAY


def _fmt(v, nd=1):
    return f"{v:.{nd}f}" if v is not None else "—"


def _chart_dividend_bar(rows: list[PoolRow], out: str, sector: str, date: str) -> tuple[str, str]:
    """Top N 有效股息率横向条形图（≥4.0% 红、以下灰），标注覆盖率。"""
    import matplotlib.pyplot as plt

    rows = sorted(rows, key=lambda r: (r.dividend_ratio_ttm or 0.0), reverse=True)
    names = [r.name for r in rows]
    divs = [r.dividend_ratio_ttm or 0.0 for r in rows]
    covers = [r.dividend_coverage for r in rows]

    fig, ax = plt.subplots(figsize=(9.2, max(3.6, 0.42 * len(rows) + 1.2)))
    colors = [_color_for(d, 4.0) for d in divs]
    bars = ax.barh(names, divs, color=colors, height=0.62, zorder=3)
    # 覆盖率标注
    for i, (b, c) in enumerate(zip(bars, covers)):
        ax.text(b.get_width() + 0.08, b.get_y() + b.get_height() / 2,
                f"覆盖率 {_fmt(c, 2)}x" if c is not None else "",
                va="center", fontsize=8.5, color=C_TEXT)
    ax.axvline(4.0, color=C_NAVY, ls="--", lw=1.2, zorder=2)
    ax.text(4.02, 0.02, "标准档股息率线 4.0%", fontsize=8, color=C_NAVY, transform=ax.get_yaxis_transform())
    ax.set_xlabel("有效股息率（%）—— TTM 与 5 年均值取较高者")
    ax.set_title(f"候选池 Top{len(rows)} 有效股息率与红利覆盖率 ｜ {sector} ｜ {date}", fontsize=12, color=C_NAVY, fontweight="bold")
    ax.set_xlim(0, max(divs) * 1.45 + 1)
    ax.invert_yaxis()
    ax.grid(axis="x", color=C_LIGHT, lw=0.8, zorder=0)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.subplots_adjust(left=0.17, right=0.86, top=0.90, bottom=0.12)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return "有效股息率对比", "红=≥4.0% 达标（高股息正面信号）；灰=未达 4.0% 线；右轴标注红利覆盖率（股息率/资金成本）"


def _chart_div_roe_scatter(rows: list[PoolRow], out: str, sector: str, date: str) -> tuple[str, str]:
    """股息率 × ROE 散点气泡图：气泡面积=市值，颜色=档位（蓝筹金/标准深蓝）。"""
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(9.2, 6.2))
    xs, ys, sizes, labels, colors = [], [], [], [], []
    for r in rows:
        if r.dividend_ratio_ttm is None or r.roe_ttm_pct is None:
            continue
        xs.append(r.dividend_ratio_ttm)
        ys.append(r.roe_ttm_pct)
        mc = r.market_cap or 100.0
        sizes.append(max(60.0, math.sqrt(mc) * 9.0))
        labels.append(r.name)
        colors.append(C_GOLD if r.tier == "bluechip" else C_NAVY)

    if xs:
        ax.scatter(xs, ys, s=sizes, c=colors, alpha=0.75, edgecolors="white", linewidths=1.2, zorder=3)
        for x, y, name in zip(xs, ys, labels):
            ax.annotate(name, (x, y), textcoords="offset points", xytext=(6, 5), fontsize=8.5, color=C_TEXT)

    ax.axvline(4.0, color=C_RED, ls="--", lw=1.0)
    ax.axhline(7.5, color=C_GOLD, ls="--", lw=1.0)
    ax.text(4.02, 0.4, "股息率 4.0%", fontsize=8, color=C_RED, transform=ax.get_yaxis_transform())
    ax.text(0.4, 7.62, "ROE 蓝筹线 7.5%", fontsize=8, color=C_GOLD)
    ax.set_xlabel("有效股息率（%）")
    ax.set_ylabel("ROE_TTM（%）")
    ax.set_title(f"股息率 × ROE 散点（气泡=市值，金=蓝筹档） ｜ {sector} ｜ {date}", fontsize=12, color=C_NAVY, fontweight="bold")
    ax.grid(color=C_LIGHT, lw=0.8, zorder=0)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.subplots_adjust(left=0.09, right=0.97, top=0.92, bottom=0.10)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return "股息率 × ROE 散点", "右上象限=高股息+高 ROE（优质红利）；金点=大盘蓝筹档（汇金/财政部持股且市值≥5000 亿）；气泡面积=市值"


def _chart_pool_stats(rows: list[PoolRow], rejected: list[RejectedRow], out: str, sector: str, date: str) -> tuple[str, str]:
    """池统计：通过/剔除构成 + 剔除原因分布（有剔除数据时）；否则画档位分布。"""
    import matplotlib.pyplot as plt
    from collections import Counter

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.2, 4.6))

    if rejected:
        # 左：通过 vs 剔除
        ax1.bar(["通过初检", "被剔除"], [len(rows), len(rejected)], color=[C_RED, C_GRAY], width=0.5, zorder=3)
        ax1.set_title("初检结果构成", fontsize=11, color=C_NAVY, fontweight="bold")
        ax1.grid(axis="y", color=C_LIGHT, lw=0.8, zorder=0)
        ax1.set_axisbelow(True)
        for i, v in enumerate([len(rows), len(rejected)]):
            ax1.text(i, v + 0.3, str(v), ha="center", fontsize=11, color=C_TEXT)
        # 右：剔除原因 Top5
        causes = Counter()
        for r in rejected:
            for c in str(r.reason).split("；"):
                c = c.strip().split("（")[0].split("<")[0].strip()  # 去掉括号细节与数值
                if c:
                    causes[c] += 1
        top = causes.most_common(5)
        if top:
            names = [c for c, _ in top][::-1]
            vals = [n for _, n in top][::-1]
            ax2.barh(names, vals, color=C_GOLD, height=0.6, zorder=3)
            ax2.set_title("剔除原因 Top5（按剔除条数）", fontsize=11, color=C_NAVY, fontweight="bold")
            ax2.grid(axis="x", color=C_LIGHT, lw=0.8, zorder=0)
            ax2.set_axisbelow(True)
            for i, v in enumerate(vals):
                ax2.text(v + 0.05, i, str(v), va="center", fontsize=9, color=C_TEXT)
    else:
        # 档位分布
        tiers = Counter(r.tier for r in rows)
        names = {"standard": "标准档", "bluechip": "蓝筹档"}
        keys = [k for k in ("standard", "bluechip") if tiers.get(k)]
        ax1.bar([names.get(k, k) for k in keys], [tiers[k] for k in keys], color=[C_NAVY, C_GOLD], width=0.5, zorder=3)
        ax1.set_title("通过池档位分布", fontsize=11, color=C_NAVY, fontweight="bold")
        for i, k in enumerate(keys):
            ax1.text(i, tiers[k] + 0.2, str(tiers[k]), ha="center", fontsize=11, color=C_TEXT)
        # 覆盖率达标占比
        cov_ok = sum(1 for r in rows if (r.dividend_coverage or 0) >= 1.5)
        ax2.bar(["覆盖率≥1.5x", "覆盖率<1.5x"], [cov_ok, len(rows) - cov_ok], color=[C_RED, C_GRAY], width=0.5, zorder=3)
        ax2.set_title("红利覆盖达标占比（≥1.5x）", fontsize=11, color=C_NAVY, fontweight="bold")
        for i, v in enumerate([cov_ok, len(rows) - cov_ok]):
            ax2.text(i, v + 0.2, str(v), ha="center", fontsize=11, color=C_TEXT)

    for ax in (ax1, ax2):
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.grid(axis="y" if ax is ax1 else "x", color=C_LIGHT, lw=0.8, zorder=0)
        ax.set_axisbelow(True)
    fig.suptitle(f"候选池统计 ｜ {sector} ｜ {date}", fontsize=12, color=C_NAVY, fontweight="bold", y=0.98)
    fig.subplots_adjust(left=0.09, right=0.97, top=0.88, bottom=0.12, wspace=0.25)
    fig.savefig(out, dpi=150)
    plt.close(fig)
    if rejected:
        return "初检结果与剔除原因", "左：通过/剔除构成；右：剔除原因 Top5（同一标的可多条原因，按条计数）"
    return "档位与覆盖达标分布", "左：标准档/蓝筹档通过数；右：红利覆盖率≥1.5x 达标占比"


_RENDERERS = {
    "dividend_bar": _chart_dividend_bar,
    "div_roe_scatter": _chart_div_roe_scatter,
    "pool_stats": _chart_pool_stats,
}


class ChartRenderTool(BaseTool):
    name = "chart-render"
    description = "候选池可视化渲染：把候选池结构化数据渲染为多张 PNG 图表（有效股息率对比/股息×ROE 散点/池统计），供人工复核与 export-pptx 嵌入。纯本地计算。"
    version = "1.0.0"

    def call(self, params: str | dict, **kwargs) -> str:
        try:
            q = ChartQuery.model_validate_json(params) if isinstance(params, str) else ChartQuery.model_validate(params)
        except Exception as e:
            return ResultPackage.err(f"参数校验失败: {e}").model_dump_json()

        _setup_font()

        date_s = q.date or _date.today().isoformat()
        out_dir = q.output_dir or os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "..", "outputs", "charts")
        )
        os.makedirs(out_dir, exist_ok=True)
        sector = q.sector_name or "候选池"

        charts: list[ChartFile] = []
        warnings: list[str] = []
        for kind in q.chart_types:
            if kind not in _RENDERERS:
                warnings.append(f"未知图表类型 {kind}，已跳过")
                continue
            fname = f"{date_s.replace('-', '')}-{kind}.png"
            out = os.path.join(out_dir, fname)
            try:
                if kind == "pool_stats":
                    title, caption = _RENDERERS[kind](q.rows, q.rejected, out, sector, date_s)
                else:
                    title, caption = _RENDERERS[kind](q.rows, out, sector, date_s)
                charts.append(ChartFile(file=out, title=title, caption=caption))
            except Exception as e:
                warnings.append(f"{kind} 渲染失败: {e}")

        if not charts:
            return ResultPackage.err("图表渲染全部失败，无输出", warnings=warnings).model_dump_json()

        result = ChartResult(charts=charts, output_dir=out_dir, count=len(charts))
        evidence = [
            Evidence(
                source_id="LOCAL_CALC",
                source_type="local_calc",
                locator=out_dir,
                query_or_method=f"{self.name}@{self.version}",
            )
        ]
        return ResultPackage.ok(result.model_dump(), evidence, warnings).model_dump_json()
