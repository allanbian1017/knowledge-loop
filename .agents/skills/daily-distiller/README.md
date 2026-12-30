# Daily Distiller Skill

## Overview

The `daily-distiller` skill automates the synthesis of today's intelligence reports into a single, high-quality **Knowledge Distillation** document. Instead of surfacing a list of summaries, it reframes raw inputs into a unified technical narrative — capturing what's significant, how concepts connect across sources, and what actions follow.

## Problem Statement

After processing newsletters, Threads posts, and YouTube videos daily, the raw reports pile up in `$DATA_REPO/reports/`. Reading them one-by-one is time-consuming and makes it easy to miss cross-cutting patterns. The real value is in the *connections* between ideas, not the individual summaries themselves.

## Solution

The skill discovers all of today's reports, reads them holistically, and synthesizes a structured Knowledge Distillation document organized around emergent themes rather than source-by-source recaps.

### Key Features

1. **Automatic Discovery:** Scans `$DATA_REPO/reports/` for all `.md` files created today (excluding `$DATA_REPO/reports/distillations/`) using file timestamps.
2. **Cross-Source Synthesis:** Groups insights into 2–4 thematic "Major Pillars" named after *concepts*, not sources.
3. **System Thinking:** Includes a "Synthesis" section that explains how pillars relate to each other as a system.
4. **Actionable Takeaway:** Produces a single strategic call-to-action grounded in the day's data.
5. **Idempotent Output:** Re-running on the same day overwrites the existing file (treated as an updated version).

## File Structure

```
daily-distiller/
├── SKILL.md                    # Skill definition and workflow steps
└── assets/
    └── output_template.md      # Output path rules, document structure, and full markdown template
```

> `assets/output_template.md` is the single source of truth for the output format. Edit it to change the document structure, section names, or markdown styling — no need to touch `SKILL.md`.

## Output Location

```
reports/
└── distillations/
    └── Knowledge_Distillation_YYYY_MM_DD.md
```

## Document Structure

Each distillation contains four fixed sections (see `assets/output_template.md` for the full markdown template):

| Section | Purpose |
|---|---|
| **📝 Executive Summary** | The overarching narrative — "What is the big picture theme today?" |
| **🏗️ / 🧩 Major Pillars (2–4)** | Coherent technical themes grouped across sources, named after concepts |
| **🔗 The Synthesis** | How the pillars relate as a system, not just a list |
| **🚀 Strategic Takeaway** | One actionable, philosophically grounded call-to-action |

## Triggering

This skill triggers when the user says:
- "summarize today's reports"
- "distill today's knowledge"
- "run daily distillation"
- "update the knowledge distillation document"

## Quality Standards

- **No 1:1 mapping** — each Pillar must group insights from *multiple* sources
- **Connections over recaps** — the most valuable distillations surface patterns that weren't obvious in individual reports
- **System-level thinking** — prioritize insights that improve the *workflow system*, not just model output

## Changelog

| Version | Date | Change Summary |
|---|---|---|
| v1.0.0 | 2026-04-29 | Initial skill: auto-discover today's reports, synthesize into Knowledge Distillation document with 4-section structure. |
| v1.1.0 | 2026-04-30 | **Output template extraction**: Moved inline document structure and markdown template out of `SKILL.md` into `assets/distillation_v1.md` for easier modification. |
| v1.2.0 | 2026-04-30 | **Template consolidation**: Merged `assets/distillation_v1.md` and `assets/output_template.md` into a single `assets/output_template.md`. Translated all skill content to English. |
| v1.3.0 | 2026-06-16 | Made output language globally configurable, defaulting to English and preferring Traditional Chinese. |
| v1.4.0 | 2026-09-03 | Migrated language lookup from `user_preferences.md` to dedicated `$DATA_REPO/data/lang_preferences.md` (`Preferred Report Language`). |
| v2.0.0 | 2026-11-24 | Reorganized into Answer-First Pyramid (`🎯 今日一句話結論` + `⚡ 本週唯一行動` → 3–4 numbered `💡 今日核心重點` → `📊 跨來源主題速覽` table → per-pillar `<details>` accordions with Just-in-Time context under `🔍 主題深入解構`), cutting initial cognitive load to ~20 scannable lines (RFC: content-summary-v5-reader-first.md, ADR-0001). |
| v2.1.0 | 2026-12-03 | Removed `>` blockquote prefix from `**🎯 今日一句話結論**` so Markdown and Discord viewers render the top conclusion at full contrast instead of muted gray (ADR-0002). |
| v2.2.0 | 2026-12-03 | Upgraded to Problem-First Answer Pyramid (`content-summary` v5.3 alignment; [RCA 2026-12-03 V1](../../../docs/rca/content_summary_rca_2026-12-03_V1.md), ADR-0003) while keeping v2.1's full-contrast `**🎯 今日一句話結論**` intact: paired `卡在哪` (zero solution jargon) → `怎麼解` bullets in `💡 今日核心重點`, problem-anchored `📊 跨來源主題速覽`, and step-by-step `🔍 失敗現場還原` traces inside per-pillar `<details>` accordions. |
| v3.0.0 | 2026-12-09 | Aligned with `content-summary` v6.0 Information Radar & Knowledge Adoption Intelligence (ADR-0004; [RCA 2026-12-09 V1](../../../docs/rca/daily_workflow_rca_2026-12-09_V1.md), [Plan](../../../docs/plan/information-radar-v6-adoption-intelligence-plan.md)): replaced `≤45 char` headline and forced `⚡ 本週唯一行動` with 2–4 sentence `🎯 今日脈絡總覽` and optional `⚡ 今日高優先採用機會` (strictly `ADOPT_NOW`/`EXPERIMENT`), replaced forced `卡在哪 → 怎麼解` with natural comprehension-first `###` sections, added `⚖️ 證據邊界與來源清單`, and added GWT `evals/evals.json`. |
| v3.0.1 | 2026-12-30 | Source entries show relevance and whether to act using the v6.3 opening answers (ADR-0005). |

## Architecture Decisions

### ADR-0001: Answer-First Pyramid & Per-Pillar Collapsible Accordions

**Status**: Accepted · **Date**: 2026-11-24

**Context**: Daily distillations previously opened Pillars with coined high-level abstractions and 100+ character nominalized prose paragraphs, overloading working memory when readers had not yet read every underlying report.

**Decision**: Mirror `content-summary` v5.0 by leading on line 1 with `🎯 今日一句話結論` + minute-bounded `⚡ 本週唯一行動`, followed by 3–4 numbered 1-line takeaways, a 2–4 row cross-source summary table, and individual `<details>` accordions per Pillar (`≤3 short bullets` each, grounding concrete engineering pain points and inline analogies before metrics).

**Consequences**: Reduces initial Distillation reading load to a 15-second single-screen scan while retaining standalone-readable cross-source evidence on click.

### ADR-0002: Full-Contrast `🎯 今日一句話結論` Without Blockquote Prefix

**Status**: Accepted · **Date**: 2026-12-03

**Context**: Wrapping `🎯 今日一句話結論` in a Markdown `>` blockquote caused GitHub, Obsidian, IDE previewers, and Discord to render the headline conclusion in muted gray text, weakening visual hierarchy.

**Decision**: Render `**🎯 今日一句話結論**：...` as a standalone top paragraph without a leading `>` blockquote prefix across `assets/output_template.md`, `distiller_reviewer`, and `discord_reports` formatter output (while keeping legacy `>` inputs parseable).

**Consequences**: The 1-sentence conclusion displays at full foreground contrast on all platforms without breaking parser compatibility for historical distillations.

### ADR-0003: Problem-First Context & Observable Failure Patterns in Daily Distillation (v2.2)

**Status**: Accepted · **Date**: 2026-12-03

**Context**: Following [RCA 2026-12-03 V1](../../../docs/rca/content_summary_rca_2026-12-03_V1.md), v2.0/v2.1 distillations suffered the same ≤45-char slogan over-compression in `💡 今日核心重點` as `content-summary` v5.0: cross-source bullets named solutions (`MCP`, `Outbox`, `Flex`) before establishing the shared engineering failure, forcing readers to infer why each pillar mattered.

**Decision**: Preserve ADR-0002's standalone full-contrast `**🎯 今日一句話結論**` (≤45 chars, no `>` blockquote), and align `daily-distiller` with `content-summary` v5.3 by upgrading `💡 今日核心重點` to paired `卡在哪` (zero solution jargon) → `怎麼解` items, anchoring `📊 跨來源主題速覽` on observable pain (`你實際會撞上的痛點`), and opening each Pillar `<details>` accordion with a jargon-free `🔍 失敗現場還原` trace (`1. … → 2. … → 3. …`) mapped to `⚙️ 關鍵機制與證據` and `⚖️ 系統串聯與代價`.

**Consequences**: Every distillation pillar is self-explanatory even if the reader has not opened the underlying individual reports, while preserving the compact 2–4 pillar collapsible layout and full-contrast headline.

### ADR-0004: Comprehension-First Synthesis & Verified Adoption Rollup (v3.0)

**Status**: Accepted · **Date**: 2026-12-09 (Supersedes ADR-0001–ADR-0003)

**Context**: Just like `content-summary` v5.3, `daily-distiller` v2.2 enforced a `≤45 char` single-sentence headline, forced every cross-source theme into `卡在哪 → 怎麼解`, and mandated an `⚡ 本週唯一行動` even on pure awareness days.

**Decision**: Align `daily-distiller` v3.0 with `content-summary` v6.0: lead with a 2–4 sentence `🎯 今日脈絡總覽`, make `⚡ 今日高優先採用機會` strictly conditional on verified `ADOPT_NOW`/`EXPERIMENT` items from today's reports, use natural comprehension-first `###` subsections under `💡 今日核心重點` and optional non-redundant `🔍 主題深入解構`, make `📊 跨來源主題速覽` optional (never empty), and preserve cross-source evidence caveats in `⚖️ 證據邊界與來源清單`.

**Consequences**: Daily distillations read naturally across both technical and news days, stop inventing weekly tasks, and map cleanly into `discord_reports/formatter.py`'s dual-format parser while remaining backward-compatible with historical v2.x distillations.

### ADR-0005 — Preserve the source action in the digest

Accepted 2026-12-30. A source can suggest a personal action without recommending a system change. The v6.3 report folds the old handling label into the opening answers. Carry its score and yes/no action into each source entry. For older reports, use the score and actual next step. This loses the handling category in the source list but keeps the digest readable across versions. Only `ADOPT_NOW` and `EXPERIMENT` qualify for the high-priority adoption section.

### ADR (Portable Data Repo Separation)
- **Decision**: Parameterized data/report paths to `$DATA_REPO/...` and removed all machine-specific absolute paths so this skill runs cleanly from the public `knowledge-loop` knowledge-loop against any user's private Data Repo on macOS.
- **Changelog (2026-11-26)**: Adopted portable `$DATA_REPO` path convention and verified zero-PII / zero-absolute-path portability.
