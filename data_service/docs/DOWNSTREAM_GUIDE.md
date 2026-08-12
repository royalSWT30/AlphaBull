# 可信数据证据层：下游接入指南

## 1. 这个服务能做什么

本服务是投研工作台的数据证据层，不负责生成投资结论。它为下游 Agent、Skill 和前端提供：

- 公司、日行情、财务指标和公告的统一接口；
- 带研究时点、来源、质量分和使用警告的公司研究快照；
- 宏观时间序列及其发布时间、可用时间和历史版本字段；
- 投研材料目录、修订关系和可引用的 Evidence ID；
- 按公司、材料类型和历史可用时点检索证据；
- 数据准备、数据状态和主动质量问题接口；
- Agent 运行、结构化信号和样本外结果登记，用于后续评估 AI 的信息增益和 Alpha 贡献；
- 一个轻量 Python SDK，避免 Agent 代码直接依赖数据库表和底层数据源。

服务采用“查询缓存”和“联网准备数据”分离的方式。下游不能直接读取 SQLite，也不应自行调用 AKShare、巨潮或其他来源。

## 2. 当前版本的能力边界

当前 `0.2.0` 是可信数据证据层 MVP：

| 能力 | 状态 | 说明 |
|---|---|---|
| FastAPI 查询接口 | 可运行 | 保留原有接口并增加可信研究接口 |
| SQLite 元数据与缓存 | 可运行 | 适合单机 Demo 和团队联调 |
| AKShare 真实采集 | 可运行 | 底层原始来源会单独标识为巨潮或新浪 |
| 巨潮公告目录 | 经 AKShare 可运行 | 直接采集器和 PDF 自动下载仍需后续配置 |
| 多源观测存储 | 可运行 | 同一事实的不同来源不再要求互相覆盖 |
| 关键字段交叉验证 | 可运行的服务类 | 第二独立来源接通后才能产生正式 verified 结果 |
| 材料目录和 Evidence ID | 可运行 | 支持登记、版本和 Point-in-Time 检索 |
| PDF 自动解析/OCR | 未内置 | 可将现有 OCR 结果通过接口登记 |
| FRED/ALFRED | 接口位已预留 | 需要 API Key 后实现采集器 |
| 中国货币网/人民银行 | 接口位已预留 | 接入前需确认机构授权和使用范围 |
| Alpha 评估记录 | 可运行 | 不自动宣称存在 Alpha，需足够样本和严谨实验 |

`GET /v1/providers` 会明确显示当前已启用和仍需配置的来源，避免把规划能力当作已接通能力。

## 3. 启动服务

在 PowerShell 中执行：

```powershell
cd "D:\China Life Asset Management Company Ltd\data_service"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
.\run_demo.ps1
```

然后打开：

- 交互式接口文档：<http://127.0.0.1:8000/docs>
- 服务健康检查：<http://127.0.0.1:8000/health>
- 数据源能力：<http://127.0.0.1:8000/v1/providers>

默认数据库包含明确标注的演示数据。演示数据用于联调，不能用于投资决策。

## 4. 下游标准调用流程

### 第一步：检查数据状态

```http
GET /v1/data/status?symbol=300750.SZ&datasets=prices,financials,announcements,evidence
```

重点检查：

- `ready`：所需数据是否存在；
- `freshness`：是否新鲜；
- `coverage`：是否完整；
- `validation_status`：是否验证或冲突；
- `quality_score`：质量评分；
- `is_demo`：是否为演示记录；
- `warnings`：使用限制。

### 第二步：需要时准备数据

```http
POST /v1/data/prepare
Content-Type: application/json

{
  "symbols": ["300750.SZ"],
  "datasets": ["prices", "financials", "announcements"],
  "start_date": "2025-01-01",
  "end_date": "2026-08-12",
  "financial_years": [2023, 2024, 2025]
}
```

离线模式会跳过联网操作；混合模式使用当前启用的 Provider 获取数据并缓存。

### 第三步：获取研究快照

```http
GET /v1/research/company/300750.SZ/snapshot?as_of=2026-08-12T15:00:00%2B08:00
```

返回内容包括：

- `snapshot_id`：本次研究数据集合的不可变标识；
- 公司资料；
- 截至研究时点的行情、财务、公告和证据；
- 统一质量元信息。

历史研究必须传 `as_of`。服务依据 `published_at/available_at` 排除当时尚未公开的财务数据和证据，减少未来函数风险。

### 第四步：检索“为什么”的证据

```http
POST /v1/evidence/search
Content-Type: application/json

{
  "query": "经营现金流",
  "symbol": "300750.SZ",
  "document_types": ["annual_report", "announcement"],
  "available_before": "2026-08-12T15:00:00+08:00",
  "top_k": 8
}
```

返回的证据包含 `evidence_id`、原文片段、章节、页码、来源、可用时间和质量分。Agent 结论应该引用 `evidence_id`，而不是只引用文件名。

### 第五步：将快照和少量证据交给 Agent

建议 Prompt 约束：

```text
只能使用输入中的结构化数据和证据。
每条重要事实必须引用 evidence_id。
metadata.validation_status=conflicted 的数据不得形成确定性结论。
metadata.is_demo=true 时只允许接口联调，不得输出正式投资判断。
```

不要把整份 PDF 重复塞给 Agent。具体数值查询结构化数据；原因类问题再调用证据检索。

## 5. Python SDK

```python
from client import DataClient

client = DataClient("http://127.0.0.1:8000")

status = client.data_status("300750.SZ")
snapshot = client.company_snapshot(
    "300750.SZ",
    as_of="2026-08-12T15:00:00+08:00",
)

evidence = client.search_evidence(
    query="经营现金流下降原因",
    symbol="300750.SZ",
    available_before="2026-08-12T15:00:00+08:00",
)

# 正式投研前执行。演示数据和低质量数据会抛出异常。
client.require_trusted(snapshot, minimum_quality=0.8)
```

完整示例见 `examples/agent_integration.py`。

## 6. 材料如何进入证据层

材料处理程序或人工管理员先登记文档：

```http
POST /v1/documents

{
  "document_id": "cninfo_300750_2025_ar",
  "symbol": "300750.SZ",
  "title": "宁德时代2025年年度报告",
  "document_type": "annual_report",
  "report_period": "2025-12-31",
  "published_at": "2026-03-25T18:00:00+08:00",
  "available_at": "2026-03-25T18:00:00+08:00",
  "source": "cninfo",
  "source_url": "https://...",
  "file_hash": "sha256...",
  "parse_status": "parsed",
  "is_demo": false
}
```

解析器再逐段登记证据：

```http
POST /v1/evidence/chunks

{
  "evidence_id": "ev_300750_2025_ar_p121_cashflow",
  "document_id": "cninfo_300750_2025_ar",
  "symbol": "300750.SZ",
  "topic": "经营现金流",
  "section_path": "财务报告/现金流量分析",
  "content": "原文片段……",
  "page_no": 121,
  "evidence_type": "explanation",
  "published_at": "2026-03-25T18:00:00+08:00",
  "available_at": "2026-03-25T18:00:00+08:00",
  "source": "cninfo",
  "source_url": "https://...",
  "quality_score": 0.98,
  "is_demo": false
}
```

`evidence_type` 必须区分：

- `fact`：原始事实或数值；
- `explanation`：公司或管理层解释；
- `opinion`：卖方或第三方观点；
- `inference`：模型或研究人员推断。

## 7. 如何记录 Alpha 验证实验

先登记一次 Agent 运行：

```python
run = client.register_run(
    agent_name="financial_quality_agent",
    snapshot_id=snapshot["snapshot_id"],
    agent_version="1.0",
    model="model-name",
    prompt_version="prompt-v3",
)
```

再登记结构化信号：

```python
signal = client.register_signal(
    run_id=run["run_id"],
    symbol="300750.SZ",
    direction="positive",
    horizon_days=60,
    confidence=0.72,
    thesis="盈利质量改善",
    claims=[{
        "claim": "经营现金流改善",
        "evidence_ids": ["ev_300750_2025_ar_p121_cashflow"],
    }],
)
```

到期后由评估任务登记股票、行业和基准收益：

```http
POST /v1/experiments/outcomes
```

汇总接口：

```http
GET /v1/experiments/evaluation
```

该接口只是实验账本。只有在固定样本、固定规则、严格 Point-in-Time、合理基准和足够样本量下，才能讨论 Alpha。

## 8. 下游必须遵守的契约

1. 只调用 HTTP API 或 Python SDK，不直接访问 SQLite。
2. 不绕过服务自行调用外部数据源，否则口径、权限和版本无法统一。
3. 正式分析必须拒绝 `is_demo=true` 的结果。
4. `conflicted` 数据必须人工复核。
5. 历史实验必须传 `as_of/available_before`。
6. 结论必须引用 Evidence ID。
7. 每次实验必须保存 `snapshot_id`，不得事后换用修订数据解释旧信号。
8. 受授权限制的数据不得通过接口向未授权人员再分发。

## 9. 管理员常用接口

| 方法 | 路径 | 用途 |
|---|---|---|
| GET | `/v1/providers` | 查看已接通和待配置数据源 |
| GET | `/v1/sources/status` | 查看各数据集真实/演示记录数 |
| GET | `/v1/quality/issues` | 查看数据质量问题 |
| POST | `/v1/data/prepare` | 按需同步数据 |
| POST | `/v1/documents` | 登记材料 |
| POST | `/v1/evidence/chunks` | 登记证据片段 |
| POST | `/v1/experiments/outcomes` | 回填样本外结果 |

## 10. 下一步接入顺序

建议在 MVP 上按以下顺序继续：

1. 巨潮 PDF 直接下载、文件哈希和修订关系自动登记；
2. Baostock 作为独立行情校验源；
3. FRED/ALFRED 宏观 Provider；
4. 人民银行、国家统计局、中国货币网公开或机构授权数据；
5. PDF 章节、表格和页码解析器；
6. BM25 + 向量召回 + 重排序；
7. 自动回填 20/60/120 日结果与严谨实验报表。

在新增数据源前，先确认数据许可、访问频率、缓存和团队再分发范围。
