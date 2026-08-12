from contextlib import asynccontextmanager
from datetime import date, datetime, timezone
import hmac
import time
import uuid

from fastapi import FastAPI, HTTPException, Path, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse

from app.config import APP_VERSION, DATA_MODE, DB_PATH, configured_api_keys
from app.database import Database
from app.repository import Repository
from app.schemas import (
    AnnouncementsResponse,
    AgentRunCreate,
    AgentSignalCreate,
    CompaniesResponse,
    CompanyResponse,
    EvidenceResponse,
    EvidenceChunkCreate,
    EvidenceSearchRequest,
    EvidenceSearchResponse,
    FinancialsResponse,
    MacroSeriesResponse,
    DocumentCreate,
    OutcomeCreate,
    PricesResponse,
    ResearchSnapshot,
    SourcesStatusResponse,
    SyncRequest,
    SyncResponse,
    DataStatusResponse,
    TrustedCompanySnapshot,
    UnifiedQueryRequest,
    AuditRequest,
)
from app.services.sync_service import SyncService
from app.services.quality_service import QualityService
from app.services.provider_router import ProviderRouter
from app.services.audit_service import AuditService


database = Database(DB_PATH)
repository = Repository(database)
sync_service = SyncService(repository)
quality_service = QualityService(repository)
provider_router = ProviderRouter()
audit_service = AuditService(repository, provider_router)


@asynccontextmanager
async def lifespan(_: FastAPI):
    database.initialize(seed_demo=True)
    yield


app = FastAPI(
    title="投研数据服务 Demo",
    description="面向下游 Agent、Skill 和前端的统一数据接口。当前内置数据均为联调样例。",
    version=APP_VERSION,
    lifespan=lifespan,
    openapi_tags=[
        {"name": "系统", "description": "服务状态和数据集状态。"},
        {"name": "公司", "description": "公司列表和公司基本资料。"},
        {"name": "行情", "description": "按日期范围读取股票行情。"},
        {"name": "财务", "description": "按年度和指标读取财务数据。"},
        {"name": "公告与文档", "description": "公司公告和年报目录。"},
        {"name": "证据", "description": "带出处、页码的原文证据。"},
        {"name": "投研聚合", "description": "一次取得公司分析所需的多类数据。"},
        {"name": "数据更新", "description": "数据管理员使用的增量同步入口。"},
        {"name": "宏观", "description": "带发布时间与历史版本的宏观序列。"},
        {"name": "材料证据", "description": "投研材料目录和可引用证据片段。"},
        {"name": "Alpha验证", "description": "记录Agent运行、信号与样本外结果。"},
    ],
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_and_access_log(request: Request, call_next):
    """Optional API-key gate plus request-level audit trail."""
    started = time.perf_counter()
    request_id = request.headers.get("x-request-id") or f"req_{uuid.uuid4().hex[:16]}"
    keys = configured_api_keys()
    role = None
    if keys and request.url.path.startswith("/v1/"):
        supplied = request.headers.get("x-api-key", "")
        matched = next((key for key in keys if hmac.compare_digest(key, supplied)), None)
        if matched is None:
            response = JSONResponse(status_code=401, content={"detail": "缺少或无效的 X-API-Key"})
            role = "unauthorized"
        else:
            role = keys[matched]
            if request.url.path.startswith("/v1/admin/") and role != "admin":
                response = JSONResponse(status_code=403, content={"detail": "该接口需要 admin 角色"})
            else:
                response = await call_next(request)
    else:
        response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    duration_ms = (time.perf_counter() - started) * 1000
    try:
        repository.record_access(
            request_id, request.method, request.url.path, role,
            response.status_code, duration_ms,
        )
    except Exception:
        # Access logging must not turn a successful data read into an outage.
        pass
    return response


def _date_text(value: date | None) -> str | None:
    return value.isoformat() if value else None


def _require_company(symbol: str) -> dict:
    company = repository.get_company(symbol)
    if not company:
        raise HTTPException(status_code=404, detail=f"未找到公司：{symbol.upper()}")
    return company


def _assemble_company_payload(symbol: str, cutoff: str, datasets: set[str] | None = None) -> dict:
    """Build one point-in-time payload before it is hashed and frozen."""
    requested = datasets or {"company", "prices", "financials", "announcements", "evidence"}
    company = _require_company(symbol)
    cutoff_date = cutoff[:10]
    data: dict = {"symbol": symbol.upper(), "as_of": cutoff}
    records: list[dict] = []
    if "company" in requested:
        data["company"] = company
        records.append(company)
    if "prices" in requested:
        data["prices"] = repository.get_prices(symbol, end_date=cutoff_date, limit=252)
        records.extend(data["prices"])
    if "financials" in requested:
        data["financials"] = [
            item for item in repository.get_financials(symbol)
            if not item.get("published_at") or item["published_at"] <= cutoff
        ]
        records.extend(data["financials"])
    if "announcements" in requested:
        data["announcements"] = repository.get_announcements(
            symbol, end_date=cutoff_date, limit=50
        )
        records.extend(data["announcements"])
    if "evidence" in requested:
        data["evidence"] = repository.search_evidence_chunks(
            "", symbol=symbol, available_before=cutoff, top_k=20
        )
        records.extend(data["evidence"])
    data["metadata"] = quality_service.metadata_for(records, as_of=cutoff)
    return data


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def root():
    return """
    <!doctype html>
    <html lang="zh-CN">
    <head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1">
      <title>投研数据服务使用说明</title>
      <style>
        body { font-family: "Microsoft YaHei", sans-serif; max-width: 980px; margin: 40px auto; padding: 0 24px; color: #1f2937; line-height: 1.7; }
        h1, h2 { color: #12355b; }
        .notice { background: #fff7ed; border-left: 4px solid #f97316; padding: 12px 16px; }
        table { width: 100%; border-collapse: collapse; margin: 16px 0; }
        th, td { border: 1px solid #d1d5db; padding: 10px; text-align: left; }
        th { background: #eff6ff; }
        code { background: #f3f4f6; padding: 2px 5px; border-radius: 4px; }
        a.button { display: inline-block; background: #2563eb; color: white; padding: 9px 16px; border-radius: 6px; text-decoration: none; margin-right: 8px; }
      </style>
    </head>
    <body>
      <h1>投研数据服务 Demo</h1>
      <p>这个服务让下游程序通过固定网址读取公司、行情、财务、公告和证据数据。</p>
      <p class="notice"><strong>注意：</strong>数据库中可能同时存在真实样例和联调样例。<code>is_demo=false</code> 表示已从外部来源取得，<code>is_demo=true</code> 表示仅供联调，不可用于投资决策。</p>
      <p><a class="button" href="/docs">打开交互式接口文档</a><a class="button" href="/v1/companies">查看公司列表</a></p>

      <h2>GET 和 POST 是什么</h2>
      <ul>
        <li><strong>GET</strong>：读取数据，不会修改数据库。例如查询公司财务数据。</li>
        <li><strong>POST</strong>：提交一个操作。例如申请更新某家公司某段日期的数据。</li>
      </ul>

      <h2>常用接口</h2>
      <table>
        <tr><th>用途</th><th>接口</th><th>说明</th></tr>
        <tr><td>公司列表</td><td><a href="/v1/companies"><code>GET /v1/companies</code></a></td><td>查看目前有哪些公司</td></tr>
        <tr><td>公司资料</td><td><a href="/v1/companies/300750.SZ"><code>GET /v1/companies/300750.SZ</code></a></td><td>查看公司名称、行业等</td></tr>
        <tr><td>行情</td><td><a href="/v1/companies/300750.SZ/prices"><code>GET .../prices</code></a></td><td>查看开高低收和成交量</td></tr>
        <tr><td>财务</td><td><a href="/v1/companies/300750.SZ/financials"><code>GET .../financials</code></a></td><td>查看营业收入、利润、毛利率等</td></tr>
        <tr><td>公告</td><td><a href="/v1/companies/300750.SZ/announcements"><code>GET .../announcements</code></a></td><td>查看公司公告目录</td></tr>
        <tr><td>证据</td><td><a href="/v1/companies/300750.SZ/evidence"><code>GET .../evidence</code></a></td><td>查看带页码和出处的证据</td></tr>
        <tr><td>研究快照</td><td><a href="/v1/companies/300750.SZ/research-snapshot"><code>GET .../research-snapshot</code></a></td><td>一次取得上述主要数据，推荐下游优先使用</td></tr>
      </table>

      <h2>在 /docs 中怎么操作</h2>
      <ol>
        <li>点击一个中文接口名称展开。</li>
        <li>点击 <strong>Try it out</strong>（试运行）。</li>
        <li>填写公司代码或日期；不需要的参数可以留空。</li>
        <li>点击 <strong>Execute</strong>（执行）。</li>
        <li>在 <strong>Response body</strong> 中查看返回的数据。</li>
      </ol>

      <h2>增加一家新公司</h2>
      <p>在接口文档中展开“数据更新 → 提交数据增量更新任务”，提交股票代码、数据类型和所需范围。同步成功后，再使用上面的 GET 接口读取。</p>
      <pre><code>{
  "symbols": ["600036.SH"],
  "datasets": ["prices", "financials", "announcements"],
  "start_date": "2025-01-01",
  "end_date": "2025-04-30",
  "financial_years": [2023, 2024]
}</code></pre>
    </body>
    </html>
    """


@app.get("/health", summary="检查服务是否正常", tags=["系统"])
def health():
    return {"status": "ok", "version": APP_VERSION, "data_mode": DATA_MODE}


@app.get(
    "/v1/companies",
    response_model=CompaniesResponse,
    summary="获取公司列表",
    description="返回目前数据库中可以查询的全部样例公司。",
    tags=["公司"],
)
def list_companies():
    return {"data": repository.list_companies()}


@app.get(
    "/v1/companies/{symbol}",
    response_model=CompanyResponse,
    summary="获取一家公司的基本资料",
    tags=["公司"],
)
def get_company(symbol: str = Path(description="证券代码，例如 300750.SZ")):
    return {"data": _require_company(symbol)}


@app.get(
    "/v1/companies/{symbol}/prices",
    response_model=PricesResponse,
    summary="查询指定日期范围的行情",
    tags=["行情"],
)
def get_prices(
    symbol: str = Path(description="证券代码，例如 300750.SZ"),
    start_date: date | None = Query(default=None, description="开始日期，可以留空"),
    end_date: date | None = Query(default=None, description="结束日期，可以留空"),
    limit: int = Query(default=60, ge=1, le=500, description="最多返回多少条"),
):
    _require_company(symbol)
    if start_date and end_date and start_date > end_date:
        raise HTTPException(status_code=422, detail="start_date 不能晚于 end_date")
    data = repository.get_prices(symbol, _date_text(start_date), _date_text(end_date), limit)
    return {"symbol": symbol.upper(), "count": len(data), "data": data}


@app.get(
    "/v1/companies/{symbol}/financials",
    response_model=FinancialsResponse,
    summary="查询财务指标",
    tags=["财务"],
)
def get_financials(
    symbol: str = Path(description="证券代码，例如 300750.SZ"),
    start_year: int | None = Query(default=None, ge=1990, le=2100, description="开始年度"),
    end_year: int | None = Query(default=None, ge=1990, le=2100, description="结束年度"),
    metrics: str | None = Query(default=None, description="逗号分隔，例如 revenue,gross_margin"),
):
    _require_company(symbol)
    if start_year and end_year and start_year > end_year:
        raise HTTPException(status_code=422, detail="start_year 不能大于 end_year")
    metric_list = [item.strip() for item in metrics.split(",")] if metrics else None
    data = repository.get_financials(symbol, start_year, end_year, metric_list)
    return {"symbol": symbol.upper(), "count": len(data), "data": data}


@app.get(
    "/v1/companies/{symbol}/announcements",
    response_model=AnnouncementsResponse,
    summary="查询公司公告",
    tags=["公告与文档"],
)
def get_announcements(
    symbol: str = Path(description="证券代码，例如 300750.SZ"),
    start_date: date | None = Query(default=None, description="开始日期，可以留空"),
    end_date: date | None = Query(default=None, description="结束日期，可以留空"),
    limit: int = Query(default=20, ge=1, le=100, description="最多返回多少条"),
):
    _require_company(symbol)
    if start_date and end_date and start_date > end_date:
        raise HTTPException(status_code=422, detail="start_date 不能晚于 end_date")
    data = repository.get_announcements(
        symbol, _date_text(start_date), _date_text(end_date), limit
    )
    return {"symbol": symbol.upper(), "count": len(data), "data": data}


@app.get(
    "/v1/companies/{symbol}/evidence",
    response_model=EvidenceResponse,
    summary="查询带出处的证据",
    tags=["证据"],
)
def get_evidence(
    symbol: str = Path(description="证券代码，例如 300750.SZ"),
    topic: str | None = Query(default=None, description="证据主题关键词，可以留空"),
    limit: int = Query(default=20, ge=1, le=100, description="最多返回多少条"),
):
    _require_company(symbol)
    data = repository.get_evidence(symbol, topic, limit)
    return {"symbol": symbol.upper(), "count": len(data), "data": data}


@app.get(
    "/v1/companies/{symbol}/research-snapshot",
    response_model=ResearchSnapshot,
    summary="获取公司研究快照（推荐）",
    description="一次返回公司资料、行情、财务、公告和证据，适合下游 Agent 直接调用。",
    tags=["投研聚合"],
)
def get_research_snapshot(symbol: str = Path(description="证券代码，例如 300750.SZ")):
    company = _require_company(symbol)
    return {
        "symbol": symbol.upper(),
        "as_of": datetime.now(timezone.utc).isoformat(),
        "data_mode": DATA_MODE,
        "is_demo": True,
        "company": company,
        "prices": repository.get_prices(symbol, limit=60),
        "financials": repository.get_financials(symbol),
        "announcements": repository.get_announcements(symbol, limit=20),
        "evidence": repository.get_evidence(symbol, limit=20),
    }


@app.get(
    "/v1/research/company/{symbol}/snapshot",
    response_model=TrustedCompanySnapshot,
    summary="获取带质量信息和快照编号的公司研究数据包",
    tags=["投研聚合"],
)
def get_trusted_company_snapshot(
    symbol: str = Path(description="证券代码，例如 300750.SZ"),
    as_of: datetime | None = Query(default=None, description="研究时点；仅返回当时可获得的信息"),
):
    cutoff = (as_of or datetime.now(timezone.utc)).isoformat()
    payload = _assemble_company_payload(symbol, cutoff)
    snapshot_id = repository.create_snapshot(
        "company",
        symbol.upper(),
        cutoff,
        {
            "symbol": symbol.upper(),
            "as_of": cutoff,
            "datasets": ["company", "prices", "financials", "announcements", "evidence"],
            "metadata": payload["metadata"],
        },
        payload=payload,
        query={"endpoint": "/v1/research/company/{symbol}/snapshot", "as_of": cutoff},
        provider_versions={
            item["provider_id"]: item.get("package_version", "built-in")
            for item in provider_router.describe()
        },
    )
    return {"snapshot_id": snapshot_id, **payload}


@app.post("/v1/query", summary="统一按需查询并生成可复现快照", tags=["投研聚合"])
def unified_query(request: UnifiedQueryRequest):
    cutoff = (request.as_of or datetime.now(timezone.utc)).isoformat()
    payload = _assemble_company_payload(request.symbol, cutoff, set(request.datasets))
    metadata = payload["metadata"]
    if request.require_non_demo and metadata["is_demo"]:
        raise HTTPException(status_code=409, detail="结果包含演示数据，不满足 require_non_demo")
    if metadata["quality_score"] < request.minimum_quality:
        raise HTTPException(
            status_code=409,
            detail=f"质量分 {metadata['quality_score']} 低于要求 {request.minimum_quality}",
        )
    snapshot_id = repository.create_snapshot(
        "query",
        request.symbol.upper(),
        cutoff,
        {"symbol": request.symbol.upper(), "datasets": request.datasets, "metadata": metadata},
        payload=payload,
        query=request.model_dump(mode="json"),
        provider_versions={
            item["provider_id"]: item.get("package_version", "built-in")
            for item in provider_router.describe()
        },
    )
    return {"snapshot_id": snapshot_id, **payload}


@app.get("/v1/snapshots/{snapshot_id}", summary="按编号取回冻结的完整数据包", tags=["投研聚合"])
def get_snapshot(snapshot_id: str):
    snapshot = repository.get_snapshot(snapshot_id)
    if not snapshot:
        raise HTTPException(status_code=404, detail=f"未找到完整快照：{snapshot_id}")
    return snapshot


@app.get(
    "/v1/data/status",
    response_model=DataStatusResponse,
    summary="检查一家公司所需数据是否已准备好",
    tags=["数据更新"],
)
def get_data_status(
    symbol: str = Query(description="证券代码"),
    datasets: str = Query(default="prices,financials,announcements,evidence"),
):
    _require_company(symbol)
    requested = [item.strip() for item in datasets.split(",") if item.strip()]
    return quality_service.data_status(symbol, requested)


@app.post(
    "/v1/data/prepare",
    response_model=SyncResponse,
    summary="按需准备数据（兼容现有同步能力）",
    tags=["数据更新"],
)
def prepare_data(request: SyncRequest):
    return sync_data(request)


@app.get(
    "/v1/macro/series/{series_id}",
    response_model=MacroSeriesResponse,
    summary="读取宏观时间序列，支持历史可得时点",
    tags=["宏观"],
)
def get_macro_series(
    series_id: str,
    start_date: date | None = None,
    end_date: date | None = None,
    as_of: datetime | None = None,
):
    data = repository.get_macro_series(
        series_id,
        _date_text(start_date),
        _date_text(end_date),
        as_of.isoformat() if as_of else None,
    )
    return {
        "series_id": series_id.upper(),
        "count": len(data),
        "data": data,
        "metadata": quality_service.metadata_for(
            data, as_of=as_of.isoformat() if as_of else None
        ),
    }


@app.get("/v1/providers", summary="查看数据源接入能力", tags=["系统"])
def list_providers():
    return {
        "providers": provider_router.describe(),
        "routing_plan": provider_router.plan(["prices", "financials", "announcements"]),
        "planned_connectors": [
            {"provider_id": "cninfo_direct", "status": "configuration_required", "datasets": ["announcements", "documents"]},
            {"provider_id": "fred_alfred", "status": "api_key_required", "datasets": ["macro"]},
            {"provider_id": "baostock", "status": "not_enabled", "datasets": ["price_validation"]},
            {"provider_id": "china_official_macro", "status": "authorization_review", "datasets": ["macro"]},
        ],
    }


@app.post("/v1/documents", summary="登记一份投研材料", tags=["材料证据"])
def register_document(request: DocumentCreate):
    if request.symbol:
        _require_company(request.symbol)
    return {"data": repository.register_document(request.model_dump())}


@app.get("/v1/documents", summary="查询投研材料目录", tags=["材料证据"])
def list_documents(
    symbol: str | None = None,
    document_type: str | None = None,
    available_before: datetime | None = None,
):
    return {
        "data": repository.list_documents(
            symbol, document_type,
            available_before.isoformat() if available_before else None,
        )
    }


@app.post("/v1/evidence/chunks", summary="登记可引用证据片段", tags=["材料证据"])
def add_evidence_chunk(request: EvidenceChunkCreate):
    if request.symbol:
        _require_company(request.symbol)
    return {"data": repository.add_evidence_chunk(request.model_dump())}


@app.post(
    "/v1/evidence/search",
    response_model=EvidenceSearchResponse,
    summary="按时点、公司和材料类型检索可引用证据",
    tags=["材料证据"],
)
def search_evidence(request: EvidenceSearchRequest):
    data = repository.search_evidence_chunks(
        request.query,
        request.symbol,
        request.document_types,
        request.available_before,
        request.top_k,
    )
    return {"query_id": f"qry_{uuid.uuid4().hex[:12]}", "count": len(data), "results": data}


@app.get("/v1/quality/issues", summary="查看主动数据质量问题", tags=["系统"])
def list_quality_issues(status: str = "open", limit: int = Query(default=100, ge=1, le=500)):
    return {"status": status, "data": repository.list_quality_issues(status, limit)}


@app.post("/v1/audit/run", summary="执行本地规则盘查及可选WeStock交叉验证", tags=["系统"])
def run_data_audit(request: AuditRequest):
    _require_company(request.symbol)
    return audit_service.run(
        request.symbol,
        external_validation=request.external_validation,
        days=request.days,
    )


@app.post("/v1/experiments/runs", summary="登记一次Agent研究运行", tags=["Alpha验证"])
@app.post("/v1/feedback/runs", summary="接收一次Agent运行记录", tags=["Alpha验证"])
def create_experiment_run(request: AgentRunCreate):
    try:
        return {"data": repository.create_agent_run(request.model_dump())}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/v1/experiments/signals", summary="登记Agent结构化信号及证据引用", tags=["Alpha验证"])
@app.post("/v1/feedback/signals", summary="接收Agent结构化信号与证据引用", tags=["Alpha验证"])
def create_experiment_signal(request: AgentSignalCreate):
    try:
        return {"data": repository.create_agent_signal(request.model_dump())}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/v1/experiments/outcomes", summary="登记到期后的实际表现", tags=["Alpha验证"])
@app.post("/v1/feedback/outcomes", summary="接收到期后的实际市场表现", tags=["Alpha验证"])
def create_experiment_outcome(request: OutcomeCreate):
    return {"data": repository.upsert_outcome(request.model_dump())}


@app.get("/v1/experiments/evaluation", summary="汇总Agent信号的样本外表现", tags=["Alpha验证"])
@app.get("/v1/feedback/evaluation", summary="汇总Agent信号的样本外表现", tags=["Alpha验证"])
def get_experiment_evaluation():
    return {
        "data": repository.experiment_evaluation(),
        "notice": "仅汇总已登记结果；样本量不足时不得据此宣称存在Alpha。",
    }


@app.get(
    "/v1/sources/status",
    response_model=SourcesStatusResponse,
    summary="查看各类数据的状态",
    tags=["系统"],
)
def get_source_status():
    return {"data_mode": DATA_MODE, "datasets": repository.source_status()}


@app.post(
    "/v1/admin/sync",
    response_model=SyncResponse,
    summary="提交数据增量更新任务",
    description="混合模式下会从免费公开源获取指定沪深A股的小范围行情、财务摘要和年报公告，并缓存到SQLite。",
    tags=["数据更新"],
)
def sync_data(request: SyncRequest):
    symbols = [symbol.upper() for symbol in request.symbols]
    if DATA_MODE == "offline":
        status = "skipped"
        affected_rows = 0
        details = {}
        errors = []
        message = "当前为离线演示模式，保留现有缓存；后续在线采集器将在此入口执行增量更新。"
    else:
        try:
            result = sync_service.run(
                symbols=symbols,
                datasets=request.datasets,
                start_date=request.start_date,
                end_date=request.end_date,
                financial_years=request.financial_years,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        status = result["status"]
        affected_rows = result["affected_rows"]
        details = result["details"]
        errors = result["errors"]
        message = (
            "已完成免费公开数据同步。"
            if status == "completed"
            else "同步未全部成功，请查看 details 和 errors；已经写入的数据仍可正常查询。"
        )

    job_id = repository.record_sync(
        symbols=symbols,
        datasets=request.datasets,
        start_date=_date_text(request.start_date),
        end_date=_date_text(request.end_date),
        mode=DATA_MODE,
        status=status,
        message=message,
    )
    return SyncResponse(
        job_id=job_id,
        status=status,
        mode=DATA_MODE,
        affected_rows=affected_rows,
        message=message,
        details=details,
        errors=errors,
    )
