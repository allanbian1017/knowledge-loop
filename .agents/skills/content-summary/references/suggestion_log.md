# Suggestion Log — Format Definition (v6.0)

The entry format generated and managed by the `rubric-grader` skill when routing eligible `ADOPT_NOW` / `EXPERIMENT` suggestions.

## Markdown Format (`$DATA_REPO/data/suggestions_pending.md`)

```markdown
---

### YYYY-MM-DD | {SourceType} | [{Title}]({source_url})
- 🏷️ {category} | 🎯 {decision} | 🧩 {archetype} | 📊 {total}/10 (A:{a} P:{p} G:{g} S:{s} N:{n})
- 📍 應用位置：{target_system}
- 📋 建議：{suggestion}
- 🧪 驗證／Go-No-Go：{validation_method}
- 📄 [報告]({report_path})
```

Where:
- `{SourceType}` is one of: `Newsletter`, `Threads`, `YouTube`, `Website`.
- `{decision}` is `ADOPT_NOW` or `EXPERIMENT`.
- `{archetype}` is one of: `JIRA_BACKLOG`, `ADR_DOC`, `PROMPT_TEMPLATE`, `TEST_FIXTURE`.
- `{total}/10` is the 5-dimension rubric composite score: Actionability (`A`), Preference Alignment (`P`), Goal Relevance (`G`), Adoption Grounding (`S`), and Novelty & Non-Redundancy (`N`).

## Parameters

### `SuggestionOutputPath` (optional)

When a `SuggestionOutputPath` is provided by the caller (e.g., `daily-workflow` parallel dispatch):
- Write the staged suggestion JSON to that path **only** when `decision` is `ADOPT_NOW` or `EXPERIMENT`.
- Use the path format: `$DATA_REPO/data/suggestions_pending/suggestion_<type>_<item_id>.json`.
- If the report has no `ADOPT_NOW` / `EXPERIMENT` opportunity, do **not** create the JSON file.

## JSON Staging Schema

```json
{
  "date": "YYYY-MM-DD",
  "source_type": "YouTube",
  "title": "Original Source Title",
  "source_url": "https://example.com/article",
  "category": "技術",
  "decision": "EXPERIMENT",
  "archetype": "TEST_FIXTURE",
  "target_system": "knowledge-loop (daily-workflow Step 4)",
  "problem_solved": "Format drift and empty sections go undetected before Discord delivery",
  "suggestion": "[TEST_FIXTURE] Add structural report validation test cases covering empty table detection and missing adoption fields",
  "prerequisites": "Stable v6.0 report schema",
  "validation_method": "Run on 16 historical samples; Go if 0 false positives on valid v6 reports and 100% catch rate on empty-table fixtures, No-Go otherwise",
  "report_path": "reports/YouTube_YYYY_MM_DD/example.md"
}
```

## Rules

- Entries in `$DATA_REPO/data/suggestions_pending.md` are written exclusively by `rubric-grader` (Grade mode).
- If `$DATA_REPO/data/suggestions_pending.md` does not exist, create it with `# 📋 Pending Suggestions`.
- Never manually append to `suggestions_pending.md` inside ingestion workers.
