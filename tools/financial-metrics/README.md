# financial-metrics

财务指标查询工具（2.2 标的初筛 · Step 4 质量与财务健康检查）。

## 用途

封装 westock-data `finance` 命令（批量模式必须指定报表类型，因此分三次调用合并 lrb/zcfz/xjll 三表），计算 ROE/资产负债率/经营现金流/EPS。

## 输入输出

| | 内容 |
|---|---|
| 输入 | `codes`（代码列表，必填）、`num`（报告期数，默认 1，1-8） |
| 输出 | 每代码：`report_date`、`roe_ttm_pct`、`debt_ratio_pct`、`net_operate_cashflow_ttm`、`net_operate_cashflow`、`eps`、`enterprise_type` |
| evidence | `WESTOCK_DATA`，locator 含完整命令 |

## 口径（易错点）

- **金额单位均为「元」**（与 quote 侧市值"亿"不同，引用时注意转换）
- `roe_ttm_pct` = 归母净利TTM / 归母权益 × 100
- `debt_ratio_pct` = 总负债 / (总负债 + 股东权益合计) × 100——**银行等金融行业天然 >90%**，工具只返回数值不做行业判定，判定在 SKILL.md Step 4（按行业可比判断）
- `name` 字段尽力为空（finance 批量表无名称列），名称以 quote-batch 为准

## 已知限制

- 批量模式不支持 summary/detail，必须指定 `--type`；本工具已按三表合并处理
- 金融行业经营现金流（净额）波动大、常为负，属行业特性，不直接视为"现金流断裂"

## 验证

```bash
python -m pytest financial-metrics/tests/ -q
```
