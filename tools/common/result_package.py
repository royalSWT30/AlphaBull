"""
标准结果包（AlphaBull Tool 规范 第 5.2 节）+ Qwen-Agent 兼容基类。

每个 Tool 的 call() 返回 ResultPackage 的 JSON 序列化字符串：
    status | data | evidence | warnings | error | trace_id
- evidence 必须带 source_id / as_of / locator / query_or_method（事实可追溯）
- 失败时 status=error，提供稳定的错误说明，不返回堆栈/密钥
"""

import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field

PACKAGE_VERSION = "1.0.0"


def _new_trace() -> str:
    return uuid.uuid4().hex[:12]


def _now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


class Evidence(BaseModel):
    """单条证据：来源、时间、定位与调用方法。"""

    source_id: str = "WESTOCK_DATA"          # 数据源标识：WESTOCK_DATA / WESTOCK_TOOL / WEB / LOCAL_CALC
    source_type: str = "external_api"        # database | external_api | local_calc | web
    as_of: str = Field(default_factory=_now_iso)   # 数据时点/调用时点（ISO 8601）
    locator: str = ""                        # 定位信息：命令+参数 / 文件路径 / 检索词
    query_or_method: str = ""                # 工具标识：<tool_id>@<version> 或 命令名


class ResultPackage(BaseModel):
    """Tool 统一返回结构（规范 5.2 标准结果包）。"""

    status: str = "success"                  # success | error
    data: dict[str, Any] = Field(default_factory=dict)
    evidence: list[Evidence] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    error: Optional[str] = None
    trace_id: str = Field(default_factory=_new_trace)

    @classmethod
    def ok(
        cls,
        data: dict[str, Any],
        evidence: Optional[list[Evidence]] = None,
        warnings: Optional[list[str]] = None,
    ) -> "ResultPackage":
        return cls(status="success", data=data, evidence=evidence or [], warnings=warnings or [])

    @classmethod
    def err(
        cls,
        message: str,
        evidence: Optional[list[Evidence]] = None,
        warnings: Optional[list[str]] = None,
    ) -> "ResultPackage":
        return cls(status="error", error=message, evidence=evidence or [], warnings=warnings or [])

    def model_dump_json(self, **kwargs) -> str:  # type: ignore[override]
        return super().model_dump_json(**kwargs)


class BaseTool:
    """Qwen-Agent 兼容适配基类（本地迷你实现，接口形态与规范 4.1 一致）。

    接入正式 Qwen-Agent 或 Tool Gateway 时，仅需替换本基类，业务逻辑不变。
    """

    name: str = ""                 # tool_id（kebab-case，稳定唯一）
    description: str = ""
    version: str = "1.0.0"
    parameters: list[dict] = []    # Qwen-Agent 参数声明
    timeout_ms: int = 20000
    permission_scope: list[str] = []
    network_policy: dict = {"mode": "deny_by_default"}
    evidence_policy: dict = {"required": True}

    def call(self, params: str | dict, **kwargs) -> str:
        """执行入口：params 为 JSON 字符串或 dict，返回标准结果包 JSON 字符串。"""
        raise NotImplementedError

    def run(self, params: str | dict, **kwargs) -> str:
        return self.call(params, **kwargs)
