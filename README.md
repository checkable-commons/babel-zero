# Babel-Zero · 数字协议可执行宪章与实测对照台

**同一条完全合法的时间字符串，为什么 15 个真实主流软件会给出不同的年份、日期和时刻？**

直接打开 [index.html](index.html)（中英文双语，零服务端，零外链追踪脚本，严格 `script-src 'self'` CSP，离线与 GitHub Pages 均可浏览），或用下方命令在本地复现全部 15 个真实生产解析器的实测结果。

[成败与证伪标准](EXPERIMENT.md) · [方法与分类定义](METHODS.md) · [Option-B 保守安全红线](SECURITY_POLICY.md) · [安全报告通道](SECURITY.md) · [规范条款清单](spec/clauses.json)

---

## 一句话说清这东西干什么

全互联网的时间戳、账单截止点、证书有效期与日志对账，建立在 **RFC 3339**（2002）、**RFC 9557 / IXDTF**（2024）、**ISO 8601-1** 与 **ECMA-262** 等自然语言标准之上。自然语言有歧义与未写死的边界，各语言官方库按各自理解实现后，便在**不报错、不崩溃**的前提下产生静默语义撕裂。

**Babel-Zero** 把规范条文编译为机器可复现的对照样本集，喂给 **5 大生态的 15 个真实生产解析器**（Python、C/SQLite、JavaScript/V8、.NET 11、Rust），只保留由真实软件现场产出的铁证——**AI 绝不充当裁判**。

## Slice 001 公开实测摘要

| 维度 | 本版公开实测结果 |
| :--- | :--- |
| 实测真实生产解析器 | **15 个**（CPython 3.12.10、Pydantic v2 / Rust `speedate`、`dateutil 2.9`、`pandas 3.0.3`、SQLite `3.49.1`、Node.js `v24.22.3` V8 `Date` + `Temporal.Instant` + `Temporal.ZonedDateTime`、.NET `11.0.1` `DateTimeOffset` + `System.Text.Json` + `XmlConvert`、Rust `chrono 0.4.46` + `time 0.3.55` + `jiff 1.1.1` Instant & ZonedDateTime） |
| 公开发布的规范对照样本 | **68 条**（锚定 RFC 3339 / RFC 9557 / ISO 8601 / ECMA-262 原文条款） |
| 跨日 / 跨年 / 幽灵日期分裂（`S1`） | **8 条** |
| 静默 UTC 时刻偏移（`S2`） | **10 条** |
| 确定性变异探索与最小反例聚类 | **84 个边界探针 → 39 个最短最小反例集群** |
| Option-B 保守安全门禁 | 严格执行：待进一步上游核对的 2 组案例已先封存本地隔离区，不进公开仓库；零漏洞利用代码公开 |
| 外部上游已独立确认的真实修正数（北极星） | **0**（未获外部开源项目或标准组织采纳前诚实标 0） |

### 最直观的 4 个 1 秒复现发现

1. **跨年进位撕裂（`2026-12-31T23:59:59.99999995Z`，29 字节）**：100% 合法 RFC 3339 时间戳。微软 **.NET 11 内部两个官方解析器自相矛盾**——`System.Text.Json` 判 **2026-12-31**，而 `DateTimeOffset.Parse` 与 `XmlConvert` 向上进位到 **2027-01-01**；13 家接受引擎共裂出 **5 个不同时刻**。
2. **幽灵日期静默改写（`2026-02-30T00:00:00Z`）**：公历不存在的 2 月 30 日，13 家解析器报错拦截，唯独 **Node.js v24 `Date`** 与 **SQLite 3.49.1** 静默改写成 **2026-03-02** 放行。
3. **闰秒四分五裂（`2016-12-31T23:59:60.500Z`）**：RFC 3339 明确允许的闰秒，11 家直接报错拒收，4 家接受却裂出 3 个跨度达 **1.0 秒** 的不同时刻；而对非法的假闰秒 `2026-06-15T12:30:60Z`，3 家反而放行。
4. **裸时间 8 小时漂移与宽容解析奇观（`2026-12-28T12:00:00` / `+08:60` / `🚀`）**：无时区时间在同台 UTC+08:00 机器上直接裂出 **8 小时** 差值；独立复现已公开的 CPython `#126883`（Python 3.12.10、`pandas 3.0.3`、`.NET 11 XmlConvert` 把 `+08:60` 滚成 `+09:00`）；Python 3.12 接受火箭表情 `🚀` 当分隔符，`pandas 3.0.3` 把 `26-12-28` 翻写成 **2028-12-26**。

---

## 最短离线验证

仅需 Python 3.10+（零第三方依赖），完全离线：

```powershell
python -B babel.py verify
python -B -m unittest discover -s tests -v
python -B babel.py inspect TS-004
```

如本机装有 Node.js / PowerShell 7 (.NET) / Rust，可一键重跑全部 15 个真实解析器、变异探索器并重建网页：

```powershell
python -B babel.py run
python -B babel.py explore
python -B babel.py build
python -B babel.py verify
```

---

## English Summary

**Babel-Zero** turns natural-language Internet specifications (**RFC 3339**, **RFC 9557 / IXDTF**, **ISO 8601-1**, **ECMA-262**) into an offline-reproducible differential testbed across **15 real production parsers** in 5 ecosystems (Python, C/SQLite, JavaScript/V8, .NET 11, Rust).

- Open [index.html](index.html) and click **English** for the interactive bilingual matrix, curated fault-line breakdowns, deterministic delta-minimized exploration clusters, and downloadable JSON/JSONL CI corpora.
- **Safety boundary (`SECURITY_POLICY.md` & `SECURITY.md`)**: Strictly operates in Option-B conservative mode — only non-weaponizable specification conformance divergences are published; items awaiting upstream review remain sealed locally in gitignored `quarantine/`.
- **Honest North Star (`EXPERIMENT.md`)**: External confirmed upstream fixes = **0** until real upstream maintainers or standards bodies merge a code, doc, or RFC change attributable to our counterexamples.
