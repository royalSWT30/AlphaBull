from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Company(StrictModel):
    symbol: str
    name: str
    exchange: str
    industry: str | None
    currency: str
    source: str
    source_url: str | None
    is_demo: bool
    updated_at: str


class Price(StrictModel):
    symbol: str
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: float | None
    source: str
    source_url: str | None
    is_demo: bool
    fetched_at: str


class FinancialMetric(StrictModel):
    symbol: str
    period: str
    metric: str
    metric_name: str
    value: float | None
    unit: str
    source: str
    source_url: str | None
    published_at: str | None
    is_demo: bool
    fetched_at: str


class Announcement(StrictModel):
    id: int
    symbol: str
    title: str
    announcement_type: str | None
    published_at: str
    source: str
    source_url: str | None
    is_demo: bool
    fetched_at: str


class Evidence(StrictModel):
    id: int
    symbol: str
    topic: str
    quote: str
    document_title: str
    document_url: str | None
    page_no: int | None
    published_at: str | None
    source: str
    is_demo: bool
    fetched_at: str


class CompaniesResponse(StrictModel):
    data: list[Company]


class CompanyResponse(StrictModel):
    data: Company


class PricesResponse(StrictModel):
    symbol: str
    count: int
    data: list[Price]


class FinancialsResponse(StrictModel):
    symbol: str
    count: int
    data: list[FinancialMetric]


class AnnouncementsResponse(StrictModel):
    symbol: str
    count: int
    data: list[Announcement]


class EvidenceResponse(StrictModel):
    symbol: str
    count: int
    data: list[Evidence]


class ResearchSnapshot(StrictModel):
    symbol: str
    as_of: str
    data_mode: str
    is_demo: bool
    company: Company
    prices: list[Price]
    financials: list[FinancialMetric]
    announcements: list[Announcement]
    evidence: list[Evidence]


class DatasetStatus(StrictModel):
    dataset: str
    count: int
    real_count: int
    demo_count: int
    latest: str | None


class SourcesStatusResponse(StrictModel):
    data_mode: str
    datasets: list[DatasetStatus]


class SyncRequest(StrictModel):
    symbols: list[str] = Field(min_length=1, examples=[["300750.SZ"]])
    datasets: list[str] = Field(
        default=["prices", "financials", "announcements"],
        examples=[["prices", "financials"]],
    )
    start_date: date | None = None
    end_date: date | None = None
    financial_years: list[int] | None = Field(
        default=None,
        description="需要获取的财务年度；留空时取最近三个已完成年度",
        examples=[[2022, 2023, 2024]],
    )

    @model_validator(mode="after")
    def validate_range(self):
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValueError("start_date 不能晚于 end_date")
        allowed = {"prices", "financials", "announcements"}
        unsupported = set(self.datasets) - allowed
        if unsupported:
            raise ValueError(f"不支持的数据类型：{', '.join(sorted(unsupported))}")
        return self


class SyncResponse(StrictModel):
    job_id: int
    status: str
    mode: str
    affected_rows: int
    message: str
    details: dict[str, dict[str, int]] = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)


class QualityMetadata(StrictModel):
    as_of: str
    available_at: str | None
    sources: list[str]
    is_demo: bool
    freshness: Literal["fresh", "stale", "missing"]
    coverage: Literal["complete", "partial", "missing"]
    validation_status: Literal["verified", "provisional", "conflicted", "unverified"]
    quality_score: float = Field(ge=0, le=1)
    warnings: list[str] = Field(default_factory=list)


class TrustedCompanySnapshot(StrictModel):
    snapshot_id: str
    symbol: str
    as_of: str
    company: Company
    prices: list[Price]
    financials: list[FinancialMetric]
    announcements: list[Announcement]
    evidence: list[dict[str, Any]]
    metadata: QualityMetadata


class DataStatusResponse(StrictModel):
    symbol: str
    ready: bool
    datasets: dict[str, QualityMetadata]
    missing: list[str]
    stale: list[str]
    recommended_action: Literal["prepare", "query"]


class UnifiedQueryRequest(StrictModel):
    symbol: str = Field(examples=["300750.SZ"])
    datasets: list[Literal["company", "prices", "financials", "announcements", "evidence"]] = Field(
        default=["company", "prices", "financials", "announcements", "evidence"]
    )
    as_of: datetime | None = None
    require_non_demo: bool = False
    minimum_quality: float = Field(default=0.0, ge=0, le=1)


class AuditRequest(StrictModel):
    symbol: str = Field(examples=["300750.SZ"])
    external_validation: bool = False
    days: int = Field(default=30, ge=5, le=500)


class MacroObservation(StrictModel):
    series_id: str
    observation_date: str
    value: float | None
    unit: str
    frequency: str
    published_at: str | None
    available_at: str | None
    source: str
    source_url: str | None
    vintage_date: str | None
    is_demo: bool
    fetched_at: str


class MacroSeriesResponse(StrictModel):
    series_id: str
    count: int
    data: list[MacroObservation]
    metadata: QualityMetadata


class DocumentCreate(StrictModel):
    document_id: str
    symbol: str | None = None
    title: str
    document_type: str
    report_period: str | None = None
    published_at: str | None = None
    available_at: str | None = None
    source: str
    source_url: str | None = None
    local_path: str | None = None
    file_hash: str | None = None
    revision_of: str | None = None
    parse_status: str = "registered"
    is_demo: bool = False


class EvidenceChunkCreate(StrictModel):
    evidence_id: str
    document_id: str | None = None
    symbol: str | None = None
    topic: str
    section_path: str | None = None
    content: str
    page_no: int | None = None
    evidence_type: Literal["fact", "explanation", "opinion", "inference"] = "fact"
    published_at: str | None = None
    available_at: str | None = None
    source: str
    source_url: str | None = None
    quality_score: float = Field(default=0.8, ge=0, le=1)
    is_demo: bool = False


class EvidenceSearchRequest(StrictModel):
    query: str = ""
    symbol: str | None = None
    document_types: list[str] | None = None
    available_before: str | None = None
    top_k: int = Field(default=8, ge=1, le=50)


class EvidenceSearchResponse(StrictModel):
    query_id: str
    count: int
    results: list[dict[str, Any]]


class AgentRunCreate(StrictModel):
    agent_name: str
    agent_version: str | None = None
    model: str | None = None
    prompt_version: str | None = None
    snapshot_id: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class Claim(StrictModel):
    claim: str
    evidence_ids: list[str] = Field(default_factory=list)


class AgentSignalCreate(StrictModel):
    run_id: str
    symbol: str
    direction: Literal["positive", "neutral", "negative"]
    score: float | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)
    horizon_days: int = Field(ge=1, le=1000)
    thesis: str | None = None
    claims: list[Claim] = Field(default_factory=list)
    signal_time: str | None = None


class OutcomeCreate(StrictModel):
    signal_id: str
    horizon_days: int = Field(ge=1, le=1000)
    evaluation_date: str
    stock_return: float | None = None
    benchmark_return: float | None = None
    industry_return: float | None = None
    excess_return: float | None = None
    max_drawdown: float | None = None
