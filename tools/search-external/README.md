# search-external 外部公开检索（数据缺口降级统一入口）

## 用途
2.1/2.2 数据缺口降级协议的兜底出口：westock 无法提供的数据（如最新股息率政策、特别分红公告解读），
由本工具定义检索契约，Agent 用 WebSearch 执行，再经 `build_result()` 统一封装为标准结果包。

## 执行模式（务实适配）
本工具**不内置搜索 API**（本机环境无可用搜索服务）：
1. `call(query, max_results)` → 返回检索契约（query + required_fields=[title,url,date] + 行动指引）
2. Agent 执行 WebSearch，取回 hits
3. Agent 调 `SearchExternalTool.build_result(query, hits)` → 标准结果包

## 关键规则
- **强制来源**：每条命中必须带 title/url/date；缺 url 或 date 的命中在 build_result 中被剔除并 warning（禁止无来源编造）
- **降级参考**：结果仅作定性参考，红利覆盖率/破净比例等硬指标不采用非结构化数据
- **证据**：evidence.source_id=WEB，locator 记录检索词；审计可追溯

## 限制
- 不能作为任何配置准入硬指标的数据来源
- 检索质量取决于 Agent 的 WebSearch 能力，本工具只保证封装与来源契约一致

## 验证命令
```bash
cd /Users/a77/WorkBuddy/2026-08-12-08-54-25/tools/search-external
/Users/a77/.workbuddy/binaries/python/envs/default/bin/python -m pytest tests/ -q
```
