#!/usr/bin/env python3
"""Scoped local-only git auto-commit helper for Knowledge Loop daily-workflow.

Commits newly generated reports under ``$DATA_REPO/reports/`` and suggestion /
calibration data files under ``$DATA_REPO/data/`` without touching unrelated
dirty or staged files, and without ever invoking ``git push``.
"""

from __future__ import annotations

import argparse
from datetime import date, datetime
import json
import os
from pathlib import Path
import subprocess
import sys
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.lib.workspace_paths import get_timezone, resolve_data_repo

SCOPED_REPORT_ROOT = "reports"
SCOPED_DATA_FILES = (
    "data/suggestions_pending.md",
    "data/suggestions_filtered.md",
    "data/suggestions_reviewed.md",
    "data/user_preferences.md",
    "data/rubric_blocklist.md",
    "data/system_context.md",
)
SCOPED_PATHS = (SCOPED_REPORT_ROOT, *SCOPED_DATA_FILES)
SCOPED_DATA_FILES_SET = frozenset(SCOPED_DATA_FILES)

VALID_PHASES = ("reports", "review", "all")

_PHASE_SUBJECTS = {
    "reports": "chore(daily-workflow): add daily reports and suggestions for {date_str}",
    "review": "chore(daily-workflow): update suggestion review and preferences for {date_str}",
    "all": "chore(daily-workflow): commit reports and suggestions for {date_str}",
}


def normalize_rel_path(rel_path: str) -> str:
    """Normalize a repository-relative path using POSIX forward slashes."""
    normalized = rel_path.replace("\\", "/").strip()
    while normalized.startswith("./"):
        normalized = normalized[2:]
    return normalized.rstrip("/") if normalized == "reports/" else normalized


def is_scoped_path(rel_path: str) -> bool:
    """Return True iff ``rel_path`` is within the allowed auto-commit scope."""
    norm = normalize_rel_path(rel_path)
    if not norm:
        return False
    if norm == SCOPED_REPORT_ROOT or norm.startswith(f"{SCOPED_REPORT_ROOT}/"):
        return True
    return norm in SCOPED_DATA_FILES_SET


def resolve_target_date(date_arg: str | None) -> str:
    """Validate an explicit YYYY-MM-DD date or compute today's date in USER_TIMEZONE."""
    if date_arg is not None and date_arg.strip():
        parsed = date.fromisoformat(date_arg.strip())
        return parsed.isoformat()

    tz_name = get_timezone(repo_root=REPO_ROOT, default="UTC")
    try:
        tz = ZoneInfo(tz_name)
    except ZoneInfoNotFoundError:
        tz = ZoneInfo("UTC")
    return datetime.now(tz).date().isoformat()


def _run_git(
    data_repo: Path,
    args: list[str],
    *,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Run git in ``data_repo`` with sandbox .gitconfig fallback resilience."""
    base_env = os.environ.copy() if env is None else env.copy()
    cmd = ["git", "-C", str(data_repo), *args]
    proc = subprocess.run(cmd, env=base_env, capture_output=True, text=True)

    stderr = proc.stderr or ""
    if (
        proc.returncode != 0
        and "unable to access" in stderr
        and ".gitconfig" in stderr
        and "Operation not permitted" in stderr
        and base_env.get("GIT_CONFIG_GLOBAL") != "/dev/null"
    ):
        retry_env = base_env.copy()
        retry_env["GIT_CONFIG_GLOBAL"] = "/dev/null"
        proc = subprocess.run(cmd, env=retry_env, capture_output=True, text=True)

    return proc


def parse_porcelain_z(raw: str) -> tuple[list[str], list[str]]:
    """Parse ``git status --porcelain=v1 -z`` output into (all_changed, untracked)."""
    tokens = raw.split("\x00")
    changed: set[str] = set()
    untracked: set[str] = set()

    idx = 0
    while idx < len(tokens):
        token = tokens[idx]
        idx += 1
        if not token or len(token) < 4:
            continue

        xy = token[:2]
        path = normalize_rel_path(token[3:])
        if is_scoped_path(path):
            changed.add(path)
            if xy == "??":
                untracked.add(path)

        if ("R" in xy or "C" in xy) and idx < len(tokens):
            orig_path = normalize_rel_path(tokens[idx])
            idx += 1
            if is_scoped_path(orig_path):
                changed.add(orig_path)

    return sorted(changed), sorted(untracked)


def build_commit_message(phase: str, date_str: str, files: list[str]) -> str:
    """Construct a structured commit message for the scoped daily-workflow commit."""
    if phase not in _PHASE_SUBJECTS:
        raise ValueError(f"Unsupported phase: {phase}")

    subject = _PHASE_SUBJECTS[phase].format(date_str=date_str)
    report_files = [f for f in files if f == SCOPED_REPORT_ROOT or f.startswith(f"{SCOPED_REPORT_ROOT}/")]
    data_files = [f for f in files if f.startswith("data/")]

    body_lines = [
        f"Scoped auto-commit (phase: {phase}): {len(report_files)} report file(s), {len(data_files)} data file(s)."
    ]
    if data_files:
        body_lines.append(f"Data files: {', '.join(data_files)}")

    return f"{subject}\n\n" + "\n".join(body_lines)


def _base_result(
    *,
    status: str,
    phase: str,
    date_str: str,
    data_repo: Path | None,
    files: list[str] | None = None,
    commit_sha: str | None = None,
    reason: str | None = None,
    message: str | None = None,
    commit_message: str | None = None,
) -> dict[str, object]:
    file_list = list(files or [])
    payload: dict[str, object] = {
        "status": status,
        "phase": phase,
        "date": date_str,
        "data_repo": str(data_repo) if data_repo is not None else None,
        "commit_sha": commit_sha,
        "files": file_list,
        "file_count": len(file_list),
    }
    if reason is not None:
        payload["reason"] = reason
    if message is not None:
        payload["message"] = message
    if commit_message is not None:
        payload["commit_message"] = commit_message
    return payload


def commit_daily_outputs(
    *,
    phase: str = "all",
    date_arg: str | None = None,
    data_repo_override: str | Path | None = None,
    dry_run: bool = False,
) -> dict[str, object]:
    """Discover and commit scoped daily-workflow outputs in ``$DATA_REPO``."""
    if phase not in VALID_PHASES:
        raise ValueError(f"Invalid phase '{phase}'; expected one of {VALID_PHASES}")

    date_str = resolve_target_date(date_arg)

    try:
        data_repo = resolve_data_repo(
            override=data_repo_override,
            repo_root=REPO_ROOT,
            require_exists=True,
        )
    except FileNotFoundError as exc:
        return _base_result(
            status="error",
            phase=phase,
            date_str=date_str,
            data_repo=None,
            reason="data_repo_not_configured",
            message=str(exc),
        )

    inside_proc = _run_git(data_repo, ["rev-parse", "--is-inside-work-tree"])
    inside_stderr = (inside_proc.stderr or "").strip()
    inside_stdout = (inside_proc.stdout or "").strip()
    if inside_proc.returncode != 0 or inside_stdout != "true":
        if "not a git repository" in inside_stderr.lower():
            return _base_result(
                status="skipped",
                phase=phase,
                date_str=date_str,
                data_repo=data_repo,
                reason="not_a_git_repo",
            )
        if inside_proc.returncode == 0 and inside_stdout != "true":
            return _base_result(
                status="skipped",
                phase=phase,
                date_str=date_str,
                data_repo=data_repo,
                reason="not_a_git_repo",
            )
        return _base_result(
            status="error",
            phase=phase,
            date_str=date_str,
            data_repo=data_repo,
            reason="git_access_error",
            message=inside_stderr or inside_stdout or f"git rev-parse exited {inside_proc.returncode}",
        )

    status_proc = _run_git(
        data_repo,
        ["status", "--porcelain=v1", "-z", "--untracked-files=all", "--", *SCOPED_PATHS],
    )
    if status_proc.returncode != 0:
        return _base_result(
            status="error",
            phase=phase,
            date_str=date_str,
            data_repo=data_repo,
            reason="git_status_failed",
            message=(status_proc.stderr or status_proc.stdout or "").strip(),
        )

    all_changed, untracked = parse_porcelain_z(status_proc.stdout)
    if not all_changed:
        return _base_result(
            status="skipped",
            phase=phase,
            date_str=date_str,
            data_repo=data_repo,
            reason="no_changes",
        )

    commit_msg = build_commit_message(phase, date_str, all_changed)
    if dry_run:
        return _base_result(
            status="dry_run",
            phase=phase,
            date_str=date_str,
            data_repo=data_repo,
            files=all_changed,
            commit_message=commit_msg,
        )

    staged_proc = _run_git(data_repo, ["diff", "--cached", "--name-only", "-z"])
    if staged_proc.returncode != 0:
        return _base_result(
            status="error",
            phase=phase,
            date_str=date_str,
            data_repo=data_repo,
            files=all_changed,
            reason="git_diff_cached_failed",
            message=(staged_proc.stderr or staged_proc.stdout or "").strip(),
        )

    staged_paths = [normalize_rel_path(p) for p in staged_proc.stdout.split("\x00") if p]
    unrelated_staged = [p for p in staged_paths if not is_scoped_path(p)]
    has_head = _run_git(data_repo, ["rev-parse", "--verify", "HEAD"]).returncode == 0

    if not unrelated_staged:
        add_proc = _run_git(data_repo, ["add", "-A", "--", *all_changed])
        if add_proc.returncode != 0:
            return _base_result(
                status="error",
                phase=phase,
                date_str=date_str,
                data_repo=data_repo,
                files=all_changed,
                reason="git_add_failed",
                message=(add_proc.stderr or add_proc.stdout or "").strip(),
            )

        verify_staged = _run_git(data_repo, ["diff", "--cached", "--name-only", "-z"])
        if verify_staged.returncode == 0 and not [p for p in verify_staged.stdout.split("\x00") if p]:
            return _base_result(
                status="skipped",
                phase=phase,
                date_str=date_str,
                data_repo=data_repo,
                reason="no_changes",
            )

        commit_proc = _run_git(data_repo, ["commit", "-m", commit_msg])
        if commit_proc.returncode != 0:
            return _base_result(
                status="error",
                phase=phase,
                date_str=date_str,
                data_repo=data_repo,
                files=all_changed,
                reason="git_commit_failed",
                message=(commit_proc.stderr or commit_proc.stdout or "").strip(),
            )
    else:
        if not has_head:
            return _base_result(
                status="error",
                phase=phase,
                date_str=date_str,
                data_repo=data_repo,
                files=all_changed,
                reason="unrelated_staged_changes_on_unborn_head",
                message=f"Unrelated files are staged on unborn HEAD: {', '.join(unrelated_staged[:5])}",
            )

        if untracked:
            intent_proc = _run_git(data_repo, ["add", "-N", "--", *untracked])
            if intent_proc.returncode != 0:
                return _base_result(
                    status="error",
                    phase=phase,
                    date_str=date_str,
                    data_repo=data_repo,
                    files=all_changed,
                    reason="git_add_failed",
                    message=(intent_proc.stderr or intent_proc.stdout or "").strip(),
                )

        commit_proc = _run_git(data_repo, ["commit", "-m", commit_msg, "--", *all_changed])
        if commit_proc.returncode != 0:
            if untracked:
                _run_git(data_repo, ["reset", "--", *untracked])
            return _base_result(
                status="error",
                phase=phase,
                date_str=date_str,
                data_repo=data_repo,
                files=all_changed,
                reason="git_commit_failed",
                message=(commit_proc.stderr or commit_proc.stdout or "").strip(),
            )

    sha_proc = _run_git(data_repo, ["rev-parse", "--short", "HEAD"])
    commit_sha = sha_proc.stdout.strip() if sha_proc.returncode == 0 else None

    return _base_result(
        status="committed",
        phase=phase,
        date_str=date_str,
        data_repo=data_repo,
        files=all_changed,
        commit_sha=commit_sha,
        commit_message=commit_msg,
    )


def format_human_line(result: dict[str, object]) -> str:
    """Format a concise 1-line summary matching daily-workflow dispatch_spec.md."""
    phase = result["phase"]
    status = result["status"]
    if status == "committed":
        return f"Git commit ({phase}): ✅ Committed ({result['commit_sha']}, {result['file_count']} files)"
    if status == "skipped":
        return f"Git commit ({phase}): ⏭️ Skipped ({result.get('reason', 'skipped')})"
    if status == "dry_run":
        return f"Git commit ({phase}): 🧪 Dry run ({result['file_count']} files)"
    reason = result.get("reason", "unknown_error")
    message = result.get("message", "")
    detail = f"{reason}: {message}" if message else str(reason)
    return f"Git commit ({phase}): ⚠️ FAILED ({detail})"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Locally commit scoped daily-workflow reports and suggestion files in $DATA_REPO."
    )
    parser.add_argument(
        "--phase",
        choices=VALID_PHASES,
        default="all",
        help="Workflow checkpoint phase (default: all)",
    )
    parser.add_argument(
        "--date",
        default=None,
        help="Target date in YYYY-MM-DD (default: today in USER_TIMEZONE)",
    )
    parser.add_argument(
        "--data-repo",
        default=None,
        help="Optional override path to $DATA_REPO",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Inspect scoped changes and commit message without staging or committing",
    )
    parser.add_argument(
        "--fail-soft",
        action="store_true",
        help="Return exit code 0 even when commit fails",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable JSON result to stdout",
    )
    args = parser.parse_args(argv)

    try:
        result = commit_daily_outputs(
            phase=args.phase,
            date_arg=args.date,
            data_repo_override=args.data_repo,
            dry_run=args.dry_run,
        )
    except ValueError as exc:
        result = _base_result(
            status="error",
            phase=args.phase,
            date_str=args.date or "",
            data_repo=None,
            reason="invalid_arguments",
            message=str(exc),
        )

    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(format_human_line(result))

    if result["status"] == "error" and not args.fail_soft:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
