---
name: daily-distiller
description: Reviews today's reports in $DATA_REPO/reports/ and generates a synthesized Knowledge Distillation document in $DATA_REPO/reports/distillations/. Use this skill whenever the user asks to "summarize today's reports", "distill today's knowledge", "run daily distillation", or "update the knowledge distillation document". It ensures technical insights about AI Agents and Context Engineering are preserved and systematized.
---

# Daily Distiller (v3.0 — Comprehension-First Cross-Source Synthesis)

Synthesizes today's intelligence reports into a comprehension-first **Knowledge Distillation** document aligned with `content-summary` v6.0 — building a coherent cross-source narrative, surfacing only genuine verified adoption opportunities, and preserving source fidelity without slogan compression or forced problem-solution framing.

## Workflow

### Step 1: Discover Today's Reports
Find all `.md` files created today in `$DATA_REPO/reports/`, **excluding** `$DATA_REPO/reports/distillations/`. Use today's local date.

```bash
find "$DATA_REPO/reports" -not -path "$DATA_REPO/reports/distillations/*" -type f -name "*.md" -newermt "YYYY-MM-DD" ! -newermt "YYYY-MM-DD+1"
```

If no reports are found, notify the user and stop.

### Step 2: Read All Reports
Read every report file in full (skipping verbatim raw transcripts unless needed to verify a claim). Note:
- **Source / Author & Relevance Score**: Prioritize `4–5 / 5` sources; mention `3 / 5` awareness items only if they connect to a cross-cutting trend; exclude `1–2 / 5` skip cards from thematic pillars.
- **Cross-cutting themes**: Group patterns appearing across multiple sources into 2–4 conceptual Pillars (never 1:1 per report).
- **Verified Adoption Opportunities**: Collect any `ADOPT_NOW` or `EXPERIMENT` proposals surfaced in individual reports.

### Step 3: Load the Output Template
Read `assets/output_template.md` — it defines the file path, v3.0 structure, and comprehension-first formatting rules.

### Step 4: Synthesize (Comprehension First, Non-Redundant Progressive Disclosure)
Check `$DATA_REPO/data/lang_preferences.md` for `Preferred Report Language` (defaulting to **English** if not configured) and follow the language rules in `../content-summary/references/summarise.md` (`Semantic clarity > Causal completeness > Source fidelity > Information density > Brevity`, context before terminology, zero obscuring shorthand metaphors):

1. **`## 🎯 今日脈絡總覽`**: Write 2–4 complete sentences synthesizing the day's overarching themes, why they connect, and what changed.
2. **`## ⚡ 今日高優先採用機會`** *(optional)*: Aggregate **only** verified `ADOPT_NOW` or `EXPERIMENT` opportunities from today's reports (with target system and validation/Go-No-Go criterion). If none exist, state concisely that today's batch is awareness/reference only — never invent a filler weekly action.
3. **`## 💡 今日核心重點`** (`2–4` cross-source conceptual pillars): Use complete, specific `### [完整句子]` headings and natural paragraphs explaining the shared pattern, why it matters, and which sources corroborate or tension against each other.
4. **`## 📊 跨來源主題速覽`** *(optional)*: Include a compact table only when comparing 2–4 pillars side-by-side genuinely clarifies relationships; never emit an empty section.
5. **`## 🔍 主題深入解構`** *(optional)*: Organize by genuinely deeper cross-source mechanisms, trade-offs, or tensions not already explained in `💡 今日核心重點` (never 1-to-1 repetition).
6. **`## ⚖️ 證據邊界與來源清單`**: Preserve cross-source evidence caveats (e.g., audio-only transcripts, unverified benchmarks) and list today's source reports.

### Step 5: Save Output
Save to:
```
$DATA_REPO/reports/distillations/Knowledge_Distillation_YYYY_MM_DD.md
```
Use today's local date in the filename.

---

## Principles
- **System over Model**: Prioritize insights that improve the workflow system, architecture, and verification loops.
- **Source Fidelity**: Never attribute claims to the wrong source or invent missing cross-source statistics.
- **Restraint over Noise**: Do not force unrelated daily articles into fake shared themes or manufacture weekly tasks.
