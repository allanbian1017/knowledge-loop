from pathlib import Path

from scripts.validate_report import main, validate_report_text


VALID_FULL_V6 = """# Sample Technical Talk

**中文主旨**：說明如何搭配靜態規則與一次性遷移指南提升 AI 重構品質。

## 🎯 30 秒理解

講者分享在大型專案使用 AI 遷移程式碼的經驗。單靠指南常漏改，單靠規則易走捷徑，兩者搭配才能兼顧完成度與品質。

**相關性評分**：4 / 5

**評分理由**：永久與暫時指南分離可直接套用於既有工作流維護。

**建議處理**：小規模驗證

**⚡ 建議下一步**：建立結構驗證腳本並在 16 篇既有樣本試跑。

🔗 [原文連結](https://example.com/talk)

## 💡 核心重點

### 單靠指南容易改不完，單靠規則會逼 AI 走捷徑

先建立不允許新增舊寫法的檢查規則，再配合暫時性遷移指南引導正確改法。

## 📊 一張表看懂

| 配置 | 完成度 | 捷徑風險 |
|---|---|---|
| 僅指南 | 中等 | 低 |
| 指南＋規則 | 高 | 低 |

## 🔍 深入解構

### 為什麼遷移中段線上錯誤率反而升高？

因為原本被隱藏的失敗條件在遷移後被迫顯式拋出。

## 🧭 對我的意義（Personal Relevance）

- 已驗證實務關聯：對應 `knowledge-loop` 的報告品質驗證缺口。

## ⚡ Adoption Intelligence｜如何採用

### 加入確定性報告結構檢查腳本

**採用決策**：EXPERIMENT

**可採用的觀念：**
把結構檢查從自然語言提示詞抽離為確定性腳本。

**應用位置：**
`knowledge-loop` 的 `daily-workflow` Step 4。

**解決的問題：**
避免空白區塊與欄位缺漏流入 Discord。

**具體做法：**
新增 `scripts/validate_report.py` 並以 fail-soft 模式執行。

**預期收益：**
零額外 Token 成本即時攔截結構缺漏。

**導入成本與前提：**
需先鎖定 v6 結構契約，估計開發 1–2 小時。

**驗證方式：**
對 16 篇樣本執行；合法報告 0 誤報且空區塊 100% 攔截 → Go，否則 No-Go。

## 📚 知識庫收藏建議

**是否值得收藏原文：** 值得收藏

**收藏理由：**
具長期可複用價值的 Agent 治理模式。

**原文值得深入的部分：**
11:53 的實測圖表。

**建議檢索標籤：**
`#ai-agent` `#static-analysis`

## ⚖️ 證據邊界與來源資訊

- 來源：Example Conference · https://example.com/talk
- 限制：語音轉錄未包含投影片精確百分比。

<details>
<summary>📄 <b>展開原始內容</b>（Raw Content — 僅 YouTube / Threads）</summary>

## Transcript Heading That Should Be Ignored
[Original Title] raw transcript text is ignored by validator.

</details>
"""

VALID_COMPACT_NEWS = """# State AI Oversight Bill Proposed

**中文主旨**：某州提出針對大型 AI 實驗室的新監管法案草案。

## 🎯 30 秒理解

該法案要求大型 AI 實驗室在發布前沿模型前提交安全評估紀錄。目前仍在委員會審議階段，實質影響尚未定案。

**相關性評分**：3 / 5

**評分理由**：與 AI 產業趨勢相關，但目前對個人系統無直接實作需求。

**建議處理**：知道即可

🔗 [原文連結](https://example.com/news)

## 💡 核心重點

### 法案鎖定前沿模型發布前的安全審查義務

目前確認的是草案條文範圍，尚未確定最終是否會經修訂通過。

## 🧭 對我的意義（Personal Relevance）

- 主題層面關聯：追蹤 AI 監管方向，對目前個人工作流無立即改動需求。

## ⚡ Adoption Intelligence｜如何採用

**採用決策**：AWARENESS_ONLY — 屬於產業法規動態，目前無需調整既有系統。

## 📚 知識庫收藏建議

**是否值得收藏原文：** 不需要收藏

**收藏理由：**
屬短期政策進度，待正式立法後再參考定案條文即可。

**原文值得深入的部分：**
無須額外深入。

**建議檢索標籤：**
`#ai-policy` `#news`

## ⚖️ 證據邊界與來源資訊

- 來源：Example Tech News · https://example.com/news
"""

VALID_SKIP_CARD = """# Generic Vendor Webinar Invite

**中文主旨**：廠商商業研討會報名通知。

## 🎯 30 秒理解

此信件僅為商業活動報名宣傳，未提供技術內容或實證資料。

**相關性評分**：1 / 5

**評分理由**：純促銷信件，與既有專案及目標無關。

**建議處理**：略過

🔗 [原文連結](https://example.com/webinar)

## 🧭 對我的意義（Personal Relevance）

- 無關。

## ⚡ Adoption Intelligence｜如何採用

**採用決策**：SKIP — 純商業行銷信件，無採用價值。

## ⚖️ 證據邊界與來源資訊

- 來源：Vendor Newsletter · https://example.com/webinar
"""


def test_valid_full_compact_and_skip_reports_pass():
    assert validate_report_text(VALID_FULL_V6, label="full.md") == []
    assert validate_report_text(VALID_COMPACT_NEWS, label="compact.md") == []
    assert validate_report_text(VALID_SKIP_CARD, label="skip.md") == []


def _without_adoption(report: str) -> str:
    start = report.index("## ⚡ Adoption Intelligence")
    return report[:start] + report[report.index("\n## ", start) + 1 :]


def test_adoption_section_optional_when_nothing_to_adopt():
    assert validate_report_text(_without_adoption(VALID_COMPACT_NEWS), label="compact.md") == []
    assert validate_report_text(_without_adoption(VALID_SKIP_CARD), label="skip.md") == []


def test_adoption_section_required_when_recommending_adoption_or_test():
    for action in ("小規模驗證", "立即採用"):
        report = _without_adoption(VALID_FULL_V6).replace("**建議處理**：小規模驗證", f"**建議處理**：{action}")
        errs = validate_report_text(report, label="full.md")
        assert any("missing required section '## ⚡ Adoption Intelligence'" in e for e in errs)


def test_accepts_only_the_known_scope_note_on_recommended_action():
    scoped = VALID_COMPACT_NEWS.replace("**建議處理**：知道即可", "**建議處理**：知道即可（僅指系統改動）")
    assert validate_report_text(scoped, label="scoped.md") == []
    other = VALID_COMPACT_NEWS.replace("**建議處理**：知道即可", "**建議處理**：知道即可（隨便寫）")
    assert any("invalid '**建議處理**'" in e for e in validate_report_text(other, label="other.md"))


def test_detects_empty_table_and_empty_deep_dive():
    broken = VALID_COMPACT_NEWS.replace(
        "## 🧭 對我的意義",
        "## 📊 一張表看懂\n\n## 🔍 深入解構\n\n## 🧭 對我的意義",
    )
    errs = validate_report_text(broken, label="empty.md")
    assert any("empty section '## 📊 一張表看懂'" in e for e in errs)
    assert any("empty section '## 🔍 深入解構'" in e for e in errs)


def test_detects_missing_adoption_fields_on_experiment():
    broken = VALID_FULL_V6.replace("**驗證方式：**\n對 16 篇樣本執行；合法報告 0 誤報且空區塊 100% 攔截 → Go，否則 No-Go。", "")
    errs = validate_report_text(broken, label="missing_adopt_field.md")
    assert any("missing field '**驗證方式**'" in e for e in errs)


def test_detects_invalid_enums_and_placeholders():
    broken = (
        VALID_COMPACT_NEWS.replace("**相關性評分**：3 / 5", "**相關性評分**：[1–5 / 5]")
        .replace("**建議處理**：知道即可", "**建議處理**：看心情")
        .replace("**是否值得收藏原文：** 不需要收藏", "**是否值得收藏原文：** 也許")
    )
    errs = validate_report_text(broken, label="enums.md")
    assert any("unfilled template placeholder '[1–5 / 5]'" in e for e in errs)
    assert any("invalid '**建議處理**'" in e for e in errs)
    assert any("invalid '**是否值得收藏原文**'" in e for e in errs)


def test_detects_out_of_order_headings():
    swapped = VALID_COMPACT_NEWS.replace(
        "## 🧭 對我的意義（Personal Relevance）\n\n- 主題層面關聯：追蹤 AI 監管方向，對目前個人工作流無立即改動需求。\n\n## ⚡ Adoption Intelligence｜如何採用\n\n**採用決策**：AWARENESS_ONLY — 屬於產業法規動態，目前無需調整既有系統。",
        "## ⚡ Adoption Intelligence｜如何採用\n\n**採用決策**：AWARENESS_ONLY — 屬於產業法規動態，目前無需調整既有系統。\n\n## 🧭 對我的意義（Personal Relevance）\n\n- 主題層面關聯：追蹤 AI 監管方向，對目前個人工作流無立即改動需求。",
    )
    errs = validate_report_text(swapped, label="order.md")
    assert any("out-of-order section" in e for e in errs)


def test_cli_exit_codes_and_warn_only(tmp_path: Path):
    good = tmp_path / "good.md"
    good.write_text(VALID_COMPACT_NEWS, encoding="utf-8")
    bad = tmp_path / "bad.md"
    bad.write_text("# Broken Only\n", encoding="utf-8")

    assert main([str(good)]) == 0
    assert main([str(bad)]) == 1
    assert main(["--warn-only", str(bad)]) == 0
