#!/usr/bin/env python3
"""X (x.com / twitter.com) content fetcher via agent-browser.

Fetches public X ``/status/`` posts and ``/article/`` long-form pages using
headed ``agent-browser`` (headless Chromium receives HTTP 403 on ``x.com``).
Optionally loads user-authenticated state (``$DATA_REPO/data/x-auth.json``) or
a persistent Chrome/agent-browser profile when available for login-gated posts.

Usage:
    # Fetch a public X post or X Article to Markdown (defaults to --headed):
    python3 scripts/fetch_x.py "https://x.com/user/article/123456" \
        --output .tmp/fetch_x_123456.md --json

    # Optional one-time login (only needed for login-gated posts/replies):
    python3 scripts/fetch_x.py --login

    # Or import auth state from an already-running Chrome with remote debugging:
    python3 scripts/fetch_x.py --import-chrome

    # Check whether optional X auth state/profile is configured:
    python3 scripts/fetch_x.py --check-auth --json
"""

from __future__ import annotations

import argparse
from contextlib import contextmanager
from dataclasses import dataclass
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Callable, Iterator, Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.lib.workspace_paths import load_local_env, resolve_data_repo

X_HOSTS = frozenset(
    {
        "x.com",
        "www.x.com",
        "mobile.x.com",
        "twitter.com",
        "www.twitter.com",
        "mobile.twitter.com",
    }
)

TRACKING_QUERY_PARAMS = frozenset(
    {
        "s",
        "t",
        "a",
        "sj",
        "ref_src",
        "ref_url",
        "src",
        "mx",
    }
)

ENV_X_AUTH_STATE = "X_AUTH_STATE_PATH"
ENV_X_BROWSER_PROFILE = "X_BROWSER_PROFILE"
ENV_X_BROWSER_HEADED = "X_BROWSER_HEADED"
DEFAULT_STATE_RELPATH = Path("data") / "x-auth.json"
DEFAULT_PROFILE_RELPATH = Path(".agent-browser") / "x-profile"

_LOGIN_URL_MARKERS = (
    "/i/flow/login",
    "/login",
    "/i/jf/onboarding",
    "/account/access",
)

_LOGIN_TEXT_MARKERS = (
    "log in or sign up for x",
    "sign in to x",
    "don’t miss what’s happening",
    "don't miss what's happening",
    "people on x are the first to know",
    "log in with username or email",
)

_ERROR_TEXT_MARKERS = (
    "something went wrong. try reloading.",
    "something went wrong\ntry reloading",
    "hmm...this page doesn’t exist",
    "hmm...this page doesn't exist",
    "this post is from an account that no longer exists",
    "this post was deleted",
)

_LEADING_NAV_LINES = frozenset(
    {
        "skip to main content",
        "to view keyboard shortcuts, press question mark",
        "view keyboard shortcuts",
        "home",
        "explore",
        "notifications",
        "messages",
        "chat",
        "grok",
        "bookmarks",
        "lists",
        "communities",
        "premium",
        "verified orgs",
        "profile",
        "more",
        "post",
        "creator studio",
        "business",
    }
)

_TRAILING_FOOTER_MARKERS = (
    "terms of service",
    "privacy policy",
    "cookie policy",
    "who to follow",
    "what’s happening",
    "what's happening",
    "relevant people",
    "live on x",
)


@dataclass(frozen=True)
class AuthConfig:
    mode: Literal["state", "profile"]
    value: str
    source: str


@dataclass(frozen=True)
class CmdResult:
    returncode: int
    stdout: str
    stderr: str


Runner = Callable[[list[str], int], CmdResult]


def _default_runner(cmd: list[str], timeout: int) -> CmdResult:
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return CmdResult(proc.returncode, proc.stdout or "", proc.stderr or "")
    except FileNotFoundError as exc:
        return CmdResult(127, "", str(exc))
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        err = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        return CmdResult(124, out, err or f"Command timed out after {timeout}s")


def is_x_url(url: str) -> bool:
    """Return True iff ``url`` points to an X / Twitter host."""
    try:
        parsed = urlsplit(url.strip())
    except ValueError:
        return False
    host = (parsed.hostname or "").lower()
    return parsed.scheme in {"http", "https"} and host in X_HOSTS


def normalize_x_url(url: str) -> str:
    """Canonicalize an X/Twitter URL to https://x.com and strip tracking params."""
    parsed = urlsplit(url.strip())
    host = (parsed.hostname or "").lower()
    if host not in X_HOSTS:
        raise ValueError(f"Not an X/Twitter URL: {url}")

    kept_params = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=False)
        if k.lower() not in TRACKING_QUERY_PARAMS and not k.lower().startswith("utm_")
    ]
    clean_query = urlencode(kept_params)
    path = parsed.path or "/"
    return urlunsplit(("https", "x.com", path, clean_query, ""))


def extract_x_id(url: str) -> str:
    """Extract a safe identifier (numeric status/article ID or slug) from an X URL."""
    parsed = urlsplit(url.strip())
    match = re.search(r"/(?:status|article)/(\d+)", parsed.path)
    if match:
        return match.group(1)
    fallback = re.sub(r"[^A-Za-z0-9_-]+", "_", parsed.path.strip("/"))
    return fallback[:32] or "post"


def _resolve_path(raw: str, repo_root: Path) -> Path:
    expanded = os.path.expanduser(raw.strip())
    candidate = Path(expanded)
    if not candidate.is_absolute():
        candidate = repo_root / candidate
    return candidate.resolve()


def _looks_like_path(value: str) -> bool:
    stripped = value.strip()
    return stripped.startswith(("~", ".", "/")) or "/" in stripped or "\\" in stripped


def default_state_path(
    *,
    repo_root: Path = REPO_ROOT,
    data_repo_override: str | Path | None = None,
) -> Path | None:
    """Return ``$DATA_REPO/data/x-auth.json`` when ``$DATA_REPO`` resolves."""
    try:
        data_repo = resolve_data_repo(
            override=data_repo_override,
            repo_root=repo_root,
            require_exists=False,
        )
    except FileNotFoundError:
        return None
    return data_repo / DEFAULT_STATE_RELPATH


def resolve_x_auth(
    *,
    state_override: str | None = None,
    profile_override: str | None = None,
    repo_root: Path = REPO_ROOT,
    data_repo_override: str | Path | None = None,
    env: dict[str, str] | None = None,
    home_dir: Path | None = None,
) -> AuthConfig | None:
    """Resolve authenticated browser state or profile using deterministic precedence.

    Precedence:
    1. Explicit ``--state`` flag (must exist)
    2. ``X_AUTH_STATE_PATH`` in env or ``workspace.local.env`` (if file exists)
    3. Explicit ``--profile`` flag (Chrome profile name or existing directory)
    4. ``X_BROWSER_PROFILE`` in env or ``workspace.local.env``
    5. Default state file: ``$DATA_REPO/data/x-auth.json`` (if exists)
    6. Default persistent profile: ``~/.agent-browser/x-profile`` (if exists)
    """
    env_map = os.environ if env is None else env
    local_env = load_local_env(repo_root)
    home = Path.home() if home_dir is None else Path(home_dir)

    if state_override and state_override.strip():
        resolved = _resolve_path(state_override, repo_root)
        if not resolved.is_file():
            raise FileNotFoundError(f"Specified X auth state file does not exist: {resolved}")
        return AuthConfig(mode="state", value=str(resolved), source="cli:--state")

    env_state = env_map.get(ENV_X_AUTH_STATE, "").strip() or local_env.get(ENV_X_AUTH_STATE, "").strip()
    if env_state:
        resolved = _resolve_path(env_state, repo_root)
        if resolved.is_file():
            src = f"env:{ENV_X_AUTH_STATE}" if env_map.get(ENV_X_AUTH_STATE, "").strip() else f"local_env:{ENV_X_AUTH_STATE}"
            return AuthConfig(mode="state", value=str(resolved), source=src)

    if profile_override and profile_override.strip():
        raw_profile = profile_override.strip()
        if _looks_like_path(raw_profile):
            resolved = _resolve_path(raw_profile, repo_root)
            return AuthConfig(mode="profile", value=str(resolved), source="cli:--profile")
        return AuthConfig(mode="profile", value=raw_profile, source="cli:--profile")

    env_profile = env_map.get(ENV_X_BROWSER_PROFILE, "").strip() or local_env.get(ENV_X_BROWSER_PROFILE, "").strip()
    if env_profile:
        src = (
            f"env:{ENV_X_BROWSER_PROFILE}"
            if env_map.get(ENV_X_BROWSER_PROFILE, "").strip()
            else f"local_env:{ENV_X_BROWSER_PROFILE}"
        )
        if _looks_like_path(env_profile):
            resolved = _resolve_path(env_profile, repo_root)
            if resolved.is_dir():
                return AuthConfig(mode="profile", value=str(resolved), source=src)
        else:
            return AuthConfig(mode="profile", value=env_profile, source=src)

    default_state = default_state_path(repo_root=repo_root, data_repo_override=data_repo_override)
    if default_state is not None and default_state.is_file():
        return AuthConfig(mode="state", value=str(default_state), source="default:data_repo/data/x-auth.json")

    default_profile = home / DEFAULT_PROFILE_RELPATH
    if default_profile.is_dir():
        return AuthConfig(mode="profile", value=str(default_profile), source="default:~/.agent-browser/x-profile")

    return None


def resolve_headed_flag(
    headed_cli: bool | None,
    *,
    repo_root: Path = REPO_ROOT,
    env: dict[str, str] | None = None,
) -> bool:
    """Return True if headed mode should be used (defaults to True for x.com).

    Headless Chromium receives HTTP 403 ("Access to x.com was denied") on X,
    so headed mode is enabled by default unless explicitly disabled via
    ``--headless`` or ``X_BROWSER_HEADED=false``.
    """
    if headed_cli is not None:
        return headed_cli
    env_map = os.environ if env is None else env
    raw = env_map.get(ENV_X_BROWSER_HEADED, "").strip()
    if not raw:
        raw = load_local_env(repo_root).get(ENV_X_BROWSER_HEADED, "").strip()
    if not raw:
        return True
    return raw.lower() not in {"0", "false", "no", "off"}


def detect_x_page_issue(final_url: str, title: str, body_text: str) -> tuple[str, str] | None:
    """Classify login wall, X error page, or empty content responses."""
    lower_url = (final_url or "").lower()
    lower_body = (body_text or "").lower()
    stripped_body = (body_text or "").strip()

    if any(marker in lower_url for marker in _LOGIN_URL_MARKERS):
        return ("auth_expired", f"Redirected to X login/auth flow ({final_url}).")

    if len(stripped_body) < 40:
        return ("empty_content", f"Extracted page body too short ({len(stripped_body)} chars).")

    # Detect login wall when login prompts dominate and substantial post content is absent
    has_login_prompt = any(marker in lower_body for marker in _LOGIN_TEXT_MARKERS)
    if has_login_prompt and len(stripped_body) < 1200:
        return ("auth_expired", "X displayed a login wall; saved auth state is missing or expired.")

    # Detect X error page ("Something went wrong. Try reloading." / deleted post)
    has_error_marker = any(marker in lower_body for marker in _ERROR_TEXT_MARKERS)
    if has_error_marker and len(stripped_body) < 1200:
        return ("error_page", "X returned an error/unavailable page instead of post content.")

    return None


def clean_x_body_text(raw_text: str) -> str:
    """Conservatively trim X sidebar/navigation boilerplate while preserving post & article text."""
    lines = [line.rstrip() for line in raw_text.splitlines()]

    # Trim leading navigation chrome only from the top of the document
    start_idx = 0
    while start_idx < len(lines):
        normalized = lines[start_idx].strip().lower()
        if not normalized or normalized in _LEADING_NAV_LINES:
            start_idx += 1
            continue
        break

    trimmed = lines[start_idx:]

    # Trim trailing sidebar/footer chrome only when it appears in the tail of the document
    cut_idx = len(trimmed)
    for idx in range(max(0, len(trimmed) - 60), len(trimmed)):
        normalized = trimmed[idx].strip().lower()
        if any(normalized.startswith(marker) for marker in _TRAILING_FOOTER_MARKERS):
            # Only cut if substantial content exists before this footer
            if sum(len(line.strip()) for line in trimmed[:idx]) >= 120:
                cut_idx = idx
                break

    cleaned = "\n".join(trimmed[:cut_idx]).strip()
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned


def format_markdown(title: str, source_url: str, final_url: str, body: str) -> str:
    """Format extracted X content as clean Markdown for downstream summarization."""
    safe_title = (title or "").strip() or "X Post"
    return (
        f"# {safe_title}\n\n"
        f"**Source**: {source_url}\n"
        f"**Final URL**: {final_url}\n\n"
        f"---\n\n"
        f"{body.strip()}\n"
    )


@contextmanager
def _profile_lock(lock_path: Path) -> Iterator[None]:
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("w", encoding="utf-8") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def _setup_hint() -> str:
    return (
        "Run `python3 scripts/fetch_x.py --login` once to sign in to X and save "
        "`$DATA_REPO/data/x-auth.json` (or `--import-chrome` if Chrome is running with "
        "`--remote-debugging-port=9222`)."
    )


def fetch_x_url(
    url: str,
    *,
    output_path: str | Path | None = None,
    state_override: str | None = None,
    profile_override: str | None = None,
    data_repo_override: str | Path | None = None,
    headed: bool | None = None,
    require_auth: bool = False,
    max_scrolls: int = 8,
    timeout_seconds: int = 45,
    repo_root: Path = REPO_ROOT,
    env: dict[str, str] | None = None,
    home_dir: Path | None = None,
    runner: Runner = _default_runner,
) -> dict[str, object]:
    """Fetch an X status or article URL via headed agent-browser (with optional auth state/profile)."""
    if not is_x_url(url):
        return {
            "status": "invalid_url",
            "source_url": url,
            "reason": "URL is not an x.com or twitter.com HTTP(S) URL.",
            "exit_code": 1,
        }

    normalized_url = normalize_x_url(url)
    x_id = extract_x_id(normalized_url)

    try:
        auth = resolve_x_auth(
            state_override=state_override,
            profile_override=profile_override,
            repo_root=repo_root,
            data_repo_override=data_repo_override,
            env=env,
            home_dir=home_dir,
        )
    except FileNotFoundError as exc:
        return {
            "status": "auth_missing",
            "source_url": url,
            "normalized_url": normalized_url,
            "reason": str(exc),
            "next_action": _setup_hint(),
            "exit_code": 2,
        }

    if auth is None and require_auth:
        return {
            "status": "auth_missing",
            "source_url": url,
            "normalized_url": normalized_url,
            "reason": "No authenticated X browser state ($DATA_REPO/data/x-auth.json) or profile configured.",
            "next_action": _setup_hint(),
            "exit_code": 2,
        }

    auth_mode = auth.mode if auth is not None else "public"
    auth_source = auth.source if auth is not None else "public:unauthenticated"
    use_headed = resolve_headed_flag(headed, repo_root=repo_root, env=env)
    session_name = f"x-fetch-{x_id}-{os.getpid()}"

    base_args = ["agent-browser", "--session", session_name]
    if auth is not None and auth.mode == "state":
        open_args = [*base_args, "--state", auth.value]
    elif auth is not None and auth.mode == "profile":
        open_args = [*base_args, "--profile", auth.value]
    else:
        open_args = [*base_args]
    if use_headed:
        open_args.append("--headed")

    def _execute() -> dict[str, object]:
        try:
            open_res = runner([*open_args, "open", normalized_url], timeout_seconds)
            if open_res.returncode != 0:
                detail = (open_res.stderr or open_res.stdout).strip() or f"exit {open_res.returncode}"
                return {
                    "status": "navigation_failed",
                    "source_url": url,
                    "normalized_url": normalized_url,
                    "auth_mode": auth_mode,
                    "auth_source": auth_source,
                    "reason": f"agent-browser open failed: {detail}",
                    "next_action": (
                        "Ensure headed mode is enabled (default; do not pass `--headless` unless X allows it), "
                        "or sign in via `python3 scripts/fetch_x.py --login`."
                    ),
                    "exit_code": 4,
                }

            # Best-effort settle for X SPA hydration
            runner([*base_args, "wait", "--load", "networkidle"], 15)
            runner([*base_args, "wait", "3000"], 10)

            url_res = runner([*base_args, "get", "url"], 15)
            final_url = url_res.stdout.strip() or normalized_url

            title_res = runner([*base_args, "get", "title"], 15)
            title = title_res.stdout.strip()

            body_res = runner([*base_args, "get", "text", "body"], 20)
            body_text = body_res.stdout or ""

            issue = detect_x_page_issue(final_url, title, body_text)
            if issue is not None:
                status, reason = issue
                return {
                    "status": status,
                    "source_url": url,
                    "normalized_url": normalized_url,
                    "final_url": final_url,
                    "auth_mode": auth_mode,
                    "auth_source": auth_source,
                    "reason": reason,
                    "next_action": _setup_hint() if status == "auth_expired" else "Verify URL in browser.",
                    "exit_code": 3 if status == "auth_expired" else 4,
                }

            # Progressive scroll to hydrate long X Articles and threads
            best_body = body_text
            stable_rounds = 0
            for _ in range(max(0, max_scrolls)):
                runner([*base_args, "scroll", "down", "1200"], 10)
                runner([*base_args, "wait", "700"], 10)
                next_res = runner([*base_args, "get", "text", "body"], 20)
                candidate = next_res.stdout or ""
                if len(candidate) > len(best_body) + 40:
                    best_body = candidate
                    stable_rounds = 0
                else:
                    stable_rounds += 1
                    if stable_rounds >= 2:
                        break

            # Refresh title in case SPA updated document.title after hydration
            refreshed_title = runner([*base_args, "get", "title"], 10).stdout.strip()
            if refreshed_title:
                title = refreshed_title

            cleaned = clean_x_body_text(best_body)
            final_issue = detect_x_page_issue(final_url, title, cleaned)
            if final_issue is not None:
                status, reason = final_issue
                return {
                    "status": status,
                    "source_url": url,
                    "normalized_url": normalized_url,
                    "final_url": final_url,
                    "auth_mode": auth_mode,
                    "auth_source": auth_source,
                    "reason": reason,
                    "exit_code": 3 if status == "auth_expired" else 4,
                }

            markdown = format_markdown(title, normalized_url, final_url, cleaned)
            written_path: str | None = None
            if output_path is not None:
                out_file = Path(output_path)
                out_file.parent.mkdir(parents=True, exist_ok=True)
                out_file.write_text(markdown, encoding="utf-8")
                written_path = str(out_file)

            return {
                "status": "ok",
                "source_url": url,
                "normalized_url": normalized_url,
                "final_url": final_url,
                "title": title,
                "auth_mode": auth_mode,
                "auth_source": auth_source,
                "char_count": len(cleaned),
                "output_path": written_path,
                "markdown": None if written_path else markdown,
                "exit_code": 0,
            }
        finally:
            runner([*base_args, "close"], 15)

    if auth is not None and auth.mode == "profile":
        lock_file = repo_root / ".tmp" / "x_profile.lock"
        with _profile_lock(lock_file):
            return _execute()
    return _execute()


def _target_state_file(state_override: str | None, data_repo_override: str | None) -> Path:
    if state_override and state_override.strip():
        return _resolve_path(state_override, REPO_ROOT)
    default_path = default_state_path(repo_root=REPO_ROOT, data_repo_override=data_repo_override)
    if default_path is None:
        raise FileNotFoundError(
            "Cannot determine default x-auth.json path because $DATA_REPO is not configured. "
            "Pass --state <path> explicitly or run ./scripts/init_workspace.sh."
        )
    return default_path


def run_interactive_login(
    *,
    state_override: str | None = None,
    data_repo_override: str | None = None,
    runner: Runner = _default_runner,
) -> int:
    """Open a headed browser for the user to log in to X, then save x-auth.json."""
    target = _target_state_file(state_override, data_repo_override)
    target.parent.mkdir(parents=True, exist_ok=True)
    session = "x-login"
    try:
        open_res = runner(
            ["agent-browser", "--session", session, "--headed", "open", "https://x.com/i/flow/login"],
            45,
        )
        if open_res.returncode != 0:
            print(f"❌ Failed to open X login window: {open_res.stderr or open_res.stdout}", file=sys.stderr)
            return 1

        print("1. Complete X sign-in in the opened browser window.")
        print("2. Wait until your X home feed loads.")
        input("3. Press Enter here to save authenticated state... ")

        save_res = runner(["agent-browser", "--session", session, "state", "save", str(target)], 30)
        if save_res.returncode != 0:
            print(f"❌ Failed to save auth state: {save_res.stderr or save_res.stdout}", file=sys.stderr)
            return 1

        os.chmod(target, 0o600)
        print(f"✅ Saved X auth state to {target} (mode 0600).")
        return 0
    finally:
        runner(["agent-browser", "--session", session, "close"], 15)


def run_import_chrome(
    *,
    state_override: str | None = None,
    data_repo_override: str | None = None,
    runner: Runner = _default_runner,
) -> int:
    """Import auth state from a running Chrome instance with remote debugging enabled."""
    target = _target_state_file(state_override, data_repo_override)
    target.parent.mkdir(parents=True, exist_ok=True)
    res = runner(["agent-browser", "--auto-connect", "state", "save", str(target)], 30)
    if res.returncode != 0:
        print(
            "❌ Failed to import state from running Chrome. Start Chrome with "
            "`--remote-debugging-port=9222` (logged in to x.com) or use `--login`.\n"
            f"Details: {res.stderr or res.stdout}",
            file=sys.stderr,
        )
        return 1
    os.chmod(target, 0o600)
    print(f"✅ Imported Chrome auth state to {target} (mode 0600).")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Fetch X (x.com / twitter.com) posts and articles using authenticated agent-browser state."
    )
    parser.add_argument("url", nargs="?", help="X / Twitter URL to fetch")
    parser.add_argument("--output", "-o", default=None, help="Write extracted Markdown to this file path")
    parser.add_argument("--state", default=None, help="Path to saved agent-browser auth state JSON")
    parser.add_argument("--profile", default=None, help="Chrome profile name or persistent profile directory path")
    parser.add_argument("--data-repo", default=None, help="Optional override path to $DATA_REPO")
    headed_group = parser.add_mutually_exclusive_group()
    headed_group.add_argument("--headed", dest="headed", action="store_true", default=None, help="Launch browser in headed mode (default for x.com)")
    headed_group.add_argument("--headless", dest="headed", action="store_false", help="Launch browser in headless mode (may receive HTTP 403 on x.com)")
    parser.add_argument("--require-auth", action="store_true", help="Fail fast if no saved X auth state/profile is configured")
    parser.add_argument("--max-scrolls", type=int, default=8, help="Max progressive scroll steps for long articles (default: 8)")
    parser.add_argument("--check-auth", action="store_true", help="Verify whether X auth state/profile is available and exit")
    parser.add_argument("--login", action="store_true", help="Open a headed browser window to sign in to X and save x-auth.json")
    parser.add_argument("--import-chrome", action="store_true", help="Import cookies/storage from running Chrome (--auto-connect)")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON output")
    args = parser.parse_args(argv)

    if args.login:
        return run_interactive_login(state_override=args.state, data_repo_override=args.data_repo)

    if args.import_chrome:
        return run_import_chrome(state_override=args.state, data_repo_override=args.data_repo)

    if args.check_auth:
        try:
            auth = resolve_x_auth(
                state_override=args.state,
                profile_override=args.profile,
                data_repo_override=args.data_repo,
            )
        except FileNotFoundError as exc:
            payload = {"status": "auth_missing", "reason": str(exc), "next_action": _setup_hint()}
            print(json.dumps(payload, ensure_ascii=False) if args.json else f"⚠️ {exc}")
            return 2
        if auth is None:
            payload = {
                "status": "auth_missing",
                "reason": "No X auth state or browser profile found.",
                "next_action": _setup_hint(),
            }
            print(json.dumps(payload, ensure_ascii=False) if args.json else f"⚠️ {payload['reason']} {payload['next_action']}")
            return 2
        payload = {"status": "ok", "auth_mode": auth.mode, "auth_source": auth.source, "auth_value": auth.value}
        print(json.dumps(payload, ensure_ascii=False) if args.json else f"✅ X auth ready ({auth.mode} via {auth.source})")
        return 0

    if not args.url:
        parser.error("Provide a URL, or use one of --check-auth, --login, --import-chrome.")

    result = fetch_x_url(
        args.url,
        output_path=args.output,
        state_override=args.state,
        profile_override=args.profile,
        data_repo_override=args.data_repo,
        headed=args.headed,
        require_auth=args.require_auth,
        max_scrolls=args.max_scrolls,
    )
    exit_code = int(result.pop("exit_code", 1))
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    elif result.get("status") == "ok":
        if result.get("output_path"):
            print(f"✅ Fetched X content ({result.get('char_count', 0)} chars) → {result['output_path']}")
        else:
            print(result.get("markdown") or "")
    else:
        reason = result.get("reason", "Fetch failed")
        next_action = result.get("next_action", "")
        print(f"⚠️ [{result.get('status')}] {reason}" + (f" Next: {next_action}" if next_action else ""), file=sys.stderr)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
