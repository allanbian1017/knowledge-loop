# Personal System Context Registry

> Last Updated: YYYY-MM-DD
> Keep this file concise (<60 lines). Store only slow-moving facts that your issue tracker (e.g., Jira) does not capture well: active systems, already-implemented capabilities, known pain points, and non-goals. Never duplicate backlog tickets here.
> If this file is missing or older than 90 days, agents must disclose context staleness instead of asserting verified system needs.

## Active Systems & Repositories
- **Knowledge Loop (`knowledge-loop`)**: Public AI content-intelligence workflow (skills, subagent personas, Discord delivery MCP server, Python verification suite).
- **[Project 2 Name]**: [1-line purpose and primary tech stack]

## Already-Implemented Capabilities (Do Not Re-Suggest)
- Parallel multi-source ingestion (`ingest-newsletter`, `ingest-youtube`, `ingest-threads`, `ingest-website`) via `daily-workflow`.
- Discord Forum daily report delivery via local `discord-reports` MCP server (`per_report` mode with Pillow table rendering).
- Suggestion grading (`rubric-grader`) and interactive preference calibration (`review-suggestions`).
- Deterministic post-generation report validation (`scripts/validate_report.py`) and public-repo hygiene checks (`scripts/audit_public_repo.py`).

## Active Pain Points & Focus Areas
- [Pain point 1: concrete observable bottleneck in a named system]
- [Pain point 2: concrete reliability or quality gap you want to improve]

## Confirmed Implemented Adoptions
- `YYYY-MM-DD` — [Short note of an external pattern actually implemented in a real system, so agents recognize it as done]

## Explicit Non-Goals
- No duplicate local Markdown backlog alongside the configured issue tracker.
- No speculative infrastructure or always-on LLM reviewers without clear evidence of value.
