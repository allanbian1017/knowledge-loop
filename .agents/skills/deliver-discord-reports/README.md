# deliver-discord-reports Skill

## Overview

The `deliver-discord-reports` skill delivers `daily-workflow` Markdown reports (`$DATA_REPO/reports/distillations/Knowledge_Distillation_YYYY_MM_DD.md` and `$DATA_REPO/reports/<Type>_YYYY_MM_DD/*.md`) to a Discord Forum or Text channel using the local Python `discord-reports` MCP server (`mcp_servers/discord_reports/`).

## Quick Setup

See the full step-by-step guide: [Discord & MCP Setup Guide](../../../docs/guides/discord-mcp-setup-guide.md).

Minimal `~/.gemini/config/mcp_config.json` entry:

```json
{
  "mcpServers": {
    "discord-reports": {
      "command": "uv",
      "args": [
        "run",
        "--directory",
        "<REPO_ROOT>/mcp_servers/discord_reports",
        "python",
        "server.py"
      ],
      "env": {
        "DISCORD_WEBHOOK_URL": "https://discord.com/api/webhooks/YOUR_ID/YOUR_TOKEN",
        "DISCORD_CHANNEL_TYPE": "forum",
        "DISCORD_DEFAULT_MODE": "per_report",
        "DISCORD_USERNAME": "Daily AI Digest"
      }
    }
  }
}
```

## MCP Tools Exposed

| Tool | Purpose | Key Parameters |
|---|---|---|
| `discord_publish_daily_reports` | Publish daily distillation + source `.md` bundle | `date`, `mode`, `include_source_files`, `force`, `dry_run` |
| `discord_send_report_file` | Send a single `.md` report inside `$DATA_REPO/reports/` | `report_path`, `thread_id`, `attach_markdown`, `dry_run` |
| `discord_delivery_status` | Query SHA-256 idempotency ledger (`$DATA_REPO/data/discord_delivery_log.json`) | `date` |

---

## Architecture Decision Records (ADRs)

### ADR-0001: Webhook-First Local Python MCP over Open-Source Alternatives
- **Context**: Neither Discord, Anthropic, nor the Antigravity Marketplace ships an official Discord MCP. Community Bot MCPs (`IQAIcom/mcp-discord`, `barryyip0625/mcp-discord`) require Bot Token + Privileged Intents and expose 20–160+ tools without Markdown sanitization or `.md` batching; community Webhook MCPs (`@kongyo2/discord-webhook-mcp`, `thesammykins/notifyme_mcp`) lack Forum `thread_name`/`thread_id` chaining and `.md` file uploads.
- **Decision**: Build a local 3-tool Python `FastMCP` + `httpx` stdio server (`mcp_servers/discord_reports/`) authenticated solely via `DISCORD_WEBHOOK_URL`.
- **Consequences**: One-minute setup with channel-scoped least-privilege access, deterministic v5.0 Markdown conversion, and full offline `pytest` coverage; push-only by design (no Discord message reading).

### ADR-0002: Forum Channel Daily Threading & Multi-File `.md` Batching
- **Context**: Daily runs can produce 1 distillation + 20+ source `.md` reports containing GFM tables and `<details>` accordions, while Discord caps messages at 2,000 chars, embeds at 6,000 total chars, and attachments at 10 files / 10 MB per request.
- **Decision**: Open one daily Forum post via `POST ?wait=true` (`thread_name`), capture `channel_id` as `thread_id`, convert tables/accordions deterministically, chunk prose `<= 1,900` chars, and upload `.md` files in `<= 10`-file / `<= 8 MB` batches via `?thread_id=...`.
- **Consequences**: Clean mobile/desktop Forum archive per day without hitting Discord 400 limits.

### ADR-0003: SHA-256 Idempotency Ledger & Credential Redaction
- **Context**: Rerunning `daily-workflow` or `deliver-discord-reports` on the same day should not spam duplicate Forum posts, and webhook tokens must never leak into logs or agent transcripts.
- **Decision**: Record a SHA-256 hash of delivered files in `$DATA_REPO/data/discord_delivery_log.json` (skipping identical reruns unless `force=True`), enforce `<repo_root>/reports/` path containment, and scrub webhook tokens on all errors.
- **Consequences**: Safe idempotent reruns and strict adherence to credential-isolation rules.

### ADR-0004: Compact 1-Message Forum Post Per Report (`per_report` Default Mode)
- **Context**: Posting full pillar deep dives and processed-report tables as thread replies adds noise, while raw `.md` attachments showed literal `<details>` HTML tags in Discord's plain-text preview.
- **Decision**: Make `per_report` the default mode: each individual source report opens 1 single-message Forum post (`🎯` + `⭐` + `⚡` + `🔗` Embed + in-memory sanitized `.md` attachment, zero thread replies), and the Daily Knowledge Distillation opens 1 single-message post last at the top (`🎯 今日一句話結論` + `⚡ 本週唯一行動` Embed + in-memory sanitized `Knowledge_Distillation_YYYY_MM_DD.md`, zero thread replies).
- **Consequences**: Every Forum post is a clean 1-message Answer-First card with full detail available cleanly in the sanitized `.md` preview, reducing HTTP volume from ~67 to ~28 requests/day while leaving local `.md` files untouched.

### ADR-0005: Pure Native Discord Markdown Without `.md` Attachments (Option C)
- **Context**: Discord's inline `.md` attachment viewer displays raw unrendered plain text (breaking GFM tables, Mermaid diagrams, and Markdown typography), while Embed borders narrow mobile viewport width.
- **Decision**: Render `per_report` and `discord_send_report_file` directly as **full-width native Discord Markdown** (`# / ## / ### / -#`, `> blockquote`, angle-bracketed `[Label](<url>)` suppressing link preview spam, GFM tables converted to 2-line bullet + column-0 `-# ↳` subtext cards, Mermaid flowcharts/subgraphs converted to Unicode arrow flows, `<details>` converted to `###` sections) with zero Embed boxes and `include_source_files=False` / `attach_markdown=False` by default.
- **Consequences**: Full-width, native typography on desktop and mobile with zero raw `<details>`, pipe tables, or Mermaid code; local `.md` files remain unchanged in git.

### ADR-0006: Dark-Mode PNG Rendering for Tables & Mermaid Diagrams (`table_renderer.py`)
- **Context**: Discord does not render GFM tables or Mermaid diagrams natively; vertical text workarounds lose side-by-side column comparison and visual flow clarity.
- **Decision**: Render `## 📊 一張表看懂` / `## 📊 跨來源主題速覽` into `overview_table.png` (`1240px` dark-mode card, 27–28px CJK typography) and each `mermaid` block into `diagram_N.png` (matching Discord dark-mode step-card or subgraph flow diagram) in memory via Pillow, sending `diagram_N.png` in its own dedicated `### 🔄 系統流程` message so neither image shrinks into a 2-up thumbnail grid (falling back gracefully to indented `` `Column` `` badges and text flows if Pillow is absent).
- **Consequences**: Full-width side-by-side comparison tables and visual flowcharts natively inside Discord with zero external API calls and ~30ms local render time.

---

### ADR-0007 — Native embeds for Markdown tables

Accepted 2026-12-30. Supersedes the table portions of ADR-0005 and ADR-0006. Raster tables shrink on mobile and depend on installed fonts. Both `per_report` and single-file delivery keep prose in order and turn each comparison into a [Discord embed](https://docs.discord.com/developers/resources/message#embed-object). The section heading stays in the message. Table embeds omit the title so the first row immediately follows the heading. The first cell identifies the row and the remaining cells carry their column labels. Rows stack vertically, trading horizontal alignment for selectable text and predictable wrapping. Separate pages respect the 25-field and 6,000-character limits. Long rows continue across fields. Only diagrams use Pillow. Compact digest modes keep their summary behavior.

### ADR-0008 — Put the comparison grid before the details

Accepted 2026-12-30. Amends ADR-0007. Stacked fields made it hard to scan down a column. Use a fenced grid with a target width of 38 monospace columns, counting wide characters as two and combining marks as zero. Repeat the header on each page and split between rows. When a table is too wide, preview up to three columns using emphasized or leading phrases and keep every cell in the following untitled fields. Linked cells also retain their clickable details. The preview can abbreviate text and client fonts may vary. The original Markdown stays intact.

### ADR-0009 — Put every cell in one grid

Accepted 2026-12-30. Supersedes the preview and detail fields of ADR-0007 and ADR-0008. Reader review compared three layouts. A preview above embed fields read like two copies of the table. Nested bullets below the preview lost the relationship between rows and columns. Use one fenced grid that contains the full text. Wrap cells within the table width, start each clause and in-cell list item on its own line, and give spare width to the column that most shortens the table. Keep a section heading in the same message as its table. Code blocks cannot render links or bold text, so list link targets below the grid. The cost is height. Columns can be as narrow as four Chinese characters, and tables with more than four columns get narrower still.

### ADR-0010 — Measure Discord's real character widths

Accepted 2026-12-30. Amends ADR-0008 and ADR-0009. Those layouts assumed that a Chinese character is exactly two Latin columns wide. Ruler screenshots showed 1.67 on desktop and 1.57 on Android, so separators drifted by up to 4.7 columns. A narrow desktop panel fits 34 Latin characters and the Android phone fits 36, so the 38-column rule also wrapped. Limit tables to 34 columns. Pad with full-width spaces for missing Chinese characters and ordinary spaces for missing Latin ones, which holds at both ratios. Rows mixing both scripts can still drift by about one column. Draw row rules without `+` marks, because dashes and Chinese text scale differently. Other phones and fonts are unmeasured.

### ADR-0011 — Keep English words whole in narrow columns

Accepted 2026-12-30. Amends ADR-0009. Column widths were chosen only to make the table shorter, so names such as `Evaluator-optimizer` broke mid-word into three lines. Let compound names wrap after a hyphen, underscore or slash, and count each split word as five extra lines when choosing widths. Dates stay whole. Across 19 tables from 13 reports, split words fell from 21 to 7 and total height rose from 571 to 584 lines. One table rose from 21 to 27 lines. Setting a fixed minimum width per column was rejected because it made a dense table 61 lines taller. A word can still split when it is too long to fit beside readable columns, such as `Parallelization` in a three-column table.

## Changelog

| Version | Date | Change Summary |
|---|---|---|
| v1.4.4 | 2026-12-30 | Wrap compound names at hyphens and widen columns to keep English words whole (ADR-0011). |
| v1.4.3 | 2026-12-30 | Align columns using measured Discord character widths and limit tables to 34 columns (ADR-0010). |
| v1.4.2 | 2026-12-30 | Show the full text of every table in one wrapped grid, with links listed below (ADR-0009). |
| v1.4.1 | 2026-12-30 | Align compact tables in code blocks and keep full details for wide or linked tables (ADR-0008). |
| v1.4.0 | 2026-12-30 | Use titleless native Discord embeds for overview and inline comparison tables, including long tables and messages without Pillow (ADR-0007). |
| v1.3.0 | 2026-11-25 | Added dark-mode Pillow PNG renderers (`table_renderer.py`) for both GFM tables (`overview_table.png`, `1240px` larger CJK typography, CJK punctuation-aware wrapping) and Mermaid diagrams (`diagram_N.png`, dedicated full-width message), upgraded star ratings to bright gold `⭐` emoji + `(N/5)`, and retained graceful text fallbacks. |
| v1.2.0 | 2026-11-25 | Switched `per_report` and `discord_send_report_file` to **Option C (Pure Native Discord Markdown)**: full-width `# / ## / ### / -#` formatting, 2-line subtext table cards, Mermaid-to-Unicode flow converter (`convert_mermaid_to_discord`), angle-bracketed preview-free links, and zero `.md` attachments by default (`include_source_files=False`). |
| v1.1.0 | 2026-11-25 | Added `per_report` mode as the new default (1 Forum post per source report + top Daily Digest post), multi-thread tracking (`thread_ids`, `posts_created`), polite pacing, and in-memory `.md` attachment sanitization (strips `<details>`/`<summary>`/`<b>` and flattens tables for Discord file previews while leaving local `.md` files untouched). |
| v1.0.0 | 2026-11-25 | Initial release: `deliver-discord-reports` skill paired with local `discord-reports` Python MCP server (`mcp_servers/discord_reports/`), Forum threading, v5.0 sanitization, `.md` batching, and SHA-256 idempotency ledger. |

### ADR (Portable Data Repo Separation)
- **Decision**: Parameterized data/report paths to `$DATA_REPO/...` and removed all machine-specific absolute paths so this skill runs cleanly from the public `knowledge-loop` knowledge-loop against any user's private Data Repo on macOS.
- **Changelog (2026-11-26)**: Adopted portable `$DATA_REPO` path convention and verified zero-PII / zero-absolute-path portability.
