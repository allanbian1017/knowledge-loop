# Daily Distiller — Output Template (Answer-First Pyramid)

Defines the output path, filename convention, and Answer-First Pyramid structure for Knowledge Distillation reports.

---

## File Output Rules

- **Directory**: `$DATA_REPO/reports/distillations/`
- **Filename format**: `Knowledge_Distillation_YYYY_MM_DD.md` (use today's local date)
- Re-running on the same day overwrites the existing file

---

## Cognitive-Load & Quality Rules

- **Answer First (3-Second Top Block)**: Line 1 after `# Title` MUST be a standalone `**🎯 今日一句話結論**` line (no `>` blockquote, so Markdown/Discord viewers do not gray it out) in plain everyday language (≤45 chars), followed immediately by a `- **⚡ 本週唯一行動**：` bullet with explicit minutes.
- **Problem-First Core Skim (`💡 今日核心重點`)**: Keep to **3–4 numbered items** (`≤5` cap). Each item leads with an **observable problem headline**, followed immediately by `- **卡在哪**：` (**zero solution jargon**, stating what breaks in practice) paired with `- **怎麼解**：` (cross-source engineering direction).
- **Problem-Anchored Cross-Source Table (`📊 跨來源主題速覽`)**: Keep to 2–4 rows (`≤25 chars/cell`), always placing the observable pain (`你實際會撞上的痛點`) before the core solution intuition.
- **Per-Pillar Accordions (`<details>`)**: Group insights across multiple sources (never 1:1 per report). Put each Pillar in its own `<details>` block (`2–4 max`), containing **`🔍 失敗現場還原`** (jargon-free observable failure pattern), **`⚙️ 關鍵機制與證據`**, and **`⚖️ 系統串聯與代價`**, with blank lines after `</summary>` and before `</details>`.

---

## Markdown Template

```markdown
# Knowledge Distillation: [直白具體的主題標題] (YYYY-MM-DD)

**🎯 今日一句話結論**：[≤45 字白話點破今日跨來源最核心的工程結論，零術語堆疊；禁止使用 `>` 引言區塊]

- **⚡ 本週唯一行動**：[1 個具體可動手的行動 + 明確分鐘數]

## 💡 今日核心重點

1. **[可觀察到的跨來源卡關現象 1，零解法術語]**（[支柱主題]）
   - **卡在哪**：[1–2 句白話說明實際會撞上什麼問題與損失，嚴禁提早塞入解法專有名詞]
   - **怎麼解**：[1–2 句整合跨來源的工程解法與取捨]

2. **[可觀察到的跨來源卡關現象 2，零解法術語]**（[支柱主題]）
   - **卡在哪**：[1–2 句具體痛點，零解法術語]
   - **怎麼解**：[1–2 句跨來源解法與取捨]

3. **[可觀察到的跨來源卡關現象 3，零解法術語]**（[支柱主題]）
   - **卡在哪**：[1–2 句具體痛點，零解法術語]
   - **怎麼解**：[1–2 句跨來源解法與取捨]

## 📊 跨來源主題速覽
| 主題支柱 | 你實際會撞上的痛點 | 核心解法直覺 | 對應來源 |
|---|---|---|---|
| **1. [支柱名稱]** | [≤25 字具體痛點] | [≤25 字白話解法] | [簡短來源名] |
| **2. [支柱名稱]** | [≤25 字具體痛點] | [≤25 字白話解法] | [簡短來源名] |

---

## 🔍 主題深入解構（點擊展開細節）

<details>
<summary><b>1. [支柱 1 白話名稱]</b> — [≤30 字一句話結論]</summary>

- **🔍 失敗現場還原**：`1. [常見做法]` → `2. [實際卡住／爆掉的環節]` → `3. [真實代價]`（零解法專有名詞）
- **⚙️ 關鍵機制與證據**：[1–3 條精簡重點整合跨報告機制與數據；首次出現之術語當場括號補 ≤10 字類比]
- **⚖️ 系統串聯與代價**：[1–2 句說明此支柱如何與其他支柱協作，以及落地邊界]

</details>

<details>
<summary><b>2. [支柱 2 白話名稱]</b> — [≤30 字一句話結論]</summary>

- **🔍 失敗現場還原**：`1. [常見做法]` → `2. [實際卡住／爆掉的環節]` → `3. [真實代價]`
- **⚙️ 關鍵機制與證據**：[1–3 條精簡重點整合跨報告機制與數據]
- **⚖️ 系統串聯與代價**：[1–2 句說明此支柱如何與其他支柱協作與代價]

</details>

<details>
<summary>📚 <b>今日合成來源清單</b>（Sources）</summary>

- [Report Filename 1](../<SourceType>_YYYY_MM_DD/<filename>.md)

</details>
```
