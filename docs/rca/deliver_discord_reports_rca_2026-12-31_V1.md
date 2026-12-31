# RCA: Discord MCP Server - Webhook Token Written to Logs

- **Date**: 2026-12-31
- **Version**: V1
- **Status**: Fix approved and implemented on 2026-12-31
- **Related Skills/Rules**:
  - [deliver-discord-reports / SKILL.md](../../.agents/skills/deliver-discord-reports/SKILL.md)
  - [Discord & MCP Setup Guide](../guides/discord-mcp-setup-guide.md)
  - [AGENTS.md](../../AGENTS.md)

---

## 1. Observed Problem

The `discord-reports` MCP server writes the full Discord webhook URL, including its secret token, to stderr for every request that gets a response. Anyone who can read that log can post to the channel.

Reproduced offline with a fake token, a mock transport, `mcp` 2.3.0 and `httpx` 0.28.1:

```
HTTP Request: POST https://discord.com/api/webhooks/<id>/FAKE_TOKEN_FOR_TEST?wait=true "HTTP/1.1 200 OK"
```

**Not established**: whether this caused the webhook exposure reported on 2026-12-30.

---

## 2. Hypotheses Checked

| Possible source | Result | Evidence |
|---|---|---|
| `httpx` request log (INFO and above) | **Leaks** | Token present for HTTP 200 and HTTP 404 responses |
| `httpcore` DEBUG log | No leak | Logs `<Request [b'POST']>` and the host, never the path |
| Exceptions logged by the MCP SDK on a failed send | No leak | Both send tools catch `Exception` and return redacted text, so nothing reaches the SDK's exception logging |

---

## 3. Root Cause

1. Creating `FastMCP("discord-reports")` in `server.py` makes the SDK call `logging.basicConfig(level=INFO)` with a stderr handler.
2. `httpx` logs each completed request at INFO with its full URL. A Discord webhook URL contains the token.
3. `redact_webhook_url` was applied only to returned errors, never to log records.

**Why tests missed it**: CI does not install the `mcp` package. The fallback shim never configures logging, so the log line never appeared.

---

## 4. Fix

`publisher.py` attaches a filter to the `httpx` logger that applies `redact_webhook_url` to every record. The method, status and webhook ID stay in the log; the token becomes `***`.

The filter is on the logger rather than on its level or handlers, so later level changes, new handlers or another `basicConfig` call do not undo it.

### Verification

`test_webhook_token_never_reaches_process_output_or_log_files` in `tests/test_discord_reports.py` sends in a fresh process and checks stdout, stderr and a log file. It covers success, HTTP error, transport error and the real `httpcore` path, each with the SDK's default logging and with logging reconfigured to DEBUG after import. It turns logging on itself and requires the redacted line, so it also proves the fix in CI.

| Environment | Without the fix | With the fix |
|---|---|---|
| CI dependencies (no `mcp`, `httpx` 0.29.0) | 6 failed, 2 passed | 8 passed |
| Real SDK (`mcp` 2.3.0, `httpx` 0.28.1) | 6 failed, 2 passed | 8 passed |

The two cases that pass either way are transport errors: `httpx` logs no request line when there is no response. They guard the returned error text.

### Limits

- Logs written before the fix are not cleaned. An exposed token must be replaced by rotating the webhook.
- A server that is already running keeps the old behavior until it is restarted.
- `DiscordPublishError` keeps the original `httpx` error as its cause. Code that bypassed the tools and logged that traceback could expose a URL if the error text contained one. Nothing in this repository does so.
