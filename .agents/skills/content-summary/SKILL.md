---
name: content-summary
description: "Shared content summarisation and AI analysis pipeline. Provides reusable references for Information Radar v6.0 comprehension-first reporting, grounded adoption intelligence, and structured suggestion staging. Referenced by ingest skills (ingest-newsletter, ingest-threads, ingest-youtube, ingest-website). Do not invoke this skill directly."
---

# content-summary

Shared reference library for the content intelligence pipeline. **Do not invoke directly** — ingest skills reference these files during their execution.

This skill follows the same pattern as `gws-shared`: it provides reusable rules and templates that multiple skills need.

## Reference Files

| File | When to read | What it provides |
|---|---|---|
| `references/output_template.md` | Before structuring the report | Standard v6.2 Information Radar & Knowledge Adoption Intelligence template: `中文主旨`, `🎯 30 秒理解` (three opening answers, score, reason, action, optional next step, link), variable 1–5 `💡 核心重點`, conditional `📊 一張表看懂`, conditional non-redundant `🔍 深入解構`, visible top-level `🧭 對我的意義` (one to three findings and at most one optional `可選的小行動`), 8-field `⚡ Adoption Intelligence` (omitted when nothing qualifies), 4-field `📚 知識庫收藏建議`, `⚖️ 證據邊界與來源資訊`, and 3-tier Adaptive Value Minimalism |
| `references/summarise.md` | Before generating any summary | Comprehension-first priority order (`Semantic clarity > Causal completeness > Source fidelity > Information density > Brevity`), 6-step internal CoT, context-before-terminology & anti-metaphor rules, 7 source-adaptive narratives, 1–5/5 relevance calibration, state-the-verdict-once and trust-only evidence rules, 5-verdict adoption rules, report-only personal findings and one optional action (Section 9.1), verbatim-quote rule, untrusted-data security, and 5-category internal self-review |
| `references/ai_analysis.md` | Before staging adoption suggestions | Personal context grounding (`$DATA_REPO/data/system_context.md`, `goals.md`, `user_preferences.md`), 2-axis Adoption Verdict (`ADOPT_NOW`/`EXPERIMENT`) × Action Archetype (`JIRA_BACKLOG`/`ADR_DOC`/`PROMPT_TEMPLATE`/`TEST_FIXTURE`) staging rules, and binary Go/No-Go checkpoint requirement |
| `references/suggestion_log.md` | After generating the adoption analysis | Append format and JSON staging rules for `$DATA_REPO/data/suggestions_pending/` |
| `references/filename_rules.md` | Before writing any report file | Path sanitisation and directory naming convention |
