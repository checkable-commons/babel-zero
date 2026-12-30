"""Static bilingual HTML observatory builder + SHA-256 manifest generator.

Produces a single self-contained, zero-network, CSP-hardened `index.html`
suitable for both offline local viewing and direct GitHub Pages hosting.
"""
from __future__ import annotations

import datetime
import json
from pathlib import Path

from .runner import sha256_file


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <meta name="referrer" content="no-referrer" />
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; img-src 'self' data:; base-uri 'none'; form-action 'none'; object-src 'none';" />
  <title>Babel-Zero · Internet Timestamps Differential Observatory</title>
  <style>
    :root {
      --bg: #f7f6f2;
      --surface: #ffffff;
      --surface-muted: #f1efe9;
      --ink: #171715;
      --ink-secondary: #57544d;
      --ink-tertiary: #78746a;
      --border: #e4e1d8;
      --border-strong: #cfc9bc;
      --accent: #1e40af;
      --accent-soft: #eef2ff;
      --s1-fg: #b42318;
      --s1-bg: #fef3f2;
      --s1-bd: #fecdca;
      --s2-fg: #b54708;
      --s2-bg: #fffaeb;
      --s2-bd: #fedf89;
      --s4-fg: #3538cd;
      --s4-bg: #eef4ff;
      --s4-bd: #c7d7fe;
      --s5-fg: #067647;
      --s5-bg: #ecfdf3;
      --s5-bd: #abefc6;
      --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace;
      --sans: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
    }
    * { box-sizing: border-box; }
    html, body { margin: 0; padding: 0; background: var(--bg); color: var(--ink); font-family: var(--sans); line-height: 1.58; -webkit-font-smoothing: antialiased; }
    a { color: var(--accent); text-decoration: none; }
    a:hover { text-decoration: underline; }
    .wrap { max-width: 1240px; margin: 0 auto; padding: 28px 24px 72px; }

    /* Top Nav */
    .topbar { display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap; padding-bottom: 20px; border-bottom: 1px solid var(--border); }
    .brand { display: flex; align-items: baseline; gap: 10px; }
    .brand-name { font-size: 19px; font-weight: 700; letter-spacing: -0.02em; }
    .brand-tag { font-size: 12px; font-family: var(--mono); color: var(--ink-secondary); background: var(--surface-muted); border: 1px solid var(--border); padding: 2px 8px; border-radius: 999px; }
    .controls { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
    .pill-badge { font-size: 12px; padding: 4px 10px; border-radius: 999px; border: 1px solid var(--s5-bd); background: var(--s5-bg); color: var(--s5-fg); font-weight: 500; }
    .lang-switch { display: inline-flex; background: var(--surface-muted); border: 1px solid var(--border); border-radius: 8px; padding: 2px; }
    .lang-btn { border: 0; background: transparent; padding: 5px 11px; border-radius: 6px; font-size: 13px; cursor: pointer; color: var(--ink-secondary); font-weight: 500; }
    .lang-btn.active { background: var(--surface); color: var(--ink); box-shadow: 0 1px 2px rgba(0,0,0,0.06); }

    /* Hero */
    .hero { padding: 34px 0 26px; }
    .hero h1 { font-size: clamp(26px, 3.2vw, 38px); line-height: 1.18; letter-spacing: -0.025em; margin: 0 0 12px; max-width: 900px; }
    .hero p { font-size: 16px; color: var(--ink-secondary); max-width: 820px; margin: 0 0 18px; }
    .hero-meta { display: flex; gap: 18px; flex-wrap: wrap; font-size: 13px; color: var(--ink-tertiary); font-family: var(--mono); }

    /* KPI Strip */
    .kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 14px; margin: 8px 0 36px; }
    .kpi { background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 18px 20px; }
    .kpi-label { font-size: 12px; color: var(--ink-secondary); font-weight: 500; margin-bottom: 6px; }
    .kpi-val { font-size: 30px; font-weight: 700; letter-spacing: -0.03em; line-height: 1.1; }
    .kpi-sub { font-size: 12px; color: var(--ink-tertiary); margin-top: 6px; }
    .kpi.s1 .kpi-val { color: var(--s1-fg); }
    .kpi.s2 .kpi-val { color: var(--s2-fg); }

    /* Section Headings */
    .sec-head { display: flex; justify-content: space-between; align-items: baseline; gap: 12px; flex-wrap: wrap; margin: 40px 0 16px; }
    .sec-head h2 { font-size: 21px; letter-spacing: -0.02em; margin: 0; }
    .sec-sub { font-size: 14px; color: var(--ink-secondary); }

    /* Headline Cases */
    .cases-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
    @media (max-width: 960px) { .cases-grid { grid-template-columns: 1fr; } }
    .case-card { background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 20px 22px; display: flex; flex-direction: column; gap: 12px; transition: border-color .15s; }
    .case-card.featured { grid-column: 1 / -1; border-color: var(--s1-bd); background: linear-gradient(180deg, #fffdfd 0%, #ffffff 35%); }
    .case-card:hover { border-color: var(--border-strong); }
    .case-top { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
    .case-id { font-family: var(--mono); font-size: 12px; font-weight: 600; color: var(--ink-secondary); }
    .sev-chip { font-size: 11px; font-weight: 600; padding: 3px 9px; border-radius: 999px; border: 1px solid transparent; white-space: nowrap; }
    .sev-S1_BOUNDARY_CROSSING { color: var(--s1-fg); background: var(--s1-bg); border-color: var(--s1-bd); }
    .sev-S2_SILENT_INSTANT_SHIFT { color: var(--s2-fg); background: var(--s2-bg); border-color: var(--s2-bd); }
    .sev-S4_ACCEPT_REJECT_SPLIT { color: var(--s4-fg); background: var(--s4-bg); border-color: var(--s4-bd); }
    .sev-S5_AGREE { color: var(--s5-fg); background: var(--s5-bg); border-color: var(--s5-bd); }
    .case-title { font-size: 16px; font-weight: 650; line-height: 1.38; margin: 0; }
    .input-pill { display: flex; justify-content: space-between; align-items: center; gap: 10px; background: var(--surface-muted); border: 1px solid var(--border); border-radius: 8px; padding: 8px 12px; font-family: var(--mono); font-size: 13px; overflow-x: auto; }
    .input-pill code { white-space: nowrap; }
    .copy-mini { border: 1px solid var(--border-strong); background: var(--surface); color: var(--ink-secondary); font-size: 11px; padding: 2px 8px; border-radius: 6px; cursor: pointer; flex-shrink: 0; white-space: nowrap; }
    .copy-mini:hover { color: var(--ink); border-color: var(--ink); }
    .case-desc { font-size: 13.5px; color: var(--ink-secondary); margin: 0; }
    .splits { display: flex; flex-direction: column; gap: 7px; border-top: 1px solid var(--border); padding-top: 10px; }
    .split-row { display: flex; justify-content: space-between; align-items: baseline; gap: 14px; font-size: 12.5px; }
    .split-eng { color: var(--ink-secondary); min-width: 0; }
    .split-val { font-family: var(--mono); font-size: 12px; font-weight: 600; color: var(--ink); text-align: right; white-space: nowrap; flex-shrink: 0; }
    .case-foot { display: flex; justify-content: space-between; align-items: center; gap: 12px; margin-top: auto; padding-top: 10px; border-top: 1px dashed var(--border); font-size: 12px; color: var(--ink-tertiary); }
    .btn-link { border: 0; background: transparent; color: var(--accent); font-size: 12.5px; font-weight: 600; cursor: pointer; padding: 2px 0; white-space: nowrap; flex-shrink: 0; }
    .btn-link:hover { text-decoration: underline; }

    /* Filters & Matrix */
    .toolbar { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; margin-bottom: 14px; background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 12px 14px; }
    .search-box { flex: 1 1 240px; border: 1px solid var(--border-strong); border-radius: 8px; padding: 7px 11px; font-size: 13.5px; background: var(--bg); color: var(--ink); }
    .filter-pills { display: flex; gap: 6px; flex-wrap: wrap; }
    .fpill { border: 1px solid var(--border); background: var(--surface-muted); color: var(--ink-secondary); border-radius: 999px; padding: 5px 11px; font-size: 12px; font-weight: 500; cursor: pointer; }
    .fpill.active { background: var(--ink); color: #fff; border-color: var(--ink); }
    .select-cat { border: 1px solid var(--border-strong); border-radius: 8px; padding: 6px 10px; font-size: 12.5px; background: var(--surface); color: var(--ink); }

    .matrix-wrap { background: var(--surface); border: 1px solid var(--border); border-radius: 14px; overflow: hidden; }
    .table-scroll { overflow-x: auto; }
    table { width: 100%; border-collapse: collapse; font-size: 13px; }
    th, td { text-align: left; padding: 9px 11px; border-bottom: 1px solid var(--border); vertical-align: middle; }
    th { background: var(--surface-muted); font-size: 11.5px; font-weight: 600; color: var(--ink-secondary); white-space: nowrap; position: sticky; top: 0; }
    tr.vrow { cursor: pointer; transition: background .1s; }
    tr.vrow:hover { background: #f9f8f4; }
    tr.vrow.selected { background: var(--accent-soft); }
    .mono { font-family: var(--mono); font-size: 12px; }
    .input-cell { font-family: var(--mono); font-size: 12px; max-width: 280px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .dots { display: flex; gap: 3px; flex-wrap: nowrap; }
    .dot { width: 18px; height: 18px; border-radius: 4px; font-size: 10px; font-family: var(--mono); font-weight: 700; display: inline-flex; align-items: center; justify-content: center; border: 1px solid transparent; }
    .dot-err { background: #f3f2ee; color: #9c988e; border-color: #e4e1d8; }
    .dot-c0 { background: #dcfce7; color: #166534; border-color: #86efac; }
    .dot-c1 { background: #fee2e2; color: #991b1b; border-color: #fca5a5; }
    .dot-c2 { background: #fef3c7; color: #92400e; border-color: #fcd34d; }
    .dot-c3 { background: #dbeafe; color: #1e40af; border-color: #93c5fd; }
    .dot-c4 { background: #f3e8ff; color: #6b21a8; border-color: #d8b4fe; }
    .dot-fl { background: #e0f2fe; color: #075985; border-color: #7dd3fc; }

    /* Inspector Panel */
    .inspector { margin-top: 18px; background: var(--surface); border: 1px solid var(--border-strong); border-radius: 14px; padding: 22px 24px; }
    .insp-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 14px; flex-wrap: wrap; border-bottom: 1px solid var(--border); padding-bottom: 14px; margin-bottom: 16px; }
    .insp-title { font-size: 18px; font-weight: 700; margin: 4px 0; }
    .quote-box { background: var(--surface-muted); border-left: 3px solid var(--ink); padding: 10px 14px; border-radius: 0 8px 8px 0; font-size: 13px; color: var(--ink-secondary); margin: 12px 0 16px; }
    .repro-bar { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; background: #191918; color: #f5f5f2; padding: 10px 14px; border-radius: 10px; font-family: var(--mono); font-size: 12.5px; margin-bottom: 16px; overflow-x: auto; }
    .repro-bar button { margin-left: auto; background: #31312e; color: #fff; border: 1px solid #4a4a45; padding: 4px 10px; border-radius: 6px; cursor: pointer; font-size: 12px; }
    .repro-bar button:hover { background: #444440; }

    /* Exploration & Footer */
    .panel { background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 20px 22px; margin-top: 16px; }
    .btn-row { display: flex; gap: 10px; flex-wrap: wrap; margin-top: 12px; }
    .btn-sec { border: 1px solid var(--border-strong); background: var(--surface); color: var(--ink); padding: 7px 14px; border-radius: 8px; font-size: 13px; font-weight: 500; cursor: pointer; }
    .btn-sec:hover { background: var(--surface-muted); }
    .legend { display: flex; gap: 12px; flex-wrap: wrap; font-size: 12px; color: var(--ink-secondary); margin: 8px 0 12px; align-items: center; }
    .legend-item { display: inline-flex; align-items: center; gap: 5px; }
    .footer { margin-top: 48px; padding-top: 20px; border-top: 1px solid var(--border); font-size: 12.5px; color: var(--ink-tertiary); display: flex; justify-content: space-between; flex-wrap: wrap; gap: 12px; }
  </style>
</head>
<body>
<div class="wrap">
  <header class="topbar">
    <div class="brand">
      <span class="brand-name">Babel-Zero</span>
      <span class="brand-tag">SLICE 001 · RFC 3339 / RFC 9557 / ISO 8601</span>
    </div>
    <div class="controls">
      <span class="pill-badge" id="safetyBadge"></span>
      <div class="lang-switch" role="group" aria-label="Language">
        <button class="lang-btn active" id="btnZh" data-lang="zh">中文</button>
        <button class="lang-btn" id="btnEn" data-lang="en">English</button>
      </div>
    </div>
  </header>

  <section class="hero">
    <h1 id="heroTitle"></h1>
    <p id="heroSub"></p>
    <div class="hero-meta" id="heroMeta"></div>
  </section>

  <section class="kpis" id="kpiStrip"></section>

  <div class="sec-head">
    <h2 id="casesTitle"></h2>
    <span class="sec-sub" id="casesSub"></span>
  </div>
  <section class="cases-grid" id="casesGrid"></section>

  <div class="sec-head">
    <h2 id="matrixTitle"></h2>
    <span class="sec-sub" id="matrixSub"></span>
  </div>
  <div class="toolbar">
    <input class="search-box" id="searchInput" type="search" placeholder="" />
    <div class="filter-pills" id="sevPills"></div>
    <select class="select-cat" id="catSelect"></select>
  </div>
  <div class="legend" id="matrixLegend"></div>
  <div class="matrix-wrap">
    <div class="table-scroll">
      <table>
        <thead id="matrixHead"></thead>
        <tbody id="matrixBody"></tbody>
      </table>
    </div>
  </div>
  <section class="inspector" id="inspectorPanel"></section>

  <div class="sec-head">
    <h2 id="exploreTitle"></h2>
    <span class="sec-sub" id="exploreSub"></span>
  </div>
  <div class="matrix-wrap">
    <div class="table-scroll">
      <table>
        <thead id="exploreHead"></thead>
        <tbody id="exploreBody"></tbody>
      </table>
    </div>
  </div>

  <div class="sec-head">
    <h2 id="enginesTitle"></h2>
    <span class="sec-sub" id="enginesSub"></span>
  </div>
  <div class="matrix-wrap">
    <div class="table-scroll">
      <table>
        <thead id="enginesHead"></thead>
        <tbody id="enginesBody"></tbody>
      </table>
    </div>
  </div>

  <section class="panel" id="reproPanel"></section>

  <footer class="footer" id="pageFooter"></footer>
</div>

<script id="babelData" type="application/json">__EMBEDDED_DATA__</script>
<script src="app.js" defer></script>
</body>
</html>
"""

APP_JS = r"""
const DATA = JSON.parse(document.getElementById('babelData').textContent);
let LANG = 'zh';
let SELECTED_SEV = 'ALL';
let SELECTED_ROW_ID = 'TS-004';

const I18N = {
  zh: {
    safetyBadge: (sg) => `Option-B 保守安全门禁 · 隔离 ${sg.quarantined_count} · 零漏洞公开`,
    heroTitle: '同一个合法时间字符串，15 个真实主流软件给出不同的年份、日期与时刻。',
    heroSub: 'Babel-Zero 把国际互联网时间标准（RFC 3339、2024 年新版 RFC 9557、ISO 8601、ECMA-262）拆解为可执行的对照测试集，直接喂给 Python、SQLite、Node.js、.NET 11、Rust 的真实生产解析器。不用信 AI 嘴说——每一条分歧都可以离线一键复现。',
    kpiEngines: '实测真实生产解析器',
    kpiEnginesSub: '覆盖 Python / C(SQLite) / JS(V8) / .NET 11 / Rust 五大生态',
    kpiS1: '跨日 / 跨年 / 幽灵日期分裂 (S1)',
    kpiS1Sub: '同一字符串被真实软件判到不同日期或年份',
    kpiS2: '静默时刻偏移 (S2)',
    kpiS2Sub: '多家软件都返回成功，但 UTC 时刻互不相同',
    kpiNorthStar: '外部已确认真实修正数（北极星）',
    kpiNorthStarSub: '未获上游开源项目或标准组织公开采纳前，诚实标 0',
    casesTitle: (n) => `${n} 个一秒复现的真实世界裂缝`,
    casesSub: '零黑话人话解读 · 点击任意卡片可在下方展开全部 15 个引擎的逐行原始输出',
    matrixTitle: (n, e) => `完整实测差分矩阵（${n} 条规范条款 × ${e} 个真实引擎）`,
    matrixSub: '点任意一行查看全部 15 个引擎的精确纳秒时刻、原文报价与复现命令',
    searchPlaceholder: '搜索编号（如 TS-004）、输入字符串、条款或关键词...',
    allCat: '全部分类',
    sevLabels: {
      ALL: '全部',
      S1_BOUNDARY_CROSSING: 'S1 跨日/跨年',
      S2_SILENT_INSTANT_SHIFT: 'S2 静默时差',
      S4_ACCEPT_REJECT_SPLIT: 'S4 接受/拒绝分裂',
      S5_AGREE: 'S5 达成共识'
    },
    legendHtml: '<span class="legend-item"><span class="dot dot-c0">A</span> 多数一致时刻</span><span class="legend-item"><span class="dot dot-c1">B</span> 不同时刻 #2（如跨年进位）</span><span class="legend-item"><span class="dot dot-c2">C</span> 不同时刻 #3</span><span class="legend-item"><span class="dot dot-c3">D</span> 不同时刻 #4</span><span class="legend-item"><span class="dot dot-fl">F</span> 无时区浮动时间</span><span class="legend-item"><span class="dot dot-err">×</span> 报错拒绝</span>',
    inspectBtn: '展开 15 引擎详情 →',
    copyBtn: '复制',
    copiedBtn: '已复制',
    exploreTitle: '自动变异探索与最小反例聚类',
    exploreSub: (e) => `确定性探针共测试 ${e.total_probes} 个边界变体，自动去重并压缩出 ${e.unique_divergence_clusters} 个最短最小反例集群`,
    enginesTitle: '参与实测的 15 个真实生产引擎与精确版本',
    enginesSub: '全部在本机真实执行，非模拟、非 AI 推断',
    reproTitle: '离线验证与数据导出（不依赖本网页或任何 AI）',
    reproDesc: '任意装有 Python 3.10+ 的电脑都可离线核验本份快照与 Option-B 安全门禁；安装了对应语言环境后，一条命令即可重跑全部 15 个真实解析器。',
    dlJson: '下载完整实测 JSON (results.json)',
    dlJsonl: '下载 CI 测试集 JSONL (vectors.jsonl)',
    dlClauses: '下载规范条款表 (clauses.json)',
    colsMatrix: ['编号', '输入字符串', '等级', '接受 / 拒绝', '最大时刻差', '15 引擎即时色块（A/B/C 表示不同时刻）'],
    colsExplore: ['等级', '最短反例输入', '字节长', '同类样本数', '接受 / 拒绝', '最大时刻差', '跨日期集合'],
    colsEngines: ['引擎 ID', '生态', '真实版本', '调用 API', '声称遵循标准', '批跑耗时'],
    inspClause: '规范原文锚点',
    inspHex: 'UTF-8 字节十六进制',
    inspCols: ['引擎', '生态 / 版本', '判定', '归一化 UTC 时刻', '与主集群差值', '原生输出 / 报错原文'],
    footerLeft: 'Babel-Zero · 开源公共品实验（Slice 001: Internet Timestamps）· 零服务端、零追踪脚本',
    footerRight: '本页仅用于标准一致性实测与研究，严格遵守 Option-B 保守披露红线。'
  },
  en: {
    safetyBadge: (sg) => `Option-B Conservative Gate · ${sg.quarantined_count} Quarantined · 0 Exploits Published`,
    heroTitle: 'One valid timestamp string. 15 real production parsers. Different years, dates, and instants.',
    heroSub: 'Babel-Zero compiles natural-language Internet timestamp standards (RFC 3339, RFC 9557 / IXDTF, ISO 8601-1, ECMA-262) into an executable differential matrix run directly against real Python, SQLite, Node.js V8, .NET 11, and Rust libraries. Zero AI adjudication — every row reproduces offline in seconds.',
    kpiEngines: 'Real Production Engines',
    kpiEnginesSub: 'Python, C (SQLite), JS (V8), .NET 11, and Rust ecosystems',
    kpiS1: 'Calendar / Year Splits (S1)',
    kpiS1Sub: 'Same input placed on different calendar days or years',
    kpiS2: 'Silent Instant Shifts (S2)',
    kpiS2Sub: 'Multiple engines return OK with different UTC instants',
    kpiNorthStar: 'External Confirmed Fixes (North Star)',
    kpiNorthStarSub: 'Honest baseline until upstream code/doc/RFC fix is merged',
    casesTitle: (n) => `${n} One-Second Reproducible Fault Lines`,
    casesSub: 'Plain-language impact paired with exact raw engine outputs · Click any card to inspect all 15 engines below',
    matrixTitle: (n, e) => `Full Differential Matrix (${n} Clause-Anchored Vectors × ${e} Real Engines)`,
    matrixSub: 'Click any row to inspect exact nanosecond instants, verbatim RFC quotes, and 1-line repro commands',
    searchPlaceholder: 'Search by ID (e.g. TS-004), input string, clause, or keyword...',
    allCat: 'All categories',
    sevLabels: {
      ALL: 'All',
      S1_BOUNDARY_CROSSING: 'S1 Calendar Split',
      S2_SILENT_INSTANT_SHIFT: 'S2 Instant Shift',
      S4_ACCEPT_REJECT_SPLIT: 'S4 Accept/Reject',
      S5_AGREE: 'S5 Consensus'
    },
    legendHtml: '<span class="legend-item"><span class="dot dot-c0">A</span> Primary instant cluster</span><span class="legend-item"><span class="dot dot-c1">B</span> Divergent instant #2</span><span class="legend-item"><span class="dot dot-c2">C</span> Divergent instant #3</span><span class="legend-item"><span class="dot dot-c3">D</span> Divergent instant #4</span><span class="legend-item"><span class="dot dot-fl">F</span> Floating / naive</span><span class="legend-item"><span class="dot dot-err">×</span> Rejected (Error)</span>',
    inspectBtn: 'Inspect all 15 engines →',
    copyBtn: 'Copy',
    copiedBtn: 'Copied',
    exploreTitle: 'Deterministic Mutation Explorer & Delta-Minimized Cliffs',
    exploreSub: (e) => `${e.total_probes} deterministic boundary probes collapsed into ${e.unique_divergence_clusters} minimal counterexample clusters`,
    enginesTitle: '15 Executed Production Engines & Exact Versions',
    enginesSub: 'Every verdict comes from live local execution — zero mocks, zero AI judgment',
    reproTitle: 'Offline Verification & Machine-Readable Exports',
    reproDesc: 'Verify dataset integrity and the Option-B safety gate completely offline with Python 3.10+, or re-execute all 15 real runtimes locally.',
    dlJson: 'Download Full Results (results.json)',
    dlJsonl: 'Download CI Vectors (vectors.jsonl)',
    dlClauses: 'Download Normative Clauses (clauses.json)',
    colsMatrix: ['ID', 'Input String', 'Severity', 'OK / ERR', 'Max Spread', '15-Engine Instant Fingerprint (A/B/C = distinct instants)'],
    colsExplore: ['Severity', 'Minimal Counterexample', 'Len', 'Cluster', 'OK / ERR', 'Max Spread', 'Distinct UTC Dates'],
    colsEngines: ['Engine ID', 'Ecosystem', 'Exact Version', 'API', 'Claimed Specs', 'Batch Time'],
    inspClause: 'Normative Clause Anchor',
    inspHex: 'UTF-8 Hex Bytes',
    inspCols: ['Engine', 'Ecosystem / Version', 'Status', 'Normalized UTC Instant', 'Delta vs Primary', 'Native Raw Output / Error'],
    footerLeft: 'Babel-Zero · Open Public-Good Experiment (Slice 001: Internet Timestamps) · Zero Backend, Zero Tracking',
    footerRight: 'Specification conformance research only; strictly governed by Option-B Conservative Disclosure Policy.'
  }
};

function esc(s) {
  return String(s ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

function displayInput(s) {
  return s.replace(/\n/g, '\\n').replace(/\t/g, '\\t');
}

function copyText(text, btn) {
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(() => {
      const old = btn.textContent;
      btn.textContent = I18N[LANG].copiedBtn;
      setTimeout(() => { btn.textContent = old; }, 1100);
    });
  }
}

function downloadBlob(filename, content, mime) {
  const blob = new Blob([content], { type: mime });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

function instantClustersForRow(row) {
  const counts = {};
  for (const eid of Object.keys(row.results)) {
    const r = row.results[eid];
    if (r.status === 'ok' && r.epoch_ns !== null) {
      counts[r.epoch_ns] = (counts[r.epoch_ns] || 0) + 1;
    }
  }
  const ordered = Object.keys(counts).sort((a, b) => counts[b] - counts[a] || (BigInt(a) < BigInt(b) ? -1 : 1));
  const map = {};
  ordered.forEach((ns, i) => { map[ns] = i; });
  return { ordered, map, primaryNs: ordered.length ? BigInt(ordered[0]) : null };
}

function formatBigDelta(deltaNs) {
  if (deltaNs === 0n) return '0 ns';
  const sign = deltaNs > 0n ? '+' : '-';
  const a = deltaNs < 0n ? -deltaNs : deltaNs;
  if (a < 1000n) return `${sign}${a} ns`;
  if (a < 1000000n) return `${sign}${(Number(a)/1000).toFixed(3)} µs`;
  if (a < 1000000000n) return `${sign}${(Number(a)/1e6).toFixed(6)} ms`;
  const sec = Number(a) / 1e9;
  if (sec < 60) return `${sign}${sec.toFixed(6)} s`;
  if (sec < 3600) return `${sign}${(sec/60).toFixed(2)} min`;
  return `${sign}${(sec/3600).toFixed(2)} h`;
}

function renderAll() {
  const t = I18N[LANG];
  const res = DATA.results;
  const sevCounts = res.summary.severity_counts;

  document.documentElement.lang = LANG === 'zh' ? 'zh-CN' : 'en';
  document.getElementById('btnZh').classList.toggle('active', LANG === 'zh');
  document.getElementById('btnEn').classList.toggle('active', LANG === 'en');
  document.getElementById('safetyBadge').textContent = t.safetyBadge(res.safety_gate);
  document.getElementById('heroTitle').textContent = t.heroTitle;
  document.getElementById('heroSub').textContent = t.heroSub;
  document.getElementById('heroMeta').innerHTML = `
    <span>SNAPSHOT: ${esc(res.generated_at_utc)}</span>
    <span>HOST TZ: UTC${res.host_context.host_utc_offset_seconds >= 0 ? '+' : ''}${res.host_context.host_utc_offset_seconds/3600}:00</span>
    <span>PROBES: ${res.summary.vector_count} CLAUSE + ${DATA.exploration.total_probes} MUTATION</span>
  `;

  document.getElementById('kpiStrip').innerHTML = `
    <div class="kpi"><div class="kpi-label">${t.kpiEngines}</div><div class="kpi-val">${res.summary.engine_count}</div><div class="kpi-sub">${t.kpiEnginesSub}</div></div>
    <div class="kpi s1"><div class="kpi-label">${t.kpiS1}</div><div class="kpi-val">${sevCounts.S1_BOUNDARY_CROSSING || 0}</div><div class="kpi-sub">${t.kpiS1Sub}</div></div>
    <div class="kpi s2"><div class="kpi-label">${t.kpiS2}</div><div class="kpi-val">${sevCounts.S2_SILENT_INSTANT_SHIFT || 0}</div><div class="kpi-sub">${t.kpiS2Sub}</div></div>
    <div class="kpi"><div class="kpi-label">${t.kpiNorthStar}</div><div class="kpi-val">${res.north_star.external_confirmed_fixes}</div><div class="kpi-sub">${t.kpiNorthStarSub}</div></div>
  `;

  // Headline Cases
  document.getElementById('casesTitle').textContent = t.casesTitle(DATA.cases.cases.length);
  document.getElementById('casesSub').textContent = t.casesSub;
  document.getElementById('casesGrid').innerHTML = DATA.cases.cases.map((c, idx) => {
    const splitsHtml = c.splits.map(sp => `
      <div class="split-row">
        <span class="split-eng">${esc(LANG === 'zh' ? sp.group_zh : sp.group_en)}</span>
        <span class="split-val">${esc(sp.verdict)}</span>
      </div>
    `).join('');
    return `
      <article class="case-card ${idx === 0 ? 'featured' : ''}">
        <div class="case-top">
          <span class="case-id">${esc(c.case_id)} · ${esc(c.vector_id)}</span>
          <span class="sev-chip sev-${esc(c.severity)}">${esc(t.sevLabels[c.severity] || c.severity)}</span>
        </div>
        <h3 class="case-title">${esc(LANG === 'zh' ? c.title_zh : c.title_en)}</h3>
        <div class="input-pill">
          <code>${esc(displayInput(c.minimal_input))}</code>
          <button class="copy-mini" data-copy-case="${esc(c.case_id)}">${t.copyBtn}</button>
        </div>
        <p class="case-desc">${esc(LANG === 'zh' ? c.plain_zh : c.plain_en)}</p>
        <div class="splits">${splitsHtml}</div>
        <div class="case-foot">
          <span>${esc(c.clause_ref)}</span>
          <button class="btn-link" data-jump-vid="${esc(c.vector_id)}">${t.inspectBtn}</button>
        </div>
      </article>
    `;
  }).join('');

  // Matrix controls
  document.getElementById('matrixTitle').textContent = t.matrixTitle(res.rows.length, res.summary.engine_count);
  document.getElementById('matrixSub').textContent = t.matrixSub;
  document.getElementById('searchInput').placeholder = t.searchPlaceholder;
  document.getElementById('matrixLegend').innerHTML = t.legendHtml;

  const sevs = ['ALL', 'S1_BOUNDARY_CROSSING', 'S2_SILENT_INSTANT_SHIFT', 'S4_ACCEPT_REJECT_SPLIT', 'S5_AGREE'];
  document.getElementById('sevPills').innerHTML = sevs.map(sv => {
    const cnt = sv === 'ALL' ? res.rows.length : (sevCounts[sv] || 0);
    return `<button class="fpill ${SELECTED_SEV === sv ? 'active' : ''}" data-sev="${sv}">${esc(t.sevLabels[sv])} (${cnt})</button>`;
  }).join('');

  const catSel = document.getElementById('catSelect');
  const prevCat = catSel.value || 'ALL';
  const cats = Array.from(new Set(res.rows.map(r => r.category)));
  catSel.innerHTML = `<option value="ALL">${t.allCat}</option>` + cats.map(c => `<option value="${esc(c)}">${esc(c)}</option>`).join('');
  catSel.value = cats.includes(prevCat) ? prevCat : 'ALL';

  document.getElementById('matrixHead').innerHTML = '<tr>' + t.colsMatrix.map(h => `<th>${esc(h)}</th>`).join('') + '</tr>';
  renderMatrix();
  renderInspector();

  // Exploration
  document.getElementById('exploreTitle').textContent = t.exploreTitle;
  document.getElementById('exploreSub').textContent = t.exploreSub(DATA.exploration);
  document.getElementById('exploreHead').innerHTML = '<tr>' + t.colsExplore.map(h => `<th>${esc(h)}</th>`).join('') + '</tr>';
  document.getElementById('exploreBody').innerHTML = DATA.exploration.clusters.slice(0, 24).map(cl => `
    <tr>
      <td><span class="sev-chip sev-${esc(cl.severity)}">${esc(t.sevLabels[cl.severity] || cl.severity)}</span></td>
      <td class="mono">${esc(displayInput(cl.minimal_input))}</td>
      <td class="mono">${cl.minimal_length} B</td>
      <td class="mono">${cl.cluster_size}</td>
      <td class="mono">${cl.ok_count} / ${cl.err_count}</td>
      <td class="mono">${esc(cl.max_delta_human)}</td>
      <td class="mono">${esc((cl.distinct_utc_ymds || []).join(', ') || '—')}</td>
    </tr>
  `).join('');

  // Engines table
  document.getElementById('enginesTitle').textContent = t.enginesTitle;
  document.getElementById('enginesSub').textContent = t.enginesSub;
  document.getElementById('enginesHead').innerHTML = '<tr>' + t.colsEngines.map(h => `<th>${esc(h)}</th>`).join('') + '</tr>';
  document.getElementById('enginesBody').innerHTML = res.engines.map(e => `
    <tr>
      <td class="mono"><strong>${esc(e.engine_id)}</strong></td>
      <td>${esc(e.ecosystem)}</td>
      <td class="mono">${esc(e.version)}</td>
      <td class="mono">${esc(e.api)}</td>
      <td class="mono">${esc((e.claimed_specs || []).join(', '))}</td>
      <td class="mono">${res.engine_batch_ms[e.engine_id]} ms</td>
    </tr>
  `).join('');

  // Repro & Exports
  document.getElementById('reproPanel').innerHTML = `
    <h3 style="margin:0 0 8px;font-size:17px;">${t.reproTitle}</h3>
    <p style="margin:0 0 12px;font-size:14px;color:var(--ink-secondary);">${t.reproDesc}</p>
    <div class="repro-bar">
      <span>python -B babel.py verify && python -B -m unittest discover -s tests -v && python -B babel.py run</span>
      <button data-copy-static="verify-cmd">${t.copyBtn}</button>
    </div>
    <div class="btn-row">
      <button class="btn-sec" data-export="results">${t.dlJson}</button>
      <button class="btn-sec" data-export="jsonl">${t.dlJsonl}</button>
      <button class="btn-sec" data-export="clauses">${t.dlClauses}</button>
    </div>
  `;

  document.getElementById('pageFooter').innerHTML = `<span>${t.footerLeft}</span><span>${t.footerRight}</span>`;
}

function setLang(l) { LANG = l; renderAll(); }
function setSev(sv) { SELECTED_SEV = sv; renderAll(); }
function jumpToVector(vid) {
  SELECTED_SEV = 'ALL';
  document.getElementById('searchInput').value = '';
  document.getElementById('catSelect').value = 'ALL';
  SELECTED_ROW_ID = vid;
  renderAll();
  document.getElementById('inspectorPanel').scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function renderMatrix() {
  const t = I18N[LANG];
  const q = (document.getElementById('searchInput').value || '').trim().toLowerCase();
  const cat = document.getElementById('catSelect').value || 'ALL';
  const eids = DATA.results.engines.map(e => e.engine_id);
  const letters = ['A', 'B', 'C', 'D', 'E', 'F'];

  const filtered = DATA.results.rows.filter(r => {
    if (SELECTED_SEV !== 'ALL' && r.classification.severity !== SELECTED_SEV) return false;
    if (cat !== 'ALL' && r.category !== cat) return false;
    if (q) {
      const hay = `${r.id} ${r.input} ${r.clause_id} ${r.title_zh} ${r.title_en} ${r.category}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  document.getElementById('matrixBody').innerHTML = filtered.map(r => {
    const c = r.classification;
    const cl = instantClustersForRow(r);
    const dots = eids.map(eid => {
      const out = r.results[eid];
      if (out.status !== 'ok') return `<span class="dot dot-err" title="${esc(eid)}: ERR">×</span>`;
      if (out.epoch_ns === null) return `<span class="dot dot-fl" title="${esc(eid)}: floating">F</span>`;
      const ci = cl.map[out.epoch_ns] ?? 0;
      const cls = `dot-c${Math.min(ci, 4)}`;
      return `<span class="dot ${cls}" title="${esc(eid)}: ${esc(out.utc_iso)}">${letters[Math.min(ci, 5)]}</span>`;
    }).join('');
    return `
      <tr class="vrow ${r.id === SELECTED_ROW_ID ? 'selected' : ''}" data-select-row="${esc(r.id)}">
        <td class="mono"><strong>${esc(r.id)}</strong></td>
        <td class="input-cell" title="${esc(displayInput(r.input))}">${esc(displayInput(r.input))}</td>
        <td><span class="sev-chip sev-${esc(c.severity)}">${esc(t.sevLabels[c.severity] || c.severity)}</span></td>
        <td class="mono">${c.ok_count} / ${c.err_count}</td>
        <td class="mono">${esc(c.max_delta_human)}</td>
        <td><div class="dots">${dots}</div></td>
      </tr>
    `;
  }).join('');
}

function selectRow(vid) {
  SELECTED_ROW_ID = vid;
  renderMatrix();
  renderInspector();
}

function renderInspector() {
  const t = I18N[LANG];
  const row = DATA.results.rows.find(r => r.id === SELECTED_ROW_ID) || DATA.results.rows[0];
  const clause = DATA.clauses.clauses.find(c => c.clause_id === row.clause_id);
  const cl = instantClustersForRow(row);
  const engMap = Object.fromEntries(DATA.results.engines.map(e => [e.engine_id, e]));

  const rowsHtml = DATA.results.engines.map(eng => {
    const out = row.results[eng.engine_id];
    let deltaCell = '—';
    let badge = `<span class="sev-chip" style="background:#f3f2ee;color:#78746a;border-color:#e4e1d8;">ERR</span>`;
    if (out.status === 'ok') {
      if (out.epoch_ns !== null && cl.primaryNs !== null) {
        const diff = BigInt(out.epoch_ns) - cl.primaryNs;
        deltaCell = formatBigDelta(diff);
        const ci = cl.map[out.epoch_ns] ?? 0;
        const style = ci === 0
          ? 'background:#dcfce7;color:#166534;border-color:#86efac;'
          : 'background:#fef3f2;color:#b42318;border-color:#fecdca;';
        badge = `<span class="sev-chip" style="${style}">OK #${ci + 1}</span>`;
      } else {
        badge = `<span class="sev-chip" style="background:#e0f2fe;color:#075985;border-color:#7dd3fc;">OK (Floating)</span>`;
      }
    }
    return `
      <tr>
        <td class="mono"><strong>${esc(eng.engine_id)}</strong></td>
        <td style="font-size:12px;color:var(--ink-secondary);">${esc(eng.ecosystem)} · ${esc(eng.version)}</td>
        <td>${badge}</td>
        <td class="mono">${esc(out.utc_iso || (out.status === 'ok' ? 'Floating (no UTC)' : '—'))}</td>
        <td class="mono">${esc(deltaCell)}</td>
        <td class="mono" style="max-width:360px;word-break:break-word;">${esc(out.status === 'ok' ? out.raw : out.error)}</td>
      </tr>
    `;
  }).join('');

  const cmd = `python -B babel.py inspect ${row.id}`;
  document.getElementById('inspectorPanel').innerHTML = `
    <div class="insp-head">
      <div>
        <div class="mono" style="color:var(--ink-secondary);">${esc(row.id)} · ${esc(row.category)} · ${esc(row.clause_id)}</div>
        <div class="insp-title">${esc(LANG === 'zh' ? row.title_zh : row.title_en)}</div>
        <div style="font-size:14px;color:var(--ink-secondary);">${esc(LANG === 'zh' ? row.why_zh : row.why_en)}</div>
      </div>
      <span class="sev-chip sev-${esc(row.classification.severity)}">${esc(t.sevLabels[row.classification.severity])}</span>
    </div>
    <div class="input-pill" style="margin-bottom:10px;">
      <span><strong>INPUT:</strong> <code>${esc(displayInput(row.input))}</code> &nbsp; <span style="color:var(--ink-tertiary);font-size:11.5px;">${t.inspHex}: ${esc(row.input_hex)}</span></span>
      <button class="copy-mini" data-copy-row="${esc(row.id)}">${t.copyBtn}</button>
    </div>
    ${clause ? `<div class="quote-box"><strong>${t.inspClause} (${esc(clause.spec)} ${esc(clause.section)}):</strong> ${esc(LANG === 'zh' ? clause.title_zh : clause.title)}<br/><span class="mono" style="font-size:12px;">“${esc(clause.normative_quote)}”</span></div>` : ''}
    <div class="repro-bar">
      <span>${esc(cmd)}</span>
      <button data-copy-cmd="${esc(row.id)}">${t.copyBtn}</button>
    </div>
    <div class="table-scroll">
      <table>
        <thead><tr>${t.inspCols.map(c => `<th>${esc(c)}</th>`).join('')}</tr></thead>
        <tbody>${rowsHtml}</tbody>
      </table>
    </div>
  `;
}

function exportResultsJson() {
  downloadBlob('babel-zero-results.json', JSON.stringify(DATA.results, null, 2), 'application/json');
}
function exportVectorsJsonl() {
  const lines = DATA.results.rows.map(r => JSON.stringify({
    id: r.id, category: r.category, clause_id: r.clause_id, input: r.input,
    expected: r.expected, severity: r.classification.severity,
    max_delta_ns: r.classification.max_delta_ns, distinct_utc_ymds: r.classification.distinct_utc_ymds
  })).join('\n') + '\n';
  downloadBlob('babel-zero-vectors.jsonl', lines, 'application/x-ndjson');
}
function exportClausesJson() {
  downloadBlob('babel-zero-clauses.json', JSON.stringify(DATA.clauses, null, 2), 'application/json');
}

document.getElementById('searchInput').addEventListener('input', renderMatrix);
document.getElementById('catSelect').addEventListener('change', renderMatrix);
document.addEventListener('click', (ev) => {
  const target = ev.target.closest('[data-lang],[data-sev],[data-jump-vid],[data-select-row],[data-copy-case],[data-copy-row],[data-copy-cmd],[data-copy-static],[data-export]');
  if (!target) return;
  if (target.dataset.lang) { setLang(target.dataset.lang); return; }
  if (target.dataset.sev) { setSev(target.dataset.sev); return; }
  if (target.dataset.jumpVid) { jumpToVector(target.dataset.jumpVid); return; }
  if (target.dataset.selectRow) { selectRow(target.dataset.selectRow); return; }
  if (target.dataset.copyCase) {
    const c = DATA.cases.cases.find(x => x.case_id === target.dataset.copyCase);
    if (c) copyText(c.minimal_input, target);
    return;
  }
  if (target.dataset.copyRow) {
    const r = DATA.results.rows.find(x => x.id === target.dataset.copyRow);
    if (r) copyText(r.input, target);
    return;
  }
  if (target.dataset.copyCmd) {
    copyText(`python -B babel.py inspect ${target.dataset.copyCmd}`, target);
    return;
  }
  if (target.dataset.copyStatic === 'verify-cmd') {
    copyText('python -B babel.py verify && python -B -m unittest discover -s tests -v && python -B babel.py run', target);
    return;
  }
  if (target.dataset.export === 'results') { exportResultsJson(); return; }
  if (target.dataset.export === 'jsonl') { exportVectorsJsonl(); return; }
  if (target.dataset.export === 'clauses') { exportClausesJson(); return; }
});

renderAll();
"""


def build_site(root: Path) -> None:
    results = json.loads((root / "data" / "results.json").read_text(encoding="utf-8"))
    clauses = json.loads((root / "spec" / "clauses.json").read_text(encoding="utf-8"))
    cases = json.loads((root / "data" / "cases.json").read_text(encoding="utf-8"))
    exploration = json.loads((root / "data" / "exploration.json").read_text(encoding="utf-8"))

    embedded = {
        "results": results,
        "clauses": clauses,
        "cases": cases,
        "exploration": exploration,
    }
    # Escape closing script tags defensively
    json_blob = json.dumps(embedded, ensure_ascii=False).replace("</", "<\\/")
    html = HTML_TEMPLATE.replace("__EMBEDDED_DATA__", json_blob)

    index_path = root / "index.html"
    index_path.write_text(html, encoding="utf-8", newline="\n")
    app_js_path = root / "app.js"
    app_js_path.write_text(APP_JS.lstrip("\n"), encoding="utf-8", newline="\n")

    tracked_files = [
        "spec/clauses.json",
        "corpus/vectors.json",
        "data/cases.json",
        "data/results.json",
        "data/vectors.jsonl",
        "data/exploration.json",
        "app.js",
        "index.html",
    ]
    manifest = {
        "schema_version": "1.0",
        "generated_at_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "policy": "Option-B Strict Conservative Gate",
        "files": {rel: sha256_file(root / rel) for rel in tracked_files if (root / rel).exists()},
    }
    manifest_path = root / "data" / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"[babel-zero] Built {index_path.relative_to(root)} ({index_path.stat().st_size:,} bytes), {app_js_path.relative_to(root)} ({app_js_path.stat().st_size:,} bytes), and {manifest_path.relative_to(root)}")
