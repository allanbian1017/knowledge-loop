#!/usr/bin/env python3
"""Deterministic structural validator for v6.x Information Radar & Knowledge Adoption Intelligence reports.

Reads two shapes of `🎯 30 秒理解`: the three reader answers (v6.3+), and the separate metadata lines of
v6.0–v6.2 reports, which stay valid.

Checks 100% objective structural invariants (zero LLM tokens, zero prose/metaphor regexes):
- Presence and canonical order of Section 8 headings matching the report's Value Tier
- Zero empty sections (especially `📊 一張表看懂` and `🔍 深入解構`)
- v6.3+: tables with at most 3 columns and 20 Chinese characters per cell
- v6.3+: a score, a yes/no action, and a save verdict in the three answers, each backed by the matching section
- v6.0–v6.2: `⚡ Adoption Intelligence` present whenever `建議處理` recommends adopting or testing something
- Valid `相關性評分` (1–5 / 5), `建議處理`, `採用決策`, and `是否值得收藏原文` enums
- Presence of all 8 adoption fields on `ADOPT_NOW` / `EXPERIMENT` opportunity blocks
- Valid source URL and zero leftover template placeholders
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

CANONICAL_SECTIONS: list[tuple[str, str]] = [
    ("summary_30s", "🎯 30 秒理解"),
    ("core_insights", "💡 核心重點"),
    ("table", "📊 一張表看懂"),
    ("deep_dive", "🔍 深入解構"),
    ("personal_relevance", "🧭 對我的意義"),
    ("adoption", "⚡ Adoption Intelligence"),
    ("kb", "📚 知識庫收藏建議"),
    ("evidence", "⚖️ 證據邊界與來源資訊"),
]

VALID_RECOMMENDED_ACTIONS = frozenset({"立即採用", "小規模驗證", "收藏原文", "知道即可", "略過"})
# `知道即可` judges system changes only; a report that also has a personal action may say so.
SCOPED_RECOMMENDED_ACTIONS = {"知道即可（僅指系統改動）": "知道即可"}
ACTIONS_REQUIRING_ADOPTION = frozenset({"立即採用", "小規模驗證"})
VALID_ADOPTION_DECISIONS = frozenset({"ADOPT_NOW", "EXPERIMENT", "SAVE_FOR_LATER", "AWARENESS_ONLY", "SKIP"})
VALID_KB_VERDICTS = frozenset({"值得收藏", "有條件收藏", "不需要收藏"})

REQUIRED_ADOPTION_FIELDS = (
    "可採用的觀念",
    "應用位置",
    "解決的問題",
    "具體做法",
    "預期收益",
    "導入成本與前提",
    "驗證方式",
)

PLACEHOLDER_PATTERNS = (
    "[Original Title]",
    "[1–5 / 5]",
    "[1-5 / 5]",
    "[立即採用 / 小規模驗證",
    "[ADOPT_NOW / EXPERIMENT",
    "[值得收藏 / 有條件收藏",
    "{url}",
    "{timestamp}",
)

_DETAILS_RAW_RE = re.compile(
    r"<details\b[^>]*>\s*<summary\b[^>]*>[\s\S]*?(?:展開原始內容|Raw Content)[\s\S]*?</summary>[\s\S]*?</details>",
    re.IGNORECASE,
)
_HTML_COMMENT_RE = re.compile(r"<!--[\s\S]*?-->")
_URL_RE = re.compile(r"(?:https?://[^\s)>]+|mailto:[^\s)>]+)")
_SCORE_RE = re.compile(r"\*\*相關性評分\*\*\s*[：:]\s*([1-5])\s*/\s*5\b")


# v6.3+: `🎯 30 秒理解` answers the reader's three questions instead of listing separate metadata lines
ANSWER_RELEVANCE = "跟我有關嗎？"
ANSWER_ACTION = "要採取行動嗎？"
ANSWER_SAVE = "要收藏原文嗎？"
_ANSWER_SCORE_RE = re.compile(r"^([1-5])\s*/\s*5(?!\d)")
PERSONAL_ACTION_MARKER = "**可選的小行動"

# v6.5+: wider tables or longer cells are hard to follow on a phone
MAX_TABLE_COLUMNS = 3
MAX_CELL_CJK = 20
_TABLE_RULE_RE = re.compile(r"^\|?[ \t]*:?-+:?[ \t]*(?:\|[ \t]*:?-+:?[ \t]*)+\|?$|^\|[ \t]*:?-+:?[ \t]*\|$")
# Links, code, Latin names and numbers are not counted: shortening them can change the meaning.
_UNCOUNTED_RE = re.compile(r"`[^`]*`|\[[^\]]*\]\([^)]*\)")
_CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")


def _strip_ignored_blocks(raw: str) -> str:
    cleaned = _DETAILS_RAW_RE.sub("", raw)
    return _HTML_COMMENT_RE.sub("", cleaned)


def _extract_sections(text: str) -> list[tuple[str, str, int]]:
    """Return ordered list of (heading_text, body_text, line_number) for top-level `## ` sections."""
    sections: list[tuple[str, str, int]] = []
    current_heading: str | None = None
    current_line = 0
    current_body: list[str] = []

    for lineno, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if stripped.startswith("## "):
            if current_heading is not None:
                sections.append((current_heading, "\n".join(current_body).strip(), current_line))
            current_heading = stripped[3:].strip()
            current_line = lineno
            current_body = []
        elif current_heading is not None:
            current_body.append(line)

    if current_heading is not None:
        sections.append((current_heading, "\n".join(current_body).strip(), current_line))
    return sections


def _extract_field_value(text: str, field_name: str) -> str:
    pattern = re.compile(rf"\*\*{re.escape(field_name)}\s*[：:]?\*\*\s*[：:]?\s*(.+)")
    match = pattern.search(text)
    if match:
        return match.group(1).strip()
    alt = re.compile(rf"\*\*{re.escape(field_name)}[：:]\*\*\s*(.+)")
    match2 = alt.search(text)
    if match2:
        return match2.group(1).strip()
    return ""


def _canonical_key(heading: str) -> str | None:
    for key, prefix in CANONICAL_SECTIONS:
        if heading.startswith(prefix):
            return key
    return None


def _uses_reader_answers(s30_body: str) -> bool:
    return f"**{ANSWER_RELEVANCE}**" in s30_body and "**相關性評分**" not in s30_body


def _validate_tables(text: str, *, label: str) -> list[str]:
    """Check table width and cell length, ignoring fenced examples."""
    errors: list[str] = []
    lines = text.splitlines()
    fence = ""
    in_table = False
    for lineno, raw in enumerate(lines, start=1):
        line = raw.strip()
        marker = re.match(r"`{3,}|~{3,}", line)
        if marker and (not fence or line.startswith(fence)):
            fence = "" if fence else marker[0]
            in_table = False
            continue
        if fence or "|" not in line:
            in_table = False
            continue
        starts_table = lineno < len(lines) and _TABLE_RULE_RE.match(lines[lineno].strip())
        if not in_table and not starts_table:
            continue
        if _TABLE_RULE_RE.match(line):
            continue
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.removeprefix("|").removesuffix("|"))]
        if not in_table and len(cells) > MAX_TABLE_COLUMNS:
            errors.append(f"{label}: table at line {lineno} has {len(cells)} columns; use at most {MAX_TABLE_COLUMNS}")
        in_table = True
        for cell in cells:
            count = len(_CJK_RE.findall(_UNCOUNTED_RE.sub("", cell)))
            if count > MAX_CELL_CJK:
                errors.append(
                    f"{label}: table cell at line {lineno} has {count} Chinese characters (limit {MAX_CELL_CJK}); "
                    f"move the explanation to prose instead of compressing it: '{cell[:24]}…'"
                )
    return errors


def _validate_reader_answers(section_map: dict[str, tuple[str, str, int]], *, label: str) -> list[str]:
    """Check the v6.3+ answers and that each one agrees with the sections below it."""
    errors: list[str] = []
    s30_body = section_map["summary_30s"][1]

    for key in ("summary_30s", "kb", "evidence"):
        if key not in section_map:
            continue
        heading, body, _ = section_map[key]
        if key in ("summary_30s", "kb") and re.search(
            r"(?m)^[ \t]*\|?[ \t]*:?-+:?[ \t]*\|[ \t]*:?-+:?[ \t]*(?:\||$)", body
        ):
            errors.append(f"{label}: '## {heading}' must use fixed fields instead of a table")
        if key == "evidence" and not re.match(r"^-\s+\*\*來源\*\*[：:][ \t]*\S", body):
            errors.append(f"{label}: '## {heading}' must start with a '- **來源**：' bullet")

    prose = [
        ln
        for ln in s30_body.splitlines()
        if ln.strip() and not ln.strip().startswith(("- **", "* **", "🔗"))
    ]
    if not prose:
        errors.append(f"{label}: '## 🎯 30 秒理解' has no prose explanation")

    score_match = _ANSWER_SCORE_RE.match(_extract_field_value(s30_body, ANSWER_RELEVANCE))
    if not score_match:
        errors.append(f"{label}: '**{ANSWER_RELEVANCE}**' must start with a score ('1–5 / 5')")
    is_skip_card = bool(score_match) and int(score_match.group(1)) <= 2

    action = _extract_field_value(s30_body, ANSWER_ACTION)
    if not action.startswith(("要", "不用")):
        errors.append(f"{label}: '**{ANSWER_ACTION}**' must start with '要' or '不用'")
    save = _extract_field_value(s30_body, ANSWER_SAVE)
    if not save.startswith(("值得", "有條件", "不用")):
        errors.append(f"{label}: '**{ANSWER_SAVE}**' must start with '值得', '有條件', or '不用'")

    adopt_body = section_map["adoption"][1] if "adoption" in section_map else ""
    adoptions = re.findall(r"\*\*採用決策\*\*\s*[：:]\s*(?:ADOPT_NOW|EXPERIMENT)\b", adopt_body)
    relevance_body = section_map["personal_relevance"][1] if "personal_relevance" in section_map else ""
    action_count = len(adoptions) + relevance_body.count(PERSONAL_ACTION_MARKER)
    if action_count > 1:
        errors.append(f"{label}: describe at most one action across 🧭 and ⚡")
    if action.startswith("要") and not action_count:
        errors.append(f"{label}: '**{ANSWER_ACTION}**' says yes but no action is described in 🧭 or ⚡")
    if action.startswith("不用") and action_count:
        errors.append(f"{label}: '**{ANSWER_ACTION}**' says no but an action is described in 🧭 or ⚡")

    if save.startswith("不用") and "kb" in section_map:
        errors.append(f"{label}: '## 📚 知識庫收藏建議' must be omitted when the source is not worth saving")
    if save.startswith(("值得", "有條件")) and "kb" not in section_map:
        errors.append(f"{label}: missing required section '## 📚 知識庫收藏建議' for a source worth saving")
    if is_skip_card:
        if not (action.startswith("不用") and save.startswith("不用")):
            errors.append(f"{label}: skip cards must answer '不用' for both action and saving")
        for key in ("core_insights", "table", "deep_dive", "adoption", "kb"):
            if key in section_map:
                errors.append(f"{label}: skip cards must omit '## {section_map[key][0]}'")
    elif "core_insights" not in section_map:
        errors.append(f"{label}: missing required section '## 💡 核心重點' for non-skip report")
    return errors


def validate_report_text(raw: str, *, label: str = "<string>") -> list[str]:
    """Validate a single v6.x Markdown report and return its structural errors."""
    errors: list[str] = []
    text = _strip_ignored_blocks(raw)

    # 1. Leftover template placeholders
    for placeholder in PLACEHOLDER_PATTERNS:
        if placeholder in text:
            errors.append(f"{label}: contains unfilled template placeholder '{placeholder}'")

    # 2. Title & 中文主旨
    title_match = re.search(r"^#\s+(.+)$", text, flags=re.MULTILINE)
    if not title_match or not title_match.group(1).strip():
        errors.append(f"{label}: missing top-level '# Title'")

    zh_subject = _extract_field_value(text, "中文主旨")
    if not zh_subject:
        errors.append(f"{label}: missing or empty '**中文主旨**'")

    # 3. Parse top-level `## ` sections
    sections = _extract_sections(text)
    section_map: dict[str, tuple[str, str, int]] = {}
    seen_canonical_indices: list[tuple[int, str]] = []
    canonical_order = {key: idx for idx, (key, _) in enumerate(CANONICAL_SECTIONS)}

    for heading, body, lineno in sections:
        key = _canonical_key(heading)
        if key is None:
            continue
        if key in section_map:
            errors.append(f"{label}: duplicate section '## {heading}' at line {lineno}")
            continue
        section_map[key] = (heading, body, lineno)
        seen_canonical_indices.append((canonical_order[key], heading))

        # No empty section is ever allowed (especially `📊 一張表看懂` and `🔍 深入解構`)
        if not body.strip():
            errors.append(f"{label}: empty section '## {heading}' at line {lineno}")

    # 4. Canonical heading order
    for prev, curr in zip(seen_canonical_indices, seen_canonical_indices[1:]):
        if curr[0] < prev[0]:
            errors.append(
                f"{label}: out-of-order section '## {curr[1]}' appears after '## {prev[1]}'"
            )

    # 5. Always-required sections (all Value Tiers)
    for req_key in ("summary_30s", "personal_relevance", "evidence"):
        if req_key not in section_map:
            prefix = dict(CANONICAL_SECTIONS)[req_key]
            errors.append(f"{label}: missing required section '## {prefix}'")

    # 6. Validate `🎯 30 秒理解` metadata & determine Value Tier
    score_val: int | None = None
    recommended_action = ""
    reader_answers = "summary_30s" in section_map and _uses_reader_answers(section_map["summary_30s"][1])
    if reader_answers:
        errors.extend(_validate_reader_answers(section_map, label=label))
        errors.extend(_validate_tables(text, label=label))
    elif "summary_30s" in section_map:
        _, s30_body, _ = section_map["summary_30s"]

        prose_lines = [
            ln.strip()
            for ln in s30_body.splitlines()
            if ln.strip()
            and not ln.strip().startswith(
                ("**相關性評分**", "**評分理由**", "**建議處理**", "**⚡ 建議下一步**", "🔗")
            )
        ]
        if not prose_lines:
            errors.append(f"{label}: '## 🎯 30 秒理解' has no prose explanation above metadata")

        score_match = _SCORE_RE.search(s30_body)
        if not score_match:
            errors.append(f"{label}: missing or invalid '**相關性評分**' (expected '1–5 / 5')")
        else:
            score_val = int(score_match.group(1))

        if not _extract_field_value(s30_body, "評分理由"):
            errors.append(f"{label}: missing or empty '**評分理由**'")

        recommended_action = _extract_field_value(s30_body, "建議處理")
        recommended_action = SCOPED_RECOMMENDED_ACTIONS.get(recommended_action, recommended_action)
        if recommended_action not in VALID_RECOMMENDED_ACTIONS:
            errors.append(
                f"{label}: invalid '**建議處理**' ('{recommended_action}'); "
                f"expected one of {sorted(VALID_RECOMMENDED_ACTIONS)}"
            )

    # Valid URL in `🎯 30 秒理解` or `⚖️ 證據邊界與來源資訊`
    if "summary_30s" in section_map:
        url_search_scope = section_map["summary_30s"][1]
        if "evidence" in section_map:
            url_search_scope += "\n" + section_map["evidence"][1]
        if not _URL_RE.search(url_search_scope):
            errors.append(f"{label}: missing valid source URL (http://, https://, or mailto:)")

    # 7. Value-tier conditional requirements (Compact 3/5 and Full 4–5/5 require `💡 核心重點` and `📚 知識庫收藏建議`)
    is_skip_card = (score_val is not None and score_val <= 2) or recommended_action == "略過"
    if not is_skip_card and not reader_answers:
        if "core_insights" not in section_map:
            errors.append(f"{label}: missing required section '## 💡 核心重點' for non-skip report")
        if "kb" not in section_map:
            errors.append(f"{label}: missing required section '## 📚 知識庫收藏建議' for non-skip report")

    # `⚡ Adoption Intelligence` is optional unless the report recommends adopting or testing something
    if recommended_action in ACTIONS_REQUIRING_ADOPTION and "adoption" not in section_map:
        errors.append(
            f"{label}: missing required section '## ⚡ Adoption Intelligence' for '**建議處理**：{recommended_action}'"
        )

    # 8. Validate `📚 知識庫收藏建議` enum when present
    if "kb" in section_map and not reader_answers:
        _, kb_body, _ = section_map["kb"]
        kb_verdict = _extract_field_value(kb_body, "是否值得收藏原文")
        if kb_verdict not in VALID_KB_VERDICTS:
            errors.append(
                f"{label}: invalid '**是否值得收藏原文**' ('{kb_verdict}'); "
                f"expected one of {sorted(VALID_KB_VERDICTS)}"
            )

    # 9. Validate `⚡ Adoption Intelligence` verdicts and required 8 fields on ADOPT_NOW / EXPERIMENT
    if "adoption" in section_map:
        _, adopt_body, _ = section_map["adoption"]
        decision_matches = re.findall(r"\*\*採用決策\*\*\s*[：:]\s*([A-Z_]+)", adopt_body)
        for dec in decision_matches:
            if dec not in VALID_ADOPTION_DECISIONS:
                errors.append(
                    f"{label}: invalid '**採用決策**' ('{dec}'); "
                    f"expected one of {sorted(VALID_ADOPTION_DECISIONS)}"
                )

        # Split by `### ` opportunity blocks and check 8 fields for ADOPT_NOW / EXPERIMENT
        blocks = re.split(r"^###\s+", adopt_body, flags=re.MULTILINE)
        for blk in blocks[1:]:
            blk_title = blk.splitlines()[0].strip() if blk.splitlines() else "<untitled>"
            dec_match = re.search(r"\*\*採用決策\*\*\s*[：:]\s*([A-Z_]+)", blk)
            if not dec_match:
                errors.append(f"{label}: adoption block '### {blk_title}' missing '**採用決策**'")
                continue
            dec = dec_match.group(1)
            if dec in {"ADOPT_NOW", "EXPERIMENT"}:
                for field_name in REQUIRED_ADOPTION_FIELDS:
                    field_re = re.compile(rf"\*\*{re.escape(field_name)}[：:]?\*\*")
                    if not field_re.search(blk):
                        errors.append(
                            f"{label}: adoption block '### {blk_title}' ({dec}) missing field '**{field_name}**'"
                        )

    return errors


def validate_report_file(path: Path) -> list[str]:
    if not path.is_file():
        return [f"{path}: file not found"]
    return validate_report_text(path.read_text(encoding="utf-8"), label=str(path))


def _collect_markdown_targets(paths: list[str]) -> list[Path]:
    targets: list[Path] = []
    for raw_p in paths:
        p = Path(raw_p)
        if p.is_dir():
            for md in sorted(p.rglob("*.md")):
                if "distillations" in md.parts:
                    continue
                targets.append(md)
        else:
            targets.append(p)
    return targets


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Deterministic structural validator for v6.x Information Radar reports."
    )
    parser.add_argument("paths", nargs="+", help="Markdown report file(s) or directory(ies) to validate.")
    parser.add_argument(
        "--warn-only",
        action="store_true",
        help="Print structural warnings but exit 0 (fail-soft mode for daily-workflow Step 4).",
    )
    args = parser.parse_args(argv)

    targets = _collect_markdown_targets(args.paths)
    if not targets:
        print("No Markdown reports found to validate.")
        return 0

    all_errors: list[str] = []
    for md_path in targets:
        errs = validate_report_file(md_path)
        if errs:
            all_errors.extend(errs)
            for err in errs:
                print(f"❌ {err}")
        else:
            print(f"✅ {md_path}")

    if all_errors:
        print(f"\nFound {len(all_errors)} structural issue(s) across {len(targets)} report(s).")
        return 0 if args.warn_only else 1

    print(f"\nAll {len(targets)} report(s) passed structural validation.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
