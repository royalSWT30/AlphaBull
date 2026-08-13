"""候选池汇报 PPTX 生成工具：把候选池数据打包为保险资管风格汇报 PPTX。

- 纯本地计算（LOCAL_CALC），不访问网络；
- 深蓝+金稳重配色（保险资管场景）；
- 可选嵌入 chart-render 的 PNG 图表页。
"""

import os
from datetime import date as _date

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

from common.result_package import BaseTool, ResultPackage, Evidence
from common.pool_schema import PoolRow, RejectedRow

from models.schema import PptxQuery, PptxResult, ChartRef

# 品牌色
C_NAVY = "1F3864"
C_NAVY_DARK = "16294A"
C_GOLD = "BF9000"
C_RED = "C0392B"
C_GRAY = "8C8C8C"
C_LIGHT = "EEF1F6"
C_WHITE = "FFFFFF"
C_TEXT = "262626"

FONT = "PingFang SC"

_EMU_INCH = 914400


def _set_font(run, size=12, bold=False, color=C_TEXT):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.name = FONT
    run.font.color.rgb = RGBColor.from_string(color)


def _add_textbox(slide, left, top, width, height, text, size=12, bold=False,
                 color=C_TEXT, align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP, wrap=True):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = wrap
    tf.vertical_anchor = valign
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    _set_font(run, size=size, bold=bold, color=color)
    return tb


def _add_rect(slide, left, top, width, height, fill, line=None):
    shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    shp.fill.solid()
    shp.fill.fore_color.rgb = RGBColor.from_string(fill)
    if line:
        shp.line.color.rgb = RGBColor.from_string(line)
        shp.line.width = Pt(0.75)
    else:
        shp.line.fill.background()
    shp.shadow.inherit = False
    return shp


def _add_footer(slide, page_no, sector, date_s):
    _add_textbox(slide, 0.55, 7.08, 8.0, 0.3, f"{sector} 权益候选池 · 保险资管权益智能体",
                 size=9, color=C_GRAY)
    _add_textbox(slide, 11.9, 7.08, 1.0, 0.3, f"{page_no:02d} / 06 · {date_s}",
                 size=9, color=C_GRAY, align=PP_ALIGN.RIGHT)


def _slide_cover(prs, sector, date_s, n_rows):
    slide = prs.slides.add_slide(prs.slide_layouts[6])  # blank
    _add_rect(slide, 0, 0, 13.333, 7.5, C_NAVY_DARK)
    _add_rect(slide, 0, 5.1, 13.333, 0.08, C_GOLD)
    _add_textbox(slide, 0.9, 1.5, 11.5, 0.6, "保险资管权益 · 候选池报告",
                 size=16, bold=True, color=C_GOLD)
    _add_textbox(slide, 0.9, 2.2, 11.5, 1.6, f"{sector}行业 · 标的候选池（Top {n_rows}）",
                 size=40, bold=True, color=C_WHITE)
    _add_textbox(slide, 0.9, 4.2, 11.5, 0.5,
                 "绝对收益导向 · 长期资金 · 低风险容忍 · 价值×红利×质量风格", size=14, color=C_LIGHT)
    _add_textbox(slide, 0.9, 5.5, 11.5, 0.5,
                 f"数据日期 {date_s} ｜ 行业池优先范式（定位板块 → 取成分池 → 池内过滤排序）", size=12, color=C_LIGHT)
    return slide


def _slide_overview(prs, q: PptxQuery, sector, date_s, pool_size, passed, n_rows):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _add_textbox(slide, 0.55, 0.35, 12.2, 0.6, "一、筛选范式与池概览", size=22, bold=True, color=C_NAVY)
    _add_rect(slide, 0.55, 0.95, 3.2, 0.045, C_GOLD)

    # 范式说明卡片
    _add_rect(slide, 0.55, 1.35, 6.1, 4.6, C_LIGHT)
    _add_textbox(slide, 0.85, 1.6, 5.6, 0.4, "行业池优先流水线", size=14, bold=True, color=C_NAVY)
    steps = [
        "1. sector_locate.py（内置脚本）：按行业关键词三级定位板块（申万一级→二级→概念兜底）",
        "2. sector_constituents.py（内置脚本）：取板块成分股构建行业池（universe）",
        "3. 池内数据补全：行情 / 分红历史（5 年均股息）/ 财务 / 国资标签",
        "4. 池内初检：标准档 + 大盘蓝筹档双档位（质量/流动性/股息底线）",
        "5. 池内评分排序：股息 40% / ROE 25% / PB 20% / 市值 15%，央企加分",
        "6. 输出候选池 Top N —— 换行业只换关键词，无行业专属逻辑",
    ]
    tb = slide.shapes.add_textbox(Inches(0.85), Inches(2.05), Inches(5.6), Inches(3.8))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, s in enumerate(steps):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        run = p.add_run()
        run.text = s
        _set_font(run, size=11.5, color=C_TEXT)
        p.space_after = Pt(6)

    # 统计数字卡片
    cards = [
        ("行业池成分股", pool_size, "只", C_NAVY),
        ("通过初检", passed, "只", C_RED),
        ("候选池输出", n_rows, "只", C_GOLD),
    ]
    x = 6.95
    for label, val, unit, color in cards:
        _add_rect(slide, x, 1.35, 2.0, 1.45, C_LIGHT)
        _add_textbox(slide, x + 0.12, 1.55, 1.8, 0.35, label, size=11, color=C_GRAY)
        _add_textbox(slide, x + 0.12, 1.92, 1.8, 0.65, f"{val}", size=30, bold=True, color=color)
        _add_textbox(slide, x + 0.12, 2.52, 1.8, 0.3, unit, size=11, color=C_GRAY)
        x += 2.15

    # 口径说明
    _add_rect(slide, 6.95, 3.15, 6.0, 2.8, C_WHITE)
    _add_rect(slide, 6.95, 3.15, 0.07, 2.8, C_GOLD)
    _add_textbox(slide, 7.25, 3.35, 5.5, 0.4, "关键口径", size=13, bold=True, color=C_NAVY)
    notes = [
        f"• 有效股息率 = TTM 与 5 年均每股分红/现价 取较高者（避免 TTM 价格失真）",
        f"• 大盘蓝筹档：汇金/财政部持股 且 市值≥5000 亿 → 股息率线 3.5% / ROE 线 7.5%",
        f"• 红利覆盖率 = 股息率 / 资金成本（{q.insurance_cost or 1.4}%），≥1.5x 为达标",
        f"• 剔除留痕供复核，不默认丢弃；候选池非结论，仍需 S3 竞争格局与 S4 估值",
    ]
    tb = slide.shapes.add_textbox(Inches(7.25), Inches(3.8), Inches(5.5), Inches(2.0))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, s in enumerate(notes):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        run = p.add_run()
        run.text = s
        _set_font(run, size=11, color=C_TEXT)
        p.space_after = Pt(8)

    _add_footer(slide, 2, sector, date_s)
    return slide


def _slide_table(prs, q: PptxQuery, sector, date_s, n_rows):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _add_textbox(slide, 0.55, 0.35, 12.2, 0.6, f"二、候选池 Top {n_rows}", size=22, bold=True, color=C_NAVY)
    _add_rect(slide, 0.55, 0.95, 3.2, 0.045, C_GOLD)

    rows = sorted(q.rows, key=lambda r: r.rank or 0)
    headers = ["排名", "代码", "名称", "档位", "现价", "PE", "PB", "股息率%", "市值(亿)", "覆盖率", "ROE%", "评分"]
    widths = [0.7, 1.05, 1.5, 0.85, 0.85, 0.8, 0.75, 1.0, 1.25, 1.0, 0.85, 0.85]
    n_cols = len(headers)

    gf = slide.shapes.add_table(len(rows) + 1, n_cols, Inches(0.55), Inches(1.25), Inches(12.25), Inches(5.6))
    table = gf.table
    # 列宽
    for i, w in enumerate(widths):
        table.columns[i].width = Inches(w)

    # 表头
    for j, h in enumerate(headers):
        cell = table.cell(0, j)
        cell.fill.solid()
        cell.fill.fore_color.rgb = RGBColor.from_string(C_NAVY)
        cell.margin_top = Inches(0.02)
        cell.margin_bottom = Inches(0.02)
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        run = p.add_run()
        run.text = h
        _set_font(run, size=11, bold=True, color=C_WHITE)

    # 数据行
    for i, r in enumerate(rows, start=1):
        vals = [
            str(r.rank or i), r.code, r.name,
            "蓝筹" if r.tier == "bluechip" else "标准",
            _f(r.price), _f(r.pe_ttm, 1), _f(r.pb_ratio, 2),
            _f(r.dividend_ratio_ttm, 2), _f(r.market_cap, 0), _f(r.dividend_coverage, 2),
            _f(r.roe_ttm_pct, 1), _f(r.score, 1),
        ]
        for j, v in enumerate(vals):
            cell = table.cell(i, j)
            cell.fill.solid()
            cell.fill.fore_color.rgb = RGBColor.from_string(C_WHITE if i % 2 else "F4F6FA")
            cell.margin_top = Inches(0.015)
            cell.margin_bottom = Inches(0.015)
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER
            run = p.add_run()
            run.text = v
            # 股息率红字（≥4% 正面信号）；档位蓝筹金
            if j == 7 and r.dividend_ratio_ttm is not None and r.dividend_ratio_ttm >= 4.0:
                _set_font(run, size=10.5, color=C_RED, bold=True)
            elif j == 3 and r.tier == "bluechip":
                _set_font(run, size=10.5, color=C_GOLD, bold=True)
            elif j == 11:
                _set_font(run, size=10.5, bold=True, color=C_TEXT)
            else:
                _set_font(run, size=10.5, color=C_TEXT)

    _add_footer(slide, 3, sector, date_s)
    return slide


def _slide_charts(prs, charts: list[ChartRef], sector, date_s):
    if not charts:
        return 0
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _add_textbox(slide, 0.55, 0.35, 12.2, 0.6, "三、候选池可视化", size=22, bold=True, color=C_NAVY)
    _add_rect(slide, 0.55, 0.95, 3.2, 0.045, C_GOLD)

    for i, ch in enumerate(charts[:3]):
        if not os.path.exists(ch.file):
            continue
        # 2x2 网格放置（至多 3 张：上 1 大图 + 下 2 并排）
        if i == 0:
            left, top, w, h = 0.55, 1.35, 12.25, 3.4
        else:
            left = 0.55 + (i - 1) * 6.2
            top, w, h = 4.85, 6.0, 1.85
        try:
            pic = slide.shapes.add_picture(ch.file, Inches(left), Inches(top), Inches(w), Inches(h))
            # 等比缩放
            ratio = pic.height / pic.width
            if ratio * Inches(w) > Inches(h):
                pic.height = Inches(h)
                pic.width = Inches(h) / ratio
        except Exception:
            continue
        if ch.title:
            _add_textbox(slide, left + 0.1, top + h + 0.02, w, 0.3, ch.title,
                         size=11, bold=True, color=C_NAVY)
    _add_footer(slide, 4, sector, date_s)
    return 1


def _slide_rejected(prs, rejected: list[RejectedRow], sector, date_s):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _add_textbox(slide, 0.55, 0.35, 12.2, 0.6, "四、被剔除标的（留痕供复核）", size=22, bold=True, color=C_NAVY)
    _add_rect(slide, 0.55, 0.95, 3.2, 0.045, C_GOLD)
    _add_textbox(slide, 0.55, 1.2, 12.2, 0.4,
                 "以下标的因质量 / 流动性 / 股息底线未通过初检——剔除留痕，不默认丢弃；若后续因子变化可复核回池。",
                 size=11, color=C_GRAY)

    if not rejected:
        _add_textbox(slide, 0.55, 2.0, 12.2, 0.5, "（无剔除记录：行业池全部通过初检）", size=12, color=C_GRAY)
    else:
        n = len(rejected)
        gf = slide.shapes.add_table(n + 1, 3, Inches(0.55), Inches(1.8), Inches(12.25), Inches(0.42 * n + 0.5))
        table = gf.table
        table.columns[0].width = Inches(1.4)
        table.columns[1].width = Inches(1.5)
        table.columns[2].width = Inches(9.35)
        for j, h in enumerate(["名称", "代码", "剔除原因"]):
            cell = table.cell(0, j)
            cell.fill.solid()
            cell.fill.fore_color.rgb = RGBColor.from_string(C_NAVY)
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT
            run = p.add_run()
            run.text = h
            _set_font(run, size=11, bold=True, color=C_WHITE)
        for i, r in enumerate(rejected, start=1):
            for j, v in enumerate([r.name, r.code, r.reason]):
                cell = table.cell(i, j)
                cell.fill.solid()
                cell.fill.fore_color.rgb = RGBColor.from_string(C_WHITE if i % 2 else "F4F6FA")
                p = cell.text_frame.paragraphs[0]
                p.alignment = PP_ALIGN.LEFT
                run = p.add_run()
                run.text = v
                _set_font(run, size=10.5, color=C_TEXT if j < 2 else C_GRAY)

    _add_footer(slide, 5, sector, date_s)
    return slide


def _slide_risk(prs, sector, date_s):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _add_textbox(slide, 0.55, 0.35, 12.2, 0.6, "五、风险提示与下一步", size=22, bold=True, color=C_NAVY)
    _add_rect(slide, 0.55, 0.95, 3.2, 0.045, C_GOLD)

    items = [
        ("数据口径", "股息率/ROE/PE 为 TTM 或近 5 年均值估算（westock 实时接口），分红为历史事实；"
                     "未来分红取决于盈利与派息政策，非承诺。"),
        ("候选非结论", "本池仅完成行业内的初筛排序，每只标的仍须过 S3 竞争格局、S4 估值与风控合规复查，"
                     "方可进入配置讨论。"),
        ("风格边界", "本池严格限定价值×红利×质量，不包含成长/主题标的；保险资金低风险容忍下，"
                     "高股息标的仍须关注资本充足率与资产质量（不良率）等基本面。"),
        ("流动性约束", "日均成交额 1 亿底线为初检门槛；实际建仓须按组合规模评估冲击成本，"
                     "超大盘（如四大行）承接力天然更强。"),
    ]
    y = 1.5
    for title, body in items:
        _add_rect(slide, 0.55, y, 0.07, 1.05, C_GOLD)
        _add_textbox(slide, 0.85, y - 0.03, 2.0, 0.4, title, size=13, bold=True, color=C_NAVY)
        _add_textbox(slide, 2.6, y - 0.03, 10.2, 1.1, body, size=11.5, color=C_TEXT)
        y += 1.35

    _add_rect(slide, 0.55, 6.35, 12.25, 0.5, C_LIGHT)
    _add_textbox(slide, 0.75, 6.45, 11.9, 0.35,
                 f"下一步：S3 竞争格局（龙头质地/集中度）→ S4 估值（绝对与相对）→ 组合层合规与压力测试",
                 size=11.5, bold=True, color=C_NAVY)
    _add_footer(slide, 6, sector, date_s)
    return slide


def _f(v, nd=2):
    return f"{v:.{nd}f}" if v is not None else "—"


class ExportPptxTool(BaseTool):
    name = "export-pptx"
    description = "候选池汇报 PPTX 生成：把候选池结构化数据打包为保险资管风格汇报（封面/范式概览/Top N 表/可视化/剔除留痕/风险提示），可嵌入 chart-render 输出的 PNG。纯本地计算。"
    version = "1.0.0"

    def call(self, params: str | dict, **kwargs) -> str:
        try:
            q = PptxQuery.model_validate_json(params) if isinstance(params, str) else PptxQuery.model_validate(params)
        except Exception as e:
            return ResultPackage.err(f"参数校验失败: {e}").model_dump_json()

        date_s = q.date or _date.today().isoformat()
        out_dir = q.output_dir or os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "..", "outputs")
        )
        os.makedirs(out_dir, exist_ok=True)
        sector = q.sector_name or "行业"
        n_rows = len(q.rows)
        pool_size = q.pool_size or (n_rows + len(q.rejected))
        passed = q.passed_count or n_rows

        fname = q.filename or f"2.2-候选池汇报-{sector}-{date_s}.pptx"
        out = os.path.join(out_dir, fname)

        prs = Presentation()
        prs.slide_width = Inches(13.333)
        prs.slide_height = Inches(7.5)

        warnings: list[str] = []
        _slide_cover(prs, sector, date_s, n_rows)
        _slide_overview(prs, q, sector, date_s, pool_size, passed, n_rows)
        _slide_table(prs, q, sector, date_s, n_rows)
        if not q.charts:
            warnings.append("未提供 chart-render 图表，跳过可视化页")
        else:
            _slide_charts(prs, q.charts, sector, date_s)
        _slide_rejected(prs, q.rejected, sector, date_s)
        _slide_risk(prs, sector, date_s)

        prs.save(out)

        result = PptxResult(file=out, pages=len(prs.slides._sldIdLst), title=f"{sector} 权益候选池报告")
        evidence = [
            Evidence(
                source_id="LOCAL_CALC",
                source_type="local_calc",
                locator=out,
                query_or_method=f"{self.name}@{self.version}",
            )
        ]
        return ResultPackage.ok(result.model_dump(), evidence, warnings).model_dump_json()
