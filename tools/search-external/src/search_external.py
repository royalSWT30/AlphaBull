"""search-external：外部检索降级兜底工具（数据缺口降级协议统一入口）。

执行方式（务实适配）：本工具不内置搜索 API，联网检索由 Agent 的 WebSearch 能力执行——
call() 校验检索词并返回「检索契约」（query + 结果格式要求），Agent 执行 WebSearch 后
调用 build_result() 按标准结果包封装（强制携带 title/url/date 来源，禁止无来源编造）。

这样保证：所有降级检索走统一工具名与统一返回契约，来源可追溯、审计可记录。
"""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from pydantic import BaseModel, Field

from common.result_package import BaseTool, Evidence, ResultPackage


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


class SearchExternalTool(BaseTool):
    name = "search-external"
    version = "1.0.0"
    description = (
        "外部公开检索（数据缺口降级统一入口）。Agent 用 WebSearch 执行后按标准结果包封装，"
        "每条结果必须带来源 URL 与日期；禁止无来源编造。仅作降级参考，不参与配置准入硬指标判定。"
    )
    parameters = [
        {"name": "query", "type": "string", "required": True, "description": "检索词"},
        {"name": "max_results", "type": "integer", "required": False, "description": "最多结果数，默认 5"},
    ]
    permission_scope = ["web:search"]
    network_policy = {"mode": "deny_by_default", "allow": ["web_search_agent"]}

    def call(self, params: str | dict, **kwargs) -> str:
        """返回检索契约；Agent 据此执行 WebSearch。"""
        try:
            query = SearchExternalQuery.model_validate_json(params) if isinstance(params, str) else SearchExternalQuery.model_validate(params)
        except Exception as e:
            return ResultPackage.err(f"参数校验失败: {e}").model_dump_json()

        contract = {
            "query": query.query,
            "max_results": query.max_results,
            "required_fields": ["title", "url", "date"],
            "action": "agent 使用 WebSearch 检索，随后调用 build_result() 封装标准结果包",
            "prohibited": "无来源结论、猜测数据、未标注日期的数字",
        }
        return ResultPackage.ok(
            {"contract": contract, "hits": []},
            warnings=["本工具为检索契约模式：联网检索由 Agent WebSearch 执行"],
        ).model_dump_json()

    @staticmethod
    def build_result(query: str, hits: list[dict], warnings: list[str] | None = None) -> str:
        """Agent 执行 WebSearch 后调用：把带来源的检索结果封装为标准结果包。

        契约 required_fields=[title,url,date]：缺少 url 或 date 的命中无法核验来源，
        一律剔除并计入 warnings（禁止无来源编造）；仅 title 的命中不保留。
        """
        validated: list[SearchHit] = []
        dropped = 0
        for h in hits:
            url = (h.get("url") or "").strip()
            date = (h.get("date") or "").strip()
            if not url or not date:
                dropped += 1
                continue
            validated.append(
                SearchHit(
                    title=(h.get("title") or "").strip(),
                    url=url,
                    snippet=(h.get("snippet") or "").strip(),
                    date=date,
                )
            )
        warnings = list(warnings or [])
        if dropped:
            warnings.append(f"已剔除 {dropped} 条缺少来源 URL/日期的命中（无法核验）")
        evidence = [
            Evidence(
                source_id="WEB", source_type="web",
                locator=f"web search: {query}",
                query_or_method=f"search-external@{SearchExternalTool.version}",
            )
        ]
        result = SearchExternalResult(query=query, hits=validated)
        return ResultPackage.ok(result.model_dump(), evidence, warnings or []).model_dump_json()


if __name__ == "__main__":
    print(SearchExternalTool().call({"query": "10年期国债收益率 2026"}))
