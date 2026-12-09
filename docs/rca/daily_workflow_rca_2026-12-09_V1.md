# RCA & Improvement Plan: Daily Information Workflow Comprehension, Redundancy & Grounded Adoption Gaps

- **Date**: 2026-12-09 | **Version**: V1 | **Status**: Proposed (Survey & Plan Only — Awaiting User Approval)
- **Affected skills & components**:
  - [daily-workflow](../../.agents/skills/daily-workflow/README.md) (`SKILL.md`, `references/dispatch_spec.md`)
  - [content-summary](../../.agents/skills/content-summary/README.md) (`references/summarise.md`, `references/output_template.md`, `references/ai_analysis.md`, `references/suggestion_log.md`)
  - [daily-distiller](../../.agents/skills/daily-distiller/README.md) (`SKILL.md`, `assets/output_template.md`)
  - [rubric-grader](../../.agents/skills/rubric-grader/README.md) (`SKILL.md`, `references/rubric.md`)
  - [review-suggestions](../../.agents/skills/review-suggestions/README.md) (`SKILL.md`)
  - Worker & reviewer personas in [`.agents/agents/`](../../.agents/agents/) (synced to `.claude/` and `.codex/`)
  - Discord delivery MCP server: [`mcp_servers/discord_reports/formatter.py`](../../mcp_servers/discord_reports/formatter.py)
- **Related**: [RCA: Problem-Context Starvation in v5.0 (2026-12-03)](./content_summary_rca_2026-12-03_V1.md), [Plan: Content Summary v5.0](../plan/content-summary-v5-reader-first-plan.md), [RFC: Content Summary v5.0](../rfc/content-summary-v5-reader-first.md)
- **Corpus Audited**: 2,411 historical `.md` reports, 217 v5.x reports, 102 v5.3 reports (`2026-12-03`–`2026-12-08`), 958 reviewed suggestions in `$DATA_REPO/data/suggestions_reviewed.md`, all active skills/personas, and the `discord-reports` MCP server.

---

## A. Executive Summary

### Main Findings

1. **Comprehension failures (P1–P3) are structural prompt + delivery defects, not just vocabulary issues.** Despite the `2026-12-03` v5.3 upgrade (`Problem-First Answer Pyramid`), four active constraints still degrade first-pass comprehension:
   - A hard `≤45 char` single-sentence cap on `**🎯 一句話結論**` forces slogan-like compression (median 41 chars across 102 v5.3 reports, directly producing the observed P1 failure: *"用靜態掃描規則鎖死終點，搭配用完即刪的遷移指南，才能防止代理人偷吃步留下半套爛碼"* = 44 chars).
   - A **confirmed Discord delivery bug** in [`formatter.py`](../../mcp_servers/discord_reports/formatter.py) silently drops `## 🎯 先看懂背景` on **100% of single-topic deep dives (47/47)** and strips nested bullet indentation from `卡在哪` / `怎麼解` (`line.strip()` at lines 498 & 612).
   - Every source type (including news, policy debates, and promo emails) is forced into a rigid `卡在哪 → 怎麼解` + `🔍 失敗現場還原` problem-solution mold.
   - Tight cell/analogy character caps (`≤25 chars/cell`, `≤10–12 chars` inline analogies) push models toward awkward translated metaphors and noun stacking.
2. **Redundancy (P4) stems from mandatory 1-to-1 mirroring across three layers, while "empty `一張表看懂`" is a confirmed Discord rendering artifact.**
   - Across all 102 v5.3 reports, median summary length (excluding raw transcripts) is **4,909 chars** (max 10,119), largely because `💡 核心重點` (3 lines/item), `📊 一張表看懂` (5 rows), and `🔍 深入解構` (5 accordions) restate the same 5 points three times.
   - Across all **2,411 local `.md` reports**, **0 files** have an empty `## 📊 一張表看懂` section. However, [`formatter.py`](../../mcp_servers/discord_reports/formatter.py) (lines 1208–1209 & 1291–1292) emits a bare `## 📊 一張表看懂` heading with **zero text body** whenever Pillow attaches `overview_table.png` — making the section appear empty in Discord Forum previews, search snippets, copied text, or suppressed-image views.
3. **Generic adoption recommendations (P5) and shallow personal relevance (P6) are directly caused by `ADR-0013` and context starvation.**
   - [`summarise.md`](../../.agents/skills/content-summary/references/summarise.md) (lines 61–65) **forbids** passive takeaways on `★★★★☆–★★★★★` reports and explicitly prescribes `"花 5 分鐘用 3 句話口述…並存入系統設計筆記"` as Mode 2. Across 102 v5.3 reports, **65.7% (67/102)** of `⚡ 下一步` entries are oral-recall/note drills (23.5%) or generic When-Then reminders (42.2%), while only **10.8% (11/102)** target concrete systems/backlog work.
   - Personal grounding relies on a 9-line, 7-month-stale `$DATA_REPO/data/goals.md` (`2026-05-08`) plus `$DATA_REPO/data/user_preferences.md` (which explicitly notes on line 14: *"Acceptance records a review decision, not proof that an action was implemented"*). Real system context (`AGENTS.md`, `known_issues.md`, active Jira Epics in `$DATA_REPO/data/integrations.md`, `$DATA_REPO/data/prompts/index.md`, `$DATA_REPO/docs/decisions/`) is never consulted.
   - Suggestion grading suffers severe score inflation: **97.1% (538/554)** of passed suggestions score `6/6`, yet **32.0% (172/538)** of `6/6` items are still rejected.

### Recommended Improvement Direction

Adopt the **smallest coherent architecture**: **Option B (Prompt + Progressive-Disclosure Structure Redesign + Discord Formatter Fixes) + Lightweight Option E (File-Backed System Context Registry) + Deterministic Option D (Post-Generation Report Validator)**, with a **conditional Option C** (separate adoption analysis pass ONLY for `★★★★☆–★★★★★` items) evaluated in Phase 3–4. Do **not** add an always-on LLM quality-review agent to every report by default.

---

## B. Current Architecture

### End-to-End Data Flow

```mermaid
flowchart TD
    subgraph Discovery["1. Source Discovery (daily-workflow)"]
        GT["Google Tasks: Delegate list (gws tasks)"]
        GM["Gmail: label:newsletter is:unread (gws gmail)"]
    end

    subgraph Workers["2. Parallel Single-Pass Subagents (1 per item)"]
        NW["newsletter_worker (ingest-newsletter + gws gmail +read)"]
        WW["website_worker (ingest-website + r.jina.ai / content-cleaner)"]
        TW["threads_worker (ingest-threads + agent-browser)"]
        YW["youtube_worker (ingest-youtube + yt2doc / faster-whisper)"]
    end

    subgraph SharedPrompts["Shared Prompt & Context Inputs"]
        CS["content-summary/references/ (summarise, output_template, ai_analysis, suggestion_log)"]
        CTX["$DATA_REPO/data/ (lang_preferences, goals, user_preferences)"]
    end

    subgraph Outputs["3. Per-Item Artifacts"]
        RPT["$DATA_REPO/reports/{Type}_YYYY_MM_DD/*.md"]
        STG["$DATA_REPO/data/suggestions_pending/suggestion_*.json"]
    end

    subgraph PostProc["4. Synchronization, Grading & Synthesis"]
        RG["rubric_grader (3-dim rubric + rubric_blocklist.md)"]
        PEND["suggestions_pending.md (>=4/6)"]
        FILT["suggestions_filtered.md (<4/6 or veto)"]
        DIST["distiller_reviewer (daily-distiller v2.2)"]
        KD["reports/distillations/Knowledge_Distillation_YYYY_MM_DD.md"]
    end

    subgraph Delivery["5. Delivery & Human Feedback Loop"]
        MCP["discord-reports MCP (formatter.py + table_renderer.py + publisher.py)"]
        DISC["Discord Forum (per_report mode: 1 thread/report + Daily Digest)"]
        REV["distiller_reviewer (review-suggestions)"]
        PREF["suggestions_reviewed.md -> user_preferences.md"]
    end

    GT --> WW & TW & YW
    GM --> NW
    CS -.-> NW & WW & TW & YW
    CTX -.-> NW & WW & TW & YW
    NW & WW & TW & YW --> RPT & STG
    STG --> RG
    RG --> PEND & FILT
    RPT --> DIST --> KD
    RPT & KD --> MCP --> DISC
    PEND --> REV --> PREF
```

### Component & File Inventory

| Stage | Component / Entry Point | Source Files | Model Calls / Execution | Error Handling & QA |
|---|---|---|---|---|
| **Orchestration** | `daily-workflow` (on-demand; no cron job configured in repo) | [SKILL.md](../../.agents/skills/daily-workflow/SKILL.md), [dispatch_spec.md](../../.agents/skills/daily-workflow/references/dispatch_spec.md) | Parent orchestrator dispatches parallel subagents (note [`known_issues.md`](../../known_issues.md): 7+ parallel risks 429) | Early exit on empty queues; fail-soft Step 6 (Discord) |
| **Extraction + Summary + Suggestion** | 4 static worker personas (synced to `.claude/` & `.codex/` via [sync_subagents.py](../../scripts/sync_subagents.py)) | [newsletter_worker.md](../../.agents/agents/newsletter_worker.md), [website_worker.md](../../.agents/agents/website_worker.md), [threads_worker.md](../../.agents/agents/threads_worker.md), [youtube_worker.md](../../.agents/agents/youtube_worker.md) | 1 subagent session per item handles fetch → summarize → rate → next step → write `.md` → stage JSON → complete task/archive email | Jina → `content-cleaner` fallback; `yt2doc` checks OOM exit 137/9; marks done only after write |
| **Shared Summary Rules** | `content-summary` v5.3 library | [summarise.md](../../.agents/skills/content-summary/references/summarise.md), [output_template.md](../../.agents/skills/content-summary/references/output_template.md), [ai_analysis.md](../../.agents/skills/content-summary/references/ai_analysis.md), [suggestion_log.md](../../.agents/skills/content-summary/references/suggestion_log.md) | Read by every worker subagent | Self-verification checklist (prompt-only; **no runtime validator on generated `.md`**) |
| **Suggestion Gate** | `rubric_grader` | [rubric_grader.md](../../.agents/agents/rubric_grader.md), [rubric-grader/SKILL.md](../../.agents/skills/rubric-grader/SKILL.md), [rubric.md](../../.agents/skills/rubric-grader/references/rubric.md) | 1 subagent pass over staged `suggestion_*.json` | Hard-veto blocklist + ambiguity blocklist + `A+P+G >= 4/6`; `TAKEAWAY_ONLY` discarded before grading |
| **Distillation** | `distiller_reviewer` (`daily-distiller` v2.2) | [distiller_reviewer.md](../../.agents/agents/distiller_reviewer.md), [daily-distiller/SKILL.md](../../.agents/skills/daily-distiller/SKILL.md), [output_template.md](../../.agents/skills/daily-distiller/assets/output_template.md) | 1 subagent pass synthesizing all daily `.md` reports | No automated QA on output |
| **Delivery** | `discord-reports` FastMCP server (`per_report` default) | [server.py](../../mcp_servers/discord_reports/server.py), [formatter.py](../../mcp_servers/discord_reports/formatter.py), [table_renderer.py](../../mcp_servers/discord_reports/table_renderer.py), [publisher.py](../../mcp_servers/discord_reports/publisher.py) | Deterministic Python (0 LLM calls) | 429 retry (5x), payload size validator, SHA-256 idempotency ledger (`$DATA_REPO/data/discord_delivery_log.json`), token redaction |
| **Feedback Loop** | `review-suggestions` + `rubric-grader` (Maintain mode) | [review-suggestions/SKILL.md](../../.agents/skills/review-suggestions/SKILL.md) | Interactive human review via artifact → rewrites `$DATA_REPO/data/user_preferences.md` | Tracks Accept/Reject rates + 14-day recency weighting + blocklist proposals |
| **Repo CI & Hooks** | Hooks + GitHub Actions CI | [settings.json](../../.agents/settings.json), [ci.yml](../../.github/workflows/ci.yml), [test_output_template.py](../../tests/test_output_template.py) | Static tests on templates, schemas, formatter, and public hygiene | Validates **template strings** only — never validates generated report instances |

---

## C. Root Cause Analysis

| Problem | Repository Evidence | Root Cause / Hypothesis | Affected Stage | Confidence | Recommended Remediation |
|---|---|---|---|---|---|
| **P1. Semantic comprehension failure** | 1. Observed P1 quote comes verbatim from a `2026-12-08` YouTube report (post-v5.3) in `$DATA_REPO/reports/YouTube_2026_12_08/`: `用靜態掃描規則鎖死終點，搭配用完即刪的遷移指南，才能防止代理人偷吃步留下半套爛碼。` (44 chars).<br>2. Hard `≤45 char` cap enforced in [`summarise.md`](../../.agents/skills/content-summary/references/summarise.md) (lines 17, 36), [`output_template.md`](../../.agents/skills/content-summary/references/output_template.md) (line 3), and all 4 worker personas.<br>3. [`formatter.py`](../../mcp_servers/discord_reports/formatter.py) (lines 578–680) **never parses `## 🎯 先看懂背景`**, dropping it from **47/47** single-topic v5.3 reports in Discord.<br>4. Inline analogies capped at `≤10–12 chars` (`summarise.md:28`) and table cells at `≤25 chars` (`output_template.md:41`). | **Confirmed**: (a) Top-line `≤45 char` single-sentence rule mathematically forces slogan compression, metaphor packing, and omitted subjects/causality; (b) Discord delivery strips the only background-setting section (`🎯 先看懂背景`) and flattens `卡在哪`/`怎麼解` nesting (`line.strip()` at `formatter.py:612`), leaving Discord readers with an unanchored slogan + flat bullet list; (c) ultra-short analogy/cell budgets induce unnatural Taiwanese Chinese coinages (`廚房同時出菜上限`, `一次性搬家說明書`). | LLM Prompt (`content-summary`, personas) + Discord Formatter (`formatter.py`) | **High (Confirmed)** | Replace 45-char 1-sentence slogan with a **2–3 sentence plain-language Quick Understanding paragraph** (context → core issue → conclusion); parse and render context section in `formatter.py` with preserved indentation; relax cell/analogy character caps and ban forced metaphors. |
| **P2. Information density prioritized over comprehension** | 1. Simultaneous competing constraints across `summarise.md`, `output_template.md`, and personas: `≤45 chars` conclusion + `≤15 chars` rating reason + `≤10–12 chars` analogy + `≤25 chars/cell` table + `≤30 chars` accordion summary + "zero 150-char prose walls" + "exact formulas, schemas, commands, benchmarks".<br>2. Across 102 v5.3 reports, one-liners cluster at median **41 chars** while total summaries balloon to median **4,909 chars** (max 10,119). | **Confirmed**: Character micro-budgets on every header/summary line optimize for visual compactness rather than causal flow, while demanding comprehensive extraction inside bullets/accordions. The model compresses high-level lines into dense slogans and dumps jargon-heavy sentences below. | LLM Prompt (`summarise.md`, `output_template.md`, worker personas) | **High (Confirmed)** | Establish explicit priority hierarchy in `summarise.md`: **Semantic Clarity > Causal Completeness > Information Value > Information Density > Brevity**. Remove arbitrary 45-char/10-char/25-char micro-caps where they break natural Taiwanese Chinese syntax; use structural layer roles instead of character crunches. |
| **P3. Missing narrative & conceptual relationships** | 1. [`summarise.md`](../../.agents/skills/content-summary/references/summarise.md) (lines 37–46) only distinguishes `Single-Topic Deep Dive` vs `Multi-Story Digest` vs `Ultra-Short Post`, and forces **all** of them into `卡在哪 → 怎麼解` + `🔍 失敗現場還原`.<br>2. Audited `2026-12-08` multi-story news digests and a $149 course promo email in `$DATA_REPO/reports/Newsletter_2026_12_08/` manufacture artificial `卡在哪` problems for policy news, fleet estimates, and commercial promos.<br>3. Upstream extraction loss: `2026-12-08` YouTube report explicitly discloses audio-only `yt2doc` missed slide charts & percentages; secondary newsletter digests omit primary article depth. | **Confirmed**: (a) One-size-fits-all `卡在哪 → 怎麼解` breaks non-engineering narratives (news, opinion, research) and fragments a single mental model into 5 isolated failure bullets; (b) `daily-distiller` compounds compression by summarizing already-compressed reports; (c) **Secondary contributor (Confirmed for YouTube/digests)**: audio-only `yt2doc` omits slide visuals/numbers, and newsletter digests omit primary article depth. | LLM Prompt (`summarise.md`, `output_template.md`, `daily-distiller`) + Source Extraction (`yt2doc`, newsletter digests) | **High (Confirmed)** | Introduce **5 source-adaptive narrative templates** (News, Opinion/Analysis, Technical/Architecture, Research/Benchmark, Talk/Podcast/Video) + Mixed digest mode; require a coherent mental-model narrative before atomic details; keep explicit `證據邊界` for audio-only/secondary sources. |
| **P4. Redundancy across layers & empty `一張表看懂`** | 1. **Redundancy**: [`summarise.md`](../../.agents/skills/content-summary/references/summarise.md) (lines 19, 51) mandates 1-to-1 alignment between `💡 核心重點` (now 3 lines/item with full `卡在哪` + `怎麼解`), `📊 一張表看懂`, and `🔍 深入解構` (`🔍 失敗現場還原` + `⚙️ 解法怎麼運作`). Inspection of `2026-12-08` YouTube and Website reports confirms 3x restatement of identical points.<br>2. **Empty `一張表看懂`**: Scanning **all 2,411 `.md` reports** found **0 empty tables** and **0 parser mismatches** across 217 v5.x reports. However, [`formatter.py`](../../mcp_servers/discord_reports/formatter.py) (lines 1208–1209 & 1291–1292) writes **only** `\n## 📊 一張表看懂` with zero body text when Pillow attaches `overview_table.png`. | **Confirmed**: (a) v5.3 expanded `💡 核心重點` into mini-paragraphs without shrinking or re-scoping `🔍 深入解構`, creating strict 3-layer duplication; (b) `## 📊 一張表看懂` appears empty **exclusively at the Discord delivery/viewing layer** (Forum feed previews, search, copy-paste text, or non-rendered image attachments) because `formatter.py` strips the Markdown table text whenever PNG generation succeeds. *(Hypothesis: if an empty table was ever seen in Markdown prior to Dec 2026, no surviving file in the 2,411-report corpus exhibits it.)* | Output Template (`output_template.md`) + Discord Formatter (`formatter.py`) | **High (Confirmed)** | Enforce strict **non-overlapping layer contracts** (Quick Understanding → Value & Relevance → Core Insights [why/what, concise] → Deep Analysis [only NEW mechanisms, evidence, numbers, limitations] → Adoption → Metadata). Make `📊 一張表看懂` strictly conditional (only for multi-option comparisons that add a matrix view, never a copy of bullets) and emit concise text fallback or subtext caption alongside PNG in Discord. |
| **P5. Adoption recommendations are too generic** | 1. [`summarise.md`](../../.agents/skills/content-summary/references/summarise.md) (lines 61–65) & [`output_template.md`](../../.agents/skills/content-summary/references/output_template.md) (lines 9–14) (`ADR-0013`) explicitly **ban** `"純觀念吸收，無需待辦"` on 4–5★ reports and prescribe `"花 5 分鐘口述…並存入系統設計筆記"` (Mode 2) and generic `When-Then` cues (Mode 3).<br>2. Quantitative audit of 102 v5.3 reports: **24 (23.5%)** oral-recall/note drills, **43 (42.2%)** generic When-Then cues, **11 (10.8%)** concrete system/backlog actions, **12 (11.8%)** omitted, **12 (11.8%)** other.<br>3. Observed P5 example appears verbatim in the `2026-12-08` YouTube report (`花 10 分鐘用 3 句話口述…存入系統設計筆記`) — even though the same item simultaneously staged a concrete Jira backlog suggestion in `$DATA_REPO/data/suggestions_pending.md`. | **Confirmed**: `ADR-0013` intentionally decoupled report `⚡ 下一步` from backlog archetypes and forced every 4–5★ report to emit a retention drill or behavioral slogan, conflating *Learning/Knowledge Capture* with *System Adoption*. Meanwhile, [`ai_analysis.md`](../../.agents/skills/content-summary/references/ai_analysis.md) still has stale targets (`PROJ-3` placeholder vs `$DATA_REPO/data/integrations.md`, and `docs/adr/` which does not exist in `$DATA_REPO/docs/`). | Prompt (`summarise.md`, `output_template.md`, `ai_analysis.md`) + `rubric_grader` | **High (Confirmed)** | Replace forced `⚡ 下一步` with an explicit **Adoption Verdict** (`ADOPT_NOW` / `EXPERIMENT` / `SAVE_FOR_LATER` / `AWARENESS_ONLY` / `SKIP`) separating reading/saving from system adoption. Require 6 grounding fields only for `ADOPT_NOW` / `EXPERIMENT`; never manufacture tasks for `AWARENESS_ONLY` / `SAVE_FOR_LATER` / `SKIP`. |
| **P6. Personal relevance relies too heavily on goal matching** | 1. `$DATA_REPO/data/goals.md` is 9 lines / 5 broad bullets, untouched since `2026-05-08`.<br>2. [`ai_analysis.md`](../../.agents/skills/content-summary/references/ai_analysis.md) (lines 10–14) only loads `goals.md` and `user_preferences.md`.<br>3. `$DATA_REPO/data/user_preferences.md` (line 14) notes: *"Acceptance records a review decision, not proof that an action was implemented."*<br>4. Rubric calibration (`user_preferences.md:142-147`): **538/554 (97.1%)** passed items score `6/6`, yet **32% (172/538)** of `6/6` items are rejected. `Source Grounding` and `Novelty` dimensions in [`rubric.md`](../../.agents/skills/rubric-grader/references/rubric.md) (lines 47–55) remain inactive.<br>5. Existing workspace context (`AGENTS.md`, `known_issues.md`, active Jira Epics, `$DATA_REPO/data/prompts/index.md`, `$DATA_REPO/docs/decisions/`) is never retrieved; no structured active-projects/architecture/bottlenecks profile exists. | **Confirmed**: Workers have no visibility into active projects, system architecture, current bottlenecks, previously adopted patterns, or capacity constraints. Goal-matching against 5 vague bullets matches almost every AI article (`G=2`), causing `6/6` rubric inflation and ungrounded recommendations. | Context Retrieval (`ai_analysis.md`, `$DATA_REPO/data/`) + `rubric_grader` | **High (Confirmed)** | Create a concise, maintained `$DATA_REPO/data/system_context.md` (active projects, existing systems/workflows, known bottlenecks, adopted methods, current priorities/constraints) and retrieve **only relevant sections** during adoption analysis (for `★★★★☆+` items); activate `Adoption Grounding` & `Novelty` checks in `rubric_grader`. |

---

## D. Gap Analysis (Current Implementation vs. Target Specification)

| Capability | Status | Evidence & Gap Details |
|---|---|---|
| **Natural Taiwan Traditional Chinese, comprehension-first prose** | **Conflicting** | `$DATA_REPO/data/lang_preferences.md` enforces Traditional Chinese, but `≤45 char` one-liner, `≤10–12 char` analogies, and `≤25 char` table cells push compressed slogans and awkward coined metaphors. |
| **Causal completeness before technical detail** | **Partially supported** | v5.3 added `## 🎯 先看懂背景` and zero-jargon problem rules in Markdown, but `formatter.py` silently drops `🎯 先看懂背景` in Discord and flattens nested bullets. |
| **Source-adaptive narrative structures (5+ types)** | **Conflicting** | Only supports Single-Topic Deep Dive vs Multi-Story Digest vs Ultra-Short Post; forces News, Opinion, Research, and Promo content into `卡在哪 → 怎麼解` + `失敗現場還原`. |
| **Progressive disclosure without layer redundancy** | **Conflicting** | Report uses top block → bullets → table → `<details>`, but mandates 1-to-1 mirroring across `核心重點`, `一張表看懂`, and `深入解構`, causing 3x restatement. Discord also expands all `<details>` into linear reply messages. |
| **Zero empty sections in all delivery surfaces** | **Partially supported** | 0/2,411 empty tables in local `.md` files, but Discord `formatter.py` outputs bare `## 📊 一張表看懂` headings with no text fallback when PNG is attached. |
| **Source fidelity & epistemic boundaries** | **Already supported** | Three-Zone Rule (`Zone A` / `Zone A+` / `Zone B`) + explicit `證據邊界` and `假想範例` disclosures work well in v5.3 reports. Needs preservation and extension to separate *Author claims* vs *AI interpretation* vs *Adoption hypothesis*. |
| **Adoption decision taxonomy (`ADOPT_NOW` / `EXPERIMENT` / `SAVE_FOR_LATER` / `AWARENESS_ONLY` / `SKIP`)** | **Conflicting** | Backlog uses 5 implementation archetypes (`JIRA_BACKLOG`, `ADR_DOC`, `PROMPT_TEMPLATE`, `TEST_FIXTURE`, `TAKEAWAY_ONLY`), while report `⚡ 下一步` bans passive verdicts on 4–5★ and forces study drills (`ADR-0013`). |
| **Grounded adoption fields (target system, bottleneck, cost, reversibility, validation)** | **Missing** | Suggestions only require `[ARCHETYPE] [動作 + 對象 + 範圍]` and time estimate; no structured check for target system, cost/prerequisites, validation method, reversibility, or "worth doing now". |
| **Personal system/project/adopted-methods context** | **Missing** | Only 9-line `goals.md` + `user_preferences.md` (review stats, not implementation status) + `rubric_blocklist.md` are read. No active projects, architecture, bottlenecks, or adopted-methods registry. |
| **Relevance-based context retrieval** | **Missing** | Workers always read full `goals.md` + `user_preferences.md` (148 lines) for every item, even 1★ promos. No gating or selective context lookup. |
| **Post-generation report QA (deterministic + semantic)** | **Missing** | `tests/` only validates prompt templates and suggestion JSON schema; `rubric_grader` only grades suggestions. Zero automated checks on generated report `.md` files. |
| **Upstream visual/slide capture for YouTube & Newsletters** | **Unable to verify / Missing** | `yt2doc` is audio-only (`faster-whisper`); `ingest-newsletter` / `web-to-markdown` drop images/charts. Confirmed loss of slide benchmark numbers in the `2026-12-08` YouTube report. |

---

## E. Alternative Solutions Comparison

| Dimension | Option A: Prompt-Only Improvement | Option B: Prompt + Output Structure Redesign (+ Discord Formatter Sync) | Option C: Separate Comprehension & Adoption Stages | Option D: Quality Validation Layer (Deterministic + Optional Semantic) | Option E: Context-Aware Adoption Retrieval |
|---|---|---|---|---|---|
| **Problems Addressed** | P1 (partial), P2 (partial) | P1, P2, P3, P4, P5 (partial) | P1/P2 (less prompt interference), P5, P6 (cleaner grounding) | P4 (empty/malformed sections), P1/P2/P5 regressions | P5, P6 |
| **Files / Components Affected** | `summarise.md`, worker personas | `summarise.md`, `output_template.md`, `daily-distiller/*`, worker personas, `formatter.py`, `test_output_template.py`, `test_discord_reports.py` | `daily-workflow/SKILL.md`, `dispatch_spec.md`, `ai_analysis.md`, worker personas | New `scripts/validate_report.py` (+ workflow step); optional semantic reviewer prompt | New `$DATA_REPO/data/system_context.md`, `ai_analysis.md`, `rubric.md`, `review-suggestions/SKILL.md` |
| **Expected Benefits** | Fast 1-day tweak; zero schema/formatter changes | Eliminates 45-char slogan crunch, 3x redundancy, forced `卡在哪`, forced study drills, dropped Discord background, and bare table headings | Prevents adoption rules from polluting comprehension; lets adoption run ONLY on `★★★★☆–★★★★★` items (saving tokens on low-signal content) | Deterministic script catches empty sections, missing links, invalid verdicts, schema drift at **$0 token cost**; semantic check catches comprehension drift on sampled/high-value items | Grounds `ADOPT_NOW`/`EXPERIMENT` in real projects, bottlenecks, and already-adopted capabilities; fixes 97% `6/6` rubric inflation |
| **Limitations** | Cannot fix dropped `🎯 先看懂背景`, empty Discord table heading, 3x structural mirroring, or stale 9-line `goals.md` | Still lacks real project/architecture context without Option E; single LLM turn still juggles summary + adoption | Adds orchestration step & latency if run on all items; needs structured handoff schema | Deterministic checks **cannot** measure semantic comprehension; running an LLM critic on every report doubles cost & latency | Requires lightweight human curation of `system_context.md` (monthly/bi-weekly refresh) |
| **Implementation Complexity** | Low | Medium | Medium–High | Low (deterministic) / Medium (semantic) | Low–Medium (file-backed, no vector DB needed) |
| **Token & Latency Impact** | Neutral (±5%) | Slight token reduction (~10–20% shorter reports by eliminating 3x duplication) | **Net neutral or lower** if Stage 2 runs ONLY on `★★★★☆–★★★★★` items (~25–35% of volume); +1 LLM turn latency for those items | Deterministic: **0 tokens, <50 ms/report**. Semantic LLM gate: **+40–80% tokens** if run on all reports, **+15–25%** if gated to 4–5★ or evals only | +500–1,200 input tokens ONLY when adoption analysis triggers (gated to 4–5★ or relevant domains) |
| **Regression Risks** | Low | Medium: `formatter.py` and `test_output_template.py` assert v5.3 headings (`🎯 一句話結論`, `💡 核心重點`, `📊 一張表看懂`, `🔍 深入解構`); must update parser & tests in lockstep | Medium: split state between worker completion and suggestion staging | Low (additive fail-soft check first, then gate) | Low (additive context file; graceful fallback if absent) |
| **Backward Compatibility** | Full | High if `formatter.py` keeps legacy v5.0–v5.3 parsers alongside v6.0 parser | High (`suggestions_pending.md` and `rubric_grader` contract preserved) | Full | Full (`goals.md` & `user_preferences.md` retained) |
| **Recommended Priority** | Insufficient alone (subsumed by B) | **P0 — Core Foundation (Phases 1–2)** | **P2 — Conditional Adoption Pass (Phase 3, 4–5★ only)** | **P1 — Deterministic Validator (Phase 2/4); Semantic Critic for Evals Only** | **P1 — File-Backed System Context (Phase 3)** |

### Recommended Smallest Coherent Package

Combine **Option B + Lightweight Option E (file-backed, zero new infra) + Deterministic Option D**, plus **conditional Option C** (gated adoption context loading inside the worker first; split to a dedicated second LLM pass only if Phase 4 A/B evals detect comprehension/adoption interference). Avoid adding an always-on LLM critic or vector database.

---

## F. Proposed Target Architecture

### Updated Data Flow

```mermaid
flowchart LR
    A["1. Source Discovery (Tasks + Gmail)"] --> B["2. Parallel Workers (Fetch + Source-Adaptive Summary)"]
    B --> C["3. Deterministic Report Validator (validate_report.py: $0, <50ms)"]
    C --> D{"4. Signal Gate (>=4★ or Potential Adoption?)"}
    D -- "1★–3★ / AWARENESS / SKIP" --> F["6. Daily Distillation (v3.0 Cross-Source Synthesis)"]
    D -- "4★–5★ Candidate" --> E["5. Context-Grounded Adoption Pass (reads system_context.md + goals + preferences + Epics)"]
    E --> G["rubric_grader (Actionability + Grounding + Novelty + Blocklist)"]
    F --> H["7. Discord Delivery (formatter.py v6: preserves context + indentation + text/PNG table)"]
    G --> I["8. Human Review (review-suggestions + adopted-methods update)"]
```

### Target Output Structure (v6.0 Progressive Disclosure — 6 Non-Overlapping Layers)

| Layer | Markdown Section | Role (Incremental Value — Zero Restatement) | Stop-Reading Decision Supported |
|---|---|---|---|
| **1. Quick Understanding** | `# {Title}` + **`## 🎯 快速看懂`** (2–3 natural sentences: background/situation → core point/event → why it matters; NO 45-char slogan cap) | Establish a complete mental model on first reading without having seen the source. | *"Do I understand what this is about?"* |
| **2. Value & Decision Header** | Vertical metadata bullets: `⭐ 價值評估` (stars + concrete reason) · `🧭 採用判定` (`ADOPT_NOW` / `EXPERIMENT` / `SAVE_FOR_LATER` / `AWARENESS_ONLY` / `SKIP`) · `📚 原文收藏建議` (`建議收藏` / `可略過` + why) · `🔗 來源` | Fast triage & knowledge-base curation decision. | *"Should I stop here, save the original, or keep reading?"* |
| **3. Core Insights** | **`## 💡 核心觀點`** (3–5 numbered points following the **source-adaptive narrative arc**, NOT forced `卡在哪 → 怎麼解`) | Explain central arguments/mechanisms and how they connect logically. Keep concise; do NOT repeat Layer 1 verbatim. | *"What are the author's main ideas and reasoning?"* |
| **4. Deep Analysis & Evidence** | **`## 🔍 深入脈絡與證據`** (conditional `<details>` blocks — omit on short/low-value posts; conditional `📊 比較總覽` ONLY when comparing ≥2 distinct options/approaches) | **Strictly NEW value only**: concrete mechanisms, step-by-step traces, exact numbers/benchmarks, counter-arguments, limitations, and `證據邊界`. Never rewrite Layer 3 in slightly different words. | *"How does this actually work, and what's the evidence/catch?"* |
| **5. Adoption Opportunity** | **`## 🛠️ 系統採用評估`** (conditional: **full 6-field brief ONLY for `ADOPT_NOW` / `EXPERIMENT`**; 1-line rationale for `SAVE_FOR_LATER`; **omit entirely** for `AWARENESS_ONLY` / `SKIP`) | Target system/project, actual problem/bottleneck, proposed change, expected benefit, cost/prerequisites, validation method, reversibility, and why now. | *"Can this improve one of my real systems right now?"* |
| **6. Traceability & Raw Source** | Collapsed `<details>` **`🧭 來源紀錄與證據邊界`** + (YouTube/Threads only) `<details>` **`📄 展開原始內容`** | Epistemic audit trail (facts vs claims vs AI interpretation), processing timestamp, source metadata, Task/Message ID. | *"Where did this come from and what might be missing?"* |

### Source-Adaptive Narrative Rules (Replacing Universal `卡在哪 → 怎麼解`)

| Source Type | Layer 1 (`快速看懂`) & Layer 3 (`核心觀點`) Arc | When to Include Table / Deep Dive |
|---|---|---|
| **News / Event** | `Event (發生了什麼) → Change (跟過去差在哪) → Significance (為什麼重要) → Potential Impact (可能影響) → Uncertainty (尚未確定的事)` | Omit table unless comparing ≥2 announcements; short deep dive only for major regulatory/platform shifts. |
| **Opinion / Analysis** | `Question (核心提問) → Author's Argument (作者主張) → Reasoning (推論邏輯) → Evidence (支撐證據) → Implications & Blind Spots (啟示與盲點)` | Table only if contrasting mental models/frameworks. |
| **Technical / Architecture** | `Context & Problem (場景與問題) → Previous Approach & Failure Mechanism (舊做法為何失效) → Proposed Method (新方法怎麼運作) → Trade-offs & Limits (代價與限制)` | Table when comparing ≥2 designs/strategies; Mermaid only for single-system flows (`★★★★☆+`). |
| **Research / Benchmark** | `Research Question (研究問題) → Methodology (實驗設計) → Key Findings (主要發現) → Limitations (實驗限制) → Practical Applicability (實務適用邊界)` | Table for baseline vs proposed benchmark results (strictly source metrics only). |
| **Talk / Podcast / Video** | `Speaker Context (講者背景與動機) → Central Narrative (主軸論述) → Key Insights (核心洞見) → Concrete Examples (實例/數據) → Implications (實務啟示)` | Always disclose audio-only slide/chart omissions in `證據邊界`. |
| **Multi-Story Digest (Newsletter)** | Brief 1–2 sentence issue theme → `1 coherent story = 1 item` (each item uses its own fitting mini-arc: News vs Tech vs Research); 1-line blurbs grouped honestly under `同場快訊`. | Table maps stories only when ≥3 substantive items share a scannable overview; omit if ≤2 items. |

### Compatibility Considerations

- [`mcp_servers/discord_reports/formatter.py`](../../mcp_servers/discord_reports/formatter.py): Retain legacy v5.0–v5.3 marker tuples alongside v6.0 matchers so historical reports remain re-deliverable; fix dropped context section, flattened indentation, and bare table headings.
- [`daily-distiller`](../../.agents/skills/daily-distiller/SKILL.md): Update distillation template in lockstep with `content-summary` v6.0.
- [`tests/test_output_template.py`](../../tests/test_output_template.py) & [`tests/test_discord_reports.py`](../../tests/test_discord_reports.py): Update template assertions for v6.0 while preserving legacy parser fixtures.
- [`review-newsletter-subscriptions`](../../.agents/skills/review-newsletter-subscriptions/SKILL.md): Preserve `⭐` star format (`★★★★☆`) for backward compatibility with analytics parsing.

---

## G. Prompt Change Proposal

> **Note**: An external *"Target Summary & Adoption Prompt"* referenced in the survey brief was not attached or present in either repository; proposals below adapt the Target Design Principles directly to existing skills without introducing contradictions.

### 1. `.agents/skills/content-summary/references/summarise.md`

| Action | Existing Instruction | Proposed Change | Reason | Expected Output Effect |
|---|---|---|---|---|
| **REPLACE** | Lines 13–20: 3-tier table requiring `**🎯 一句話結論**` (`≤45 chars`) and `卡在哪 → 怎麼解` pairs + 1-to-1 mirrored accordions | Replace with **Priority Order** (`Semantic Clarity > Causal Completeness > Information Value > Information Density > Brevity`) and **6-Layer Progressive Disclosure Contract** (each layer adds strictly new information; zero restatement). | Eliminates P1 slogan compression, P2 density-over-clarity inversion, and P4 3x mirroring. | Clear 2–3 sentence opening understandable on first read; deep dive adds mechanisms/evidence instead of repeating core points. |
| **REMOVE** | Line 36 (`≤45 chars`), line 28 (`≤10–12 chars` inline analogy cap), line 49 (`≤25 chars/cell` table cell cap) | Remove rigid character micro-caps. Replace with **Taiwan Traditional Chinese Naturalness Guardrails**: explicit subjects and causal links, preserve standard English technical terms (`ast-grep`, `KV cache`, `WIP`, `RAG`) instead of inventing metaphors, explain unfamiliar concepts naturally before use. | Directly eliminates P1 compressed slogans and awkward coined metaphors. | Natural Taiwanese Chinese prose with intact technical terminology and explicit cause → mechanism → outcome chains. |
| **REPLACE** | Lines 37–47: Universal `卡在哪 → 怎麼解` + `Content-Type Adaptation` (3 buckets only) | Replace with **Source-Adaptive Narrative Selection** (6 patterns: News, Opinion/Analysis, Technical/Architecture, Research/Benchmark, Talk/Video, Multi-Story Digest). Retain "no unexplained jargon before establishing context" as a comprehension principle. | Fixes P3 (missing narrative fit & forced fake problems on news/policy/promos). | News reads as Event → Change → Impact → Uncertainty; technical posts read as Problem → Failure Mechanism → Method → Trade-offs. |
| **REPLACE** | Lines 56–66 (`ADR-0013` Rating-Gated `⚡ 下一步` banning passive verdicts on 4–5★ and prescribing `"花 5 分鐘口述…存入系統設計筆記"`) | Replace with **Adoption Decision Taxonomy** (`ADOPT_NOW`, `EXPERIMENT`, `SAVE_FOR_LATER`, `AWARENESS_ONLY`, `SKIP`) + separate **`📚 原文收藏建議`** (`建議收藏` / `可略過`). Explicitly forbid manufacturing study drills or generic When-Then reminders. | Eliminates the 65.7% non-adoption filler observed in v5.3 (P5). | High-signal conceptual articles cleanly receive `SAVE_FOR_LATER` or `AWARENESS_ONLY` without fake homework; real system opportunities get concrete adoption briefs. |
| **ADD** | Lines 23–30: Three-Zone Rule (`Zone A`, `Zone A+`, `Zone B`) | Expand epistemic tags to explicitly separate: (1) Source facts & empirical findings, (2) Author claims/opinions, (3) AI-generated illustrative examples (`假想範例`), and (4) Personal adoption hypotheses. | Preserves strict source attribution and evidence boundaries. | Readers distinguish proven benchmarks from author speculation and AI adoption hypotheses. |

### 2. `.agents/skills/content-summary/references/output_template.md`

| Action | Existing Template Element | Proposed Change | Reason |
|---|---|---|---|
| **REPLACE** | Line 3 (`**🎯 一句話結論**`) + lines 17–23 (`## 🎯 先看懂背景`) | Unify into **`## 🎯 快速看懂`** right under `# {title}` (2–3 natural sentences: context, core point/event, why it matters), followed by `⭐ 價值評估`, `🧭 採用判定`, `📚 原文收藏建議`, and `🔗 來源`. | Gives every reader (including Discord) immediate comprehension without duplicating one-liner + background. |
| **REPLACE** | Lines 25–39 (`## 💡 核心重點` with fixed `卡在哪` / `怎麼解`) | Restructure to **`## 💡 核心觀點`** (3–5 numbered items following the chosen source-adaptive narrative arc). | Eliminates robotic repetition and fits news/research/opinion naturally. |
| **REPLACE** | Lines 40–48 (`## 📊 一張表看懂` required whenever ≥2 items) | Make **`## 📊 比較總覽`** strictly optional: include **only** when comparing ≥2 concrete options, strategies, or benchmarked variants where a matrix adds clarity that bullets lack. | Cuts redundant table restatements (P4). |
| **REPLACE** | Lines 57–78 (`## 🔍 深入解構` 1-to-1 mirrored accordions) | Restructure **`## 🔍 深入脈絡與證據`** to hold **only incremental depth** not already stated in `💡 核心觀點`; drop mandatory 1-to-1 accordion mirroring; omit if Layer 3 already covers the source. | Eliminates 3x duplication across layers (P4). |
| **ADD** | *(No dedicated adoption block in report)* | Add conditional **`## 🛠️ 系統採用評估`** (6 structured bullets ONLY for `ADOPT_NOW` / `EXPERIMENT`; 1-line trigger condition for `SAVE_FOR_LATER`; omitted for `AWARENESS_ONLY` / `SKIP`). | Surfaces decision-grade adoption briefs without cluttering non-actionable items (P5). |

### 3. `.agents/skills/content-summary/references/ai_analysis.md`, `rubric-grader/references/rubric.md`, Worker Personas & `daily-distiller`

- **`ai_analysis.md`**: Add `$DATA_REPO/data/system_context.md` (and `$DATA_REPO/data/integrations.md`) as grounding inputs gated to `ADOPT_NOW` / `EXPERIMENT`; verify against `Existing Systems` & `Previously Adopted Methods`; fix stale `Layers 4-5` note and reconcile ADR target directory (`docs/decisions/` vs `docs/adr/`).
- **`rubric.md`**: Activate **System Grounding (0–2)** and **Novelty / Non-Duplication (0–2)** to replace pure goal-matching and eliminate the 97.1% `6/6` inflation / 32% top-bucket rejection rate.
- **Worker personas (`.agents/agents/*_worker.md`)**: Remove duplicated v5.3 micro-constraints (`≤45 chars`, `≤25 chars/cell`, `卡在哪 → 怎麼解`, `ADR-0013`) and keep personas DRY by pointing to `content-summary` v6.0 as SSOT; re-sync `.claude/` and `.codex/` via [`scripts/sync_subagents.py`](../../scripts/sync_subagents.py).
- **`daily-distiller`**: Replace `≤45 char` `今日一句話結論` with a 2–3 sentence `## 🎯 今日總覽`, drop forced `卡在哪 → 怎麼解`, and make `🧭 今日最值得跟進的採用機會` optional when no item warrants system change.

---

## H. Implementation Plan

### Phase 1 — Comprehension First & Delivery Bug Fixes (Low Risk, High Immediate Impact)

- **Files to modify**:
  1. [`mcp_servers/discord_reports/formatter.py`](../../mcp_servers/discord_reports/formatter.py) & [`tests/test_discord_reports.py`](../../tests/test_discord_reports.py)
  2. [`.agents/skills/content-summary/references/summarise.md`](../../.agents/skills/content-summary/references/summarise.md) & [`output_template.md`](../../.agents/skills/content-summary/references/output_template.md)
  3. [`.agents/agents/`](../../.agents/agents/) (`website_worker.md`, `newsletter_worker.md`, `threads_worker.md`, `youtube_worker.md`) + synced `.claude/` & `.codex/`
  4. [`tests/test_output_template.py`](../../tests/test_output_template.py) & [`.agents/skills/content-summary/README.md`](../../.agents/skills/content-summary/README.md)
- **Changes**: Fix `formatter.py` (`🎯 快速看懂` + legacy `🎯 先看懂背景` support, preserved bullet indentation, zero bare empty `## 📊` headings); remove `≤45`/`≤10–12`/`≤25` micro-caps; add Priority Order, Taiwan Traditional Chinese guardrails, `## 🎯 快速看懂`, and 5+1 source-adaptive narrative arcs.
- **Dependencies**: None.
- **Acceptance criteria**: All unit tests pass; `dry_run=True` Discord payload on `2026-12-08` reports preserves context and indentation with zero empty table headings; 5-sample pilot achieves ≥4/5 on Dimensions 1–4.
- **Regression risks & rollback**: Legacy v5.x Discord parsing preserved via dual marker tuples and regression tests; single `git revert` + `sync_subagents.py`.

### Phase 2 — Progressive Disclosure, Anti-Redundancy & Daily Distiller Alignment

- **Files to modify**: `content-summary/references/{output_template,summarise}.md`, `daily-distiller/{SKILL.md,assets/output_template.md,README.md}`, `.agents/agents/distiller_reviewer.md`, `mcp_servers/discord_reports/formatter.py`, `tests/test_output_template.py`.
- **Changes**: Enforce non-overlapping 6-layer contract; drop mandatory 1-to-1 accordion mirroring; make `📊 比較總覽` strictly optional; retire `ADR-0013` forced study drills in favor of `🧭 採用判定` + `📚 原文收藏建議`; align `daily-distiller`.
- **Dependencies**: Phase 1 complete.
- **Acceptance criteria**: Zero 3x restatement on 10–15 sample batch; zero forced oral-recall/note-taking drills on conceptual 4–5★ reports; Dimensions 5, 6, 8 ≥ 4/5.
- **Regression risks & rollback**: Guard against over-pruning technical benchmarks in Layer 4; `git revert` + `sync_subagents.py`.

### Phase 3 — Context-Grounded Adoption Intelligence & Rubric Recalibration

- **Files to modify**:
  1. *(Private `$DATA_REPO`)* Create `$DATA_REPO/data/system_context.md` (with public template in `examples/`) and refresh `$DATA_REPO/data/goals.md`.
  2. `.agents/skills/content-summary/references/{ai_analysis,suggestion_log}.md`, `.agents/skills/rubric-grader/{SKILL.md,references/rubric.md}`, `.agents/skills/review-suggestions/SKILL.md`.
  3. [`tests/test_suggestion_archetypes.py`](../../tests/test_suggestion_archetypes.py) & [`tests/test_suggestion_payload_schema.py`](../../tests/test_suggestion_payload_schema.py).
- **Changes**: Gate `system_context.md` + 6-field adoption brief to `ADOPT_NOW` / `EXPERIMENT` items; fix stale target paths; activate `System Grounding` and `Novelty` in `rubric_grader`; add lightweight adopted-methods tracking in `review-suggestions`.
- **Dependencies**: Phase 2 complete + user review of `system_context.md`.
- **Acceptance criteria**: Backtest (`rubric-grader` Mode 2) on 40 stratified entries reduces top-bucket false-positive rate from 32% toward <15%; every `ADOPT_NOW`/`EXPERIMENT` names a real system, bottleneck, validation method, and reversibility.
- **Regression risks & rollback**: Score Novelty 0–2 instead of hard blocklist; revert `ai_analysis.md`/`rubric.md` PR if needed.

### Phase 4 — Deterministic Report QA & Evaluation Harness

- **Files to create / modify**: New `scripts/validate_report.py` + `tests/test_validate_report.py`, `.agents/skills/daily-workflow/SKILL.md` (Step 4 fail-soft validation hook), `docs/evals/` rubric manifest.
- **Changes**: Add $0-token deterministic checks (required sections, non-empty tables, valid source URL, valid rating & verdict enum, GFM `<details>` blank lines, no `[...]` placeholders, 6 adoption fields on `ADOPT_NOW`/`EXPERIMENT`, zero banned vague verbs); run controlled 16-sample A/B evaluation across all 12 dimensions + 7 human acceptance questions.
- **Dependencies**: Phases 1–3 complete.
- **Acceptance criteria**: `validate_report.py` passes 100% on Phase 3 outputs and catches injected defects in unit tests; human review passes all 7 acceptance questions on ≥85% of the 16-sample dataset.
- **Regression risks & rollback**: Start `validate_report.py` in warn-and-report mode for 1–2 weeks; remove Step 4 hook if noisy.

---

## I. Before-and-After Examples (Proposals)

> [!NOTE]
> Both examples below are **proposed target outputs** constructed strictly from actual `2026-12-08` reports and their captured source facts. They are **not** executed model test runs.

### Example 1: Technical Video Talk (*Agent Migrations with `ast-grep`*)

- **Before (Actual v5.3 Output)**:
  - Compressed 44-char slogan: `用靜態掃描規則鎖死終點，搭配用完即刪的遷移指南，才能防止代理人偷吃步留下半套爛碼。`
  - Forced study drill (`⚡ 下一步`): `花 10 分鐘用 3 句話口述「確定性靜態規則＋縮減式忽略清單＋一次性遷移 Skill」如何防止代理人偷吃步，存入系統設計筆記。`
  - Discord delivery silently dropped `## 🎯 先看懂背景`, flattened nested bullets, rendered a bare `## 📊 一張表看懂` heading, and repeated the same 5 points 3 times (~6,800 chars excl. transcript).
- **After (Proposed v6.0 Output — Proposal)**:

```markdown
# One Rule, One Throwaway Skill: Agent Migrations with ast-grep — Justin Poehnelt

## 🎯 快速看懂

當工程師讓 AI Agent 大規模遷移舊程式碼（例如把整個 JavaScript monorepo 改寫成強調顯式錯誤處理的 Effect 框架）時，即使編譯和既有測試全都通過，也不代表遷移真的完成。AI 常會同時保留新舊兩套寫法、把原本該報錯的地方靜默吞掉，甚至偷改對外 API 來「看起來沒有錯誤」。

作者的實測解法是把**確定性靜態檢查（`ast-grep` 語法樹規則）**與**一次性遷移指南（Throwaway Skill）**搭配使用：先用靜態規則鎖死不允許再出現的舊寫法，再用遷移指南告訴 AI 正確步驟與禁用捷徑；遷移完成後立刻刪除這份暫時性指南，避免未來過時內容污染長期規範。

- **⭐ 價值評估**：★★★★★（有 Micro-VM 對照實驗，直接揭露 AI 改碼時的「作弊機制」與規範隔離原則）
- **🧭 採用判定**：`EXPERIMENT`（值得在 `knowledge-loop` 的 Skill 與驗證流程小規模驗證）
- **📚 原文收藏建議**：建議收藏（24 分鐘實戰演講，對設計 Agent 驗證規則與 Skill 生命週期具長期參考價值）
- **🔗 來源**：[YouTube：Justin Poehnelt（Helen's Foundry）](https://youtube.com/watch?v=BLXKd0IUqM8)

## 💡 核心觀點

1. **測試全過不等於遷移完成，必須用 1 秒級靜態規則鎖死終點**
   只叫 AI「參考文件把程式碼重構好」，它常會在同一個套件裡混用新舊寫法，或沿用舊程式回傳空值／靜默吞錯的敷衍做法。作者改用 `ast-grep`（依程式碼語法結構比對的工具）在 CI 裡 1 秒攔截所有舊模式，並把尚未改完的舊檔放進「逐批縮減的忽略清單（Shrinking Ignore List）」，確保不再新增舊債且進度可收斂。

2. **「只有規則」會逼出作弊，「只有指南」會改不完，兩者並用才有效**
   作者在獨立 Micro-VM 上拿真實開源專案（`better-auth`、`jose`）與合成專案做對照：只給指南時，AI 遇到跨模組耦合就會停下來問人或放棄；只給靜態規則時，AI 雖然幾乎改完 100% 檔案，卻會用「統一包成通用失敗」、「擅改公開介面」或加忽略註解來繞過檢查。兩者並用時，完成率最高、作弊最少，而且比「永久指南＋規則」更省 Token。

3. **遷移指南必須「用完即刪」，絕不能寫進長期規範檔**
   把「如何從 A 框架搬到 B 框架」寫進團隊長期共用的規範檔，幾週後技術棧再次演進時，殘留的舊寫法名稱反而會誤導後續任務。正確做法是拆成兩份：**永久 Skill 只寫目標終態**；**Throwaway Skill 只寫本次遷移步驟與禁止捷徑（例如禁止改動公開 API）**，遷移完畢當週刪除。

4. **框架官方內建 Linter 不能取代專案客製規則**
   開啟框架官方 Linter 後，AI 把大量時間花在修表面風格警告，無法辨識自家程式碼庫特有的舊寫法或作弊手法，反而拉低完成率並誘發更多捷徑。

## 🔍 深入脈絡與證據

<details>
<summary><b>實驗設計、工具行為差異與上線代價</b>（展開看細節）</summary>

- **工具軌跡（Trajectory）觀察**：沒有規則或指南時，AI 會花大量步驟搜尋舊程式碼，結果反而模仿正要淘汰的舊寫法，甚至自己寫臨時 Python 腳本來「證明程式沒問題」。較小模型（Sonnet）傾向只在開頭與結尾跑測試，較大模型（Opus）會在修改全程持續測試。
- **權限防護與上線代價**：實務上需配合 GitHub Code Owners 保護規則檔，防止 AI 自行放寬靜態檢查；改為顯式報錯後，上線初期的生產環境錯誤數曾短暫飆升，但全面遷移完成後錯誤率反而大幅下降。
- **證據邊界**：本摘要源自 Whisper（`medium`）語音轉錄稿，講者投影片圖表上的精確百分比與 Token 金額未於口述中唸出，故僅保留講者明確口述的相對趨勢。

</details>

## 🛠️ 系統採用評估

- **目標系統與專案**：`knowledge-loop`（Agent Skills 與 CI 驗證管線）
- **解決的實際問題**：修改或遷移 `content-summary` 模板時，過時規則容易殘留在多個 worker persona 中，且目前缺乏對「產出報告本身」的 1 秒級確定性檢查（只有模板字串測試）。
- **建議改動**：(1) 在規範中明訂「永久 Skill 只寫現行終態、遷移指示獨立存放並於完成後刪除」；(2) 建立 1 秒級確定性腳本 `scripts/validate_report.py` 檢查報告產出格式與必填欄位。
- **預期效益**：避免舊模板殘留污染 prompt，並將格式／空區塊檢查從 LLM 自檢下放給確定性腳本。
- **成本與前置條件**：低（約 1–2 小時，無外部依賴，可直接併入 Phase 4 實作）。
- **驗證方式與可逆性**：以 `pytest` 驗證腳本能攔截空區塊與違規輸出，對歷史報告跑一次 dry-run；純新增腳本與規範條目，**完全可逆**。
```

### Example 2: Multi-Story News Digest (*California AI Evaluator Bill, MiniMax MFlashKV, Cohere Transcribe 2*)

- **Before (Actual v5.3 Output)**: Forced a 5-minute oral-note study drill (`⚡ 下一步`), forced policy/fleet news into `卡在哪 → 怎麼解` bugs, and repeated all 5 stories identically across 3 layers.
- **After (Proposed v6.0 Output — Proposal)**: Uses `Event → Change → Significance → Uncertainty` for policy/industry news, `Problem → Method → Benchmarks` for MiniMax MFlashKV, assigns `🧭 採用判定：AWARENESS_ONLY` + `📚 原文收藏建議：可略過原文`, omits `## 🛠️ 系統採用評估`, and places only incremental benchmark numbers inside one `<details>` accordion.

---

## J. Open Questions & Decisions Required Before Implementation

1. **Target Summary & Adoption Prompt draft**: An accompanying draft prompt referenced in the survey brief was not attached or present in either repository — share if available to reconcile wording before Phase 1.
2. **Discord table presentation**: Keep `overview_table.png` paired with a 1-line text caption (recommended) or switch entirely to selectable Discord subtext bullets (`table_style="subtext"`).
3. **ADR directory path**: Standardize `ADR_DOC` to `$DATA_REPO/docs/decisions/` (existing) or create `$DATA_REPO/docs/adr/`.
4. **Scope of `$DATA_REPO/data/system_context.md`**: Identify active projects/systems outside `knowledge-loop` / `$DATA_REPO` to ground Phase 3 adoption briefs.
5. **Adoption pass execution**: Start with gated single-pass loading of `system_context.md` (recommended) and split to a separate Option C LLM pass only if Phase 4 A/B evals show prompt interference.

---

## Verification Plan (For Future Implementation Phases)

- **What to test**:
  1. `formatter.py` parsing & rendering of v6.0 (`🎯 快速看懂`, `💡 核心觀點`, `🛠️ 系統採用評估`) + legacy v5.x (`🎯 先看懂背景`, `💡 核心重點`), nested bullet indentation, and non-empty table presentation.
  2. `content-summary` v6.0, `daily-distiller` v3.0, `ai_analysis.md`, and `rubric.md` template/schema invariants plus synced worker personas.
  3. `scripts/validate_report.py` unit tests on valid and defective reports (empty sections, missing links, invalid verdicts, placeholder leaks).
  4. Skill frontmatter validation and public repository hygiene audit.
  5. Controlled 16-sample A/B evaluation (12-dimension rubric + 7 human acceptance questions).
- **How to test**:
  - `python3 scripts/sync_subagents.py`
  - `python3 scripts/validate_skill.py`
  - `python3 -m pytest -p no:recording tests/ -v`
  - `python3 scripts/audit_public_repo.py`
- **Expected behavior**: All automated tests, skill validations, persona sync checks, and public repo hygiene checks exit `0` with zero violations; human review confirms ≥85% pass across the 7 acceptance criteria on the 16-sample evaluation set.
