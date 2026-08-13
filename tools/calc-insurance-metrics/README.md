# calc-insurance-metrics 资金适配指标计算

## 用途
2.1 Step 6：把行情数据翻译成保险资管决策语言——加权股息率 / 破净比例 / 红利覆盖率 / 覆盖等级。

## 输入
| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| stocks | array | 是 | quote-batch 输出的行情行（code/name/total_market_cap/dividend_ratio_ttm/pb_ratio） |
| insurance_cost | number | 是 | 保险资金成本（%），如 1.4 |
| coverage_threshold | number | 否 | 强覆盖线，默认 1.5 |

## 输出
weighted_dividend_yield / break_net_ratio / dividend_coverage / coverage_level
（强覆盖≥1.5x / 可覆盖1.0-1.5x / 不足<1.0x / 数据不足）

## 计算口径
- 加权股息率 = Σ(市值×股息率) / Σ市值
- 破净比例 = PB<1 样本占比
- 红利覆盖率 = 加权股息率 / 资金成本

## 证据策略
本地计算不产生新来源；evidence 声明 LOCAL_CALC 并注明输入规模，事实真实性由
上游 quote-batch 等工具的 evidence 保证（调用方须保留上游结果包）。

## 验证命令
```bash
cd /Users/a77/WorkBuddy/2026-08-12-08-54-25/tools/calc-insurance-metrics
/Users/a77/.workbuddy/binaries/python/envs/default/bin/python -m pytest tests/ -q
```
