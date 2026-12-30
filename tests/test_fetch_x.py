"""Automated tests for scripts/fetch_x.py (authenticated X fetcher via agent-browser)."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts import fetch_x


class TestUrlHelpers:
    @pytest.mark.parametrize(
        "url,expected",
        [
            ("https://x.com/addyosmani/status/2136723307953262903?SJ=abc&s=09", True),
            ("https://www.x.com/warpdotdev/article/2135794237148922335", True),
            ("https://mobile.x.com/bcherny/status/2135821781680509089", True),
            ("https://twitter.com/user/status/12345", True),
            ("https://mobile.twitter.com/user/status/12345", True),
            ("https://threads.com/share/BAsjt7U4Cw/", False),
            ("https://example.com/x.com/status/123", False),
            ("ftp://x.com/user/status/123", False),
            ("not-a-url", False),
        ],
    )
    def test_is_x_url(self, url: str, expected: bool) -> None:
        assert fetch_x.is_x_url(url) is expected

    def test_normalize_x_url_strips_tracking_params_and_canonicalizes_host(self) -> None:
        raw = "http://mobile.twitter.com/addyosmani/status/2136723307953262903?SJ=foo&s=09&utm_source=share&lang=en"
        assert fetch_x.normalize_x_url(raw) == "https://x.com/addyosmani/status/2136723307953262903?lang=en"

    def test_normalize_x_url_preserves_article_path(self) -> None:
        raw = "https://x.com/warpdotdev/article/2135794237148922335?a=xyz&s=46"
        assert fetch_x.normalize_x_url(raw) == "https://x.com/warpdotdev/article/2135794237148922335"

    def test_extract_x_id(self) -> None:
        assert fetch_x.extract_x_id("https://x.com/user/status/2136723307953262903?s=09") == "2136723307953262903"
        assert fetch_x.extract_x_id("https://x.com/user/article/2135794237148922335") == "2135794237148922335"
        assert fetch_x.extract_x_id("https://x.com/i/article/2135994655087202304") == "2135994655087202304"


class TestAuthResolution:
    def test_returns_none_when_no_auth_configured(self, tmp_path: Path) -> None:
        repo = tmp_path / "repo"
        data_repo = tmp_path / "data_repo"
        home = tmp_path / "home"
        repo.mkdir()
        (data_repo / "data").mkdir(parents=True)
        home.mkdir()

        auth = fetch_x.resolve_x_auth(
            repo_root=repo,
            data_repo_override=data_repo,
            env={},
            home_dir=home,
        )
        assert auth is None

    def test_default_data_repo_state_file_detected(self, tmp_path: Path) -> None:
        repo = tmp_path / "repo"
        data_repo = tmp_path / "data_repo"
        home = tmp_path / "home"
        repo.mkdir()
        (data_repo / "data").mkdir(parents=True)
        home.mkdir()
        state_file = data_repo / "data" / "x-auth.json"
        state_file.write_text('{"cookies": []}', encoding="utf-8")

        auth = fetch_x.resolve_x_auth(
            repo_root=repo,
            data_repo_override=data_repo,
            env={},
            home_dir=home,
        )
        assert auth is not None
        assert auth.mode == "state"
        assert Path(auth.value) == state_file.resolve()

    def test_default_profile_dir_fallback_when_no_state_file(self, tmp_path: Path) -> None:
        repo = tmp_path / "repo"
        data_repo = tmp_path / "data_repo"
        home = tmp_path / "home"
        repo.mkdir()
        (data_repo / "data").mkdir(parents=True)
        profile_dir = home / ".agent-browser" / "x-profile"
        profile_dir.mkdir(parents=True)

        auth = fetch_x.resolve_x_auth(
            repo_root=repo,
            data_repo_override=data_repo,
            env={},
            home_dir=home,
        )
        assert auth is not None
        assert auth.mode == "profile"
        assert Path(auth.value) == profile_dir

    def test_env_profile_name_supported(self, tmp_path: Path) -> None:
        repo = tmp_path / "repo"
        data_repo = tmp_path / "data_repo"
        home = tmp_path / "home"
        repo.mkdir()
        (data_repo / "data").mkdir(parents=True)
        home.mkdir()

        auth = fetch_x.resolve_x_auth(
            repo_root=repo,
            data_repo_override=data_repo,
            env={"X_BROWSER_PROFILE": "Default"},
            home_dir=home,
        )
        assert auth is not None
        assert auth.mode == "profile"
        assert auth.value == "Default"

    def test_missing_explicit_state_raises_file_not_found(self, tmp_path: Path) -> None:
        repo = tmp_path / "repo"
        repo.mkdir()
        with pytest.raises(FileNotFoundError):
            fetch_x.resolve_x_auth(
                state_override=str(tmp_path / "does-not-exist.json"),
                repo_root=repo,
                env={},
                home_dir=tmp_path,
            )

    def test_resolve_headed_flag_defaults_true_and_respects_overrides(self, tmp_path: Path) -> None:
        repo = tmp_path / "repo"
        repo.mkdir()
        assert fetch_x.resolve_headed_flag(None, repo_root=repo, env={}) is True
        assert fetch_x.resolve_headed_flag(False, repo_root=repo, env={}) is False
        (repo / "workspace.local.env").write_text("X_BROWSER_HEADED=false\n", encoding="utf-8")
        assert fetch_x.resolve_headed_flag(None, repo_root=repo, env={}) is False
        assert fetch_x.resolve_headed_flag(None, repo_root=repo, env={"X_BROWSER_HEADED": "true"}) is True


class TestContentInspectionAndCleaning:
    def test_detects_login_url_redirect(self) -> None:
        issue = fetch_x.detect_x_page_issue(
            "https://x.com/i/flow/login?redirect_after_login=%2Fuser%2Fstatus%2F1",
            "Log in to X",
            "Sign in to X to continue reading this post and join the conversation.",
        )
        assert issue is not None
        assert issue[0] == "auth_expired"

    def test_detects_login_wall_text(self) -> None:
        issue = fetch_x.detect_x_page_issue(
            "https://x.com/user/status/1",
            "Post",
            "Log in or sign up for X\nSee what's happening and join the conversation\nContinue with Google",
        )
        assert issue is not None
        assert issue[0] == "auth_expired"

    def test_detects_error_page(self) -> None:
        issue = fetch_x.detect_x_page_issue(
            "https://x.com/user/article/1",
            "X",
            "Something went wrong. Try reloading. If the problem persists, please try again later.",
        )
        assert issue is not None
        assert issue[0] == "error_page"

    def test_valid_long_article_passes(self) -> None:
        body = "Building the self-improvement loop for software factories.\n" + ("Detailed paragraph content. " * 25)
        assert fetch_x.detect_x_page_issue("https://x.com/warpdotdev/article/1", "Warp Article", body) is None

    def test_clean_x_body_text_strips_nav_and_footer_only(self) -> None:
        raw = "\n".join(
            [
                "Skip to main content",
                "Home",
                "Explore",
                "Notifications",
                "Post",
                "Building the self-improvement loop for software factories",
                "Warp (@warpdotdev)",
                "Paragraph one explains how deterministic feedback loops improve software factories reliably.",
                "Paragraph two explains evaluation gates, rollback criteria, and empirical metrics in production.",
                "Terms of Service",
                "Privacy Policy",
                "© 2026 X Corp.",
            ]
        )
        cleaned = fetch_x.clean_x_body_text(raw)
        assert cleaned.startswith("Building the self-improvement loop")
        assert "Paragraph two explains evaluation gates" in cleaned
        assert "Terms of Service" not in cleaned
        assert "Skip to main content" not in cleaned


class TestFetchXUrl:
    def test_fail_fast_when_require_auth_and_auth_missing(self, tmp_path: Path) -> None:
        repo = tmp_path / "repo"
        data_repo = tmp_path / "data_repo"
        home = tmp_path / "home"
        repo.mkdir()
        (data_repo / "data").mkdir(parents=True)
        home.mkdir()

        calls: list[list[str]] = []

        def fake_runner(cmd: list[str], timeout: int) -> fetch_x.CmdResult:
            calls.append(cmd)
            return fetch_x.CmdResult(0, "", "")

        res = fetch_x.fetch_x_url(
            "https://x.com/warpdotdev/article/2135794237148922335",
            require_auth=True,
            repo_root=repo,
            data_repo_override=data_repo,
            env={},
            home_dir=home,
            runner=fake_runner,
        )
        assert res["status"] == "auth_missing"
        assert res["exit_code"] == 2
        assert calls == []

    def test_public_headed_fetch_succeeds_without_auth_state(self, tmp_path: Path) -> None:
        repo = tmp_path / "repo"
        data_repo = tmp_path / "data_repo"
        home = tmp_path / "home"
        repo.mkdir()
        (data_repo / "data").mkdir(parents=True)
        home.mkdir()

        calls: list[list[str]] = []

        def fake_runner(cmd: list[str], timeout: int) -> fetch_x.CmdResult:
            calls.append(cmd)
            if "open" in cmd:
                return fetch_x.CmdResult(0, "✓ Opened", "")
            if cmd[-2:] == ["get", "url"]:
                return fetch_x.CmdResult(0, "https://x.com/warpdotdev/article/2135794237148922335", "")
            if cmd[-2:] == ["get", "title"]:
                return fetch_x.CmdResult(0, "Warp Article | Warp on X", "")
            if cmd[-3:] == ["get", "text", "body"]:
                return fetch_x.CmdResult(
                    0,
                    "Building the self-improvement loop for software factories.\n"
                    + "Detailed engineering walkthrough of scorers and automated evaluation loops. " * 3,
                    "",
                )
            return fetch_x.CmdResult(0, "", "")

        res = fetch_x.fetch_x_url(
            "https://x.com/warpdotdev/article/2135794237148922335",
            repo_root=repo,
            data_repo_override=data_repo,
            env={},
            home_dir=home,
            runner=fake_runner,
        )
        assert res["status"] == "ok"
        assert res["exit_code"] == 0
        assert res["auth_mode"] == "public"
        assert "--headed" in calls[0]
        assert "--state" not in calls[0]
        assert "--profile" not in calls[0]
        assert calls[-1][-1] == "close"

    def test_successful_article_fetch_with_scroll_and_cleanup(self, tmp_path: Path) -> None:
        repo = tmp_path / "repo"
        data_repo = tmp_path / "data_repo"
        home = tmp_path / "home"
        repo.mkdir()
        (data_repo / "data").mkdir(parents=True)
        home.mkdir()
        state_file = data_repo / "data" / "x-auth.json"
        state_file.write_text('{"cookies": [{"name": "auth_token"}]}', encoding="utf-8")
        out_md = tmp_path / "out" / "article.md"

        calls: list[list[str]] = []
        body_reads = [
            "Home\nExplore\nWarp Article\nPart 1 of the article detailing software factory loops and verification.",
            "Home\nExplore\nWarp Article\nPart 1 of the article detailing software factory loops and verification.\nPart 2 with deeper benchmarks and architecture tradeoffs across agent runs.",
            "Home\nExplore\nWarp Article\nPart 1 of the article detailing software factory loops and verification.\nPart 2 with deeper benchmarks and architecture tradeoffs across agent runs.",
            "Home\nExplore\nWarp Article\nPart 1 of the article detailing software factory loops and verification.\nPart 2 with deeper benchmarks and architecture tradeoffs across agent runs.\nTerms of Service",
        ]
        body_idx = 0

        def fake_runner(cmd: list[str], timeout: int) -> fetch_x.CmdResult:
            nonlocal body_idx
            calls.append(cmd)
            if "open" in cmd:
                return fetch_x.CmdResult(0, "✓ Opened", "")
            if cmd[-2:] == ["get", "url"]:
                return fetch_x.CmdResult(0, "https://x.com/warpdotdev/article/2135794237148922335", "")
            if cmd[-2:] == ["get", "title"]:
                return fetch_x.CmdResult(0, "Building the self-improvement loop | Warp on X", "")
            if cmd[-3:] == ["get", "text", "body"]:
                text = body_reads[min(body_idx, len(body_reads) - 1)]
                body_idx += 1
                return fetch_x.CmdResult(0, text, "")
            return fetch_x.CmdResult(0, "", "")

        res = fetch_x.fetch_x_url(
            "https://x.com/warpdotdev/article/2135794237148922335?s=09",
            output_path=out_md,
            repo_root=repo,
            data_repo_override=data_repo,
            env={},
            home_dir=home,
            runner=fake_runner,
        )

        assert res["status"] == "ok"
        assert res["exit_code"] == 0
        assert res["auth_mode"] == "state"
        assert out_md.is_file()
        written = out_md.read_text(encoding="utf-8")
        assert "# Building the self-improvement loop | Warp on X" in written
        assert "Part 2 with deeper benchmarks" in written
        assert "Terms of Service" not in written
        # Verify --state used on open and browser closed cleanly
        open_cmd = calls[0]
        assert "--state" in open_cmd
        assert str(state_file.resolve()) in open_cmd
        assert calls[-1][-1] == "close"

    def test_auth_expired_returns_exit_3_and_closes_session(self, tmp_path: Path) -> None:
        repo = tmp_path / "repo"
        data_repo = tmp_path / "data_repo"
        repo.mkdir()
        (data_repo / "data").mkdir(parents=True)
        state_file = data_repo / "data" / "x-auth.json"
        state_file.write_text("{}", encoding="utf-8")

        calls: list[list[str]] = []

        def fake_runner(cmd: list[str], timeout: int) -> fetch_x.CmdResult:
            calls.append(cmd)
            if cmd[-2:] == ["get", "url"]:
                return fetch_x.CmdResult(0, "https://x.com/i/flow/login", "")
            if cmd[-3:] == ["get", "text", "body"]:
                return fetch_x.CmdResult(0, "Sign in to X to view this post.", "")
            return fetch_x.CmdResult(0, "", "")

        res = fetch_x.fetch_x_url(
            "https://x.com/addyosmani/status/2136723307953262903",
            repo_root=repo,
            data_repo_override=data_repo,
            env={},
            home_dir=tmp_path,
            runner=fake_runner,
        )
        assert res["status"] == "auth_expired"
        assert res["exit_code"] == 3
        assert calls[-1][-1] == "close"

    def test_navigation_failed_and_headed_flag_passed(self, tmp_path: Path) -> None:
        repo = tmp_path / "repo"
        data_repo = tmp_path / "data_repo"
        repo.mkdir()
        (data_repo / "data").mkdir(parents=True)
        profile_dir = tmp_path / ".agent-browser" / "x-profile"
        profile_dir.mkdir(parents=True)

        calls: list[list[str]] = []

        def fake_runner(cmd: list[str], timeout: int) -> fetch_x.CmdResult:
            calls.append(cmd)
            if "open" in cmd:
                return fetch_x.CmdResult(1, "", "✗ Navigation failed: net::ERR_HTTP_RESPONSE_CODE_FAILURE")
            return fetch_x.CmdResult(0, "", "")

        res = fetch_x.fetch_x_url(
            "https://x.com/addyosmani/status/2136723307953262903",
            headed=True,
            repo_root=repo,
            data_repo_override=data_repo,
            env={},
            home_dir=tmp_path,
            runner=fake_runner,
        )
        assert res["status"] == "navigation_failed"
        assert res["exit_code"] == 4
        assert "--profile" in calls[0]
        assert "--headed" in calls[0]
        assert calls[-1][-1] == "close"

    def test_cli_check_auth_returns_json_when_missing(self, tmp_path: Path) -> None:
        data_repo = tmp_path / "data_repo"
        (data_repo / "data").mkdir(parents=True)
        proc = subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "scripts" / "fetch_x.py"),
                "--check-auth",
                "--data-repo",
                str(data_repo),
                "--json",
            ],
            capture_output=True,
            text=True,
            env={"PATH": "", "HOME": str(tmp_path)},
        )
        assert proc.returncode == 2
        payload = json.loads(proc.stdout)
        assert payload["status"] == "auth_missing"
