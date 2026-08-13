# AlphaBull

保险资管权益投研智能体 —— 数据证据层 + 行业配置工作流的组合仓库。

```mermaid
flowchart LR
    DS[data_service<br/>投研数据证据层] --> SK[S2 行业配置工作流<br/>skills + tools]
    SK --> OUT[配置建议报告<br/>结论 + 证据链 + 深度验证]
```

## 仓库结构

| 路径 | 内容 |
|---|---|
| `data_service/` | **投研数据证据层**（FastAPI）：AKShare/WeStock 多源适配、数据包标准化、质量校验、不可变快照、统一 API / Python Client。版本 0.3.0，详见其自带 README |
| `skills/` | **S2 行业配置工作流** Skill 包：父层 `s2-industry-panorama` + 子 skill `s2-1-market-overview`（市场概览/配置准入）+ `s2-2-stock-screening`（标的初筛/深度验证） |
| `tools/` | 工作流工具集：8 个工具（行情/保险口径指标/外部检索/分红/财务/图表/PPT/报告组装）+ 共享库 |
| `scripts/` | 编排脚本：run_21（2.1）/ e2e_22（2.2）/ e2e_s2_report（S2 完整链路）/ e2e_21 |
| `docs/equity-agent/` | equity-agent 交付说明（依赖/安装/运行/测试/口径/限制） |

## 快速开始

- **equity-agent（行业配置工作流）**：安装与三步运行见 [`docs/equity-agent/README.md`](docs/equity-agent/README.md)
  ```bash
  python scripts/run_21_market_overview.py   # ① 2.1 市场概览
  python scripts/e2e_22_validation.py        # ② 2.2 标的初筛
  python scripts/e2e_s2_report.py            # ③ S2 完整链路（4 章报告）
  ```
- **data_service（数据证据层）**：安装、同步与 API 使用见 [`data_service/README.md`](data_service/README.md)

## 设计纪律

- **证据链可审计**：工具统一返回 `status|data|evidence|warnings|error|trace_id`，`evidence` 必带来源/时点/定位；无来源事实不写入报告
- **数据不编造**：数据源不可得字段走外部检索降级并标注来源，或列入「待外部佐证项」
- **口径明确**：EPS_TTM 推算、深度验证四维度、准入术语体系（通过/不通过/有条件通过/数据不足）等约定见 equity-agent 交付说明 §7
