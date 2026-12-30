---
name: ingest-website
description: "Fetch a generic website URL and produce a summary report in the configured output language (defaulting to English) using the Jina Reader API, then mark the Google Task as completed. Use when the user provides a website URL to process, says 'ingest this article', 'summarize this page', 'process this website', or when invoked by daily-workflow for tasks in the Delegate list that are not Threads or YouTube URLs. Triggers include any http/https URL that is not threads.net, threads.com, youtube.com, or youtu.be."
---

# ingest-website

Full lifecycle for a single website task: fetch via Jina Reader → summarise → write report → append suggestion → mark done.

> **Prerequisites**: Network access to `r.jina.ai`; `agent-browser` (headed mode by default, optional `$DATA_REPO/data/x-auth.json` for login-gated posts) for `x.com` / `twitter.com` URLs. For Google Tasks API calls, refer to `../gws-tasks/SKILL.md`.

## Parameters

| Parameter | Required | Description |
|---|---|---|
| `WEBSITE_URL` | Yes | The website URL to fetch and summarise. |
| `TASK_ID` | Yes | Google Tasks task ID to mark as completed. |
| `DELEGATE_LIST_ID` | Yes | Google Tasks tasklist ID for the Delegate list. |
| `SuggestionOutputPath` | Optional | When provided by `daily-workflow`, pass through to `suggestion_log.md` to write to a per-subagent file instead of the default location. |

---

## Procedure

### Step 1 — Fetch the website content

#### Step 1a — X (`x.com` / `twitter.com`) URLs (Headed `agent-browser`, Optional Auth)

If `WEBSITE_URL` has hostname `x.com`, `www.x.com`, `mobile.x.com`, `twitter.com`, `www.twitter.com`, or `mobile.twitter.com`, do **not** call Jina Reader (`r.jina.ai` hits X's login wall on `/status/` and error shells on `/article/`). Instead, run the deterministic browser fetcher (uses `--headed` by default to avoid X's headless HTTP 403 block, and automatically loads `$DATA_REPO/data/x-auth.json` or a configured profile if present):

```bash
python3 scripts/fetch_x.py "<WEBSITE_URL>" --output ".tmp/fetch_x_<TASK_ID>.md" --json
```

Inspect the JSON result:
- `status == "ok"`: Read `.tmp/fetch_x_<TASK_ID>.md` and proceed directly to **Step 2**.
- `status == "auth_missing"` or `status == "auth_expired"`: **Fail fast** — do NOT retry Jina or unauthenticated headless scraping, and do NOT mark the Google Task as completed. Log:
  ```
  ⚠️ Skipping '<title>': X auth required (<status>). Run `python3 scripts/fetch_x.py --login` to save $DATA_REPO/data/x-auth.json.
  ```
- Any other non-ok status (`error_page`, `navigation_failed`, `empty_content`): Log the `reason` and skip without marking the task as completed.

#### Step 1b — All Other Websites (Jina Reader + `content-cleaner` fallback)

Prepend `https://r.jina.ai/` to the target URL and fetch using `read_url_content`:

```
https://r.jina.ai/<TARGET_URL>
```

**If Jina Reader fails** (empty response, HTTP error, or clearly broken content):

> 📄 Fall back to the `content-cleaner` skill to perform a direct HTTP fetch with AI text extraction.

If both fail, log the error and skip — do NOT mark the task as completed:

```
⚠️ Skipping '<title>': fetch failed (Jina + content-cleaner both failed).
```

### Step 2 — Generate a summary in the configured output language

> 📄 Read `../content-summary/references/summarise.md`

### Step 3 — Write the report

> 📄 Read `../content-summary/references/filename_rules.md`

Directory: `$DATA_REPO/reports/Website_YYYY_MM_DD/`  
Filename: `[domain]_[slugified_title].md` (hostname without `www.`, then slugified page title)

> 📄 Read `../content-summary/references/output_template.md`

**Website-specific metadata**:
- Include `Domain: <hostname>` (e.g. `martinfowler.com`) and optional original publish date (`發布日期: YYYY-MM-DD`) in the `來源紀錄` line inside the `🧭 對我的意義與來源資訊` `<details>` block of `output_template.md`.
- Do NOT add top-of-file metadata boilerplate above the `🎯 一句話結論` callout.

**Omit `## 📄 原始內容`** entirely — do not include the raw Jina Markdown in the report.

Confirm the file is written before proceeding.

### Step 4 — Append suggestion to pending backlog

> 📄 Read `../content-summary/references/ai_analysis.md`

> 📄 Follow `../content-summary/references/suggestion_log.md`

`{SourceType}` = `Website`

If `SuggestionOutputPath` was provided by the caller, pass it through to `suggestion_log.md`.

### Step 5 — Mark the task as completed

```bash
gws tasks tasks patch \
  --params '{"tasklist": "<DELEGATE_LIST_ID>", "task": "<TASK_ID>"}' \
  --json '{"status": "completed"}'
```

Log: `"✅ Task '<title>' marked as completed. Report saved to $DATA_REPO/reports/Website_YYYY_MM_DD/<filename>.md"`

---

## Troubleshooting

**X (`x.com`) returns `auth_missing` or `auth_expired`**: Run `python3 scripts/fetch_x.py --login` once to sign in to X in a headed browser and save `$DATA_REPO/data/x-auth.json` (mode `0600`, gitignored), or run `python3 scripts/fetch_x.py --import-chrome` when Chrome is running with `--remote-debugging-port=9222`. If X rejects headless mode even with saved state, set `X_BROWSER_HEADED=true` in `workspace.local.env` or pass `--headed`.

**Jina returns empty or garbled content**: Dynamic React/SPA sites may not render well. Fall back to `content-cleaner` and proceed with whatever text is extracted.

**`gws tasks tasks patch` fails**: Double-check `tasklist` and `task` are IDs (not titles).
