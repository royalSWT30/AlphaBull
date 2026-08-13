"""export-pptx 输入输出契约（候选池汇报 PPTX）。"""

from pydantic import BaseModel, Field

from common.pool_schema import PoolRow, RejectedRow


class ChartRef(BaseModel):
    file: str = Field(..., description="PNG 绝对路径")
    title: str = Field("", description="图表标题")


class PptxQuery(BaseModel):
    rows: list[PoolRow] = Field(..., min_length=1, description="候选池 Top N（与候选池表口径一致）")
    rejected: list[RejectedRow] = Field(default_factory=list, description="被剔除标的清单（可选）")
    charts: list[ChartRef] = Field(default_factory=list, description="chart-render 输出（可选，嵌入图表页）")
    sector_name: str = Field("", description="行业名")
    date: str = Field("", description="数据日期 YYYY-MM-DD，空取当天")
    insurance_cost: float | None = Field(None, description="保险资金成本（%），用于覆盖率口径标注")
    pool_size: int | None = Field(None, description="行业池成分股总数（用于概览页）")
    passed_count: int | None = Field(None, description="通过初检数（用于概览页，默认 len(rows)）")
    output_dir: str = Field("", description="输出目录（绝对路径，空则 tools/outputs/）")
    filename: str = Field("", description="输出文件名（.pptx，空则自动生成）")


class PptxResult(BaseModel):
    file: str = Field(..., description="PPTX 绝对路径")
    pages: int = Field(..., description="页数")
    title: str = Field(..., description="报告标题")
