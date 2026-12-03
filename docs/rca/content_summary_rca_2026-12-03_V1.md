# RCA: Problem-Context Starvation in v5.0 Summary Reports

- **Date**: 2026-12-03 | **Version**: V1 | **Status**: Resolved in PR (`content-summary` v5.3.0, `daily-distiller` v2.2.0)
- **Affected skills**: [content-summary](../../.agents/skills/content-summary/README.md) (`SKILL.md`, `references/output_template.md`, `references/summarise.md`), [daily-distiller](../../.agents/skills/daily-distiller/README.md) (`SKILL.md`, `assets/output_template.md`), and worker personas in `.agents/agents/` (synced to `.claude/` and `.codex/`)
- **Related**: [RFC: Content Summary v5.0](../rfc/content-summary-v5-reader-first.md), [ADR-0009–ADR-0011](../../.agents/skills/content-summary/README.md#adr-0009-answer-first-pyramid--single-merged-takeaway-list-v50), [ADR-0013](../../.agents/skills/content-summary/README.md#adr-0013-decouple-report--下一步-micro-actions-from-backlog-action-archetypes)

## Symptom

After adopting the v5.0 Answer-First Pyramid (`2026-11-24`), daily intelligence reports became visually compact (~25 lines above `<details>`), but readers reported that **each bullet point and problem description still lacked enough context to understand what problem was actually being solved** — especially when the reader had not read the original article.

## Evidence

Auditing the `2026-12-03` daily batch (specifically a 5-star single-topic architecture deep dive on multi-agent orchestrators and a 4-star multi-story engineering newsletter digest) revealed recurring structural failure modes across both report formats:

| Audit Dimension | Observed Pattern in v5.0 Reports | Impact on Reader Comprehension |
|---|---|---|
| Top bullets (`💡 核心重點`) | 5/5 bullets in the orchestrator report led with solution names (`MCP`, `RPC`, `Outbox`, `AppThread`) and compressed the failure mode into 2–4 characters (`易塞車`, `防當機錯亂`) | Readers who did not already know the mechanism could not tell what breaks without it |
| Solution jargon inside problem statements | Problem lines introduced solution/architecture terms (`MCP`, `Outbox`, `Dispatch ID`, `RPC`, `Search Grounding`) before explaining the observable symptom | Readers had to decode abstract mechanism names while still trying to figure out the underlying bug |
| Accordion `為什麼卡住` cap (`1 句短句`, `≤6 行`) | Distinct distributed-systems failures (pre-dispatch crash zombie tasks vs. post-dispatch timeout stale overwrites) were jammed into a single semicolon-separated sentence | No step-by-step causal timeline; readers could not trace how the naive design fails |
| Multi-story newsletter bullet grouping | 1 engineering case study (DoorDash search gateway) was split across bullets 1–2, while unrelated items (lip-reading headphones + open-weight coding model; code review + self-hosted security LLM) were smashed into single lines | Diluted problem context on major stories and created incoherent grab-bag bullets |
| Solution comparison table (`📊 一張表看懂`) | Architecture comparisons jumped straight into `Tool A vs. Tool B | Trade-off` without an observable problem column | Readers could not map each row to the user/system failure it prevents |

## Root Causes

1. **Hard `≤45 char` single-sentence cap on `💡 核心重點` caused solution-first over-compression.**
   [`output_template.md`](../../.agents/skills/content-summary/references/output_template.md) and [`summarise.md`](../../.agents/skills/content-summary/references/summarise.md) restricted every above-the-fold bullet to one ≤45-character sentence. Because authors still tried to pack mechanism names and inline parenthetical glosses into that budget, the *problem* was squeezed down to a cryptic 2–4 character label or dropped entirely.
2. **No separation between observable problem reality and solution vocabulary.**
   v5.0's Zone A+ rule allowed 10-character inline analogies for jargon, but did not prohibit solution/architecture jargon (`MCP`, `Outbox`, `Dispatch ID`, `ProviderThread`, `Semantic Cache`) from appearing *inside* problem descriptions before the observable failure was established.
3. **Over-tight `1 句短句` / `≤6 行` constraint inside `<details>` accordions.**
   Even when a reader explicitly clicked a `<details>` accordion to understand *why* something breaks, [`output_template.md`](../../.agents/skills/content-summary/references/output_template.md) restricted `為什麼卡住` to one short sentence, preventing concrete step-by-step failure traces (`Step 1 → Step 2 → Step 3`).
4. **No structural distinction between single-topic deep dives and multi-story digests.**
   Single-topic deep dives lacked a compact shared running scenario to anchor all layers in one mental model, whereas multi-story digests lacked a strict `1 coherent story/problem = 1 bullet` rule (and an explicit escape hatch for 1-line community news blurbs so workers do not fabricate problems).

## Resolution (`content-summary` v5.3.0 & `daily-distiller` v2.2.0)

Validated through iterative prototyping on two real reports before changing any skill instructions (4 iterations on a single-topic architecture deep dive + 1 generalization test on a multi-story newsletter digest), while preserving `ADR-0013` / `ADR-0002` top-of-file contracts (`**🎯 一句話結論**` ≤45 chars without `>` blockquote and rating-gated `⚡ 下一步`) completely untouched:

| # | Change | Target Files |
|---|---|---|
| 1 | **Problem-First Paired Bullets (`卡在哪 → 怎麼解`)**: Keep `≤5` scannable numbered items under `## 💡 核心重點`. Each bullet leads with an observable problem headline, followed immediately by `卡在哪` (**zero solution jargon**, stating what you expect, where it gets stuck, and what breaks) paired directly with `怎麼解` (eliminating scroll/working-memory tax between problems and solutions). | `content-summary/references/{output_template,summarise}.md`, `daily-distiller/assets/output_template.md` |
| 2 | **Zero-Jargon Problem Invariant & Zone A+ Illustrative Bridges**: Explicitly ban solution/architecture names inside `卡在哪` and `🔍 失敗現場還原`. Expand Zone A+ to allow a single concrete illustrative scenario (explicitly disclosed as illustrative, with zero fabricated stats or unstated author claims) when unpacking abstract systems articles. | `content-summary/references/summarise.md` |
| 3 | **Content-Type Adaptation (Single-Topic vs. Multi-Story)**: Single-topic deep dives add a compact `## 🎯 先看懂背景` block (one shared running scenario + root dilemma) before the `≤5` atomic failure points; multi-story digests omit shared background, enforce `1 coherent story/problem = 1 bullet`, and group 1-line news blurbs honestly as `同場社群快訊` inside the final accordion. | `content-summary/references/{output_template,summarise}.md`, `.agents/agents/{website,newsletter}_worker.md` |
| 4 | **Step-by-Step Failure Traces & Problem-Anchored Tables**: Require an observable problem column (`你實際會看到的現象` / `你實際會撞上的痛點`) in `📊 一張表看懂`, and upgrade `<details>` accordions to `🔍 失敗現場還原` (`1. … → 2. … → 3. …` trace) → `⚙️ 解法怎麼運作` → `⚖️ 數據與代價` (~8–12 airy lines, still banning 150-char prose walls). | `content-summary/references/{output_template,summarise}.md`, `daily-distiller/{SKILL,assets/output_template}.md`, `.agents/agents/*.md` |
| 5 | **Documentation, Persona Sync & Automated Tests**: Add `ADR-0014` to `content-summary/README.md`, `ADR-0003` to `daily-distiller/README.md`, sync all personas to `.claude/` and `.codex/` via `scripts/sync_subagents.py`, and add v5.3/v2.2 template assertions alongside existing `ADR-0013`/`ADR-0002` tests in `tests/test_output_template.py`. | `README.md` files, `.claude/*`, `.codex/*`, `tests/test_output_template.py` |

## Verification Plan

- **What**:
  1. Unit tests verifying v5.3 template ordering, preserved `ADR-0013`/`ADR-0002` full-contrast `**🎯 一句話結論**` (no `>` blockquote) and rating-gated `⚡ 下一步`, GFM `<details>` blank-line formatting, paired `卡在哪` / `怎麼解` bullets, `🔍 失敗現場還原` traces, zero-jargon problem guardrails, content-type adaptation rules, and aligned `daily-distiller` v2.2 template.
  2. Skill frontmatter validation on both modified skills (`content-summary`, `daily-distiller`).
  3. Subagent persona synchronization check across `.agents/agents/`, `.claude/`, and `.codex/`.
  4. Public repository hygiene & portability audit confirming zero PII, zero hardcoded local paths, and zero broken relative Markdown links.
- **How**:
  - `python3 scripts/sync_subagents.py`
  - `python3 -m pytest -p no:recording tests/ --ignore=tests/test_compile_session_learnings.py`
  - `python3 scripts/validate_skill.py .agents/skills/content-summary/SKILL.md .agents/skills/daily-distiller/SKILL.md`
  - `python3 scripts/audit_public_repo.py`
- **Expected**: All unit tests pass (including both `ADR-0013`/`ADR-0002` checks and new v5.3 checks), both skills pass frontmatter validation, all synced persona files match `.agents/agents/`, and the public hygiene audit exits `0` with zero findings.
