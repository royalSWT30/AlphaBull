"""search-external 输入输出模型（契约副本，src 内为可执行定义）。

模式：检索契约 + Agent WebSearch 执行 + build_result() 统一封装。
required_fields=[title, url, date]：缺 url/date 的命中在 build_result 中被剔除。
"""

from pydantic import BaseModel, Field


class SearchExternalQuery(BaseModel):
    query: str = Field(..., min_length=2, description="检索词，如：10年期国债收益率 中债登 2026")
    max_results: int = Field(5, ge=1, le=10, description="最多返回结果数")


class SearchHit(BaseModel):
    title: str = Field(..., description="结果标题")
    url: str = Field(..., description="来源 URL（必填，禁止无来源编造）")
    snippet: str = Field("", description="摘要")
    date: str = Field("", description="发布日期/数据日期（必填）")


class SearchExternalResult(BaseModel):
    query: str
    hits: list[SearchHit] = Field(default_factory=list)
    note: str = "外部检索仅作降级参考；硬指标（红利覆盖率/破净比例）不采用非结构化数据"
