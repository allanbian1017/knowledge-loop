# Daily Distiller — Output Template (v3.0 — Comprehension-First Synthesis)

Defines the output path, filename convention, and v3.0 Knowledge Distillation structure for `content-summary` v6.x.

---

## File Output Rules

- **Directory**: `$DATA_REPO/reports/distillations/`
- **Filename format**: `Knowledge_Distillation_YYYY_MM_DD.md` (use today's local date)
- Re-running on the same day overwrites the existing file

---

## Comprehension & Quality Rules

- **Priority Order**: `Semantic clarity > Causal completeness > Source fidelity and information value > Information density > Brevity`.
- **Context Before Terminology**: Explain mechanisms in plain language before introducing technical terms; avoid slogan compression and obscuring shorthand metaphors (`鎖死終點`, `逐日燒減`, `精準盯死`, etc.).
- **Source-Adaptive Synthesis**: Group genuine cross-source themes (2–4 Pillars max; never 1:1 per report); do not force news or policy items into a problem-solution mold.
- **Honest Adoption Rollup**: Surface `## ⚡ 今日高優先採用機會` only when today's reports produced genuine `ADOPT_NOW` or `EXPERIMENT` proposals; otherwise omit or state concisely that today's batch is awareness/reference only.
- **Non-Redundant Deep Dive**: `## 🔍 主題深入解構` must add new cross-source tensions, mechanisms, or architectural trade-offs rather than restating `## 💡 今日核心重點`. Omit `## 📊 跨來源主題速覽` if it adds no comparison value — never emit an empty section.

---

## Markdown Template

```markdown
# Knowledge Distillation: [直白具體的今日主題標題] (YYYY-MM-DD)

## 🎯 今日脈絡總覽

[使用 2–4 句完整自然語意，交代今日多篇來源共同指向的核心變化、背景脈絡與為什麼值得注意。不壓縮成口號，不強行把無關主題硬湊成單一結論。]

<!-- 選填區塊：僅在今日來源報告確實產出 ADOPT_NOW 或 EXPERIMENT 採用機會時保留；若今日皆為 SAVE_FOR_LATER / AWARENESS_ONLY / SKIP，可用 1 句誠實說明今日無須立即採取行動，切勿虛構「本週唯一行動」或口述／筆記作業。 -->
## ⚡ 今日高優先採用機會

- **[採用決策：ADOPT_NOW / EXPERIMENT]** [具體方向] → **應用位置**：[系統／流程] · **驗證／Go-No-Go**：[具體判斷標準]（來源：[報告標題]）

## 💡 今日核心重點

### [跨來源核心主題 1：使用完整且具體的句子]

[以自然段落交代跨來源共同指出的背景、核心觀念與機制（先白話解釋再提專有名詞），以及為什麼這組關聯值得注意，並標明各自對應的來源脈絡。]

### [跨來源核心主題 2：使用完整且具體的句子]

[以自然段落說明第二組跨來源洞見與影響。]

<!-- 選填區塊：僅在比較 2–4 個主題支柱的維度能明顯降低理解成本時保留；否則直接省略整個標題，禁止輸出空白區塊。 -->
## 📊 跨來源主題速覽

| 主題支柱 | 共同面對的情境或變化 | 跨來源核心共識／解法方向 | 對應來源 |
|---|---|---|---|
| [支柱 1] | [具體情境或變化] | [具體觀點或做法] | [來源簡稱] |
| [支柱 2] | [具體情境或變化] | [具體觀點或做法] | [來源簡稱] |

<!-- 選填區塊：針對「今日核心重點」尚未展開的深層機制、來源間的分歧張力或落地取捨進行進階討論；禁止機械式重複上方每一點。 -->
## 🔍 主題深入解構

### [進階問題、系統交互作用或來源間的觀點張力 1]

[說明此節補充了哪一層新的系統理解、實作邊界或跨來源權衡。]

## ⚖️ 證據邊界與來源清單

- **跨來源證據限制**：[標註今日來源中屬於語音轉錄缺圖表、未經獨立驗證之基準數據、或僅為新聞快訊的邊界。]
- **今日合成來源**：
  <!-- v6.3 直接引用開頭的相關性分數與行動答案。舊報告依評分與實際下一步判斷。個人行動不列入高優先採用機會。 -->
  - [Report Title 1](../<SourceType>_YYYY_MM_DD/<filename>.md)（相關性：`[N / 5]` · 行動：`[要／不用]`）
  - [Report Title 2](../<SourceType>_YYYY_MM_DD/<filename>.md)（相關性：`[N / 5]` · 行動：`[要／不用]`）
```
