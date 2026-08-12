# 投研数据证据层（Data Service）

这是给下游 Agent、Skill 和前端使用的统一数据底座。它不是 Agent 本身，也不负责生成投资观点；它负责把外部资讯、内部材料和结构化数据整理成**可查询、可引用、可盘查、可复现**的数据包，并可选接收 Agent 的结构化输出，用于验证“AI 是否发现了可重复的 Alpha”。

当前版本：`0.3.0`。

> 默认数据库含 `is_demo=true` 的联调数据。演示数据不能用于正式投研或投资决策。

## 1. 系统中的位置

```mermaid
flowchart TB
    A[外部数据源<br/>AKShare / WeStock / 公告 / 宏观] --> P[Provider Router<br/>统一来源适配]
    B[内部数据库] --> Q[数据查询与盘查]
    C[内部文档资产] --> K[文档目录与证据片段]
    P --> D[标准化数据模型]
    Q --> D
    K --> D
    D --> V[质量校验 / 多源交叉验证 / 时点过滤]
    V --> S[不可变研究快照]
    S --> API[统一 API / Python Client]
    API --> AG[下游 Agent]
    AG -. 可选结构化反馈 .-> F[Feedback / Alpha 样本外验证]
```

你提供给 Agent 的主链路是单向的：`数据源 → 数据证据层 → Agent`。`/v1/feedback/*` 是独立的可选实验链路，用来保存 Agent 的运行、信号和到期结果，不会把 Agent 观点混入原始事实数据。

## 2. 已支持的功能

- 按需同步与本地缓存：只拉取指定证券、数据集和日期范围，不需要下载全市场全部历史。
- 统一数据接口：公司、行情、财务、公告、宏观序列、文档目录和证据片段。
- Point-in-time 查询：按 `as_of` 排除当时尚不可获得的信息，降低未来函数风险。
- 完整不可变快照：冻结 Agent 当时收到的全部载荷、查询条件、服务版本、Provider 版本和 SHA-256 哈希。
- 数据质量元信息：新鲜度、覆盖率、来源、演示标记、验证状态、质量分和警告。
- 主动数据盘查：OHLC 合法性、缺失值、负成交量，以及可选 WeStock 跨源收盘价验证。
- 材料证据管理：Document ID、Evidence ID、页码、原文、来源链接、可得时间和修订关系。
- Alpha 验证闭环：登记 Agent 运行、结构化信号、证据引用和样本外收益。
- 可选安全控制：API Key、reader/admin 角色和请求访问日志。
- 兼容旧接口：已有 `/v1/companies/*` 和 `/v1/experiments/*` 继续可用。

## 3. 快速启动

PowerShell：

```powershell
cd data_service
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
.\run_demo.ps1
```

启动后访问：

- 交互式 API 文档：<http://127.0.0.1:8000/docs>
- 健康检查：<http://127.0.0.1:8000/health>
- Provider 状态：<http://127.0.0.1:8000/v1/providers>

SQLite 文件所在目录必须对运行服务的账号可写，因为快照、盘查问题和访问日志会写入数据库。可通过环境变量改位置：

```powershell
$env:DATA_SERVICE_DB_PATH = "D:\data_service_runtime\research.sqlite"
```

## 4. 下游最推荐的调用方式

### 4.1 一次按需查询

```http
POST /v1/query
Content-Type: application/json

{
  "symbol": "300750.SZ",
  "datasets": ["company", "prices", "financials", "announcements", "evidence"],
  "as_of": "2026-08-12T15:00:00+08:00",
  "require_non_demo": false,
  "minimum_quality": 0.0
}
```

返回内容包含：

- `snapshot_id`：本次输入的唯一可复现编号；
- 各类事实数据和 Evidence；
- `metadata`：质量状态，Agent 必须先检查；
- `as_of`：研究时点。

正式环境建议设置 `require_non_demo=true` 和团队认可的 `minimum_quality`。条件不满足时接口返回 `409`，下游应停止生成正式结论或降级为“数据不足”。

### 4.2 精确回放

```http
GET /v1/snapshots/{snapshot_id}
```

这个接口返回冻结的完整 `payload`，以及：

- `payload_hash`；
- `schema_version`；
- `service_version`；
- `provider_versions`；
- 原始 `query`。

所以复盘某次 Agent 结论时，不需要重新下载市场数据，也不会因为上游后来修订而悄悄改变当时输入。

### 4.3 Python Client

```python
from client import DataClient

data = DataClient(base_url="http://127.0.0.1:8000")

result = data.query(
    "300750.SZ",
    datasets=["company", "prices", "financials", "evidence"],
    as_of="2026-08-12T15:00:00+08:00",
)

if result["metadata"]["validation_status"] == "conflicted":
    raise RuntimeError("数据存在跨源冲突，暂停正式分析")

agent_input = result
snapshot_id = result["snapshot_id"]
```

回放：

```python
frozen = data.snapshot(snapshot_id)
assert frozen["payload"]["symbol"] == "300750.SZ"
```

## 5. 是否要把所有市场数据下载到本地？

不需要。推荐采用三层策略：

1. 热数据：当前研究池、持仓池及最近窗口，增量落地 SQLite；
2. 温数据：常用财务、公告索引和文档解析结果，本地缓存；
3. 冷数据：全市场长历史按请求从上游取，必要时再入库。

Agent 在分析某家公司前先调用：

```http
GET /v1/data/status?symbol=300750.SZ&datasets=prices,financials,announcements,evidence
```

如果 `recommended_action=prepare`，再调用 `POST /v1/data/prepare`。这样是“按需同步 + 增量缓存”，不是全量下载。

## 6. WeStock 如何接入

WeStock 在本系统中是一个可插拔 Provider，首要用途是补充外部数据和进行交叉验证，而不是让 Agent 绕过数据底座直接调用。

安全策略：服务**不会自动运行 `npx -y` 下载代码**。管理员应先审查并固定 `westock-data-clawhub` 版本，在受控环境安装，然后把启动器绝对路径配置给服务：

```powershell
$env:WESTOCK_CLI_PATH = "D:\approved-tools\westock-data.cmd"
$env:WESTOCK_PACKAGE_VERSION = "1.0.4"
```

检查状态：

```http
GET /v1/providers
```

未配置时显示 `configuration_required`，系统仍可离线运行，调用主动外部验证会返回 `skipped`，不会导致主查询失败。

当前适配器已实现：

- K 线 Markdown 表格解析和标准行情映射；
- 财务表格的原始结构化读取；
- 固定操作白名单、超时、输出大小限制和错误隔离；
- 原始来源标记为 `tencent_self_selected_stock`。

WeStock 的输出格式和上游接口可能变化，因此正式启用前应保留一组真实输出作为契约测试。财务表在字段映射完成审核前不覆盖主财务表。

## 7. 主动盘查与多源交叉验证

只做本地规则盘查：

```http
POST /v1/audit/run

{
  "symbol": "300750.SZ",
  "external_validation": false,
  "days": 30
}
```

启用 WeStock 后，将 `external_validation` 改成 `true`，系统会比较同日收盘价；偏差超过阈值时写入 `/v1/quality/issues`，而不是静默选择其中一个值。

这部分是数据支撑工作的亮点：不是“多接一个 API”，而是把多源并行采集转化为可解释的质量结论。

## 8. Agent 输出是否可以回传？

可以，但必须走独立 Feedback 命名空间：

```text
POST /v1/feedback/runs       记录模型、Prompt版本和使用的snapshot_id
POST /v1/feedback/signals    记录方向、置信度、期限、论点和Evidence ID
POST /v1/feedback/outcomes   到期后记录股票、基准、行业收益和回撤
GET  /v1/feedback/evaluation 汇总样本外表现
```

旧路径 `/v1/experiments/*` 是等价兼容别名。

它回答的不是“Agent 说得像不像研究员”，而是：在固定时点、固定数据快照、固定模型版本下，信号相对基准是否在样本外持续有效。样本太少、只看命中案例或使用未来信息，都不能证明 Alpha。

## 9. 数据安全

本地联调默认不启用鉴权。部署到团队网络时可配置：

```powershell
$env:DATA_SERVICE_API_KEYS = "downstream-reader-key:reader,data-admin-key:admin"
```

下游请求需携带：

```http
X-API-Key: downstream-reader-key
```

`/v1/admin/*` 只允许 `admin`。每个请求会生成或沿用 `X-Request-ID`，并写入 `access_logs`。API Key 只是 MVP 安全措施；正式企业部署还应在网关层增加 TLS、密钥托管、IP 白名单、限流、字段脱敏和内部文档权限隔离。

Python Client 可直接传入：

```python
data = DataClient(base_url="http://data-service:8000", api_key="downstream-reader-key")
```

## 10. 核心接口表

| 方法 | 路径 | 下游用途 |
|---|---|---|
| POST | `/v1/query` | 按数据集统一查询并冻结快照 |
| GET | `/v1/snapshots/{id}` | 精确回放 Agent 当时输入 |
| GET | `/v1/data/status` | 查询前检查覆盖与质量 |
| POST | `/v1/data/prepare` | 按需增量准备数据 |
| POST | `/v1/evidence/search` | 按公司、时点和材料类型搜索证据 |
| GET | `/v1/macro/series/{id}` | 获取带历史可得时点的宏观序列 |
| GET | `/v1/providers` | 查看 Provider、状态和路由计划 |
| POST | `/v1/audit/run` | 本地规则盘查及可选跨源验证 |
| GET | `/v1/quality/issues` | 查看主动发现的数据问题 |
| POST | `/v1/feedback/*` | 可选接收 Agent 实验输出 |

所有字段定义和请求示例以启动后的 `/docs` 为准。

## 11. 测试

```powershell
$env:PYTHONDONTWRITEBYTECODE = "1"
.\.venv\Scripts\python.exe -m pytest -q
```

新增能力的契约测试位于 `tests/test_v03_api.py`，覆盖完整快照回放、Provider 状态、主动盘查和 Feedback 别名。

## 12. 当前边界与下一步

当前是可复现的 MVP，不等于生产级全市场数据平台：

- SQLite 适合课程项目、小团队和单机联调；大规模并发可迁移到 PostgreSQL/ClickHouse，对外契约不变；
- 文档已支持登记和 Evidence 检索，但 PDF OCR、版面解析和向量召回仍需接入独立任务；
- WeStock 财务字段需用真实固定样本完成契约映射；
- 数据授权、频率限制和再分发边界应由团队逐源确认；
- Alpha 必须以足够样本、时间切分、交易成本和样本外结果证明。

建议下一阶段优先级：真实数据源契约测试 → 公告/PDF 自动解析 → 定时增量任务 → 数据质量看板 → PostgreSQL/ClickHouse 迁移。
