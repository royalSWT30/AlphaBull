# chart-render · 候选池可视化渲染

## 用途
S2 输出层第一步：把 2.2 候选池结构化数据（PoolRow，与候选池表口径一致）渲染为多张 PNG 图表，供**人工复核**与 **export-pptx 嵌入**。

## 输入（ChartQuery）
| 字段 | 必填 | 说明 |
|------|------|------|
| `rows` | 是 | 候选池 Top N（PoolRow：rank/code/name/tier/price/pe_ttm/pb_ratio/dividend_ratio_ttm/market_cap/amount/dividend_coverage/dividend_years/roe_ttm_pct/central_ssoe/path/score） |
| `rejected` | 否 | 被剔除标的清单（RejectedRow：name/code/reason），用于池统计图的剔除原因分布 |
| `sector_name` | 否 | 行业名（图表标题） |
| `date` | 否 | 数据日期 YYYY-MM-DD，空取当天 |
| `output_dir` | 否 | 输出目录，空默认 `tools/outputs/charts/` |
| `chart_types` | 否 | 图类型，默认全部：`dividend_bar` / `div_roe_scatter` / `pool_stats` |

## 输出（ChartResult）
- `charts[]`: `{file(绝对路径 PNG), title, caption(口径说明)}`
- `output_dir` / `count`
- evidence: LOCAL_CALC

## 图表与口径
1. **dividend_bar · 有效股息率对比**：横向条形，红=≥4.0% 达标（高股息正面信号）、灰=未达标；标注红利覆盖率；画标准档 4.0% 参考线。
2. **div_roe_scatter · 股息率×ROE 散点**：气泡面积=市值（sqrt 缩放）；金点=大盘蓝筹档、深蓝=标准档；股息率 4.0% 竖线与 ROE 7.5% 蓝筹线；右上象限=高股息+高 ROE 优质红利。
3. **pool_stats · 池统计**：有 `rejected` 时画「通过 vs 剔除」+ 剔除原因 Top5（按条计数）；无 rejected 时画档位分布 + 红利覆盖率≥1.5x 达标占比。

## 数据来源
纯本地计算（LOCAL_CALC），不访问网络；中文字体自动注册（macOS `Arial Unicode.ttf` 优先，回退 `PingFang.ttc` / `STHeiti Light.ttc`）。

## 检查项（人工复核时用）
- 高股息标的是否与候选池表一致（口径：有效股息率 = TTM 与 5 年均值取较高者）；
- 蓝筹档标的（金点）是否符合「汇金/财政部持股且市值≥5000 亿」；
- 剔除原因分布是否与剔除清单一致（同一标的可多条原因，按条计数）。
