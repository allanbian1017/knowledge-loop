# RFC: Two-Phase Local Scoped Auto-Commit for `daily-workflow`

## 1. Summary

Automate local git commits in `$DATA_REPO` during `daily-workflow` so newly generated daily reports, distillations, suggestion queues, and review calibrations are snapshotted safely without manual git steps. A deterministic script (`scripts/commit_daily_outputs.py`) executes at two fail-soft checkpoints (Step 7 after Discord delivery and Step 9 after Suggestion Review), staging only scoped paths while preserving unrelated staged or dirty work.

## 2. Status

- **Current Status**: Approved — 2026-12-15
- **Proposal Date**: 2026-12-15
- **Last Updated**: 2026-12-15

## 3. Motivation

- Running `daily-workflow` generates date-stamped Markdown reports under `$DATA_REPO/reports/` and updates suggestion logs and preference files under `$DATA_REPO/data/`, requiring a manual `git add` + `git commit` after every run.
- Because `Review Suggestions` is interactive and may be deferred or aborted mid-session, relying on a single post-review commit risks leaving generated reports uncommitted.
- `$DATA_REPO` may simultaneously contain unrelated work-in-progress edits (e.g., `data/goals.md`, `.tmp/`, or staged changes) that must never be swept into automated daily commits or pushed to a remote automatically.

---

## 4. Detailed Design

### 4.1 Architecture & Workflow

```mermaid
graph TD
    A[Step 6: Deliver to Discord] --> B[Step 7: commit_daily_outputs.py --phase reports --fail-soft]
    B --> C[Step 8: Review Suggestions]
    C --> D[Step 9: commit_daily_outputs.py --phase review --fail-soft]
    D --> E[Step 10: Final Summary]
```

### 4.2 Scoped Path Allowlist

Only paths matching the allowlist below are eligible for staging and committing:

| Scope Category | Included Paths | Excluded Examples |
|---|---|---|
| Reports tree | `reports/` (all files beneath) | `notes/`, `.tmp/` |
| Suggestion & calibration files | `data/suggestions_pending.md`, `data/suggestions_filtered.md`, `data/suggestions_reviewed.md`, `data/user_preferences.md`, `data/rubric_blocklist.md`, `data/system_context.md` | `data/suggestions_pending/*.json`, `data/goals.md`, `data/discord_delivery_log.json` |

### 4.3 File & Module Changes

- **[NEW]** `scripts/commit_daily_outputs.py` — Deterministic CLI reusing `scripts.lib.workspace_paths` (`resolve_data_repo`, `get_timezone`) to discover scoped changes, protect pre-existing unrelated staged changes via path-limited commits (`git add -N` + `git commit -- <paths>`), and create local commits cleanly.
- **[MODIFY]** `.agents/skills/daily-workflow/SKILL.md` — Insert fail-soft Step 7 (`--phase reports`) and Step 9 (`--phase review`), renumbering `Review Suggestions` to Step 8 and `Final Summary` to Step 10.
- **[MODIFY]** `.agents/skills/daily-workflow/references/dispatch_spec.md` — Add `Git commit (reports):` and `Git commit (review):` lines to the Final Summary output schema.
- **[MODIFY]** `.agents/skills/daily-workflow/README.md` — Add ADR-0007 and `v3.4.0` changelog entry.
- **[MODIFY]** `docs/guides/discord-mcp-setup-guide.md` — Align step numbers with the 10-step pipeline.
- **[MODIFY]** `tests/test_discord_reports.py` — Update `daily-workflow` step heading assertions (`Step 8` and `Step 10`).
- **[NEW]** `tests/test_commit_daily_outputs.py` — Automated pytest suite covering scoping, two-phase commits, unrelated staged preservation, unborn HEAD, dry-run, fail-soft exit codes, and skill contract checks.

---

## 5. Drawbacks & Risks

- **Pre-existing unrelated staged changes on unborn HEAD**: Git cannot isolate `git commit -- <paths>` when `HEAD` does not yet exist and unrelated files are already staged; mitigated by failing fast with a clear `unrelated_staged_changes_on_unborn_head` error (fail-soft in workflow).
- **Local-only commits**: Changes stay local until the user decides to push, which avoids accidental remote pushes or auth failures while keeping history clean.
- **Minimal runtime overhead**: Runs two fast local `git` subprocess sequences (~50–150 ms total) with zero LLM tokens.

---

## 6. Alternatives Considered

- **Option A: Auto-commit + `git push` after Step 7 only**
  - *Description*: Single commit and automatic push at workflow end.
  - *Rationale for Rejection*: Fails if interactive review is skipped/deferred, and automatic pushing risks remote rejection or exposing unreviewed local state without user confirmation.
- **Option B: Commit entire `$DATA_REPO` working tree (`git add -A`)**
  - *Description*: Stage all modified and untracked files in `$DATA_REPO`.
  - *Rationale for Rejection*: Would sweep unrelated personal notes, `data/goals.md` edits, or transient files into daily commits.

---

# ADR: Two-Phase Local-Only Scoped Auto-Commit for `$DATA_REPO`

## Context

`daily-workflow` generates reports and updates suggestion/calibration files in `$DATA_REPO` across both non-interactive ingestion/distillation (Steps 1–6) and interactive review (Step 8). Users may defer review or have unrelated dirty/staged files in `$DATA_REPO`.

## Decision Drivers

- Protect generated daily reports immediately without waiting for interactive review.
- Never push to remotes automatically or overwrite unrelated staged work.
- Keep `daily-workflow` fail-soft so git/sandbox issues never block review or final summary.

## Decisions Made

1. Execute local-only commits (`1a` — never `git push`) via `scripts/commit_daily_outputs.py`.
2. Use two fail-soft checkpoints (`2b`): Step 7 (`--phase reports`) after Discord delivery and Step 9 (`--phase review`) after `Review Suggestions`.
3. Enforce strict path scoping (`3a`) to `reports/` and 6 suggestion/review data files, preserving unrelated staged changes when `HEAD` exists.

## Consequences

- **Positive**: Reports and review updates are reliably committed in clean, meaningful slices; deferred reviews leave reports safely committed and trigger zero-noise `no_changes` skips in Step 9.
- **Negative**: Adds two lightweight `git` steps to the pipeline and leaves pushing to the user.
