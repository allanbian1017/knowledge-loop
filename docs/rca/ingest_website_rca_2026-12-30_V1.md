# RCA: 100% Fetch Failure on X (`x.com`) Status and Article URLs

- **Date**: 2026-12-30 | **Version**: V1 | **Status**: Implemented (Option A — 2026-12-30); see [Implementation Status](#implementation-status)
- **Affected skills**: [ingest-website](../../.agents/skills/ingest-website/SKILL.md), [daily-workflow](../../.agents/skills/daily-workflow/SKILL.md), [content-cleaner](../../.agents/skills/content-cleaner/SKILL.md)
- **Related**: [known_issues.md](../../known_issues.md), [smart-fallback-routing.md](../rfc/smart-fallback-routing.md), [agent-browser authentication.md](../../.agents/skills/agent-browser/references/authentication.md)

---

## Symptom

During the 2026-12-30 `daily-workflow` run, **7 / 7 (100%)** `x.com` URLs in the Google Tasks `Delegate` queue (3 `/status/` URLs and 4 `/article/` URLs) failed ingestion across both documented fetch paths (`r.jina.ai` with `twitter.com` rewrite and `content-cleaner` / `agent-browser`), leaving all 7 tasks incomplete.

Previously, identical URL types (`x.com/*/status/*` and `x.com/*/article/*`) succeeded on **2026-12-18** and **2026-12-21**.

---

## Quantitative Evidence

| Probe / Run | Target Type | Sample Size | Outcome | Exact Error Observed |
|---|---|---:|---|---|
| 2026-12-30 `daily-workflow` (`website_worker`) | `x.com/*/status/*` | 3 | **0 / 3 (0%)** | Jina returned `## Log in or sign up for X`; `agent-browser` returned `net::ERR_HTTP_RESPONSE_CODE_FAILURE` |
| 2026-12-30 `daily-workflow` (`website_worker`) | `x.com/*/article/*` | 4 | **0 / 4 (0%)** | Jina returned `## Something went wrong`; `agent-browser` returned `HTTP 403` / `net::ERR_HTTP_RESPONSE_CODE_FAILURE` |
| Regression replay of 2026-12-21 succeeded URLs via `r.jina.ai` (`twitter.com` rewrite) | 1 status + 1 article | 2 | **0 / 2 (0%)** | Both redirected `Final URL: https://x.com/...`; status hit login wall, article hit `## Something went wrong` |
| `r.jina.ai` with `X-Engine: browser` + `X-No-Cache: true` | 1 status + 1 article | 2 | **0 / 2 (0%)** | Identical login wall (status) and `## Something went wrong` (article) |
| Official `publish.x.com/oembed` (`-L`) | 1 status + 1 article | 2 | **0 / 2 usable** | Status returned only a stub `t.co` link (`location: https://x.com/i/article/...`, no body); article returned `HTTP 404` |
| Unauthenticated `agent-browser` (`v0.27.1`) | 1 status | 1 | **0 / 1 (0%)** | `✗ Navigation failed: net::ERR_HTTP_RESPONSE_CODE_FAILURE`; no `x-auth.json` or saved `~/.agent-browser/sessions/` exists |

---

## Root Causes

1. **The `x.com` → `twitter.com` Jina Reader workaround has broken upstream.**
   [`known_issues.md`](../../known_issues.md) documented rewriting `x.com` to `twitter.com` when calling `r.jina.ai`. As of 2026-12-30, `twitter.com` redirects immediately to `https://x.com/...`, where X enforces a logged-out login wall on `/status/` pages and returns an error shell (`## Something went wrong`) on `/article/` pages—even for URLs that succeeded 9 days earlier (2026-12-21) and even with `X-Engine: browser` + `X-No-Cache: true`.
2. **Unauthenticated headless `agent-browser` cannot load `x.com`.**
   When Jina fails, [`ingest-website/SKILL.md`](../../.agents/skills/ingest-website/SKILL.md) falls back to `content-cleaner`, which launches unauthenticated headless Chromium via `agent-browser`. X rejects these requests with `HTTP 403` / `net::ERR_HTTP_RESPONSE_CODE_FAILURE`. Unlike [`fetch-threads-post/SKILL.md`](../../.agents/skills/fetch-threads-post/SKILL.md), there is no authenticated state loading (`x-auth.json` / persistent browser profile) or pre-check.
3. **Official X oEmbed does not support X Articles or long-form content.**
   `publish.x.com/oembed` returns `HTTP 404` for `/article/` URLs and only returns a stub `t.co` link (redirecting to `x.com/i/article/...`) for status posts that wrap an X Article.
4. **No X-specific routing or fail-fast pre-check in `daily-workflow`.**
   All `x.com` / `twitter.com` URLs fall into generic `website_queue`, spawning 7 full `website_worker` subagents that each repeat the same failing Jina + unauthenticated `agent-browser` sequence.

---

## Proposed Fix Options (Not Applied; Needs Approval)

All options strictly use documented, sanctioned access paths (no login-wall or anti-bot bypasses):

### Option A — Authenticated `agent-browser` Profile / State (Zero API Cost)
Add a dedicated X fetch path (e.g., `fetch-x-post` skill or deterministic `scripts/fetch_x.py` called by `ingest-website`) using your own authenticated browser session—matching the existing `agent-browser` authentication pattern (`--profile` / `--state` or `--auto-connect` from logged-in Chrome, stored gitignored in `$DATA_REPO` or `~/.agent-browser/`):
- **Pros**: $0 API cost; renders full `/status/` threads, Note Tweets, and `/article/` bodies identically to your browser; same pattern can also fix the 2 failing Threads tasks (`threads-auth.json`).
- **Cons**: Requires one-time manual login (`--headed` or Chrome `--auto-connect state save`) and periodic re-login when cookies expire; headless Chromium may still need `--channel chrome` (or `--headed`) if X flags headless fingerprints.

### Option B — Official X API v2 Pay-Per-Use Integration (Best for Scheduled Headless Runs)
Add a deterministic `scripts/fetch_x.py` that calls official X API v2 (`GET https://api.x.com/2/tweets/{id}?tweet.fields=text,note_tweet,article,author_id,created_at&expansions=author_id`) using your credentials in macOS Keychain / gitignored `workspace.local.env`:
- **Pros**: 100% headless & reliable for scheduled daily tasks; no cookie expiration or browser fingerprint issues; official pay-per-use pricing (~`$0.005`/post read, ~$1/month at 7 posts/day).
- **Cons**: Requires an X Developer account with funded credits; must verify `/article/{id}` ID mapping and whether `article` read requires OAuth 2.0 User Context vs App-Only Bearer Token.

### Option C — Hybrid (Recommended)
Implement a deterministic `scripts/fetch_x.py` adapter + update [`ingest-website/SKILL.md`](../../.agents/skills/ingest-website/SKILL.md) and [`known_issues.md`](../../known_issues.md) with an ordered, fail-fast chain:
1. If official X API credentials exist in env/Keychain → fetch via X API v2.
2. Else if an authenticated `agent-browser` X profile/state exists (e.g. `$DATA_REPO/data/x-auth.json` or configured profile) → fetch via `agent-browser` and extract full post/article text.
3. Else → **fail fast** in <1s with a clear actionable setup message instead of spawning broken Jina/headless loops.

---

## Automated Verification Plan (After Approval)

- **What to test**:
  1. URL parser & normalizer for `x.com/*/status/*`, `x.com/*/article/*`, `x.com/i/article/*`, and `twitter.com` equivalents (including query-param stripping).
  2. Fail-fast behavior when neither X API credentials nor saved `x-auth.json`/profile is present (exits non-zero with structured reason, zero wasted network retries).
  3. Mocked X API v2 response parsing (standard tweet, `note_tweet`, and `article` payload) and mocked `agent-browser` login-wall detection.
  4. Skill validation and public-repo hygiene checks.
- **How to test**:
  ```bash
  python3 -m pytest -p no:recording tests/test_fetch_x.py
  python3 scripts/validate_skill.py .agents/skills/ingest-website/SKILL.md
  python3 scripts/audit_public_repo.py
  ```
- **Expected behavior**: All unit/fixture tests pass with 0 failures; `validate_skill.py` passes; `audit_public_repo.py` reports 0 PII/absolute-path violations; live smoke test on 1 pending `/status/` and 1 pending `/article/` URL succeeds once your chosen auth method is configured.

---

## Implementation Status

Implemented on 2026-12-30 (headed `agent-browser` default + optional authenticated state/profile).

**Key live discovery**: Headless Chromium received `HTTP 403` (`Access to x.com was denied`), whereas `--headed` `agent-browser` loaded both public `/article/` and `/status/` pages directly without requiring login (`Warp` article: **8,989 chars**; `Addy Osmani` article-status: **23,938 chars**). `scripts/fetch_x.py` therefore defaults to `--headed` with optional `$DATA_REPO/data/x-auth.json` / profile support for login-gated posts.

| Change | Status | Location |
|---|---|---|
| Deterministic X fetcher (headed default + optional `--state` / `--profile`, `--login`, `--import-chrome`, `--check-auth`, progressive scroll, login-wall detection, profile lock) | Done | `scripts/fetch_x.py` |
| `ingest-website` Step 1a X routing & fail-fast auth handling | Done | `.agents/skills/ingest-website/SKILL.md` |
| Skill ADR-0002 & Changelog v1.4.0 | Done | `.agents/skills/ingest-website/README.md` |
| Update obsolete `twitter.com` Jina workaround | Done | `known_issues.md` |
| Gitignore protection for `*auth*.json` / `data/x-auth.json` | Done | `.gitignore` & `$DATA_REPO/.gitignore` |
| Automated unit & fixture test suite (29 tests) | Done | `tests/test_fetch_x.py` |
