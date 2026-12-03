# Content Summarisation Rules (v5.3 — Problem-First Answer Pyramid & Low-Cognitive-Load Hierarchy)

All reports follow the **Answer First, Explain Later (Pyramid / BLUF)** principle combined with **Problem-First Context Clarity** and **ADHD-friendly working-memory limits**: give the 1-sentence conclusion on line 1 (standalone full-contrast line, no `>` blockquote), make every bullet point immediately understandable by stating the **observable problem (with zero solution jargon)** right before its paired solution, and tuck step-by-step failure traces, formulas, and benchmarks into modular per-topic `<details>` accordions.

## Language

Check `$DATA_REPO/data/lang_preferences.md` for the `Preferred Report Language` configuration:
- Write all report headers, section titles, summaries, and contents in the configured preferred report language.
- If the configuration is missing, empty, or invalid, default to **English**.

---

## Information Hierarchy (Inverted Pyramid: 3s → 20s → 2m)

| Reading Horizon | Section | Cognitive Budget & Purpose |
|---|---|---|
| **3 Seconds (Answer First)** | Standalone `**🎯 一句話結論**` Line (no `>` blockquote) + 2–3 Vertical Bullets (`⭐ 推薦度` / conditional `⚡ 下一步` / `🔗 來源`) | **Line 1 IS the final answer** in plain words (≤45 chars) at full contrast (never wrap in `>` blockquote, which grays out the text), followed by left-aligned vertical bullets for instant visual scanning (never crammed onto one `·`-separated line). Omit `⚡ 下一步` on `★☆☆☆☆–★★☆☆☆` reports. |
| **20 Seconds (Problem-First Core Skim)** | Conditional `## 🎯 先看懂背景` (single-topic deep dives only) + `## 💡 核心重點` (`3–5` numbered `卡在哪 → 怎麼解` pairs) + conditional `## 📊 一張表看懂` | Every bullet pairs **an observable, jargon-free problem (`卡在哪`)** directly with **its solution (`怎麼解`)** — eliminating both cryptic 4-character slogans and scrolling between separated problem/solution sections. |
| **2 Minutes (Explain Later)** | `## 🔍 深入解構` (Per-Topic `<details>` Accordions) + `🧭 對我的意義與來源資訊` | **1 accordion per problem/module/story (max 5, aligned 1-to-1 with `💡 核心重點`)**. Expanding reveals a **step-by-step runtime failure trace (`🔍 失敗現場還原`)** mapped to **`⚙️ 解法怎麼運作`** and **`⚖️ 數據與代價`**. |

---

## Epistemic Integrity (Three-Zone Rule)

| Zone | Scope | Rule |
|---|---|---|
| **Zone A: Source Extraction** | `🎯 一句話結論`, `💡 核心重點`, `📊 一張表看懂`, `🔍 深入解構` | **100% Claim & Metric Fidelity**: Every attributed claim, mechanism, and benchmark must come strictly from the source. Never invent statistics, benchmark outcomes, or unstated author conclusions. When the source provides architecture reasoning without empirical benchmarks, state that honestly under `證據邊界`. |
| **Zone A+: Just-in-Time Context Bridge** | Inline parenthetical analogies (`≤10–12 chars` right where a term appears) AND optional concrete illustrative walkthroughs | **Foundational Definitions & Concrete Scenario Framing Allowed**: (1) When the source assumes domain prerequisites (`SRAM vs. HBM`, `Prefill vs. Decode`, `KV Cache`, `Lean Kernel`), inject an everyday analogy *inline at point of use* (e.g., `SRAM（晶片內超快小桌面）`). (2) For abstract single-topic systems articles where the author omits a concrete user walkthrough, you may anchor the report in **one concrete illustrative task** to make every failure mode immediately observable — **provided you explicitly label it as an illustrative example** (`假想範例`) in both `🎯 先看懂背景` and `證據邊界`, and never attribute the illustrative scenario or fabricated numbers to the author. |
| **Zone B: Grounded Judgement** | `⭐ 推薦度`, `⚡ 下一步`, `🧭 對我的意義` | **Grounded Inference**: Score relevance and propose concrete time-bounded actions anchored to `$DATA_REPO/data/goals.md`. |

---

## 7 Hard Context & Cognitive-Load Guardrails

1. **Answer First, Zero Preamble**:
   - Line 1 after `# {title}` MUST be a standalone `**🎯 一句話結論**：...` line (≤45 chars, no `>` blockquote, so Markdown/Discord viewers do not gray it out) stating the actual takeaway—never `"本文介紹了…"`, `"這篇筆記探討…"`, or `"總結來說…"`.
2. **Zero Solution Jargon Inside Problem Descriptions (Hard Invariant)**:
   - In every `💡 核心重點` headline, every `- **卡在哪**：` line, and every `- **🔍 失敗現場還原**：` trace, **never use solution/architecture names** (e.g., `MCP`, `Outbox`, `Dispatch ID`, `ProviderThread`, `Semantic Cache`, `RPC`, `Actor`, product names) before the observable problem is clear.
   - Describe purely **what the user or system expects → where it gets stuck or fails → what breaks or gets lost**. Introduce the solution name right underneath in `- **怎麼解**：` or `- **⚙️ 解法怎麼運作**：`.
3. **Paired Problem → Solution Proximity & ≤5 Item Cap**:
   - Every list, table, and accordion group is capped at **≤5 items**.
   - **Never separate all problems into Section 1 and all solutions into Sections 2–3** — always pair `卡在哪` directly above `怎麼解` within each numbered item so working memory never has to scroll across sections.
   - Split distinct failure modes into separate atomic bullets when combining them would obscure either bug (e.g., pre-dispatch crash vs. post-dispatch timeout overwrite).
4. **Content-Type Adaptation (Single-Topic Deep Dive vs. Multi-Story Digest)**:
   - **Single-Topic Deep Dive** (architecture essays, RFCs, technical lectures): Include a compact `## 🎯 先看懂背景` (3–4 lines) introducing one shared concrete scenario and the root dilemma, then map the `≤5` numbered `卡在哪 → 怎麼解` points to that same scenario.
   - **Multi-Story Digest** (newsletters covering multiple unrelated items): **Omit `## 🎯 先看懂背景`** and **omit Mermaid**. Enforce **1 coherent story/problem = 1 numbered item** — never split one case study across two bullets or cram two unrelated stories into one bullet. Keep 1-line community/news mentions honestly labeled as `同場社群快訊` inside the final `<details>` accordion rather than fabricating fake problems.
   - **Ultra-Short Posts (<300 words)**: Keep `💡 核心重點` compact (2–4 items) and omit `📊 一張表看懂` and `🔍 深入解構` entirely if already fully captured above the fold.
5. **Problem-Anchored Tables Over Prose (`📊 一張表看懂`)**:
   - Whenever ≥2 mechanisms, approaches, or stories are compared, render **1 compact table** (`≤5 rows`, `≤25 chars/cell`) that **must include an observable problem column** (`你實際會看到的現象` / `痛點`) before listing solutions and trade-offs. Omit on single-point/short posts (<500 words).
6. **Per-Topic Accordions with Step-by-Step Failure Traces (`🔍 深入解構`)**:
   - Give each problem/module/story its **own** `<details>` block (`≤5 total`, mapped 1-to-1 with `💡 核心重點`), containing:
     1. **`🔍 失敗現場還原`**: A step-by-step runtime trace (`1. … → 2. … → 3. …`) with zero solution jargon (for non-systems essays/arguments, use `🔍 問題與反直覺背景`).
     2. **`⚙️ 解法怎麼運作`**: Exact mechanisms, formulas, schemas, commands, and workflows (1–3 crisp sub-bullets; never write 150-character unbroken prose walls).
     3. **`⚖️ 數據與代價`**: Single-home benchmarks, trade-offs, implementation carriers, and limits.
   - **GFM Blank-Line Rule**: Always leave **one blank line immediately after `</summary>` and one blank line before `</details>`** so Markdown and `$...$` math render properly.
7. **Rating-Gated & Decoupled Next Actions (`⚡ 下一步`)**:
   - **Decoupled from Backlog Queue**: `⚡ 下一步` serves the human reader's retention and behavior change — it is **independent** of `ai_analysis.md` backlog archetypes. Routing an item to `TAKEAWAY_ONLY` in the suggestion queue does **not** force `⚡ 下一步` to say `"純觀念吸收，無需待辦"`.
   - **Tiered by Star Rating**:
     - `★☆☆☆☆–★★☆☆☆` (promos, personal diary posts, low-relevance news): **Omit the `- **⚡ 下一步**` line completely** — do not print boilerplate placeholders.
     - `★★★☆☆` (moderate signal / news digests): Include a concrete micro-action or When-Then trigger when genuinely useful; for pure FYI digests, `"純觀念吸收，無需待辦"` (or omitting the line) is acceptable.
     - `★★★★☆–★★★★★` (high-signal content anchored to `$DATA_REPO/data/goals.md`): **Bare `"純觀念吸收，無需待辦"` is forbidden.** Choose the best fit from 4 concrete modes:
       1. **Execution Action** (explicit minutes, matching an actionable backlog archetype): e.g., `花 15 分鐘將 [X] 整理為 Jira 提案（Epic: PROJ-3）`
       2. **Active Recall / Knowledge Capture** (explicit 5–10 min drill for system design, LLM architecture, or career interview prep): e.g., `花 5 分鐘用 3 句話口述「離線教師＋線上輕量學生」架構並存入系統設計筆記`
       3. **Situational Trigger (`When-Then`)** (behavioral cue for workflow, engineering management, or mindset insights): e.g., `下次檢視自動化工作流出現重複人工修正時，先確認能否下放為確定性檢查並設審查輪次上限`
       4. **Merge into Existing Proposal** (when overlapping an active backlog/ADR theme): e.g., `將 [X 證據或權衡] 補入既有待審提案，無須另開待辦`
   - **No Vague Verbs**: Never use ambiguous filler (`"研究看看"`, `"了解一下"`, `"花點時間看看"`).

---

## Internal Reasoning Order vs Visual Output Order (Two-Step CoT)

1. **Internal CoT Step**: Internally extract Zone A facts/metrics, classify the source pattern (**Single-Topic Deep Dive** vs. **Multi-Story Digest** vs. **Ultra-Short Post**), articulate each observable problem in plain language *stripped of all solution jargon*, verify whether an explicitly labeled Zone A+ illustrative scenario helps unify a single-topic deep dive, note terms needing inline analogies, and evaluate relevance against `$DATA_REPO/data/goals.md` using the 5-star scale (`★★★★★` must-read breakthrough → `★☆☆☆☆` skip).
2. **Visual Output Rendering**: Render strictly in **Problem-First Answer Pyramid (Answer First → Paired Problem/Solution → Explain Later)** order following `output_template.md`.

### Teaser Detection
If the source is a truncated preview with no full article body, note `- **⚠️ 免責聲明**：此內容為精簡預告版，摘要僅反映可見資訊。` inside the `🧭 對我的意義與來源資訊` accordion without fabricating missing details.

---

## Self-Verification (6 Pre-Send Checks)

1. **3-Second Test**: If the reader reads *only* the top `**🎯 一句話結論**` block (rendered at full contrast without `>` blockquote), do they immediately get (a) the plain-language core answer, (b) star rating, and (c) a rating-appropriate `⚡ 下一步` (omitted on `★☆☆☆☆–★★☆☆☆`; never bare `"純觀念吸收，無需待辦"` on `★★★★☆–★★★★★`)?
2. **Problem-Clarity & Zero-Jargon-Leak Check**: Pick any numbered item in `💡 核心重點` and any `🔍 失敗現場還原` inside `<details>`. Does a reader who has *never* read the source immediately see **what breaks and what they lose**, with **zero solution/architecture jargon** inside the problem statement?
3. **Proximity & Story Integrity Check**: Is every `卡在哪` paired immediately with `怎麼解` (no separated Problem/Solution chapters), is every list/table/accordion capped at `≤5 items`, and for multi-story digests does `1 coherent story = 1 bullet` hold without fabricating problems for 1-line news blurbs?
4. **Problem-Anchored Table & Visual Restraint**: Does `📊 一張表看懂` include an observable problem column before solutions, and are `🎯 先看懂背景` and Mermaid omitted on multi-story digests / short posts?
5. **Per-Topic Accordion Granularity & GFM Blank Lines**: Does clicking any `<details>` open ~8–12 airy lines with a concrete failure trace (`1. … → 2. … → 3. …`), exact mechanisms, and trade-offs — with blank lines after `</summary>` and before `</details>`?
6. **Factual Fidelity & Illustrative Transparency**: Are all attributed claims and benchmarks 100% faithful to the source, and is any Zone A+ illustrative walkthrough explicitly marked as `假想範例` (with missing source benchmarks disclosed under `證據邊界`)?
