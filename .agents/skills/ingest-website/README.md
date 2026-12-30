# ingest-website Skill

## Overview

The `ingest-website` skill handles the full lifecycle for a single generic website task: fetch content via Jina Reader API → generate a summary in the configured output language → write a Markdown report → append an AI analysis suggestion → mark the Google Task as completed.

It is designed to run as a standalone one-shot skill or be invoked per-task by `daily-workflow` for all tasks in the Delegate list that contain a valid HTTP/HTTPS URL that is not a Threads or YouTube link.

## Problem Statement

The daily content pipeline successfully processes newsletters, Threads posts, and YouTube videos. However, users frequently delegate generic articles, documentation pages, and technical blogs via Google Tasks. These URLs were previously skipped with `"Skipping '<title>': no supported URL"`, leaving valuable content unprocessed.

## Solution

A dedicated `ingest-website` skill that uses the `web-to-markdown` approach (Jina Reader API at `r.jina.ai`) for fast, clean Markdown extraction. Falls back to `content-cleaner` for sites where Jina fails. Raw content is omitted from reports to keep token consumption low during daily distillation.

### Key Features

1. **Jina Reader Fetch**: Prepends `https://r.jina.ai/` to the target URL — typically resolves in seconds with no JS execution required.
2. **Soft-Failure Fallback**: If Jina fails, falls back to `content-cleaner` (direct HTTP + AI extraction). If both fail, logs and skips without halting the pipeline.
3. **Shared Summarisation Rules**: Reads `content-summary/references/summarise.md` — Zero Hallucination, 7-Layer Analysis, configured output language.
4. **Structured Output**: Markdown report with domain metadata, 7-layer analysis, and no raw content section (see `../content-summary/references/output_template.md`).
5. **Separate AI Analysis Backlog**: AI suggestion appended to `$DATA_REPO/data/suggestions_pending.md` with `{SourceType}` = `Website`.
6. **Full Lifecycle**: Marks the Google Task as completed after confirming the report and suggestion are written.

## File Structure

```
ingest-website/
├── SKILL.md                    # Skill definition and workflow steps
└── README.md                   # This file
```

## Dependencies

- `web-to-markdown` / Jina Reader (`r.jina.ai`) — primary content fetch mechanism for generic websites.
- `scripts/fetch_x.py` + `agent-browser` — authenticated browser fetch path for `x.com` / `twitter.com` `/status/` posts and `/article/` pages.
- `content-cleaner` — fallback for generic sites that don't render well in Jina.
- `content-summary` — shared summarisation rules, AI analysis definitions, suggestion log format, filename rules.
- `gws-tasks` — marking the Google Task as completed via `gws tasks tasks patch`.

## Triggering

This skill triggers when the user says:
- "ingest this article"
- "summarize this page"
- "process this website"
- Provides any `http://` or `https://` URL that is not Threads or YouTube

Or when invoked per-task by `daily-workflow` as a **focused parallel subagent** (Step 3c). The orchestrator passes `WEBSITE_URL`, `TASK_ID`, `DELEGATE_LIST_ID`, and an optional `SuggestionOutputPath` for per-subagent file isolation.

## Output Location

```
reports/
└── Website_YYYY_MM_DD/
    └── {domain}_{slugified_title}.md
```

## Changelog

| Version | Date | Change Summary |
|---|---|---|
| v1.0.0 | 2026-05-25 | Initial skill: Jina Reader fetch with content-cleaner fallback, Traditional Chinese 7-layer summary, no raw content section. Integrated into daily-workflow Step 4W. |
| v1.1.0 | 2026-06-16 | Made output language globally configurable, defaulting to English and preferring Traditional Chinese. |
| v1.2.0 | 2026-07-24 | Added optional `SuggestionOutputPath` parameter. When provided by `daily-workflow` parallel dispatch, passes through to `suggestion_log.md` to write to a per-subagent staging file instead of the default location (RFC: parallel-content-processing). |
| v1.3.0 | 2026-11-24 | Aligned Website metadata with `content-summary` v5.0 Answer-First Pyramid, placing `Domain` and publish date inside the collapsed `🧭 對我的意義與來源資訊` footer block without duplicating URL/date lines (RFC: content-summary-v5-reader-first.md, ADR-0001). |
| v1.4.0 | 2026-12-30 | Added authenticated `agent-browser` X fetch path (`scripts/fetch_x.py`) for `x.com` / `twitter.com` `/status/` and `/article/` URLs with fail-fast auth checking and profile lock serialization (RCA: `docs/rca/ingest_website_rca_2026-12-30_V1.md`, ADR-0002). |

## Architecture Decisions

### ADR-0001: Footer Metadata Alignment for Answer-First Layout

**Status**: Accepted · **Date**: 2026-11-24

**Context**: Prior Website reports printed `原文連結` and date fields twice across two top-of-file metadata blocks, pushing the core conclusion below boilerplate.

**Decision**: Populate Website-specific `Domain` (and optional publish date) inside the collapsed `🧭 對我的意義與來源資訊` footer block defined in `content-summary` v5.0 so line 1 starts directly with `🎯 一句話結論`.

**Consequences**: Zero top-of-file metadata clutter and no duplicate URL/timestamp lines.

### ADR-0002: Authenticated `agent-browser` Fetch Path for X (`x.com` / `twitter.com`)

**Status**: Accepted · **Date**: 2026-12-30

**Context**: As documented in [ingest_website_rca_2026-12-30_V1.md](../../../docs/rca/ingest_website_rca_2026-12-30_V1.md), X began redirecting `twitter.com` URLs to `x.com` with logged-out login walls on `/status/` pages and error shells on `/article/` pages, causing 7/7 X URLs to fail across both Jina Reader (`r.jina.ai`) and unauthenticated `content-cleaner` / `agent-browser`. Official X oEmbed returned `HTTP 404` for `/article/` URLs and stub links for article-wrapping posts.

**Decision**: Route `x.com` / `twitter.com` URLs in Step 1a directly to a deterministic `scripts/fetch_x.py` adapter backed by headed `agent-browser` (defaulting to `--headed` because headless Chromium receives `HTTP 403` on `x.com`, while headed Chromium loads public `/status/` and `/article/` pages directly without requiring login). Automatically load user-authenticated state (`$DATA_REPO/data/x-auth.json`, gitignored, mode `0600`) or a persistent profile (`X_BROWSER_PROFILE` / `~/.agent-browser/x-profile`, serialized with a file lock) when configured for login-gated posts, and fail fast with actionable `--login` instructions if a page hits a login wall.

**Trade-offs & Consequences**:
- **Pros**: $0 API cost; renders full `/status/` threads and `/article/` long-form pages; parallel-safe when using `--state x-auth.json`; strictly uses documented, user-authenticated access without bypassing auth controls.
- **Cons**: Requires one-time manual sign-in (`python3 scripts/fetch_x.py --login` or `--import-chrome`) and periodic refresh when X session cookies expire; if X blocks headless Chromium on a given network, users can enable `X_BROWSER_HEADED=true` in `workspace.local.env`.

### ADR (Portable Data Repo Separation)
- **Decision**: Parameterized data/report paths to `$DATA_REPO/...` and removed all machine-specific absolute paths so this skill runs cleanly from the public `knowledge-loop` knowledge-loop against any user's private Data Repo on macOS.
- **Changelog (2026-11-26)**: Adopted portable `$DATA_REPO` path convention and verified zero-PII / zero-absolute-path portability.
