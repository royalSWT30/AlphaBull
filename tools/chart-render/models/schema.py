"""chart-render 输入输出契约（与 tools/common/pool_schema.py 的 PoolRow 对齐）。"""

from pydantic import BaseModel, Field

from common.pool_schema import PoolRow, RejectedRow

CHART_TYPES = ["dividend_bar", "div_roe_scatter", "pool_stats"]


class ChartQuery(BaseModel):
    rows: list[PoolRow] = Field(..., min_length=1, description="候选池 Top N 行（与候选池表口径一致）")
    rejected: list[RejectedRow] = Field(default_factory=list, description="被剔除标的清单（可选，用于 pool_stats 图）")
    sector_name: str = Field("", description="行业名（用于标题）")
    date: str = Field("", description="数据日期（YYYY-MM-DD，空则取当天）")
    output_dir: str = Field("", description="输出目录（绝对路径，空则 tools/outputs/charts/）")
    chart_types: list[str] = Field(default_factory=lambda: list(CHART_TYPES), description="要渲染的图类型，默认全部")


class ChartFile(BaseModel):
    file: str = Field(..., description="PNG 绝对路径")
    title: str = Field(..., description="图表标题")
    caption: str = Field(..., description="图注（口径说明）")


class ChartResult(BaseModel):
    charts: list[ChartFile] = Field(..., description="渲染出的图表文件列表")
    output_dir: str = Field(..., description="输出目录")
    count: int = Field(..., description="渲染图数量")
