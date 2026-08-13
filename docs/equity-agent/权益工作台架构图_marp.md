---
marp: true
theme: default
paginate: false
style: |
  :root {
    --navy: #24496e;
    --ink: #2f4658;
    --muted: #607582;
    --gold: #8c6a2b;
    --gold-soft: #fff7e8;
    --purple: #6e4aa8;
    --purple-soft: #f4effb;
    --blue: #236a9b;
    --blue-soft: #eef6fb;
    --green: #2e7d5b;
    --green-soft: #edf8f1;
    --red: #b23b3b;
    --red-soft: #fdf1f1;
    --line: #d7e0e6;
  }

  section {
    display: flex !important;
    flex-direction: column;
    justify-content: flex-start !important;
    align-items: stretch;
    padding: 38px 26px 10px 26px;
    color: var(--ink);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", Arial, sans-serif;
  }

  /* ---- Title bar ---- */
  .arch-title {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    border-bottom: 3px solid var(--gold);
    padding-bottom: 8px;
    margin-bottom: 10px;
  }
  .arch-title .t-main {
    font-size: 22px;
    font-weight: 800;
    color: var(--navy);
  }
  .arch-title .t-brand {
    font-size: 13px;
    font-weight: 700;
    color: var(--gold);
    letter-spacing: 1px;
  }

  /* ---- Three-column body ---- */
  .arch-body {
    display: flex;
    gap: 9px;
    flex: 1;
    min-height: 0;
  }
  .main-col {
    flex: 1 1 auto;
    display: flex;
    flex-direction: column;
    min-width: 0;
  }

  /* ---- Side rails ---- */
  .rail {
    flex: 0 0 128px;
    border-radius: 4px;
    padding: 4px 8px 4px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }
  .rail-body {
    flex: 1;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    padding: 6px 0 0px;
  }
  .rail-audit  { border: 1.5px solid var(--red);  border-top: 5px solid var(--red);  background: var(--red-soft); }
  .rail-human  { border: 1.5px solid var(--gold); border-top: 5px solid var(--gold); background: #fff6e9; }
  .rail-title {
    font-size: 12.5px;
    font-weight: 800;
    text-align: center;
    margin-bottom: 5px;
    line-height: 1.3;
  }
  .rail-audit .rail-title { color: var(--red); }
  .rail-human .rail-title { color: var(--gold); }
  .rail-title .sub { display: block; font-size: 10px; font-weight: 600; color: var(--muted); }
  .rail-item {
    background: #fff;
    border: 1px solid var(--line);
    border-radius: 3px;
    padding: 7px 6px;
    font-size: 10px;
    line-height: 1.32;
    color: var(--ink);
    text-align: center;
    flex: 0 0 auto;
  }
  .rail-item strong { display: block; font-size: 11px; margin-bottom: 1px; }
  .rail-audit .rail-item strong { color: var(--red); }
  .rail-human .rail-item strong { color: var(--gold); }
  .rail-arrow {
    text-align: center;
    font-size: 10px;
    margin: 1px 0;
    letter-spacing: 0.5px;
    flex: 0 0 auto;
  }
  .rail-audit .rail-arrow { color: var(--red); }
  .rail-human .rail-arrow { color: var(--gold); }

  /* ---- Layer shell ---- */
  .layer {
    border: 1.5px solid var(--lc);
    border-left: 6px solid var(--lc);
    border-radius: 4px;
    background: var(--lb);
    padding: 7px 11px 6px;
    margin-bottom: 0px;
  }
  .layer-skill { --lc: var(--purple); --lb: var(--purple-soft); }
  .layer-agent { --lc: var(--gold);   --lb: var(--gold-soft); }
  .layer-ai    { --lc: var(--blue);   --lb: var(--blue-soft); }
  .layer-data  { --lc: var(--green);  --lb: var(--green-soft); }

  .layer-name {
    font-size: 12px;
    font-weight: 800;
    color: var(--lc);
    margin-bottom: 6px;
    letter-spacing: 0.5px;
    text-transform: uppercase;
  }

  /* ---- Flow arrow ---- */
  .flow {
    text-align: center;
    font-size: 10.5px;
    color: var(--muted);
    margin: 5px 0;
    letter-spacing: 0.3px;
  }
  .flow .arrow { color: var(--gold); font-size: 13px; }
  .flow strong { color: var(--navy); }

  /* ---- Skill boxes ---- */
  .row { display: flex; gap: 7px; }

  .skill-box {
    flex: 1;
    background: #fff;
    border: 1px solid var(--line);
    border-top: 3px solid var(--purple);
    border-radius: 3px;
    padding: 8px 10px 7px;
    line-height: 1.36;
  }
  .skill-box strong {
    display: block;
    font-size: 14px;
    color: var(--purple);
    margin-bottom: 3px;
  }
  .skill-box .desc {
    color: var(--ink);
    font-size: 11.5px;
    line-height: 1.36;
  }
  .skill-box .tech {
    color: var(--muted);
    font-size: 10px;
    line-height: 1.3;
    margin-top: 3px;
  }

  /* ---- Agent boxes (6 columns, compressed) ---- */
  .agent-box {
    flex: 1;
    background: #fff;
    border: 1px solid var(--line);
    border-top: 3px solid var(--gold);
    border-radius: 3px;
    padding: 4px 5px 3px;
    line-height: 1.22;
    overflow: hidden;
  }
  .agent-box strong {
    display: block;
    font-size: 11.5px;
    color: var(--gold);
    margin-bottom: 1px;
  }
  .agent-box .desc {
    color: var(--ink);
    font-size: 10px;
    line-height: 1.22;
  }
  .agent-box .tech {
    color: var(--muted);
    font-size: 9px;
    line-height: 1.15;
    margin-top: 1px;
  }

  /* Caller tag on agent boxes */
  .caller {
    display: inline-block;
    margin-top: 2px;
    padding: 1px 4px;
    border-radius: 2px;
    font-size: 9px;
    font-weight: 700;
    color: #fff;
    letter-spacing: 0.3px;
    white-space: nowrap;
  }
  .caller.s1 { background: var(--purple); }
  .caller.s2 { background: var(--blue); }
  .caller.s3 { background: var(--green); }

  /* Agent collaboration note */
  .collab-note {
    margin-top: 3px;
    padding: 2px 8px;
    font-size: 10px;
    color: var(--muted);
    text-align: center;
  }
  .collab-note strong { color: var(--gold); }

  /* ---- AI tools grid ---- */
  .ai-grid {
    display: grid;
    grid-template-columns: repeat(6, 1fr);
    gap: 6px;
  }
  .ai-item {
    background: #fff;
    border: 1px solid var(--line);
    border-top: 3px solid var(--blue);
    border-radius: 3px;
    padding: 8px 5px 7px;
    text-align: center;
    line-height: 1.25;
  }
  .ai-item .name {
    font-size: 13px;
    font-weight: 800;
    color: var(--blue);
  }
  .ai-item .spec {
    display: block;
    margin-top: 2px;
    color: var(--muted);
    font-size: 9.5px;
    line-height: 1.3;
  }

  /* ---- Data source grid ---- */
  .ds-grid {
    display: grid;
    grid-template-columns: repeat(8, 1fr);
    gap: 4px;
  }
  .ds-item {
    background: #fff;
    border: 1px solid var(--line);
    border-top: 3px solid var(--green);
    border-radius: 3px;
    padding: 4px 4px 3px;
    text-align: center;
    line-height: 1.2;
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    height: 100%;
  }
  .ds-item .name {
    font-size: 12px;
    font-weight: 800;
    color: var(--green);
  }
  .ds-item .spec {
    display: block;
    margin-top: 2px;
    color: var(--muted);
    font-size: 9px;
    line-height: 1.2;
  }

  /* ---- Implementation badges ---- */
  .done {
    display: inline-block;
    font-size: 8.5px;
    font-weight: 700;
    color: #fff;
    background: var(--green);
    border-radius: 2px;
    padding: 0 4px;
    margin-left: 3px;
    vertical-align: 1px;
  }
  .todo {
    display: inline-block;
    font-size: 8.5px;
    font-weight: 700;
    color: var(--muted);
    background: #eef2f4;
    border-radius: 2px;
    padding: 0 4px;
    margin-left: 3px;
    vertical-align: 1px;
  }
  .ds-item .done, .ds-item .todo { font-size: 8px; }
---

<div class="arch-title">
  <span class="t-main">权益投研工作台 · 系统架构</span>
  <span class="t-brand">AlphaBull · 保险资管权益基金</span>
</div>

<div class="arch-body">

<!-- ===== 左：审计智能体（自下而上） ===== -->
<div class="rail rail-audit">
  <div class="rail-title">审计智能体<span class="sub">自下而上 · 全链路校验</span></div>
  <div class="rail-body">
    <div class="rail-item"><strong>输出合规审计</strong>证据链 · 审计日志 · 可追溯</div>
    <div class="rail-arrow">▲ 逐层上传</div>
    <div class="rail-item"><strong>压力测试</strong>极端情景 · 参数扰动 · 回撤冲击</div>
    <div class="rail-arrow">▲</div>
    <div class="rail-item"><strong>LLM 幻觉检查</strong>事实核验 · 引用溯源 · 结论一致性</div>
    <div class="rail-arrow">▲</div>
    <div class="rail-item"><strong>计算复算</strong>指标口径核对 · 结果可复现</div>
    <div class="rail-arrow">▲</div>
    <div class="rail-item"><strong>数据质量校验</strong>多源交叉 · 缺失 / 异常检测</div>
  </div>
</div>

<!-- ===== 中：四层主体 ===== -->
<div class="main-col">

<!-- ===== 专项分析 Skill 层（三板块） ===== -->
<div class="layer layer-skill">
  <div class="layer-name">专项分析 Skill 层 · 三板块：行情资讯 → 标的选股 → 业绩跟踪</div>
  <div class="row">
    <div class="skill-box">
      <strong>行情资讯<span class="todo">规划中</span></strong>
      <div class="desc">每日行情速览与资讯聚合：板块/指数异动识别 → 资金面与市场情绪综述 → 生成《盘前简报》</div>
      <div class="tech">调用：新闻舆情 · 市场研判 ｜ AI：LLM 综述 · NLP 舆情 · 异常检测</div>
    </div>
    <div class="skill-box">
      <strong>标的选股<span class="done">已实现</span></strong>
      <div class="desc">S2 行业配置工作流：行业全景研判 → 配置准入判定 → 候选池初筛 + 深度验证 → 4 章配置建议报告</div>
      <div class="tech">调用：市场研判(2.1) · 标的筛选(2.2) ｜ AI：LLM 推理 · 可视化 · 报告组装</div>
    </div>
    <div class="skill-box">
      <strong>业绩跟踪<span class="todo">规划中</span></strong>
      <div class="desc">持仓业绩归因与复盘：Brinson 行业/个股 + 风格归因 → 跟踪误差/信息比率 → 事件佐证 → 调仓建议</div>
      <div class="tech">调用：业绩归因 · 风险追踪 ｜ AI：LLM 推理 · 异常检测 · 可视化</div>
    </div>
  </div>
</div>

<div class="flow"><span class="arrow">▼</span> <strong>Skill 编排调度</strong> · Multi-Agent 协作 · 结构化中间产物流转</div>

<!-- ===== 智能体协作层（六模块） ===== -->
<div class="layer layer-agent">
  <div class="layer-name">智能体协作层 · Tool Use · 按频率 / 资产类别 / 分析维度解耦</div>
  <div class="row">
    <div class="agent-box">
      <strong>行业公告<span class="todo">规划</span></strong>
      <div class="desc">公告采集（定期/分红/增减持/重大事项）→ 关键条款提取 → 持仓关联提醒</div>
      <div class="tech">NLP 事件提取 · LLM 摘要</div>
      <span class="caller s2">→ 行情资讯</span>
    </div>
    <div class="agent-box">
      <strong>新闻舆情<span class="todo">规划</span></strong>
      <div class="desc">财经新闻/舆情采集 → 情感分析 + 负面信号分类 → 持仓/候选关联预警</div>
      <div class="tech">NLP 情感 · 事件提取</div>
      <span class="caller s2">→ 行情资讯</span>
    </div>
    <div class="agent-box">
      <strong>市场研判<span class="done">已实现</span></strong>
      <div class="desc">2.1 板块定位 → 规模/结构/估值分位 → 宏观利率 → 配置准入判定</div>
      <div class="tech">LLM 综述 · 可视化</div>
      <span class="caller s3">→ 标的选股</span>
    </div>
    <div class="agent-box">
      <strong>标的筛选<span class="done">已实现</span></strong>
      <div class="desc">2.2 候选池筛选评分 → 深度验证（分红率/ROE 持续性/现金流覆盖/资本结构）</div>
      <div class="tech">规则计算 · 异常检测</div>
      <span class="caller s3">→ 标的选股</span>
    </div>
    <div class="agent-box">
      <strong>业绩归因<span class="todo">规划</span></strong>
      <div class="desc">组合收益拆解（Brinson 行业/个股 + 风格因子）→ 归因图 + 解读</div>
      <div class="tech">LLM 推理 · 可视化</div>
      <span class="caller s1">→ 业绩跟踪</span>
    </div>
    <div class="agent-box">
      <strong>风险追踪<span class="todo">规划</span></strong>
      <div class="desc">回撤/VaR/集中度/合规监控 → 阈值预警 + 压力测试</div>
      <div class="tech">异常检测 · 压力测试</div>
      <span class="caller s1">→ 业绩跟踪</span>
    </div>
  </div>
  <div class="collab-note"><strong>智能体间协作：</strong>市场研判 → 标的筛选（S2 传导闭环）· 行业公告 / 新闻舆情 → 业绩归因 / 风险追踪（事件佐证）· 同一标的多次调用结果缓存复用</div>
</div>

<div class="flow"><span class="arrow">▼</span> <strong>Tool Use</strong> · AI 能力调用 · LLM 推理 / RAG 检索 / NLP 分析 / OCR 解析</div>

<!-- ===== AI 能力引擎（不变） ===== -->
<div class="layer layer-ai">
  <div class="layer-name">AI 能力引擎 · 模型推理 · 语义检索 · 文档解析</div>
  <div class="ai-grid">
    <div class="ai-item">
      <div class="name">LLM 推理引擎</div>
      <span class="spec">GPT-4 / Claude<br>评分卡 · 报告 · 速评合成</span>
    </div>
    <div class="ai-item">
      <div class="name">RAG 知识库</div>
      <span class="spec">ChromaDB + bge-large-zh<br>研报 / 纪要 / 投决记录检索</span>
    </div>
    <div class="ai-item">
      <div class="name">NLP 舆情分析</div>
      <span class="spec">情感分析 · 事件提取<br>负面信号分类</span>
    </div>
    <div class="ai-item">
      <div class="name">OCR 文档解析</div>
      <span class="spec">TextIn xParse<br>财报 PDF → 结构化数据</span>
    </div>
    <div class="ai-item">
      <div class="name">数据异常检测</div>
      <span class="spec">Z-score / IQR 统计检测<br>多源交叉验证</span>
    </div>
    <div class="ai-item">
      <div class="name">可视化引擎</div>
      <span class="spec">Echarts / Plotly<br>曲线 / 热力图 / 归因图</span>
    </div>
  </div>
</div>

<div class="flow"><span class="arrow">▼</span> <strong>数据管道</strong> · westock CLI + data_service API · 清洗 / 标准化 / 入库 · 证据可追溯</div>

<!-- ===== 数据底座（data_service + westock 双轨） ===== -->
<div class="layer layer-data">
  <div class="layer-name">数据底座 · data_service（公司级）+ westock（市场级）· 多源交叉验证</div>
  <div class="ds-grid">
    <div class="ds-item"><div class="name">个股深度数据<span class="done">已实现</span></div><span class="spec">行情 · 财务 · 公告<br>证据追溯</span></div>
    <div class="ds-item"><div class="name">市场行情数据<span class="done">已实现</span></div><span class="spec">板块 · 指数 · 个股<br>实时行情</span></div>
    <div class="ds-item"><div class="name">宏观与资金<span class="done">已实现</span></div><span class="spec">SHIBOR · 国债收益率<br>资金成本</span></div>
    <div class="ds-item"><div class="name">分红与财务<span class="done">已实现</span></div><span class="spec">分红历史 · 三表<br>ROE/TTM 口径</span></div>
    <div class="ds-item"><div class="name">公告披露<span class="todo">规划</span></div><span class="spec">巨潮 · 交易所<br>公告 PDF</span></div>
    <div class="ds-item"><div class="name">新闻舆情<span class="todo">规划</span></div><span class="spec">财联社 · 东财<br>财经资讯</span></div>
    <div class="ds-item"><div class="name">研报与纪要<span class="todo">规划</span></div><span class="spec">卖方研报 · 投决纪要<br>标题 + 摘要</span></div>
    <div class="ds-item"><div class="name">全球宏观<span class="todo">规划</span></div><span class="spec">FRED · yfinance<br>美债 / 全球资产</span></div>
  </div>
</div>

</div>

<!-- ===== 右：人机交互（自上而下） ===== -->
<div class="rail rail-human">
  <div class="rail-title">人机交互<span class="sub">自上而下 · 环节人工审核</span></div>
  <div class="rail-body">
    <div class="rail-item"><strong>Skill 层</strong>报告结论 · 配置建议<br>人工审阅确认</div>
    <div class="rail-arrow">▼ 逐层下发</div>
    <div class="rail-item"><strong>协作层</strong>候选池 · 归因解读<br>预警复核</div>
    <div class="rail-arrow">▼</div>
    <div class="rail-item"><strong>AI 层</strong>LLM 输出 · 敏感结论<br>人工审核</div>
    <div class="rail-arrow">▼</div>
    <div class="rail-item"><strong>数据层</strong>数据入库确认<br>异常数据处置</div>
  </div>
</div>

</div>
