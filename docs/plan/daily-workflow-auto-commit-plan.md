# Implementation Plan - Two-Phase Local Scoped Auto-Commit for `daily-workflow`

Add deterministic, fail-soft, local-only scoped git auto-committing to `daily-workflow` so `$DATA_REPO/reports/` and suggestion/review data files are committed automatically after Discord delivery and again after suggestion review if modified.

For the detailed technical architecture, design trade-offs, and decisions, please refer to the corresponding RFC/ADR: [Two-Phase Local Scoped Auto-Commit RFC](../rfc/daily-workflow-auto-commit.md).

## User Review Required

> [!NOTE]
> Auto-commits are strictly **local-only** in `$DATA_REPO` (never `git push`) and strictly **scoped** to `reports/` and 6 suggestion/calibration files (`data/suggestions_pending.md`, `data/suggestions_filtered.md`, `data/suggestions_reviewed.md`, `data/user_preferences.md`, `data/rubric_blocklist.md`, `data/system_context.md`). Unrelated staged or dirty files are preserved untouched.

## Open Questions

None — push behavior (`1a` local-only), timing (`2b` two-phase checkpoints), and file scope (`3a`) were confirmed prior to implementation.

---

## Proposed Changes

### Auto-Commit Helper Script

#### [NEW] [commit_daily_outputs.py](../../scripts/commit_daily_outputs.py)
* Resolves `$DATA_REPO` and timezone via `scripts/lib/workspace_paths.py`.
* Discovers changes restricted to `SCOPED_PATHS` (`reports` + the 6 suggestion/review data files).
* Supports `--phase {reports,review,all}`, `--date`, `--data-repo`, `--dry-run`, `--fail-soft`, and `--json`.
* Preserves unrelated pre-existing staged files using `git add -N` + `git commit -- <paths>` when `HEAD` exists.
* Handles sandbox `.gitconfig` restrictions via `GIT_CONFIG_GLOBAL=/dev/null` retry fallback.

---

### `daily-workflow` Skill & Documentation

#### [MODIFY] [SKILL.md](../../.agents/skills/daily-workflow/SKILL.md)
* Added `python3:*` to `allowed-tools` and updated pipeline diagram to 10 steps.
* Added fail-soft **Step 7 — Commit Reports & Pending Suggestions** (`--phase reports --fail-soft`) and **Step 9 — Commit Review Updates** (`--phase review --fail-soft`), shifting `Review Suggestions` to Step 8 and `Final Summary` to Step 10.

#### [MODIFY] [dispatch_spec.md](../../.agents/skills/daily-workflow/references/dispatch_spec.md)
* Added `Git commit (reports):` and `Git commit (review):` lines to Final Summary output schema.

#### [MODIFY] [README.md](../../.agents/skills/daily-workflow/README.md)
* Updated pipeline summary, added `ADR-0007`, and logged `v3.4.0` changelog entry.

#### [MODIFY] [discord-mcp-setup-guide.md](../guides/discord-mcp-setup-guide.md)
* Updated Step 7/8/10 references in the `daily-workflow` automatic execution note.

#### [MODIFY] [test_discord_reports.py](../../tests/test_discord_reports.py)
* Updated `daily-workflow` `SKILL.md` heading assertions to `Step 8 — Review Suggestions` and `Step 10 — Final Summary`.

---

### Automated Verification Suite

#### [NEW] [test_commit_daily_outputs.py](../../tests/test_commit_daily_outputs.py)
* Added 9 pytest tests covering path scoping, two-phase commits, unrelated staged preservation, unborn HEAD, empty/non-git skips, dry-run, fail-soft exit codes, and CLI/skill contract checks.

---

## Verification Plan

### Automated Tests
- **What to test**: Scoped auto-commit behavior, git edge cases, skill validation, repo hygiene, and existing test suite compatibility.
  - **How to test**:
    - `python3 -m pytest -p no:recording tests/test_commit_daily_outputs.py -v`
    - `python3 -m pytest -p no:recording tests/ -v`
    - `python3 scripts/validate_skill.py`
    - `python3 scripts/audit_public_repo.py`
  - **Expected behavior**: All 9 new tests pass, full pytest suite passes with 0 failures, all 20 skills pass validation, and `audit_public_repo.py` reports 0 violations.
