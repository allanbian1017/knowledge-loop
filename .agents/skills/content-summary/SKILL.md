---
name: content-summary
description: "Shared content summarisation and AI analysis pipeline. Provides reusable references for Information Radar v6.5.0 comprehension-first reporting, grounded adoption intelligence, and structured suggestion staging. Referenced by ingest skills (ingest-newsletter, ingest-threads, ingest-youtube, ingest-website). Do not invoke this skill directly."
---

# content-summary

Shared reference library for the content intelligence pipeline. **Do not invoke directly** — ingest skills reference these files during their execution.

This skill follows the same pattern as `gws-shared`: it provides reusable rules and templates that multiple skills need.

## Draft first, format second

Follow `references/summarise.md` Section 4. Start from the reader's question, the source and the reader's context. If a draft is supplied, use it directly for the formatting pass. Load the output template after drafting. Only the final report is published.

Preserve the draft's layout in 💡. Keep 🧭 to its three strongest points. Use the template's fixed fields in 🎯, ⚡ and 📚, and labeled bullets in ⚖️. Convert metadata tables into those fields. Use tables for repeated comparisons, including supporting examples under a fixed field when they improve readability. Limit tables to three columns and about 20 Chinese characters per cell. Move longer explanations to prose instead of compressing them.

## Reference Files

| File | When to read | What it provides |
|---|---|---|
| `references/output_template.md` | After drafting | Standard v6.5.0 Information Radar & Knowledge Adoption Intelligence template: `中文主旨`, `🎯 30 秒理解` (main point plus three answers: relevant? act? save?), flexible `💡 核心重點`, `🧭 對我的意義` (grounded findings and at most one `可選的小行動`), `⚖️ 證據邊界與來源資訊`, and the conditional sections `📊 一張表看懂`, `🔍 深入解構`, 8-field `⚡ Adoption Intelligence`, and `📚 知識庫收藏建議` |
| `references/summarise.md` | Before generating any summary | Comprehension-first priority order (`Semantic clarity > Causal completeness > Source fidelity > Information density > Brevity`), draft and formatting passes, context-before-terminology & anti-metaphor rules, 7 source-adaptive narratives, 1–5/5 relevance calibration, draft preservation and required fields, trust-only evidence rules, 5-verdict adoption rules, report-only personal findings and one optional action (Section 9.1), verbatim-quote rule, untrusted-data security, and 5-category internal self-review |
| `references/ai_analysis.md` | Before staging adoption suggestions | Personal context grounding (`$DATA_REPO/data/system_context.md`, `goals.md`, `user_preferences.md`), 2-axis Adoption Verdict (`ADOPT_NOW`/`EXPERIMENT`) × Action Archetype (`JIRA_BACKLOG`/`ADR_DOC`/`PROMPT_TEMPLATE`/`TEST_FIXTURE`) staging rules, and binary Go/No-Go checkpoint requirement |
| `references/suggestion_log.md` | After generating the adoption analysis | Append format and JSON staging rules for `$DATA_REPO/data/suggestions_pending/` |
| `references/filename_rules.md` | Before writing any report file | Path sanitisation and directory naming convention |
