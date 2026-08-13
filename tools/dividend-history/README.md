# dividend-history

历史分红查询工具（2.2 标的初筛 · Step 4 股息支付持续性检查）。

## 用途

封装 westock-data `dividend list <codes> --years N`，输出每股现金分红序列、分红年数统计与可持续判定。**核心价值：防"高股息陷阱"（今年高分明年断）**。

## 输入输出

| | 内容 |
|---|---|
| 输入 | `codes`（代码列表，必填）、`years`（回溯窗口，默认 5）、`min_pay_years`（可持续判定下限，默认 3） |
| 输出 | 每代码：`records`（report_end/year/每股派现元/分红总额元/方案）、`pay_years`（窗口内分红年数，同年多次合并）、`total_dividend`、`avg_cash_dividend_per_share`（年均每股分红）、`sustainable`（pay_years ≥ min_pay_years） |
| evidence | `WESTOCK_DATA`，locator 含完整命令 |

## 口径

- `cash_dividend_per_share` = cashDiviRMB（每10股派现）/ 10，单位元/股
- 分红年数按 reportEndDate 前 4 位去重（同年年报+中报多次分红合并为 1 年）
- 记录按报告期倒序（最新在前）
- `avg_cash_dividend_per_share` = 窗口内有效每股分红之和 / years（含断档年份按 0 计入窗口平均），供 2.2 skill 内置脚本 candidate_filter.py 算 5 年平均股息率 = 年均每股分红 ÷ quote `price` × 100

## 判定规则

- `sustainable = pay_years >= min_pay_years`；不满足时产生 warning，提示"待人工验证"（SKILL.md 初检纪律：股息支付持续性为硬指标，无法确认则不通过）

## 验证

```bash
python -m pytest dividend-history/tests/ -q
```
