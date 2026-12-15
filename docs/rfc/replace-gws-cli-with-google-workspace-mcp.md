# RFC: Replace `gws` CLI with Managed Google Workspace MCP Servers

## 1. Summary
Migrate Knowledge Loop's Gmail and Google Tasks integrations from the local `gws` CLI (`googleworkspace/cli`) to Google's managed remote **Google Workspace MCP** servers ([Configure Google Workspace MCP servers](https://developers.google.com/workspace/guides/configure-mcp-servers)): **Gmail MCP** (`https://gmailmcp.googleapis.com/mcp/v1self` or `/mcp/v1`) and **Google Tasks MCP** (`https://tasksmcp.googleapis.com/mcp/v1self` or `/mcp/v1`). This eliminates recurring macOS sandbox/keyring failures, removes all three bundled `gws-*` CLI adapter skills (reducing the catalog from 20 to 17 skills), and standardizes external integrations on MCP.

## 2. Status
- **Current Status**: Rejected — 2026-12-15
- **Proposal Date**: 2026-12-15
- **Last Updated**: 2026-12-15
- **Decision Rationale**: Not proceeding with implementation. Cross-coding-agent portability (running consistently across Antigravity, Claude Code, Codex, and future agents) is a hard requirement; per-client remote OAuth MCP setup and host-dependent subagent MCP propagation are unacceptable drawbacks compared to a single local `gws` CLI binary.

## 3. Motivation
Current `gws` CLI usage across `daily-workflow` and the `ingest-*` pipeline causes persistent operational friction and maintenance overhead:
1. **macOS Sandbox & Keyring Failures**: As recorded in [known_issues.md](../../known_issues.md), sandboxed subagents hit OS keychain errors (`Failed to set key in OS keyring: Platform secure storage failure`, requiring `GOOGLE_WORKSPACE_CLI_KEYRING_BACKEND=file`), discovery cache collisions (`error[discovery]: File exists (os error 17)`), and shell wrapper blocks.
2. **Recurring Token-Expiry Outages**: Local OAuth refresh tokens managed via `gws auth login` periodically expire or get revoked, halting `daily-workflow` runs until manual terminal re-authentication ([daily_workflow_rca_2026-09-20_V1.md](../rca/daily_workflow_rca_2026-09-20_V1.md), [daily_workflow_rca_2026-10-15_V1.md](../rca/daily_workflow_rca_2026-10-15_V1.md)).
3. **Brittle Shell Quoting & API Quirks**: Skills must construct nested JSON-in-bash flags (`--params '{...}' --json '{...}'`), guard against zsh `!` expansion, and work around CLI/API quirks (`gws tasks tasks update` missing-`id` bug) while granting broad `Bash(gws:*)` permissions.
4. **Protocol Fragmentation**: Knowledge Loop already uses MCP for Discord (`discord-reports`) and optional Notion integrations; moving Gmail and Tasks onto Google's official managed MCP servers unifies the integration layer and removes three third-party CLI adapter skills (`gws-shared`, `gws-gmail`, `gws-tasks`).

---

## 4. Detailed Design

### 4.1 Architecture & Workflow
```mermaid
flowchart LR
    DW["daily-workflow (Orchestrator)"] -->|"list_task_lists / list_tasks"| TMCP["Google Tasks MCP (tasksmcp.googleapis.com)"]
    DW -->|search_threads| GMCP["Gmail MCP (gmailmcp.googleapis.com)"]
    DW -->|"dispatch MESSAGE_ID"| NW["newsletter_worker (ingest-newsletter)"]
    DW -->|"dispatch URL + TASK_ID"| TW["threads / website / youtube workers"]
    NW -->|"get_message FULL_CONTENT\nunlabel_message UNREAD+INBOX"| GMCP
    TW -->|complete_task| TMCP
```

### 4.2 `gws` CLI to Google Workspace MCP Tool Mapping

| Workflow Step | Previous `gws` CLI Command | New Google Workspace MCP Call |
|---|---|---|
| Discover `Delegate` list ([daily-workflow](../../.agents/skills/daily-workflow/SKILL.md) Step 1) | `gws tasks tasklists list` | **Tasks MCP** `list_task_lists` → match `title == "Delegate"` (or override from `$DATA_REPO/data/integrations.md`) |
| List open tasks (`daily-workflow` Step 1) | `gws tasks tasks list --params '{"tasklist": "<ID>", "showCompleted": false, "maxResults": 100}'` | **Tasks MCP** `list_tasks` (`taskListId="<DELEGATE_LIST_ID>"`, `showCompleted=false`, `maxResults=100`; paginate via `pageToken` if returned) |
| Discover unread newsletters (`daily-workflow` Step 1/3, [ingest-newsletter](../../.agents/skills/ingest-newsletter/SKILL.md) Step 1) | `gws gmail users messages list --params '{"userId": "me", "q": "label:newsletter is:unread", "maxResults": 10}'` | **Gmail MCP** `search_threads` (`query="label:newsletter is:unread"`, `pageSize=10`) → filter messages carrying `"UNREAD"` in `labelIds` (call `get_thread` if `messageCount > 5`) |
| Read newsletter headers & HTML (`ingest-newsletter` Step 2-1) | `gws gmail +read --id [MESSAGE_ID] --headers --html` | **Gmail MCP** `get_message` (`messageId="<MESSAGE_ID>"`, `messageFormat="FULL_CONTENT"`) |
| Mark newsletter read & archive (`ingest-newsletter` Step 2-5) | `gws gmail users messages modify --params '{"userId": "me", "id": "[MESSAGE_ID]"}' --json '{"removeLabelIds": ["UNREAD", "INBOX"]}'` | **Gmail MCP** `unlabel_message` (`messageId="<MESSAGE_ID>"`, `labelIds=["UNREAD", "INBOX"]`) |
| Complete Google Task ([ingest-threads](../../.agents/skills/ingest-threads/SKILL.md) Step 5, [ingest-website](../../.agents/skills/ingest-website/SKILL.md) Step 5, [ingest-youtube](../../.agents/skills/ingest-youtube/SKILL.md) Step 7) | `gws tasks tasks patch --params '{"tasklist": "<DELEGATE_LIST_ID>", "task": "<TASK_ID>"}' --json '{"status": "completed"}'` | **Tasks MCP** `complete_task` (`taskListId="<DELEGATE_LIST_ID>"`, `taskId="<TASK_ID>"`) |

### 4.3 `PLAIN_TEXT` vs `FULL_CONTENT` in Gmail MCP `get_message`
Setting `messageFormat="PLAIN_TEXT"` (Gmail MCP's default) does **not** render HTML emails into clean Markdown and does **not** let `ingest-newsletter` skip content cleaning safely:
- **What `PLAIN_TEXT` actually does**: `get_message` with `PLAIN_TEXT` returns only the raw `text/plain` MIME part of an email and omits the `text/html` body.
- **Why `PLAIN_TEXT` causes silent truncation**: Newsletter senders frequently put a truncated teaser or stub in the `text/plain` MIME part while placing the full issue in `text/html`. As documented in [ingest-newsletter_rca_2026-05-15_V1.md](../rca/ingest-newsletter_rca_2026-05-15_V1.md), Hugging Face Daily Papers included only 2 of 12+ papers in `text/plain` while the full list lived in `text/html`.
- **Content-cleaning interaction**: `ingest-newsletter` does not invoke `content-cleaner`; `newsletter_worker` reads the message directly, strips sponsors/noise during summarization, and omits `Raw Content` from the final report.
- **Design Decision**: `ingest-newsletter` MUST pass `messageFormat="FULL_CONTENT"` explicitly on `get_message` so both text formats (including full HTML) are retrieved and `From` / `Subject` headers are verified complete.

### 4.4 `/mcp/v1` vs `/mcp/v1self`, Form Elicitation, and `MissingRequiredClientCapability`
Google's managed Workspace MCP servers expose two Streamable HTTP endpoint variants:
- **Primary Endpoint (`/mcp/v1`)**: Exposes the full toolset, including higher-impact actions (e.g., Gmail `send_message`, `reply`, `forward`; Tasks `delete_task`) guarded by server-driven **MCP Form Elicitation** for human-in-the-loop approval. If an MCP client that does **not** declare Form Elicitation capability invokes an elicitation-gated tool on `/mcp/v1`, the server rejects the call with `MissingRequiredClientCapability`.
- **Self-Mode Endpoint (`/mcp/v1self`)**: Designed for MCP hosts/clients that do not support Form Elicitation. It omits those elicitation-gated tools (`send_message`, `reply`, `forward`, `delete_task`) so unsupported clients never hit `MissingRequiredClientCapability`.
- **Compatibility with Knowledge Loop Write Operations**:
  - **Tasks MCP `/mcp/v1self`** **retains `complete_task`** (alongside `list_task_lists`, `list_tasks`, `get_task`, `create_task`, `update_task`, `uncomplete_task`, `undelete_task`).
  - **Gmail MCP `/mcp/v1self`** **retains `unlabel_message`** (supporting system label IDs `"UNREAD"` and `"INBOX"`).
  - Therefore, using `/mcp/v1self` **does NOT prevent** Knowledge Loop from completing Google Tasks or marking newsletters read and archived.
  - Note: `unlabel_message` still carries MCP tool annotations `readOnlyHint: false` and `destructiveHint: true`, so host-side client tool-approval policies still govern whether the user is prompted before mutating labels.
- **Recommendation**: Recommend `/mcp/v1self` (`https://gmailmcp.googleapis.com/mcp/v1self` and `https://tasksmcp.googleapis.com/mcp/v1self`) as the safer default for hands-free Knowledge Loop pipelines—it prevents accidental email sending or task deletion and avoids `MissingRequiredClientCapability` across diverse MCP clients—while documenting `/mcp/v1` as an option for elicitation-capable clients that want send/delete tools.

### 4.5 File & Module Changes

#### Skills Removed (Catalog: 20 → 17 Skills)
- **[DELETE]** `.agents/skills/gws-shared/` (`SKILL.md`) — CLI auth, global flags, and zsh quoting no longer needed.
- **[DELETE]** `.agents/skills/gws-gmail/` (`SKILL.md`) — replaced by Gmail MCP (`search_threads`, `get_thread`, `get_message`, `unlabel_message`).
- **[DELETE]** `.agents/skills/gws-tasks/` (`SKILL.md`) — replaced by Tasks MCP (`list_task_lists`, `list_tasks`, `complete_task`).

#### Skills, Personas, Docs & Verification Updated
- **[MODIFY]** `skills-lock.json` — remove `gws-gmail`, `gws-shared`, `gws-tasks`; retain `agent-browser`.
- **[MODIFY]** `THIRD_PARTY.md` — remove the `gws-*` row from the bundled third-party table.
- **[MODIFY]** `.agents/skills/daily-workflow/SKILL.md`, `README.md`, `references/dispatch_spec.md` — drop `gws:*` from `allowed-tools`, switch Step 1 & Step 3 discovery to Tasks MCP + Gmail MCP, and add ADR/Changelog.
- **[MODIFY]** `.agents/skills/ingest-newsletter/SKILL.md`, `README.md` — switch batch search, `get_message` (`FULL_CONTENT`), and `unlabel_message` (`UNREAD`, `INBOX`) to Gmail MCP; update ADR/Changelog.
- **[MODIFY]** `.agents/skills/ingest-threads/SKILL.md`, `README.md` — narrow `allowed-tools` to `Bash(agent-browser:*)`; complete tasks via Tasks MCP `complete_task`.
- **[MODIFY]** `.agents/skills/ingest-website/SKILL.md`, `README.md` — complete tasks via Tasks MCP `complete_task` (zero `Bash` requirement for Tasks).
- **[MODIFY]** `.agents/skills/ingest-youtube/SKILL.md`, `README.md` — drop `Bash(gws:*)`; complete tasks via Tasks MCP `complete_task` before `rm` cleanup.
- **[MODIFY]** `.agents/skills/content-summary/SKILL.md`, `README.md`, `references/output_template.md` — remove `gws-shared` analogy and replace `` `gws-gmail` `` with `` `Gmail MCP` ``.
- **[MODIFY]** `.agents/agents/newsletter_worker.md` (+ regenerated `.claude/agents/`, `.claude/subagents/`, `.codex/agents/`, `.codex/subagents/` via `scripts/sync_subagents.py`) — remove `- gws-gmail` from `skills:`.
- **[NEW]** `docs/guides/google-workspace-mcp-setup-guide.md` — GCP project/API enablement (`tasks.googleapis.com`, `tasksmcp.googleapis.com`, `gmail.googleapis.com`, `gmailmcp.googleapis.com`), OAuth 2.0 setup, `/mcp/v1self` vs `/mcp/v1` endpoints, client config snippets, Standard Tier quota notes, and troubleshooting.
- **[NEW]** `docs/plan/replace-gws-cli-with-workspace-mcp-plan.md` — implementation plan synced per `AGENTS.md`.
- **[MODIFY]** `docs/guides/setup-guide.md`, `README.md`, `known_issues.md` — update onboarding to MCP, update skill catalog count (`17 Skills`, `CLI Adapters (1)`), and replace `## gws` CLI entries with `## google_workspace_mcp` + `## subagents`.
- **[MODIFY]** `scripts/audit_public_repo.py`, `tests/test_public_repo_hygiene.py` — remove `"gws-gmail-"` link-check exception, update skill count assertion (`20` → `17`), and add regression check ensuring zero `gws` CLI references in active skills/personas.

---

## 5. Drawbacks & Risks
1. **Context Window / Tool Registry Overhead**: Adding two remote MCP servers introduces ~15–25 tool schemas into the client's MCP registry (mitigated in hosts that support lazy/deferred MCP tool loading).
2. **Per-Client OAuth Configuration Overhead**: Unlike a single `gws` binary on `$PATH` shared across Antigravity, Claude Code, and Codex, remote Streamable HTTP MCP requires configuring GCP OAuth Client ID/Secret and redirect URIs per host client.
3. **Subagent MCP Propagation Dependency**: Parallel workers (`newsletter_worker`, `threads_worker`, `website_worker`, `youtube_worker`) already set `enable_mcp_tools: true`, but rely on the host harness propagating authenticated remote MCP tools into child subagents.
4. **Loss of Shell Composability**: Cannot pipe raw API responses to `jq`, redirect large newsletter HTML to `.tmp/`, or fall back to shell base64 MIME decoding during ad-hoc debugging.
5. **Thread-First Gmail Search & Standard Tier Quota**: `search_threads` returns up to 5 messages per thread (requiring an extra `get_thread` call when `messageCount > 5`) and counts against Google's Standard Tier limit of **5,000 requests/day per project per product** (ample for personal daily workflows, but enforced without billing).
6. **Client-Side Approval Prompts on Mutations**: Even on `/mcp/v1self`, `unlabel_message` (`destructiveHint: true`) may trigger host-level confirmation prompts unless the user configures auto-approval rules for that tool.

---

## 6. Alternatives Considered
- **Option A: Keep `gws` CLI (Status Quo)**
  - *Description*: Continue using `googleworkspace/cli` and the three `gws-*` skills with `known_issues.md` workarounds.
  - *Rationale for Rejection*: Persistent macOS sandbox keyring/cache breakages, periodic manual OAuth re-logins, and third-party skill maintenance outweigh CLI convenience.
- **Option B: Dual-Mode Support (`gws` CLI + Google Workspace MCP)**
  - *Description*: Keep `gws-*` skills as a fallback alongside MCP instructions.
  - *Rationale for Rejection*: Doubles documentation complexity, preserves `Bash(gws:*)` blast radius, and keeps three obsolete third-party skills in the catalog.
- **Option C: Default `get_message` to `PLAIN_TEXT` and Fall Back to `FULL_CONTENT`**
  - *Description*: Request `PLAIN_TEXT` first to save tokens, then re-fetch `FULL_CONTENT` if truncated.
  - *Rationale for Rejection*: Reliably detecting silent truncation (e.g., 2 of 12 newsletter items) without inspecting the HTML is error-prone; `FULL_CONTENT` guarantees completeness in one round-trip. (May be revisited later only for explicitly allowlisted senders.)
- **Option D: Host-Specific Gmail Plugin CLI**
  - *Description*: Replace `gws` with an IDE/client-specific local email plugin.
  - *Rationale for Rejection*: Knowledge Loop targets multiple agent platforms (Antigravity, Claude Code, Codex) and also requires Google Tasks integration.

---

# ADR: Retain `gws` CLI Over Google Workspace MCP (Proposal Rejected)

## Context
Evaluated replacing the local `gws` CLI with Google's managed remote Google Workspace MCP servers (`gmailmcp.googleapis.com`, `tasksmcp.googleapis.com`) across `daily-workflow`, four `ingest-*` skills, and four worker subagents.

## Decision Drivers
- **Cross-coding-agent portability (primary, non-negotiable)**: Workflows must run consistently across Antigravity, Claude Code, Codex, and future coding agents.
- Uniform subagent tool availability without host-specific MCP propagation guarantees.
- macOS sandbox reliability.
- Minimal setup and maintenance footprint.

## Decisions Made
**Reject** the migration proposal and **retain `gws` CLI** (keeping `.agents/skills/gws-shared`, `gws-gmail`, and `gws-tasks`) as the canonical Gmail and Google Tasks adapter. Preserve this RFC's tool mapping, `PLAIN_TEXT` vs `FULL_CONTENT` analysis, `/mcp/v1` vs `/mcp/v1self` findings, and trade-off analysis as a documented architectural record.

## Consequences
- **Positive**: A single `gws` binary works uniformly across coding agents with zero per-client OAuth/MCP config drift, guaranteed subagent access via shell, and preserved shell composability (`jq`, `.tmp/` redirection).
- **Negative**: Retains existing macOS sandbox keyring/cache workarounds in [known_issues.md](../../known_issues.md) and three bundled `gws-*` adapter skills.
- **Revisit Criteria**: Re-evaluate only if major coding agents converge on standardized, portable remote OAuth MCP configuration with guaranteed subagent propagation.
