"""Tests for scripts/commit_daily_outputs.py and daily-workflow auto-commit integration."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.commit_daily_outputs import commit_daily_outputs, is_scoped_path


def _sandbox_git_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = os.environ.copy()
    env["GIT_CONFIG_GLOBAL"] = "/dev/null"
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    if extra:
        env.update(extra)
    return env


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        env=_sandbox_git_env(),
        capture_output=True,
        text=True,
    )
    if check and proc.returncode != 0:
        raise AssertionError(
            f"git {' '.join(args)} failed (exit {proc.returncode}):\n"
            f"stdout: {proc.stdout}\nstderr: {proc.stderr}"
        )
    return proc


def _init_git_repo(repo: Path, *, with_initial_commit: bool = True, configure_identity: bool = True) -> None:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init")
    if configure_identity:
        _git(repo, "config", "user.name", "Test User")
        _git(repo, "config", "user.email", "test-user@example.com")

    if with_initial_commit:
        (repo / "data").mkdir(parents=True, exist_ok=True)
        (repo / "data" / "goals.md").write_text("# Goals\n- Initial goal\n", encoding="utf-8")
        (repo / "data" / "suggestions_pending.md").write_text("# Pending Suggestions\n", encoding="utf-8")
        (repo / "data" / "suggestions_filtered.md").write_text("# Filtered Suggestions\n", encoding="utf-8")
        (repo / "data" / "suggestions_reviewed.md").write_text("# Reviewed Suggestions\n", encoding="utf-8")
        (repo / "data" / "user_preferences.md").write_text("# User Preference Profile\n", encoding="utf-8")
        (repo / "data" / "rubric_blocklist.md").write_text("# Blocklist\n", encoding="utf-8")
        (repo / "data" / "system_context.md").write_text("# System Context\n", encoding="utf-8")
        _git(repo, "add", "-A")
        _git(repo, "commit", "-m", "chore: initial data repo")


def _head_files(repo: Path) -> list[str]:
    out = _git(repo, "show", "--pretty=format:", "--name-only", "HEAD").stdout
    return sorted(line.strip() for line in out.splitlines() if line.strip())


def _commit_count(repo: Path) -> int:
    return int(_git(repo, "rev-list", "--count", "HEAD").stdout.strip())


def test_commits_scoped_reports_and_suggestions_only(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    data_repo = tmp_path / "data-repo"
    _init_git_repo(data_repo)

    # Scoped files
    report_dir = data_repo / "reports" / "Website_2026_12_15"
    dist_dir = data_repo / "reports" / "distillations"
    report_dir.mkdir(parents=True)
    dist_dir.mkdir(parents=True)
    (report_dir / "article.md").write_text("# Article\n", encoding="utf-8")
    (dist_dir / "Knowledge_Distillation_2026_12_15.md").write_text("# Distillation\n", encoding="utf-8")
    (data_repo / "data" / "suggestions_pending.md").write_text("# Pending Suggestions\n\n### S1\n", encoding="utf-8")
    (data_repo / "data" / "suggestions_filtered.md").write_text("# Filtered Suggestions\n\n### F1\n", encoding="utf-8")

    # Unscoped files that must stay uncommitted
    (data_repo / "data" / "goals.md").write_text("# Goals\n- Modified unrelated\n", encoding="utf-8")
    (data_repo / ".tmp").mkdir(parents=True)
    (data_repo / ".tmp" / "scratch.txt").write_text("scratch\n", encoding="utf-8")
    (data_repo / "data" / "suggestions_pending").mkdir(parents=True)
    (data_repo / "data" / "suggestions_pending" / "orphan.json").write_text("{}\n", encoding="utf-8")
    (data_repo / "notes").mkdir(parents=True)
    (data_repo / "notes" / "todo.md").write_text("personal note\n", encoding="utf-8")

    assert is_scoped_path("reports/Website_2026_12_15/article.md") is True
    assert is_scoped_path("data/suggestions_pending.md") is True
    assert is_scoped_path("data/suggestions_pending/orphan.json") is False
    assert is_scoped_path("data/goals.md") is False
    assert is_scoped_path("data/discord_delivery_log.json") is False

    res = commit_daily_outputs(phase="reports", date_arg="2026-12-15", data_repo_override=data_repo)
    assert res["status"] == "committed"
    assert res["commit_sha"]
    assert res["file_count"] == 4
    expected_files = [
        "data/suggestions_filtered.md",
        "data/suggestions_pending.md",
        "reports/Website_2026_12_15/article.md",
        "reports/distillations/Knowledge_Distillation_2026_12_15.md",
    ]
    assert res["files"] == expected_files
    assert _head_files(data_repo) == expected_files

    commit_body = _git(data_repo, "log", "-1", "--pretty=%B").stdout
    assert "chore(daily-workflow): add daily reports and suggestions for 2026-12-15" in commit_body
    assert "Scoped auto-commit (phase: reports): 2 report file(s), 2 data file(s)." in commit_body

    # Unscoped changes remain dirty/untracked
    porcelain = _git(data_repo, "status", "--porcelain=v1", "--untracked-files=all").stdout
    assert "data/goals.md" in porcelain
    assert ".tmp/scratch.txt" in porcelain
    assert "data/suggestions_pending/orphan.json" in porcelain
    assert "notes/todo.md" in porcelain


def test_two_phase_workflow_reports_then_review(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    data_repo = tmp_path / "data-repo"
    _init_git_repo(data_repo)

    # Phase 1: reports + pending suggestions
    (data_repo / "reports" / "Newsletter_2026_12_15").mkdir(parents=True)
    (data_repo / "reports" / "Newsletter_2026_12_15" / "digest.md").write_text("# Digest\n", encoding="utf-8")
    (data_repo / "data" / "suggestions_pending.md").write_text("# Pending\n\n### S1\n", encoding="utf-8")

    res1 = commit_daily_outputs(phase="reports", date_arg="2026-12-15", data_repo_override=data_repo)
    assert res1["status"] == "committed"
    assert _commit_count(data_repo) == 2

    # Phase 2: interactive review updates
    (data_repo / "data" / "suggestions_pending.md").write_text("# Pending\n", encoding="utf-8")
    (data_repo / "data" / "suggestions_reviewed.md").write_text("# Reviewed\n\n### S1 Accept\n", encoding="utf-8")
    (data_repo / "data" / "user_preferences.md").write_text("# User Preference Profile\n- Updated\n", encoding="utf-8")
    (data_repo / "data" / "rubric_blocklist.md").write_text("# Blocklist\n- Rule 1\n", encoding="utf-8")
    (data_repo / "data" / "system_context.md").write_text("# System Context\n- Item 1\n", encoding="utf-8")

    res2 = commit_daily_outputs(phase="review", date_arg="2026-12-15", data_repo_override=data_repo)
    assert res2["status"] == "committed"
    assert _commit_count(data_repo) == 3
    assert res2["files"] == [
        "data/rubric_blocklist.md",
        "data/suggestions_pending.md",
        "data/suggestions_reviewed.md",
        "data/system_context.md",
        "data/user_preferences.md",
    ]
    subject2 = _git(data_repo, "log", "-1", "--pretty=%s").stdout.strip()
    assert subject2 == "chore(daily-workflow): update suggestion review and preferences for 2026-12-15"

    # Repeat Phase 2 with no edits -> clean skip
    res3 = commit_daily_outputs(phase="review", date_arg="2026-12-15", data_repo_override=data_repo)
    assert res3["status"] == "skipped"
    assert res3["reason"] == "no_changes"
    assert _commit_count(data_repo) == 3


def test_preserves_unrelated_staged_changes(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    data_repo = tmp_path / "data-repo"
    _init_git_repo(data_repo)

    # Pre-stage an unrelated file
    (data_repo / "data" / "goals.md").write_text("# Goals\n- Staged edit\n", encoding="utf-8")
    _git(data_repo, "add", "data/goals.md")

    # Add scoped changes
    (data_repo / "reports" / "Website_2026_12_15").mkdir(parents=True)
    (data_repo / "reports" / "Website_2026_12_15" / "a.md").write_text("# A\n", encoding="utf-8")
    (data_repo / "data" / "suggestions_pending.md").write_text("# Pending\n\n### S1\n", encoding="utf-8")

    res = commit_daily_outputs(phase="reports", date_arg="2026-12-15", data_repo_override=data_repo)
    assert res["status"] == "committed"
    assert _head_files(data_repo) == [
        "data/suggestions_pending.md",
        "reports/Website_2026_12_15/a.md",
    ]

    # data/goals.md must NOT be in HEAD commit and MUST still be staged
    still_staged = _git(data_repo, "diff", "--cached", "--name-only").stdout.splitlines()
    assert still_staged == ["data/goals.md"]


def test_unborn_head_initial_commit(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    data_repo = tmp_path / "unborn-repo"
    _init_git_repo(data_repo, with_initial_commit=False)

    (data_repo / "reports" / "Threads_2026_12_15").mkdir(parents=True)
    (data_repo / "reports" / "Threads_2026_12_15" / "post.md").write_text("# Post\n", encoding="utf-8")
    (data_repo / "data").mkdir(parents=True)
    (data_repo / "data" / "suggestions_pending.md").write_text("# Pending\n", encoding="utf-8")

    res = commit_daily_outputs(phase="reports", date_arg="2026-12-15", data_repo_override=data_repo)
    assert res["status"] == "committed"
    assert _commit_count(data_repo) == 1
    assert _head_files(data_repo) == [
        "data/suggestions_pending.md",
        "reports/Threads_2026_12_15/post.md",
    ]


def test_skips_when_no_scoped_changes(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    data_repo = tmp_path / "clean-repo"
    _init_git_repo(data_repo)

    (data_repo / "data" / "goals.md").write_text("# Goals\n- Dirty unrelated\n", encoding="utf-8")

    res = commit_daily_outputs(phase="all", date_arg="2026-12-15", data_repo_override=data_repo)
    assert res["status"] == "skipped"
    assert res["reason"] == "no_changes"
    assert _commit_count(data_repo) == 1


def test_skips_when_not_a_git_repo(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    plain_dir = tmp_path / "plain-data-dir"
    (plain_dir / "reports" / "Website_2026_12_15").mkdir(parents=True)
    (plain_dir / "reports" / "Website_2026_12_15" / "a.md").write_text("# A\n", encoding="utf-8")

    res = commit_daily_outputs(phase="reports", date_arg="2026-12-15", data_repo_override=plain_dir)
    assert res["status"] == "skipped"
    assert res["reason"] == "not_a_git_repo"


def test_dry_run_does_not_stage_or_commit(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    data_repo = tmp_path / "dry-run-repo"
    _init_git_repo(data_repo)

    (data_repo / "reports" / "YouTube_2026_12_15").mkdir(parents=True)
    (data_repo / "reports" / "YouTube_2026_12_15" / "talk.md").write_text("# Talk\n", encoding="utf-8")
    (data_repo / "data" / "suggestions_pending.md").write_text("# Pending\n\n### S1\n", encoding="utf-8")

    before_status = _git(data_repo, "status", "--porcelain=v1", "--untracked-files=all").stdout

    res = commit_daily_outputs(phase="reports", date_arg="2026-12-15", data_repo_override=data_repo, dry_run=True)
    assert res["status"] == "dry_run"
    assert res["commit_sha"] is None
    assert res["files"] == [
        "data/suggestions_pending.md",
        "reports/YouTube_2026_12_15/talk.md",
    ]
    assert "chore(daily-workflow): add daily reports and suggestions for 2026-12-15" in str(res["commit_message"])
    assert _commit_count(data_repo) == 1
    assert _git(data_repo, "diff", "--cached", "--name-only").stdout == ""
    assert _git(data_repo, "status", "--porcelain=v1", "--untracked-files=all").stdout == before_status


def test_fail_soft_vs_strict_exit_codes(tmp_path):
    data_repo = tmp_path / "unborn-staged-repo"
    _init_git_repo(data_repo, with_initial_commit=False)

    (data_repo / "data").mkdir(parents=True)
    (data_repo / "data" / "goals.md").write_text("# Goals\n", encoding="utf-8")
    _git(data_repo, "add", "data/goals.md")

    (data_repo / "reports").mkdir(parents=True)
    (data_repo / "reports" / "a.md").write_text("# A\n", encoding="utf-8")

    script = str(REPO_ROOT / "scripts" / "commit_daily_outputs.py")
    strict_proc = subprocess.run(
        [sys.executable, script, "--phase", "reports", "--date", "2026-12-15", "--data-repo", str(data_repo), "--json"],
        cwd=REPO_ROOT,
        env=_sandbox_git_env(),
        capture_output=True,
        text=True,
    )
    assert strict_proc.returncode == 1
    strict_payload = json.loads(strict_proc.stdout)
    assert strict_payload["status"] == "error"
    assert strict_payload["reason"] == "unrelated_staged_changes_on_unborn_head"

    soft_proc = subprocess.run(
        [
            sys.executable,
            script,
            "--phase",
            "reports",
            "--date",
            "2026-12-15",
            "--data-repo",
            str(data_repo),
            "--fail-soft",
            "--json",
        ],
        cwd=REPO_ROOT,
        env=_sandbox_git_env(),
        capture_output=True,
        text=True,
    )
    assert soft_proc.returncode == 0
    soft_payload = json.loads(soft_proc.stdout)
    assert soft_payload["status"] == "error"
    assert soft_payload["reason"] == "unrelated_staged_changes_on_unborn_head"


def test_cli_output_and_daily_workflow_contract(tmp_path):
    data_repo = tmp_path / "cli-repo"
    _init_git_repo(data_repo)
    (data_repo / "reports" / "Website_2026_12_15").mkdir(parents=True)
    (data_repo / "reports" / "Website_2026_12_15" / "item.md").write_text("# Item\n", encoding="utf-8")

    script = str(REPO_ROOT / "scripts" / "commit_daily_outputs.py")
    human_proc = subprocess.run(
        [sys.executable, script, "--phase", "reports", "--date", "2026-12-15", "--data-repo", str(data_repo), "--fail-soft"],
        cwd=REPO_ROOT,
        env=_sandbox_git_env(),
        capture_output=True,
        text=True,
    )
    assert human_proc.returncode == 0, human_proc.stderr
    assert human_proc.stdout.strip().startswith("Git commit (reports): ✅ Committed (")

    skip_proc = subprocess.run(
        [sys.executable, script, "--phase", "review", "--date", "2026-12-15", "--data-repo", str(data_repo), "--json"],
        cwd=REPO_ROOT,
        env=_sandbox_git_env(),
        capture_output=True,
        text=True,
    )
    assert skip_proc.returncode == 0, skip_proc.stderr
    assert json.loads(skip_proc.stdout)["status"] == "skipped"

    dw_skill = (REPO_ROOT / ".agents" / "skills" / "daily-workflow" / "SKILL.md").read_text(encoding="utf-8")
    assert "Step 7 — Commit Reports & Pending Suggestions (Fail-Soft)" in dw_skill
    assert "python3 scripts/commit_daily_outputs.py --phase reports --fail-soft" in dw_skill
    assert "Step 8 — Review Suggestions" in dw_skill
    assert "Step 9 — Commit Review Updates (Fail-Soft)" in dw_skill
    assert "python3 scripts/commit_daily_outputs.py --phase review --fail-soft" in dw_skill
    assert "Step 10 — Final Summary" in dw_skill

    dispatch_spec = (
        REPO_ROOT / ".agents" / "skills" / "daily-workflow" / "references" / "dispatch_spec.md"
    ).read_text(encoding="utf-8")
    assert "Git commit (reports):" in dispatch_spec
    assert "Git commit (review):" in dispatch_spec

    dw_readme = (REPO_ROOT / ".agents" / "skills" / "daily-workflow" / "README.md").read_text(encoding="utf-8")
    assert "ADR-0007" in dw_readme
    assert "v3.4.0" in dw_readme
