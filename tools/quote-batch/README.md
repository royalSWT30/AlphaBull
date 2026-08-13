# quote-batch 批量行情查询

## 用途
2.1/2.2 共用核心工具：批量获取 PE/PB/股息率/市值/成交额。2.1 S2/S3 龙头表、2.2 S4 初检均依赖本工具。

## 输入
| 字段 | 类型 | 必填 | 默认 | 说明 |
|------|------|------|------|------|
| codes | array | 是 | — | 证券代码列表（sh/sz/hk 前缀） |
| batch_size | integer | 否 | 10 | 每批上限（1-10，westock 限制） |

## 输出（data.quotes 每行）
code / name / price / change_percent / chg_ytd / pe_ratio / pb_ratio /
dividend_ratio_ttm / total_market_cap(亿) / amount(元) / time

## 数据来源
westock-data `quote`（腾讯自选股，实时）。字段为 quote 侧 snake_case 口径。

## 注意
- 字段缺失返回 None，不编造。
- 与 filter/ranking 侧字段名不同（PE_TTM vs pe_ratio），业务层统一以 quote 侧为准。

## 验证命令
```bash
cd /Users/a77/WorkBuddy/2026-08-12-08-54-25/tools/quote-batch
/Users/a77/.workbuddy/binaries/python/envs/default/bin/python -m pytest tests/ -q
```
