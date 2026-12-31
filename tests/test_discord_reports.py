"""Offline pytest verification suite for Discord report delivery (AC-1 through AC-13)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

import httpx
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from mcp_servers.discord_reports.formatter import (
    MAX_CONTENT_CHARS,
    MAX_EMBED_DESC,
    MAX_EMBED_FIELDS,
    MAX_EMBED_TITLE,
    MAX_EMBEDS_PER_MSG,
    MAX_FIELD_NAME,
    MAX_FIELD_VALUE,
    MAX_FILES_PER_BATCH,
    MAX_FOOTER_TEXT,
    MAX_THREAD_NAME,
    MAX_TOTAL_EMBED_CHARS,
    batch_attachment_files,
    build_daily_delivery_plan,
    build_single_report_plan,
    chunk_text,
    convert_mermaid_to_discord,
    discover_daily_reports,
    embed_char_count,
    parse_distillation,
    parse_source_report,
    sanitize_for_discord,
    validate_message_plan,
)
from mcp_servers.discord_reports.publisher import (
    DeliveryLedger,
    DiscordPublishError,
    DiscordWebhookPublisher,
    redact_webhook_url,
)
from mcp_servers.discord_reports.server import (
    TOOL_NAMES,
    _delivery_status_impl,
    _publish_daily_reports_impl,
    _send_report_file_impl,
    mcp,
    resolve_report_path,
)

SAMPLE_V5_DISTILLATION = """# Knowledge Distillation: 產碼變免費後，把關與系統設計才是真瓶頸 (2026-11-25)

> **🎯 今日一句話結論**：AI 寫碼幾乎零成本，成敗取決於「把驗收鎖在程式庫外」與「先審計畫再動手」的控制力。

- **⚡ 本週唯一行動**：花 15 分鐘在 `docs/adr/` 寫 1 份決策紀錄。

## 💡 今日核心重點
1. **驗收鎖在程式庫外才防作弊**：AI 會改測資湊綠燈，必須把驗收題移到庫外。
2. **長程協作靠分層與乾淨重啟**：平級搶鎖會拖垮速度，改用分層佇列才不走偏。

## 📊 跨來源主題速覽
| 主題支柱 | 卡在哪裡（白話痛點） | 核心解法直覺 | 對應來源 |
|---|---|---|---|
| **1. 庫外驗收與外殼** | AI改測資且盲跑易走偏 | 庫外場景＋外殼狀態機 | Osmani、StrongDM |
| **2. 分層與常駐架構** | 搶鎖卡死且記憶互相蓋 | 收件匣排隊與乾淨重啟 | Claude、Cursor |

---

## 🔍 主題深入解構（點擊展開細節）

<details>
<summary><b>1. 庫外驗收與外殼控制</b> — 自治權不能超過低成本且防作弊的驗證能力</summary>

- **痛點與脈絡**：AI 寫碼近乎免費，但把測試放在程式庫內易遭偷改測資作弊。
- **關鍵機制與數據**：StrongDM 將端對端場景移出程式庫；Pi 外殼調優讓分數從 39% 升至 55%。
- **系統怎麼串聯**：先鎖死品質再交給多代理長跑。

</details>

<details>
<summary>📚 <b>今日合成來源清單</b>（Sources — 2 篇報告）</summary>

- [Brief_AI.md](../Newsletter_2026_11_25/Brief_AI.md)
- [addyosmani.md](../Website_2026_11_25/addyosmani.md)

</details>
"""

SAMPLE_LEGACY_DISTILLATION = """# Knowledge Distillation: AI 系統信任邊界 (2026-11-23)

## 📝 Executive Summary
今日的技術訊號指向同一個核心工程命題：當產出規模超越人工逐行審查極限時，必須以確定性驗證建立信任。

---

## 🏗️ 1. 確定性驗證邊界
- **規格鎖定**：以多套獨立檢查器驗收。

---

## 🚀 Strategic Takeaway
不要為你讀不完的產出背書。

---
*Synthesized from:*
- [Report.md](../Newsletter_2026_11_23/Report.md)
"""

SAMPLE_V5_SOURCE = """# Sample Source Article

> **🎯 一句話結論**：先審 200 行計畫勝過事後啃 2,000 行程式。

- **⭐ 推薦度**：★★★★★（直擊核心）
- **⚡ 下一步**：花 15 分鐘寫 1 份 ADR
- **🔗 來源**：[Website：Example](https://example.com/article)

## 💡 核心重點
1. **重點一**：用確定性狀態機限制迴圈。

```mermaid
flowchart LR
    A[Start] --> B[End]
```
"""


def _write(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def _assert_all_discord_limits(plans) -> None:
    for plan in plans:
        validate_message_plan(plan)
        if plan.content is not None:
            assert len(plan.content) <= MAX_CONTENT_CHARS
        if plan.thread_name is not None:
            assert len(plan.thread_name) <= MAX_THREAD_NAME
        assert len(plan.embeds) <= MAX_EMBEDS_PER_MSG
        total_emb = 0
        for emb in plan.embeds:
            assert len(emb.get("title", "")) <= MAX_EMBED_TITLE
            assert len(emb.get("description", "")) <= MAX_EMBED_DESC
            assert len((emb.get("footer") or {}).get("text", "")) <= MAX_FOOTER_TEXT
            fields = emb.get("fields", [])
            assert len(fields) <= MAX_EMBED_FIELDS
            for f in fields:
                assert len(f.get("name", "")) <= MAX_FIELD_NAME
                assert len(f.get("value", "")) <= MAX_FIELD_VALUE
            total_emb += embed_char_count(emb)
        assert total_emb <= MAX_TOTAL_EMBED_CHARS
        assert len(plan.files) <= MAX_FILES_PER_BATCH


# --- AC-1: Daily Report Discovery ---


def test_discover_daily_reports_sorted_and_early_exit(tmp_path: Path) -> None:
    empty_bundle = discover_daily_reports(tmp_path, "2026-11-25")
    assert empty_bundle.distillation is None
    assert empty_bundle.sources == []

    res = _publish_daily_reports_impl(date="2026-11-25", repo_root=tmp_path)
    assert res == {
        "status": "no_reports",
        "date": "2026-11-25",
        "messages_sent": 0,
        "files_attached": 0,
    }

    _write(
        tmp_path / "reports" / "distillations" / "Knowledge_Distillation_2026_11_25.md",
        SAMPLE_V5_DISTILLATION,
    )
    _write(tmp_path / "reports" / "Website_2026_11_25" / "b_site.md", SAMPLE_V5_SOURCE)
    _write(tmp_path / "reports" / "Website_2026_11_25" / "a_site.md", SAMPLE_V5_SOURCE)
    _write(tmp_path / "reports" / "Newsletter_2026_11_25" / "n1.md", SAMPLE_V5_SOURCE)
    _write(tmp_path / "reports" / "Threads_2026_11_25" / "t1.md", SAMPLE_V5_SOURCE)
    _write(tmp_path / "reports" / "YouTube_2026_11_25" / "y1.md", SAMPLE_V5_SOURCE)

    bundle = discover_daily_reports(tmp_path, "2026-11-25")
    assert bundle.distillation is not None
    assert [(s.category, s.path.name) for s in bundle.sources] == [
        ("Newsletter", "n1.md"),
        ("Threads", "t1.md"),
        ("Website", "a_site.md"),
        ("Website", "b_site.md"),
        ("YouTube", "y1.md"),
    ]


def test_sources_without_distillation_fallback(tmp_path: Path) -> None:
    _write(tmp_path / "reports" / "Website_2026_11_25" / "only_site.md", SAMPLE_V5_SOURCE)
    bundle = discover_daily_reports(tmp_path, "2026-11-25")
    assert bundle.distillation is None
    assert len(bundle.sources) == 1

    plans = build_daily_delivery_plan(bundle, mode="digest", include_source_files=True, channel_type="forum")
    _assert_all_discord_limits(plans)
    assert plans[0].thread_name == "📰 Daily Digest — 2026-11-25"
    assert plans[0].files == []
    assert any(p.files == [tmp_path / "reports" / "Website_2026_11_25" / "only_site.md"] for p in plans)


# --- AC-2: v5.0 & Legacy Parsing ---


def test_parse_v5_and_legacy_distillation_and_source(tmp_path: Path) -> None:
    v5_path = _write(
        tmp_path / "reports" / "distillations" / "Knowledge_Distillation_2026_11_25.md",
        SAMPLE_V5_DISTILLATION,
    )
    v5 = parse_distillation(v5_path, tmp_path)
    assert not v5.is_legacy
    assert "把驗收鎖在程式庫外" in v5.one_liner
    assert "15 分鐘" in v5.weekly_action
    assert len(v5.key_points) == 2
    assert len(v5.overview_bullets) == 2
    # Must exclude "今日合成來源清單" footer accordion
    assert len(v5.pillars) == 1
    assert "1. 庫外驗收與外殼控制" in v5.pillars[0][0]

    legacy_path = _write(
        tmp_path / "reports" / "distillations" / "Knowledge_Distillation_2026_11_23.md",
        SAMPLE_LEGACY_DISTILLATION,
    )
    legacy = parse_distillation(legacy_path, tmp_path)
    assert legacy.is_legacy
    assert "確定性驗證建立信任" in legacy.one_liner
    assert "不要為你讀不完的產出背書" in legacy.weekly_action
    assert len(legacy.pillars) == 1

    long_url = "https://elink.example.com/ss/c/" + ("a" * 640)
    src_path = _write(
        tmp_path / "reports" / "Newsletter_2026_11_25" / "long_url.md",
        SAMPLE_V5_SOURCE.replace("https://example.com/article", long_url),
    )
    src = parse_source_report(src_path, "Newsletter", tmp_path)
    assert src.rating == "★★★★★"
    assert src.source_url == long_url


def test_parse_real_repo_distillations_when_present() -> None:
    for fname in ("Knowledge_Distillation_2026_11_25.md", "Knowledge_Distillation_2026_11_23.md"):
        fpath = REPO_ROOT / "reports" / "distillations" / fname
        if fpath.is_file():
            parsed = parse_distillation(fpath, REPO_ROOT)
            assert parsed.title
            assert parsed.one_liner


# --- AC-3: Discord-Safe Markdown Sanitization ---


def test_sanitize_gfm_table_details_relative_links_and_mermaid() -> None:
    raw = (
        "Intro [local doc](../Website_2026_11_25/a.md) and [ext](https://example.com).\n\n"
        "| 支柱 | 痛點 | 解法 | 來源 |\n"
        "|---|---|---|---|\n"
        "| **1. 閘門** | 亂跑 | 鎖邊界 | Osmani |\n\n"
        "<details>\n<summary><b>1. 標題</b> — 結論</summary>\n\n"
        "- 重點內容\n\n</details>\n\n"
        "```mermaid\nflowchart LR\nA-->B\n```"
    )
    cleaned = sanitize_for_discord(raw, strip_mermaid=True)
    assert "|---|" not in cleaned
    assert "<details>" not in cleaned
    assert "<summary>" not in cleaned
    assert "<b>" not in cleaned
    assert "../Website_2026_11_25/a.md" not in cleaned
    assert "local doc" in cleaned
    assert "[ext](https://example.com)" in cleaned
    assert "• **1. 閘門** — 亂跑 → 鎖邊界 (Osmani)" in cleaned
    assert "### 1. 標題 — 結論" in cleaned
    assert "```mermaid" not in cleaned

    # Also strip <details open> with attributes
    attr_cleaned = sanitize_for_discord(
        "<details open>\n<summary class='x'><b>Open Title</b></summary>\n\nBody\n</details>"
    )
    assert "<details" not in attr_cleaned
    assert "</details>" not in attr_cleaned
    assert "### Open Title" in attr_cleaned


def test_uploaded_md_attachment_is_sanitized_in_memory_without_modifying_disk(tmp_path: Path) -> None:
    dist_path = _write(
        tmp_path / "reports" / "distillations" / "Knowledge_Distillation_2026_11_25.md",
        SAMPLE_V5_DISTILLATION,
    )
    bundle = discover_daily_reports(tmp_path, "2026-11-25")
    plans = build_daily_delivery_plan(
        bundle, mode="distillation_only", include_source_files=True, channel_type="forum"
    )

    uploaded_bodies: list[str] = []

    def capture_handler(request: httpx.Request) -> httpx.Response:
        uploaded_bodies.append(request.content.decode("utf-8", errors="ignore"))
        return httpx.Response(200, json={"id": "m1", "channel_id": "t1"})

    pub = DiscordWebhookPublisher(
        "https://discord.com/api/webhooks/111/secret_tok_123",
        channel_type="forum",
        transport=httpx.MockTransport(capture_handler),
        sleep_fn=lambda _: None,
    )
    pub.publish_plans(plans)

    assert len(uploaded_bodies) == 1
    assert "<details" not in uploaded_bodies[0]
    assert "</details>" not in uploaded_bodies[0]
    assert "<summary" not in uploaded_bodies[0]
    assert "### 1. 庫外驗收與外殼控制" in uploaded_bodies[0]
    # Original on-disk file MUST keep <details> intact
    on_disk = dist_path.read_text(encoding="utf-8")
    assert "<details>" in on_disk
    assert "</details>" in on_disk


# --- AC-4: Hard Discord Character & Field Budgets ---


def test_hard_character_and_embed_limits(tmp_path: Path) -> None:
    huge_title = "T" * 350
    huge_one_liner = "結論" * 2000  # 4000 chars
    huge_pillar_body = ("這是一段非常長的段落。" * 150 + "\n\n") * 4
    dist_md = (
        f"# {huge_title}\n\n"
        f"> **🎯 今日一句話結論**：{huge_one_liner}\n\n"
        f"- **⚡ 本週唯一行動**：{'行動' * 100}\n\n"
        "## 💡 今日核心重點\n"
        "1. " + ("重點" * 400) + "\n\n"
        "## 🔍 主題深入解構\n"
        "<details>\n<summary><b>1. 超長支柱</b></summary>\n\n"
        f"{huge_pillar_body}\n</details>\n"
    )
    _write(tmp_path / "reports" / "distillations" / "Knowledge_Distillation_2026_11_25.md", dist_md)

    long_url = "https://tracking.example.com/" + ("x" * 650)
    for i in range(30):
        _write(
            tmp_path / "reports" / "Website_2026_11_25" / f"article_{i:02d}.md",
            f"# {'Article ' + str(i) + ' ' + ('X' * 120)}\n\n"
            f"> **🎯 一句話結論**：{'摘要' * 100}\n\n"
            f"- **⭐ 推薦度**：★★★★☆\n"
            f"- **🔗 來源**：[Link]({long_url})\n",
        )

    bundle = discover_daily_reports(tmp_path, "2026-11-25")
    for mode in ("per_report", "digest", "distillation_only", "full"):
        plans = build_daily_delivery_plan(bundle, mode=mode, include_source_files=True, channel_type="forum")
        _assert_all_discord_limits(plans)

    # Also test chunk_text directly with unbroken token > 2000
    chunks = chunk_text("A" * 4500, limit=1900)
    assert len(chunks) == 3
    assert all(len(c) <= 1900 for c in chunks)


# --- AC-5: Multi-File Attachment Batching & Modes ---


def test_attachment_batching_over_10_files_and_modes(tmp_path: Path) -> None:
    _write(
        tmp_path / "reports" / "distillations" / "Knowledge_Distillation_2026_11_25.md",
        SAMPLE_V5_DISTILLATION,
    )
    for i in range(25):
        _write(tmp_path / "reports" / "Newsletter_2026_11_25" / f"news_{i:02d}.md", SAMPLE_V5_SOURCE)

    bundle = discover_daily_reports(tmp_path, "2026-11-25")

    digest_plans = build_daily_delivery_plan(
        bundle, mode="digest", include_source_files=True, channel_type="forum"
    )
    _assert_all_discord_limits(digest_plans)
    assert digest_plans[0].files == [bundle.distillation.path]
    batch_counts = [len(p.files) for p in digest_plans[1:] if p.files]
    assert batch_counts == [10, 10, 5]

    dist_only_plans = build_daily_delivery_plan(
        bundle, mode="distillation_only", include_source_files=True, channel_type="forum"
    )
    assert len(dist_only_plans) == 1
    assert dist_only_plans[0].files == [bundle.distillation.path]

    no_src_plans = build_daily_delivery_plan(
        bundle, mode="digest", include_source_files=False, channel_type="forum"
    )
    assert sum(len(p.files) for p in no_src_plans) == 1

    full_plans = build_daily_delivery_plan(
        bundle, mode="full", include_source_files=True, channel_type="forum"
    )
    _assert_all_discord_limits(full_plans)
    assert sum(len(p.files) for p in full_plans) == 26


def test_attachment_batching_size_limit(tmp_path: Path) -> None:
    f1 = _write(tmp_path / "f1.md", "A" * (5 * 1024 * 1024))
    f2 = _write(tmp_path / "f2.md", "B" * (5 * 1024 * 1024))
    f3 = _write(tmp_path / "f3.md", "C" * (2 * 1024 * 1024))
    too_big = _write(tmp_path / "huge.md", "D" * (11 * 1024 * 1024))

    batches = batch_attachment_files([f1, f2, f3, too_big])
    assert batches == [[f1], [f2, f3]]


def test_convert_mermaid_to_discord_linear_subgraph_and_sequence() -> None:
    linear = '```mermaid\nflowchart LR\n    A["意圖"] --> B["任務佇列"] --> C["審查閘門"]\n```'
    assert convert_mermaid_to_discord(linear) == "`意圖` ➔ `任務佇列` ➔ `審查閘門`"

    branched = (
        '```mermaid\nflowchart TD\n'
        '    subgraph S1 ["第一層"]\n'
        '        Req["請求<br/>外部"] --> Gate{"分流"}\n'
        '        Gate -- "快速" --> Fast["小模型"]\n'
        '    end\n```'
    )
    conv_b = convert_mermaid_to_discord(branched)
    assert "**第一層**" in conv_b
    assert "- **請求 / 外部** ➔ **分流**" in conv_b
    assert "- **分流** —(*快速*)➔ **小模型**" in conv_b
    assert "<br/>" not in conv_b

    seq = "```mermaid\nsequenceDiagram\n    participant A as Agent\n    A->>Discord: Post\n```"
    assert convert_mermaid_to_discord(seq) == "- **Agent** ➔ **Discord**：Post"


def test_per_report_mode_opens_separate_forum_posts_with_digest_last(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rich_source = (
        SAMPLE_V5_SOURCE
        + "\n## 📊 一張表看懂\n| 層級 | 痛點 | 解法 | 代價 |\n|---|---|---|---|\n| **亮工廠** | 審查累 | 先審計畫 | 省時間 |\n\n"
        + "<details>\n<summary><b>1. 深入主題</b> — 結論</summary>\n\n- 關鍵證據與數據\n\n</details>\n\n"
        + "<details>\n<summary>📄 <b>展開原始內容</b></summary>\n\nRaw dump should be excluded\n\n</details>\n"
    )
    _write(
        tmp_path / "reports" / "distillations" / "Knowledge_Distillation_2026_11_25.md",
        SAMPLE_V5_DISTILLATION,
    )
    _write(tmp_path / "reports" / "Newsletter_2026_11_25" / "n1.md", rich_source)
    _write(tmp_path / "reports" / "Website_2026_11_25" / "w1.md", rich_source)

    bundle = discover_daily_reports(tmp_path, "2026-11-25")
    assert len(bundle.sources[0].key_points) == 1
    assert len(bundle.sources[0].overview_subtext_lines) == 4
    assert len(bundle.sources[0].mermaid_flows) == 1
    assert len(bundle.sources[0].deep_dives) == 1
    assert "Raw dump" not in bundle.sources[0].deep_dives[0][1]

    # Short tables fit in the message. Only the wide digest needs extra fields.
    plans = build_daily_delivery_plan(
        bundle, mode="per_report", include_source_files=False, channel_type="forum"
    )
    _assert_all_discord_limits(plans)
    assert not any(p.embeds for p in plans)
    assert all(p.files == [] for p in plans)

    thread_openers = [p for p in plans if p.thread_name is not None]
    assert len(thread_openers) == 3  # 2 source reports + 1 distillation
    assert thread_openers[0].thread_name.startswith("📧 [2026-11-25]")
    assert thread_openers[1].thread_name.startswith("🌐 [2026-11-25]")

    # Forum opener carries the overview grid, while Mermaid stays in a separate reply.
    src_opener = thread_openers[0].content or ""
    assert "# Sample Source Article" in src_opener
    assert "⭐⭐⭐⭐⭐ (5/5)" in src_opener
    assert "-# ⭐" not in src_opener
    assert "<https://example.com/article>" in src_opener
    assert src_opener.count("## 📊 一張表看懂") == 1
    assert "```mermaid" not in src_opener
    assert "<details" not in src_opener
    assert thread_openers[0].inline_files == []
    assert not thread_openers[0].embeds
    assert (
        "```\n層級\u3000 | 痛點\u3000 | 解法\u3000\u3000 | 代價\n"
        "-------------------------------\n"
        "亮工廠 | 審查累 | 先審計畫 | 省時間\n```"
    ) in src_opener

    # Mermaid PNG gets its own dedicated full-width message right under ### 🔄 系統流程
    mermaid_plans = [p for p in plans if any(f.filename == "diagram_1.png" for f in p.inline_files)]
    assert len(mermaid_plans) == 2
    assert mermaid_plans[0].content == "### 🔄 系統流程"
    assert mermaid_plans[0].inline_files[0].content.startswith(b"\x89PNG\r\n\x1a\n")

    # Daily Digest is posted LAST so it appears at the top of Discord Forum
    dist_plan = thread_openers[-1]
    assert dist_plan.thread_name == "📰 Daily Digest — 2026-11-25"
    assert dist_plan.is_primary_thread is True
    assert "**🎯 今日一句話結論**" in (dist_plan.content or "")
    assert "> **🎯 今日一句話結論**" not in (dist_plan.content or "")
    assert "> **🎯 一句話結論**" not in src_opener
    assert "**🎯 一句話結論**" in src_opener
    assert "## 💡 今日核心重點" in (dist_plan.content or "")
    assert not dist_plan.inline_files
    assert dist_plan.content.count("## 📊 跨來源主題速覽") == 1
    assert "```" in dist_plan.content
    assert "AI改測資且盲跑易走偏" in _grid_columns([dist_plan])[1]

    # Only Mermaid depends on Pillow.
    import mcp_servers.discord_reports.formatter as fmt_mod

    monkeypatch.setattr(fmt_mod, "is_pillow_available", lambda: False)
    fallback_plans = build_daily_delivery_plan(
        bundle, mode="per_report", include_source_files=False, channel_type="forum"
    )
    fb_openers = [p for p in fallback_plans if p.thread_name is not None]
    assert all(p.inline_files == [] for p in fallback_plans)
    assert "### 🔄 系統流程\n`Start` ➔ `End`" in (fb_openers[0].content or "")
    assert [p.embeds for p in fb_openers] == [p.embeds for p in thread_openers]
    monkeypatch.undo()

    # Verify multi-thread HTTP routing via DiscordWebhookPublisher (only two Mermaid files)
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "https://discord.com/api/webhooks/111/secret_tok_multi")
    monkeypatch.setenv("DISCORD_CHANNEL_TYPE", "forum")
    monkeypatch.delenv("DISCORD_DEFAULT_MODE", raising=False)

    created_threads = {"n": 0}
    seen_urls: list[str] = []

    def multi_thread_handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        seen_urls.append(url)
        if "thread_id=" not in url:
            assert "```\n" in json.loads(request.content)["content"]
            created_threads["n"] += 1
            return httpx.Response(
                200,
                json={"id": f"op_{created_threads['n']}", "channel_id": f"thread_{created_threads['n']}"},
            )
        return httpx.Response(200, json={"id": "reply_ok", "channel_id": "reply_ch"})

    res = _publish_daily_reports_impl(
        date="2026-11-25",
        repo_root=tmp_path,
        transport=httpx.MockTransport(multi_thread_handler),
        sleep_fn=lambda _: None,
    )
    assert res["status"] == "sent"
    assert res["mode"] == "per_report"
    assert res["posts_created"] == 3
    assert res["thread_ids"] == ["thread_1", "thread_2", "thread_3"]
    assert res["thread_id"] == "thread_3"
    assert res["files_attached"] == 2
    assert any("thread_id=thread_1" in u for u in seen_urls)
    assert any("thread_id=thread_2" in u for u in seen_urls)
    assert any("thread_id=thread_3" in u for u in seen_urls)


# --- AC-6: Forum Threading & Text Fallback ---


def test_forum_thread_chaining_text_fallback_and_400_hint(tmp_path: Path) -> None:
    _write(
        tmp_path / "reports" / "distillations" / "Knowledge_Distillation_2026_11_25.md",
        SAMPLE_V5_DISTILLATION,
    )
    _write(tmp_path / "reports" / "Website_2026_11_25" / "w1.md", SAMPLE_V5_SOURCE)
    bundle = discover_daily_reports(tmp_path, "2026-11-25")
    plans = build_daily_delivery_plan(bundle, mode="digest", include_source_files=True, channel_type="forum")

    captured_requests: list[tuple[str, str]] = []

    def forum_handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append((str(request.url), request.content.decode("utf-8", errors="ignore")))
        return httpx.Response(200, json={"id": f"msg_{len(captured_requests)}", "channel_id": "999888777"})

    pub = DiscordWebhookPublisher(
        "https://discord.com/api/webhooks/111/secret_tok_123",
        channel_type="forum",
        transport=httpx.MockTransport(forum_handler),
        sleep_fn=lambda _: None,
    )
    res = pub.publish_plans(plans)
    assert res["thread_id"] == "999888777"
    assert res["messages_sent"] == len(plans)
    assert res["files_attached"] == 2
    assert "wait=true" in captured_requests[0][0]
    assert "thread_id=" not in captured_requests[0][0]
    assert "thread_name" in captured_requests[0][1]
    assert all("thread_id=999888777" in url for url, _ in captured_requests[1:])

    # Text channel fallback omits thread_name and thread_id
    text_plans = build_daily_delivery_plan(bundle, mode="digest", include_source_files=True, channel_type="text")
    text_urls: list[str] = []

    def text_handler(request: httpx.Request) -> httpx.Response:
        text_urls.append(str(request.url))
        assert b"thread_name" not in request.content
        return httpx.Response(200, json={"id": "msg_t", "channel_id": "555"})

    pub_text = DiscordWebhookPublisher(
        "https://discord.com/api/webhooks/111/secret_tok_123",
        channel_type="text",
        transport=httpx.MockTransport(text_handler),
        sleep_fn=lambda _: None,
    )
    pub_text.publish_plans(text_plans)
    assert all("thread_id=" not in u for u in text_urls)

    # HTTP 400 forum/thread mismatch gives actionable hint
    def bad_400(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"code": 220001, "message": "Webhooks can only create threads in forum channels"})

    pub_bad = DiscordWebhookPublisher(
        "https://discord.com/api/webhooks/111/secret_tok_123",
        channel_type="forum",
        transport=httpx.MockTransport(bad_400),
        sleep_fn=lambda _: None,
    )
    with pytest.raises(DiscordPublishError) as exc_info:
        pub_bad.publish_plans(plans)
    assert "DISCORD_CHANNEL_TYPE" in str(exc_info.value)
    assert "secret_tok_123" not in str(exc_info.value)


# --- AC-7: 429 Rate Limit Backoff ---


def test_rate_limit_429_retry_and_exhaustion(tmp_path: Path) -> None:
    _write(
        tmp_path / "reports" / "distillations" / "Knowledge_Distillation_2026_11_25.md",
        SAMPLE_V5_DISTILLATION,
    )
    bundle = discover_daily_reports(tmp_path, "2026-11-25")
    plans = build_daily_delivery_plan(bundle, mode="distillation_only", channel_type="forum")

    sleep_calls: list[float] = []
    attempts = {"count": 0}

    def retry_then_ok(request: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        if attempts["count"] <= 2:
            return httpx.Response(429, headers={"Retry-After": "0.5"}, json={"retry_after": 0.5})
        return httpx.Response(200, json={"id": "ok_1", "channel_id": "321"})

    pub = DiscordWebhookPublisher(
        "https://discord.com/api/webhooks/111/secret_tok_123",
        channel_type="forum",
        transport=httpx.MockTransport(retry_then_ok),
        sleep_fn=sleep_calls.append,
    )
    res = pub.publish_plans(plans)
    assert res["thread_id"] == "321"
    assert sleep_calls == [0.5, 0.5]

    # Exhaustion after 3 retries raises clean redacted DiscordPublishError
    def always_429(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"retry_after": 0.25})

    pub_fail = DiscordWebhookPublisher(
        "https://discord.com/api/webhooks/111/secret_tok_123",
        channel_type="forum",
        transport=httpx.MockTransport(always_429),
        sleep_fn=lambda _: None,
        max_retries=3,
    )
    with pytest.raises(DiscordPublishError) as exc_info:
        pub_fail.publish_plans(plans)
    assert "429" in str(exc_info.value)
    assert "secret_tok_123" not in str(exc_info.value)


# --- AC-8 & AC-9: Idempotency Ledger, Dry-Run, and MCP Server Contract ---


def test_idempotency_dry_run_and_missing_webhook(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    dist_path = _write(
        tmp_path / "reports" / "distillations" / "Knowledge_Distillation_2026_11_25.md",
        SAMPLE_V5_DISTILLATION,
    )
    _write(tmp_path / "reports" / "Website_2026_11_25" / "w1.md", SAMPLE_V5_SOURCE)

    # dry_run works even without DISCORD_WEBHOOK_URL and makes zero HTTP calls or ledger writes
    monkeypatch.delenv("DISCORD_WEBHOOK_URL", raising=False)
    dry_res = _publish_daily_reports_impl(date="2026-11-25", dry_run=True, repo_root=tmp_path)
    assert dry_res["status"] == "dry_run"
    assert dry_res["messages_planned"] >= 2
    assert not (tmp_path / "data" / "discord_delivery_log.json").exists()

    # Live send without DISCORD_WEBHOOK_URL returns structured error
    err_res = _publish_daily_reports_impl(date="2026-11-25", dry_run=False, repo_root=tmp_path)
    assert err_res["status"] == "error"
    assert "DISCORD_WEBHOOK_URL" in err_res["error"]

    # Configure webhook + mock transport
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "https://discord.com/api/webhooks/111/secret_tok_xyz")
    monkeypatch.setenv("DISCORD_CHANNEL_TYPE", "forum")

    calls = {"n": 0}

    def ok_handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(200, json={"id": f"m_{calls['n']}", "channel_id": "thread_abc"})

    transport = httpx.MockTransport(ok_handler)

    sent_1 = _publish_daily_reports_impl(
        date="2026-11-25", repo_root=tmp_path, transport=transport, sleep_fn=lambda _: None
    )
    assert sent_1["status"] == "sent"
    assert sent_1["thread_id"] == "thread_abc"
    first_calls = calls["n"]
    assert first_calls >= 2

    # Second run skips without HTTP calls
    skipped = _publish_daily_reports_impl(
        date="2026-11-25", repo_root=tmp_path, transport=transport, sleep_fn=lambda _: None
    )
    assert skipped["status"] == "skipped"
    assert skipped["reason"] == "already_delivered"
    assert skipped["thread_id"] == "thread_abc"
    assert calls["n"] == first_calls

    # force=True resends
    forced = _publish_daily_reports_impl(
        date="2026-11-25", force=True, repo_root=tmp_path, transport=transport, sleep_fn=lambda _: None
    )
    assert forced["status"] == "sent"
    assert calls["n"] > first_calls

    # Content modification triggers resend automatically
    prev_calls = calls["n"]
    dist_path.write_text(SAMPLE_V5_DISTILLATION + "\nUpdated line\n", encoding="utf-8")
    changed = _publish_daily_reports_impl(
        date="2026-11-25", repo_root=tmp_path, transport=transport, sleep_fn=lambda _: None
    )
    assert changed["status"] == "sent"
    assert calls["n"] > prev_calls

    # Status tool returns receipt without exposing webhook URL
    status = _delivery_status_impl(date="2026-11-25", repo_root=tmp_path)
    assert status["status"] == "ok"
    assert status["delivered"] is True
    assert "secret_tok_xyz" not in json.dumps(status)

    # Verify MCP tool exports
    if hasattr(mcp, "_registered_tools"):
        assert set(TOOL_NAMES).issubset(set(mcp._registered_tools))


# --- AC-10: Token Redaction & Path Containment ---


def test_webhook_token_redaction_and_path_containment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    secret_url = "https://discord.com/api/webhooks/987654321/MySuperSecretToken999"
    scrubbed = redact_webhook_url(f"Failed POST {secret_url}?wait=true", secret_url)
    assert "MySuperSecretToken999" not in scrubbed
    assert "/webhooks/987654321/***" in scrubbed

    _write(tmp_path / "reports" / "Website_2026_11_25" / "ok.md", SAMPLE_V5_SOURCE)
    _write(tmp_path / "data" / "secret.md", "# Secret")

    # Traversal and outside-reports rejections
    for bad in ("../data/secret.md", "data/secret.md", "reports/../../etc/passwd", "/etc/passwd", ""):
        with pytest.raises(ValueError):
            resolve_report_path(bad, tmp_path)

    # Symlink escape rejection
    outside = _write(tmp_path / "outside.md", "# Outside")
    sym = tmp_path / "reports" / "Website_2026_11_25" / "escape.md"
    sym.symlink_to(outside)
    with pytest.raises(ValueError):
        resolve_report_path("reports/Website_2026_11_25/escape.md", tmp_path)

    # Single report tool returns structured error on traversal and scrubs token on HTTP error
    res_bad = _send_report_file_impl("../data/secret.md", repo_root=tmp_path)
    assert res_bad["status"] == "error"
    assert "reports/" in res_bad["error"]

    monkeypatch.setenv("DISCORD_WEBHOOK_URL", secret_url)

    def fail_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(f"Cannot reach {secret_url}")

    res_net = _send_report_file_impl(
        "reports/Website_2026_11_25/ok.md",
        repo_root=tmp_path,
        transport=httpx.MockTransport(fail_handler),
        sleep_fn=lambda _: None,
    )
    assert res_net["status"] == "error"
    assert "MySuperSecretToken999" not in res_net["error"]


# Runs in a fresh interpreter so it sees the process's real output, not pytest's logging setup.
_SEND_WITH_LOGGING_SCRIPT = """
import json, logging, os, sys
from pathlib import Path

import httpcore
import httpx

from mcp_servers.discord_reports.server import _send_report_file_impl

outcome, setup, root, log_file = sys.argv[1:]

# What the MCP SDK does when it creates the server. CI has no SDK, so do it here too.
logging.basicConfig(level="INFO", format="%(message)s", handlers=[logging.StreamHandler()])
if setup == "reconfigured":
    logging.basicConfig(level="DEBUG", force=True)
    for name in ("httpx", "httpcore"):
        logging.getLogger(name).setLevel("DEBUG")
    logging.getLogger().addHandler(logging.FileHandler(log_file))


def respond(request):
    if outcome == "http_error":
        return httpx.Response(404, text=f"Unknown webhook {request.url}")
    if outcome == "transport_error":
        raise httpx.ConnectError(f"Cannot reach {request.url}", request=request)
    return httpx.Response(200, json={"channel_id": "1"})


transport = httpx.MockTransport(respond)
if outcome in ("httpcore", "httpcore_redirect"):
    transport = httpx.HTTPTransport()
    status = "200 OK"
    if outcome == "httpcore_redirect":
        # httpcore logs response headers at DEBUG, and Location can repeat the webhook URL.
        status = "301 Moved\\r\\nLocation: " + os.environ["DISCORD_WEBHOOK_URL"]
    head = f"HTTP/1.1 {status}\\r\\nConnection: close\\r\\nContent-Length: 2\\r\\n\\r\\n"
    reply = [head.encode(), b"{}"]
    transport._pool = httpcore.ConnectionPool(network_backend=httpcore.MockBackend(reply))

result = _send_report_file_impl(
    "reports/Website_2026_11_25/ok.md",
    repo_root=Path(root),
    transport=transport,
    sleep_fn=lambda _: None,
)
print(json.dumps(result))
"""


@pytest.mark.parametrize("setup", ["sdk_default", "reconfigured"])
@pytest.mark.parametrize("outcome", ["success", "http_error", "transport_error", "httpcore", "httpcore_redirect"])
def test_webhook_token_never_reaches_process_output_or_log_files(
    tmp_path: Path, outcome: str, setup: str
) -> None:
    token = "FAKE_TOKEN_FOR_TEST"
    _write(tmp_path / "reports" / "Website_2026_11_25" / "ok.md", SAMPLE_V5_SOURCE)
    log_file = tmp_path / "server.log"

    proc = subprocess.run(
        [sys.executable, "-c", _SEND_WITH_LOGGING_SCRIPT, outcome, setup, str(tmp_path), str(log_file)],
        cwd=REPO_ROOT,
        env={**os.environ, "DISCORD_WEBHOOK_URL": f"https://discord.com/api/webhooks/111/{token}"},
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr

    logs = [proc.stderr]
    if setup == "reconfigured":
        logs.append(log_file.read_text(encoding="utf-8"))
    for output in (proc.stdout, *logs):
        assert token not in output

    result = json.loads(proc.stdout)
    if outcome != "httpcore_redirect":
        assert result["status"] == ("sent" if outcome in ("success", "httpcore") else "error"), result
    for log in logs:
        # Prove logging was on, so this cannot pass just because nothing was logged.
        if outcome != "transport_error":
            assert "HTTP Request: POST https://discord.com/api/webhooks/111/***?wait=true" in log
        if outcome.startswith("httpcore") and setup == "reconfigured":
            assert "receive_response_headers.complete" in log
        if outcome == "httpcore_redirect" and setup == "reconfigured":
            assert "(b'Location', b'https://discord.com/api/webhooks/111/***')" in log


# --- AC-11, AC-12, AC-13: Skills, Workflow Integration, Hygiene & User Guide ---


def test_skills_workflow_gitignore_and_user_guide() -> None:
    deliver_skill = (REPO_ROOT / ".agents" / "skills" / "deliver-discord-reports" / "SKILL.md").read_text(
        encoding="utf-8"
    )
    assert len(deliver_skill.splitlines()) < 200
    assert "discord_publish_daily_reports" in deliver_skill

    deliver_readme = (REPO_ROOT / ".agents" / "skills" / "deliver-discord-reports" / "README.md").read_text(
        encoding="utf-8"
    )
    assert "ADR-" in deliver_readme
    assert "Changelog" in deliver_readme

    dw_skill = (REPO_ROOT / ".agents" / "skills" / "daily-workflow" / "SKILL.md").read_text(encoding="utf-8")
    assert "Step 6 — Deliver to Discord" in dw_skill
    assert "Fail-Soft" in dw_skill or "fail-soft" in dw_skill
    assert "Step 8 — Review Suggestions" in dw_skill
    assert "Step 10 — Final Summary" in dw_skill

    dispatch_spec = (
        REPO_ROOT / ".agents" / "skills" / "daily-workflow" / "references" / "dispatch_spec.md"
    ).read_text(encoding="utf-8")
    assert "Discord delivery:" in dispatch_spec

    dw_readme = (REPO_ROOT / ".agents" / "skills" / "daily-workflow" / "README.md").read_text(encoding="utf-8")
    assert "ADR-" in dw_readme
    assert "v3.1.0" in dw_readme

    gitignore = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "data/discord_delivery_log.json" in gitignore
    assert "mcp_servers/discord_reports/.venv/" in gitignore

    guide = (REPO_ROOT / "docs" / "guides" / "discord-mcp-setup-guide.md").read_text(encoding="utf-8")
    assert "DISCORD_WEBHOOK_URL" in guide
    assert "DISCORD_CHANNEL_TYPE" in guide
    assert "uv sync --directory mcp_servers/discord_reports" in guide
    assert ("/" + "Users/") not in guide

    pyproject = (REPO_ROOT / "mcp_servers" / "discord_reports" / "pyproject.toml").read_text(
        encoding="utf-8"
    )
    assert "package = false" in pyproject
    assert "[build-system]" not in pyproject


def test_server_resolves_knowledge_loop_data_repo_env(tmp_path, monkeypatch):
    """MCP server discovers reports from KNOWLEDGE_LOOP_DATA_REPO without explicit repo_root."""
    data_repo = tmp_path / "external-data-repo"
    dist_dir = data_repo / "reports" / "distillations"
    dist_dir.mkdir(parents=True)
    (dist_dir / "Knowledge_Distillation_2026_11_26.md").write_text(
        "# Knowledge Distillation\n\n> 🎯 **今日一句話結論**：Test\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("KNOWLEDGE_LOOP_DATA_REPO", str(data_repo))
    res = _publish_daily_reports_impl(date="2026-11-26", dry_run=True)
    assert res["status"] == "dry_run"
    assert res["posts_planned"] >= 1


def test_v6_full_report_progressive_thread_split_and_table_grid(tmp_path):
    """v6.0 full report renders 4-layer Discord thread split and never emits a bare empty table heading."""
    yt_dir = tmp_path / "reports" / "YouTube_2026_12_09"
    yt_dir.mkdir(parents=True)
    v6_report = yt_dir / "Agent_Migrations_v6.md"
    v6_report.write_text(
        "# Agent Migrations with ast-grep\n\n"
        "**中文主旨**：說明如何搭配靜態語法規則與一次性遷移指南避免 AI 遷移只做一半。\n\n"
        "## 🎯 30 秒理解\n\n"
        "講者分享把 JavaScript 專案從 Promise 遷移到 Effect 的經驗。單靠提示詞常漏改，單靠規則會逼 AI 走捷徑。\n\n"
        "**相關性評分**：4 / 5\n\n"
        "**評分理由**：永久與暫時 Skill 分離可直接應用於 knowledge-loop。\n\n"
        "**建議處理**：小規模驗證\n\n"
        "**⚡ 建議下一步**：在本次改版中分離永久 Skill 與過渡計畫。\n\n"
        "🔗 [原文連結](https://youtube.com/watch?v=example123)\n\n"
        "## 💡 核心重點\n\n"
        "### 編譯與既有測試全過，不代表遷移真的完成\n\n"
        "AI 可能保留舊介面並吞掉錯誤，使既有測試仍亮綠燈。\n\n"
        "### 必須把永久最佳實踐指南與一次性遷移指南分開\n\n"
        "暫時指南在遷移結束後直接刪除，避免過時工具殘留污染後續任務。\n\n"
        "## 📊 一張表看懂\n\n"
        "| 組合 | 完成度 | 捷徑傾向 |\n"
        "|---|---|---|\n"
        "| 僅 Skill | 中等 | 低 |\n"
        "| 遷移 Skill＋規則 | 高 | 低 |\n\n"
        "## 🔍 深入解構\n\n"
        "### 為什麼遷移中段正式環境錯誤率反而上升？\n\n"
        "因為原本被靜默吞掉的失敗情境被迫顯式暴露出來。\n\n"
        "## 🧭 對我的意義（Personal Relevance）\n\n"
        "- 直接對應 knowledge-loop 的永久 Skill 維護痛點。\n\n"
        "## ⚡ Adoption Intelligence｜如何採用\n\n"
        "### 加入確定性報告結構檢查腳本\n\n"
        "**採用決策**：EXPERIMENT\n\n"
        "**驗證方式**：跑在 16 篇樣本上，0 誤報則 Go。\n\n"
        "## 📚 知識庫收藏建議\n\n"
        "**是否值得收藏原文：** 值得收藏\n\n"
        "## ⚖️ 證據邊界與來源資訊\n\n"
        "- 僅有語音逐字稿，未包含投影片數字。\n\n"
        "<details>\n"
        "<summary>📄 <b>展開原始內容</b>（Raw Content — 僅 YouTube / Threads）</summary>\n\n"
        "## Fake Transcript Heading\n"
        "Raw transcript text should never leak into parsed sections.\n\n"
        "</details>\n",
        encoding="utf-8",
    )

    bundle = discover_daily_reports(tmp_path, "2026-12-09")
    assert len(bundle.sources) == 1
    src = bundle.sources[0]
    assert src.is_v6 is True
    assert src.rating == "4 / 5"
    assert src.recommended_action == "小規模驗證"
    assert src.source_url == "https://youtube.com/watch?v=example123"
    assert "Fake Transcript Heading" not in (src.evidence_and_source or "")

    plans = build_daily_delivery_plan(bundle, mode="per_report", channel_type="forum")
    all_contents = [p.content or "" for p in plans]
    full_text = "\n---\n".join(all_contents)

    assert "**中文主旨**" in all_contents[0]
    assert "## 🎯 30 秒理解" in all_contents[0]
    assert "## 💡 核心重點" in full_text
    assert "### 編譯與既有測試全過，不代表遷移真的完成" in full_text
    assert full_text.count("## 📊 一張表看懂") == 1
    assert not any(p.embeds for p in plans)
    assert "遷移 Skill＋規則 | 高" in full_text
    assert "## 🔍 深入解構" in full_text
    assert "## 🧭 對我的意義（Personal Relevance）" in full_text
    assert "## ⚡ Adoption Intelligence｜如何採用" in full_text
    assert "## 📚 知識庫收藏建議" in full_text
    assert "## ⚖️ 證據邊界與來源資訊" in full_text
    assert "Raw transcript text" not in full_text


def test_v63_reader_answers_are_shown_once_and_still_feed_embeds(tmp_path):
    """v6.3 answers carry the score and action; Discord must not print them a second time."""
    web_dir = tmp_path / "reports" / "Website_2026_12_30"
    web_dir.mkdir(parents=True)
    (web_dir / "Essay_v63.md").write_text(
        "# The Sample Essay\n\n"
        "**中文主旨**：談如何替並行的目標排出先後。\n\n"
        "## 🎯 30 秒理解\n\n"
        "作者認為同時推進太多目標會讓每一個都變慢。\n\n"
        "- **跟我有關嗎？** 3 / 5，目標清單並列五項。\n"
        "- **要採取行動嗎？** 要，約 15 分鐘：替一個目標寫下取捨。\n"
        "- **要收藏原文嗎？** 不用，重點都在下面。\n\n"
        "🔗 [原文連結](https://example.com/essay)\n\n"
        "## 💡 核心重點\n\n### 先決定誰讓步\n\n沒有寫下的順序會由急事決定。\n\n"
        "## 🧭 對我的意義（Personal Relevance）\n\n- 清單沒有寫先後。\n\n"
        "**可選的小行動（約 15 分鐘）**：在清單標出先暫停的目標。\n\n"
        "## ⚖️ 證據邊界與來源資訊\n\n- 來源：Example Blog\n",
        encoding="utf-8",
    )

    bundle = discover_daily_reports(tmp_path, "2026-12-30")
    src = bundle.sources[0]
    assert src.has_reader_answers is True
    assert src.rating == "3 / 5"
    assert src.next_step == "約 15 分鐘：替一個目標寫下取捨。"
    assert src.source_url == "https://example.com/essay"

    plans = build_daily_delivery_plan(bundle, mode="per_report", channel_type="forum")
    joined = "\n".join(p.content or "" for p in plans)
    assert joined.count("替一個目標寫下取捨") == 1
    assert joined.count("3 / 5") == 1
    assert "**要收藏原文嗎？** 不用" in joined
    assert "https://example.com/essay" in joined
    assert "**建議處理**" not in joined
    assert "## 📚 知識庫收藏建議" not in joined
    full = build_daily_delivery_plan(bundle, mode="full")
    assert any(src.next_step in embed["description"] for p in full for embed in p.embeds)


def test_reader_answers_use_only_summary_metadata_and_keep_v62_next_step(tmp_path):
    report = tmp_path / "essay.md"
    summary = (
        "# Essay\n\n## 🎯 30 秒理解\n\n這篇文章談評分。\n\n"
        "- **跟我有關嗎？** 3 / 5，與目前的閱讀主題有關。\n"
        "- **要採取行動嗎？** 不用，現有做法已涵蓋。\n"
        "- **要收藏原文嗎？** 不用，摘要就夠。\n"
    )
    report.write_text(summary + "\n## 💡 核心重點\n\n相關性評分與評分理由的用途不同。\n", encoding="utf-8")
    current = parse_source_report(report, "Website", tmp_path)
    assert current.has_reader_answers and current.rating == "3 / 5"
    assert not current.next_step and not current.rating_reason

    legacy = summary.replace("3 / 5，", "有，").replace("不用，現有做法已涵蓋", "要，先試一次")
    report.write_text(legacy + "\n**相關性評分**：4 / 5\n**⚡ 建議下一步**：舊的步驟。\n", encoding="utf-8")
    old = parse_source_report(report, "Website", tmp_path)
    assert not old.has_reader_answers and old.rating == "4 / 5"
    assert old.next_step == "舊的步驟。"


def test_v6_skip_card_omits_optional_sections_and_empty_table(tmp_path):
    """1–2/5 Skip Card omits 💡, 📊, 🔍, and 📚 cleanly without empty headings."""
    nl_dir = tmp_path / "reports" / "Newsletter_2026_12_09"
    nl_dir.mkdir(parents=True)
    (nl_dir / "Promo_Noise.md").write_text(
        "# Generic Webinar Promo\n\n"
        "**中文主旨**：廠商推銷活動通知，無實質技術資訊。\n\n"
        "## 🎯 30 秒理解\n\n"
        "本信件僅為商業活動報名宣傳，未提供技術細節或實測數據。\n\n"
        "**相關性評分**：1 / 5\n\n"
        "**評分理由**：純商業行銷信件，與既有專案無關。\n\n"
        "**建議處理**：略過\n\n"
        "🔗 [原文連結](https://example.com/promo)\n\n"
        "## 🧭 對我的意義（Personal Relevance）\n\n"
        "- 與目前系統與目標無關。\n\n"
        "## ⚡ Adoption Intelligence｜如何採用\n\n"
        "**採用決策**：SKIP — 純行銷活動，無採用價值。\n\n"
        "## ⚖️ 證據邊界與來源資訊\n\n"
        "- 來源：Marketing Newsletter · https://example.com/promo\n",
        encoding="utf-8",
    )

    bundle = discover_daily_reports(tmp_path, "2026-12-09")
    plans = build_daily_delivery_plan(bundle, mode="per_report", channel_type="forum")
    joined = "\n".join(p.content or "" for p in plans)
    assert "## 💡 核心重點" not in joined
    assert "## 📊 一張表看懂" not in joined
    assert "## 🔍 深入解構" not in joined
    assert "## 📚 知識庫收藏建議" not in joined
    assert "## ⚡ Adoption Intelligence｜如何採用" in joined


def test_legacy_v53_preserves_background_context_and_nested_indentation(tmp_path):
    """Legacy v5.3 reports no longer silently drop `## 🎯 先看懂背景` or strip nested bullet indentation."""
    web_dir = tmp_path / "reports" / "Website_2026_12_09"
    web_dir.mkdir(parents=True)
    (web_dir / "Legacy_v53.md").write_text(
        "# Legacy Deep Dive\n\n"
        "**🎯 一句話結論**：舊版單句摘要。\n\n"
        "- **⭐ 推薦度**：★★★★☆（有參考價值）\n"
        "- **🔗 來源**：[Website](https://example.com/v53)\n\n"
        "## 🎯 先看懂背景\n\n"
        "> 貫穿場景：跨節點排程系統需要避免重複執行。\n\n"
        "## 💡 核心重點\n\n"
        "1. **背景工作容易重複派發**\n"
        "   - **卡在哪**：節點重啟後任務被重複領取。\n"
        "   - **怎麼解**：使用交易鎖定任務狀態。\n",
        encoding="utf-8",
    )

    bundle = discover_daily_reports(tmp_path, "2026-12-09")
    src = bundle.sources[0]
    assert src.is_v6 is False
    assert "跨節點排程系統" in src.background_context
    assert any(kp.startswith("   - **卡在哪**") for kp in src.key_points)

    plans = build_daily_delivery_plan(bundle, mode="per_report", channel_type="forum")
    opener = plans[0].content or ""
    assert "## 🎯 先看懂背景" in opener
    assert "跨節點排程系統" in opener


def test_v3_distillation_parsing_and_discord_rendering(tmp_path):
    """v3.0 Knowledge Distillation parses overview prose, adoption highlights, and table embed."""
    dist_dir = tmp_path / "reports" / "distillations"
    dist_dir.mkdir(parents=True)
    (dist_dir / "Knowledge_Distillation_2026_12_09.md").write_text(
        "# Knowledge Distillation: Agent Verification & Skill Hygiene (2026-12-09)\n\n"
        "## 🎯 今日脈絡總覽\n\n"
        "今日兩篇核心來源共同指出，單靠自然語言提示詞不足以約束 AI Agent 的長期行為，必須搭配確定性驗證工具。\n\n"
        "## ⚡ 今日高優先採用機會\n\n"
        "- **[EXPERIMENT]** 加入結構檢查腳本 → **應用位置**：knowledge-loop · **驗證／Go-No-Go**：0 誤報則 Go\n\n"
        "## 💡 今日核心重點\n\n"
        "### 把可驗證條件下放給確定性腳本，讓 Skill 專注在語意引導\n\n"
        "兩篇來源都驗證了規則與指南分工能同時提高完成度與降低成本。\n\n"
        "## 📊 跨來源主題速覽\n\n"
        "| 主題支柱 | 共同情境 | 核心方向 | 對應來源 |\n"
        "|---|---|---|---|\n"
        "| 驗證分工 | Agent 走捷徑 | 腳本＋指南並用 | YouTube, Website |\n\n"
        "## 🔍 主題深入解構\n\n"
        "### 確定性檢查無法覆蓋的商業邏輯邊界\n\n"
        "靜態檢查只能保證結構與規則，商業邏輯仍需人類審查。\n\n"
        "## ⚖️ 證據邊界與來源清單\n\n"
        "- YouTube 來源缺少投影片原始數字。\n",
        encoding="utf-8",
    )

    bundle = discover_daily_reports(tmp_path, "2026-12-09")
    assert bundle.distillation is not None
    assert bundle.distillation.is_v6 is True
    plans = build_daily_delivery_plan(bundle, mode="per_report", channel_type="forum")
    joined = "\n".join(p.content or "" for p in plans)
    assert "## 🎯 今日脈絡總覽" in joined
    assert "## ⚡ 今日高優先採用機會" in joined
    assert joined.count("## 📊 跨來源主題速覽") == 1
    assert "## 🔍 主題深入解構" in joined
    assert "## ⚖️ 證據邊界與來源清單" in joined
    assert not any(p.embeds for p in plans)
    assert "驗證分工" in _grid_columns(plans[:1])[0]



def test_inline_tables_preserve_prose_links_and_code(tmp_path):
    path = tmp_path / "reports" / "Website_2026_12_30" / "comparison.md"
    _write(path, (
        "# Comparisons\n\n## 🎯 30 秒理解\n\nExample\n\n## 💡 核心重點\n\nBefore\n\n### Three cases\n\n"
        "| Item | Result |\n|---|---|\n| A\\|B | [docs](https://example.org)<br>note |\n\n"
        "Middle\n\nTest | Expected\n:---|---:\ntwo | [private](../private.md)\n\n"
        "After\n\n~~~md\n| example | example |\n|---|---|\n| x | y |\n~~~\n\n"
        "## 🧭 對我的意義\n\n| Goal | Next |\n|---|---|\n| review | test |\n"
    ))
    plans = build_single_report_plan(path, tmp_path, thread_id="existing", attach_markdown=True)
    assert all(p.thread_name is None and not p.inline_files for p in plans)
    assert [file for p in plans for file in p.files] == [path]
    assert "Before" in plans[0].content and "Middle" in plans[1].content
    assert "### Three cases\n```\n" in plans[0].content
    assert not any(p.embeds for p in plans)
    assert "After" in plans[2].content and "| x | y |" in plans[2].content
    assert plans[0].content.endswith("A|B  | docs / note\n```\n- [docs](<https://example.org>)")
    assert "two  | private" in plans[1].content and "../private.md" not in plans[1].content
    assert "review | test" in plans[3].content


def _grid_columns(plans):
    """Join each column of every grid, so wrapped cells can be compared with their source."""
    columns = {}
    for plan in plans:
        for grid in (plan.content or "").split("```")[1::2]:
            for line in grid.strip("\n").splitlines()[1:]:
                if set(line) != {"-"}:
                    for i, part in enumerate(re.split(r" \|(?: |$)", line)):
                        columns[i] = columns.get(i, "") + "".join(part.split())
    return columns


def test_table_pages_keep_all_rows_in_one_thread(tmp_path):
    path = tmp_path / "reports" / "Website_2026_12_30" / "large.md"
    huge = "🚀" * 3500
    long_name = "測" * 260
    rows = "".join(f"| k{i} | v{i} |\n" for i in range(26))
    _write(path, "# Large\n\n## 📊 一張表看懂\n| Key | Value |\n|---|---|\n" +
           rows + f"| wide | {huge} |\n| {long_name} | x |\n| | tail |\n")
    plans = build_single_report_plan(path, tmp_path)
    assert plans[0].thread_name and all(p.thread_name is None for p in plans[1:])
    assert all(not p.embeds and not p.files for p in plans)
    assert all(len(p.content.encode("utf-16-le")) <= 2 * MAX_CONTENT_CHARS for p in plans)
    grids = [p.content.split("```")[1] for p in plans if "```" in p.content]
    assert len(grids) > 2 and all(g.strip().startswith("Key") for g in grids)
    columns = _grid_columns(plans)
    assert columns[0] == "".join(f"k{i}" for i in range(26)) + "wide" + long_name + "—"
    assert columns[1] == "".join(f"v{i}" for i in range(26)) + huge + "xtail"


def test_wide_table_keeps_every_cell_in_one_grid(tmp_path):
    path = tmp_path / "reports" / "Website_2026_12_30" / "practice.md"
    _write(path, (
        "# Practice\n\n## 📊 一張表看懂\n"
        "| 原則 | 例子 |\n|---|---|\n"
        "| 讓**習慣**變簡單 | 先**寫一句**，再補上前因後果；最後整理成一段（約百字）。 |\n"
        "| **回饋** | • **打勾**後就收工<br>• 週末回顧 |\n"
    ))
    plan, = build_single_report_plan(path, tmp_path)
    assert not plan.embeds
    assert plan.content.endswith(
        "## 📊 一張表看懂\n```\n"
        "原則\u3000\u3000 | 例子\n"
        "--------------------------------\n"
        "讓習慣變 | 先寫一句，再補上前因後果；\n"
        "簡單\u3000\u3000 | 最後整理成一段（約百字）。\n"
        "--------------------------------\n"
        "回饋\u3000\u3000 | • 打勾後就收工\n"
        "\u3000\u3000\u3000\u3000 | • 週末回顧\n```"
    )


def test_grid_separators_line_up_at_discord_character_widths(tmp_path):
    path = tmp_path / "reports" / "Website_2026_12_30" / "mixed.md"
    _write(path, (
        "# Mixed\n\n## 📊 一張表看懂\n| 法則 | Tool | 做法 |\n|---|---|---|\n"
        "| 1. 讓提示顯而易見 | Heptabase 筆記 | 將 Windows 11 桌面清空，只留瀏覽器 Edge 與筆記軟體 |\n"
        "| 行動 | App | 每天寫 100 字；喝完咖啡後立刻寫幾句筆記 |\n"
    ))
    plan, = build_single_report_plan(path, tmp_path)
    lines = plan.content.split("```")[1].strip().splitlines()
    # Measured in Discord on desktop and Android, relative to one Latin character.
    for ratio in (5 / 3, 1.57):
        def width(text):
            return sum(ratio if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)

        assert max(map(width, lines)) <= 34.5
        positions = [[width(line[:m.start()]) for m in re.finditer(r"\|", line)] for line in lines]
        for column in zip(*filter(None, positions)):
            assert max(column) - min(column) <= 1


def test_grid_wraps_compound_names_at_hyphens_instead_of_mid_word(tmp_path):
    path = tmp_path / "reports" / "Website_2026_12_30" / "patterns.md"
    _write(path, (
        "# Patterns\n\n## 📊 一張表看懂\n| 模式 | 怎麼運作 | 什麼時候用 |\n|---|---|---|\n"
        "| Orchestrator-workers | 主要的 LLM 拆解任務並分派出去 | 事先無法預測需要哪些子任務 |\n"
        "| Evaluator-optimizer | 一個 LLM 產生，另一個評估，反覆修改 | 標準明確，而且修改後真的會變好 |\n"
        "| 2026-12-30 | 記錄日期 | 日期不能拆開 |\n"
    ))
    plan, = build_single_report_plan(path, tmp_path)
    grid = plan.content.split("```")[1]
    pieces = {word for word in re.findall(r"[!-{}~]+", grid) if word.strip("-")}
    assert pieces == {"Orchestrator-", "workers", "Evaluator-", "optimizer", "LLM", "2026-12-30"}


def test_heading_moves_with_a_table_that_needs_its_own_message(tmp_path):
    path = tmp_path / "reports" / "Website_2026_12_30" / "heading.md"
    rows = "".join(f"| 項目{i} | {'說明' * 40} |\n" for i in range(5))
    _write(path, "# Heading\n\n## 🎯 30 秒理解\n\nShort\n\n## 💡 核心重點\n\n" + "前言" * 600 +
           f"\n\n### 四個法則\n\n| 法則 | 做法 |\n|---|---|\n{rows}")
    plans = build_single_report_plan(path, tmp_path)
    assert plans[0].thread_name and "### 四個法則" not in plans[0].content
    assert plans[1].content.startswith("### 四個法則\n```\n法則")


def test_long_grid_repeats_header_and_keeps_rows_and_fences_intact(tmp_path):
    path = tmp_path / "reports" / "Website_2026_12_30" / "results.md"
    rows = [f"| 試驗{i} | {i} ms |" for i in range(300)]
    _write(path, "# Results\n\n## 📊 一張表看懂\n| ID | Time |\n|---|---|\n" + "\n".join(rows))
    plans = build_single_report_plan(path, tmp_path)
    assert len(plans) > 1
    results = []
    for plan in plans:
        assert not plan.embeds and plan.content.count("```") == 2
        header, rule, *body = plan.content.split("```")[1].strip().splitlines()
        assert "".join(header.split()) == "ID|Time" and set(rule) == {"-"}
        results.extend(line.split("|")[0].strip() for line in body)
    assert results == [f"試驗{i}" for i in range(300)]
