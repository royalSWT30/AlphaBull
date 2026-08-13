"""financial-metrics：财务指标查询工具（2.2 Step 4 质量与财务健康检查 + 深度验证数据源）。

封装 westock-data `finance <codes> --type <lrb|zcfz|xjll> --num N`（批量模式必须指定报表类型，
因此分三次调用合并三张表），计算：
- ROE（净资产收益率 %）= NPParentCompanyOwnersTTM(归母净利TTM) / SEWithoutMI(归母权益) * 100
- roe_history_pct（近 N 期 ROE 序列，最新在前）——供「盈利能力持续性」验证
- 资产负债率（%）= TotalLiability / (TotalLiability + TotalShareholderEquity) * 100
- equity_ratio_pct（归母权益/总资产 %）——银行资本充足程度代理（约 6-10%）
- loan_ratio_pct（发放贷款及垫款/总资产 %）——银行信贷敞口占比
- 经营现金流（元）= NetOperateCashFlowTTM（TTM 口径）；可读 NetOperateCashFlow 单期
- EPS_TTM（元/股）≈ ROE_TTM × 每股净资产（归母权益/股本）——TTM 口径推算值，供 payout 计算；
  财报 BasicEPS 是报告期累计值（Q1/中报未年化，直接用会把 payout 算虚高），原值保留在 eps_basic 供核对

注意：金额单位均为「元」；金融/银行行业负债率天然 >90%，须按行业可比判断，
不适用制造业口径，工具只返回数值不做行业判定（判定在 SKILL.md Step 4）。
"""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from pydantic import BaseModel, Field

from common.result_package import BaseTool, Evidence, ResultPackage
from common import westock_client as wc


class FinancialMetricsQuery(BaseModel):
    codes: list[str] = Field(..., min_length=1, description="证券代码列表（sh/sz/hk/us 前缀），如 ['sh600036','sh601398']")
    num: int = Field(1, ge=1, le=8, description="报告期数（每表取最新 N 期），默认 1")


class FinancialMetricsRow(BaseModel):
    code: str = Field(..., description="证券代码")
    name: str = Field("", description="证券名称")
    report_date: str = Field("", description="报告期（如 2026-03-31）")
    roe_ttm_pct: float | None = Field(None, description="ROE TTM（%）= 归母净利TTM/归母权益×100")
    roe_history_pct: list[float | None] = Field(default_factory=list, description="近 N 期 ROE TTM（%），按报告期倒序（最新在前）")
    debt_ratio_pct: float | None = Field(None, description="资产负债率（%），银行等金融行业天然>90%，须按行业判断")
    equity_ratio_pct: float | None = Field(None, description="归母权益/总资产（%），资本充足程度代理（银行约 6-10%）")
    loan_ratio_pct: float | None = Field(None, description="发放贷款及垫款/总资产（%），信贷敞口占比（银行特有）")
    net_operate_cashflow_ttm: float | None = Field(None, description="经营现金流净额 TTM（元）")
    net_operate_cashflow: float | None = Field(None, description="经营现金流净额 单期（元）")
    eps: float | None = Field(None, description="EPS TTM（元/股）≈ ROE_TTM×每股净资产（归母权益/股本），供 payout 等比率计算")
    eps_basic: float | None = Field(None, description="财报最新报告期 BasicEPS（报告期累计值，Q1/中报未年化，仅作核对，勿直接用于年化比率）")
    paid_in_capital: float | None = Field(None, description="股本（元，PaidInCapital；A 股面值 1 元，可用于计算分红总额）")
    enterprise_type: str = Field("", description="企业类型（如 商业银行），用于 ROE 门槛行业放宽判断")


class FinancialMetricsResult(BaseModel):
    rows: list[FinancialMetricsRow] = Field(..., description="各代码的财务指标")
    num: int = Field(..., description="报告期数")


class FinancialMetricsTool(BaseTool):
    name = "financial-metrics"
    version = "1.0.0"
    description = (
        "财务指标查询：ROE(TTM)+近N期ROE历史/资产负债率/归母权益占比/贷款占比/经营现金流(TTM)/EPS(TTM推算)/股本，"
        "来自三张报表合并（利润表+资产负债表+现金流量表）。金额单位元；负债率不按行业判定，由调用方判断；"
        "equity_ratio/loan_ratio 为银行等金融机构资本结构与信贷敞口代理指标；"
        "eps 为 TTM 推算值（ROE_TTM×每股净资产），原始 BasicEPS 在 eps_basic（报告期累计值未年化）。"
    )
    parameters = [
        {"name": "codes", "type": "array", "required": True, "description": "证券代码列表，如 ['sh600036']"},
        {"name": "num", "type": "integer", "required": False, "description": "报告期数，默认 1"},
    ]
    permission_scope = ["data:market:read"]
    network_policy = {"mode": "deny_by_default", "allow": ["westock"]}

    def call(self, params: str | dict, **kwargs) -> str:
        try:
            query = FinancialMetricsQuery.model_validate_json(params) if isinstance(params, str) else FinancialMetricsQuery.model_validate(params)
        except Exception as e:
            return ResultPackage.err(f"参数校验失败: {e}").model_dump_json()

        warnings = []
        codes_str = ",".join(query.codes)
        locator = f"finance {codes_str} --type <lrb,zcfz,xjll> --num {query.num}"
        try:
            lrb = wc.finance(codes_str, "lrb", query.num)
            zcfz = wc.finance(codes_str, "zcfz", query.num)
            xjll = wc.finance(codes_str, "xjll", query.num)
        except wc.WestockError as e:
            return ResultPackage.err(f"finance 调用失败: {e}").model_dump_json()

        def latest(rows: list[dict], code: str) -> dict:
            """取某代码在报表中的最新一期行（_date 最大）。

            单代码返回表用 SecuCode 列，批量（≥2 代码）用 symbol 列——两种都兼容。
            """
            cand = [r for r in rows if r.get("symbol") == code or r.get("SecuCode") == code]
            if not cand:
                return {}
            cand.sort(key=lambda r: str(r.get("_date", "")), reverse=True)
            return cand[0]

        def first_nonempty(rows: list[dict], code: str, field: str) -> str:
            """扫全部报告期取第一个非空属性值（企业属性不随时间变，绕过单期字段缺失）。"""
            for r in rows:
                if (r.get("symbol") == code or r.get("SecuCode") == code) and r.get(field):
                    return str(r[field])
            return ""

        def roe_history(rows_l: list[dict], rows_z: list[dict], code: str) -> list[float | None]:
            """近 N 期 ROE TTM（按报告期倒序，最新在前）。

            银行/金融股受拨备计提影响，单期 ROE 波动大——多期序列用于「盈利能力持续性」验证
            （e2e 深度验证：近 4 期全部 ≥ 行业放宽线才算持续达标）。
            """
            by_date: dict[str, list] = {}
            for src, tbl in (("l", rows_l), ("z", rows_z)):
                for r in tbl:
                    if r.get("symbol") == code or r.get("SecuCode") == code:
                        by_date.setdefault(str(r.get("_date", "")), [None, None])
                        idx = 0 if src == "l" else 1
                        by_date[str(r.get("_date", ""))][idx] = r
            out = []
            for d in sorted(by_date, reverse=True):
                l, z = by_date[d]
                ni, eq = (l or {}).get("NPParentCompanyOwnersTTM"), (z or {}).get("SEWithoutMI")
                if ni is not None and eq:
                    try:
                        out.append(round(float(ni) / float(eq) * 100, 2))
                        continue
                    except (TypeError, ValueError, ZeroDivisionError):
                        pass
                out.append(None)
            return out[: max(query.num, 1)]

        rows = []
        for code in query.codes:
            l, z, x = latest(lrb, code), latest(zcfz, code), latest(xjll, code)
            if not l and not z and not x:
                warnings.append(f"{code}: 三张报表均无返回（可能代码无效）")
                rows.append(FinancialMetricsRow(code=code))
                continue

            roe = None
            ni_ttm, equity = l.get("NPParentCompanyOwnersTTM"), z.get("SEWithoutMI")
            if ni_ttm is not None and equity:
                try:
                    roe = round(float(ni_ttm) / float(equity) * 100, 2)
                except (TypeError, ValueError, ZeroDivisionError):
                    roe = None

            debt_ratio = None
            liab, equity_total = z.get("TotalLiability"), z.get("TotalShareholderEquity")
            if liab is not None and equity_total:
                try:
                    debt_ratio = round(float(liab) / (float(liab) + float(equity_total)) * 100, 2)
                except (TypeError, ValueError, ZeroDivisionError):
                    debt_ratio = None

            # 资本结构代理（银行特有）：归母权益占比 / 贷款占比（分母=总资产）
            equity_ratio = loan_ratio = None
            if liab is not None and equity_total:
                total_assets = float(liab) + float(equity_total)
                if total_assets > 0:
                    if equity is not None:
                        equity_ratio = round(float(equity) / total_assets * 100, 2)
                    loan = z.get("LoanAndAdvance")
                    if loan is not None:
                        loan_ratio = round(float(loan) / total_assets * 100, 2)

            # EPS_TTM 推算：ROE_TTM × 每股净资产（归母权益/股本）。
            # 财报 BasicEPS 为报告期累计值（如 8 月时最新为 Q1，未年化），直接用会把 payout 算虚高
            # （实测招行 BasicEPS 1.49 vs TTM 推算 5.13）→ eps 只暴露 TTM 口径，原始值留 eps_basic 核对。
            eps = eps_basic = None
            try:
                eps_basic = float(l["BasicEPS"]) if l.get("BasicEPS") is not None else None
            except (TypeError, ValueError):
                eps_basic = None
            pic = z.get("PaidInCapital")
            if roe is not None and equity is not None and pic:
                try:
                    eps = round(roe / 100 * (float(equity) / float(pic)), 2)
                except (TypeError, ValueError, ZeroDivisionError):
                    eps = None

            rows.append(FinancialMetricsRow(
                code=code,
                name="",
                report_date=str(l.get("_date") or z.get("_date") or x.get("_date") or ""),
                roe_ttm_pct=roe,
                roe_history_pct=roe_history(lrb, zcfz, code),
                debt_ratio_pct=debt_ratio,
                equity_ratio_pct=equity_ratio,
                loan_ratio_pct=loan_ratio,
                net_operate_cashflow_ttm=x.get("NetOperateCashFlowTTM"),
                net_operate_cashflow=x.get("NetOperateCashFlow"),
                eps=eps,
                eps_basic=eps_basic,
                paid_in_capital=z.get("PaidInCapital"),
                enterprise_type=first_nonempty(lrb, code, "EnterpriseType") or first_nonempty(zcfz, code, "EnterpriseType"),
            ))

        # 名称补全（lrb/zcfz/xjll 均无名称列，尽力而为；主名称由 quote-batch 提供）
        evidence = [
            Evidence(
                source_id="WESTOCK_DATA", source_type="external_api",
                locator=locator,
                query_or_method=f"{self.name}@{self.version}",
            )
        ]
        result = FinancialMetricsResult(rows=rows, num=query.num)
        return ResultPackage.ok(result.model_dump(), evidence, warnings).model_dump_json()


if __name__ == "__main__":
    print(FinancialMetricsTool().call({"codes": ["sh600036", "sh601398"], "num": 1}))
