# AI Analysis & Adoption Suggestion Staging (v6.0)

This reference defines how worker subagents ground personal relevance and stage actionable adoption proposals (`ADOPT_NOW` / `EXPERIMENT`) for `rubric-grader` and `review-suggestions`.

The human-readable `## 🧭 對我的意義（Personal Relevance）` and `## ⚡ Adoption Intelligence｜如何採用` sections live inside the report itself; this staging contract governs **only** what enters the programmatic suggestion review queue (`$DATA_REPO/data/suggestions_pending/`).

## Prerequisites — Read Before Generating

> ⚠️ 進行個人關聯分析與建議篩選前，必須：
> 1. 若 `$DATA_REPO/data/system_context.md` 存在，先讀取既有系統、已實作能力、已知痛點與非目標（檢查 `Last Updated`：若檔案缺失或超過 90 天未更新，於報告 `🧭 對我的意義` 與 `⚖️ 證據邊界` 明確揭露脈絡時效限制，禁止虛構未經證實的系統問題）。
> 2. 讀取 `$DATA_REPO/data/goals.md` 取得長期目標，並明確區分「主題方向關聯」與「已驗證的實務關聯」。
> 3. 若 `$DATA_REPO/data/user_preferences.md` 與 `$DATA_REPO/data/rubric_blocklist.md` 存在，用其校準行動偏好並排除已拒絕或已實作的項目。

---

> The findings and optional personal action in `🧭 對我的意義` (`summarise.md` Section 9.1), including any draft text, are report-only. The action is not an adoption verdict and never enters the staging queue, even when the report has no `ADOPT_NOW` / `EXPERIMENT` item.

---

## Two-Axis Staging Contract: Adoption Verdict × Action Archetype

### Axis 1: Adoption Verdict (Queue Eligibility Gate)

Only **`ADOPT_NOW`** and **`EXPERIMENT`** opportunities are eligible to be staged as suggestion JSON files:

| Adoption Verdict | Staged to Pending Queue? | Behavior |
|---|---|---|
| `ADOPT_NOW` | **Yes** | Verified need + identifiable target system + prerequisites satisfied → stage 1 JSON for `rubric-grader`. |
| `EXPERIMENT` | **Yes** | Promising opportunity with uncertainty → stage 1 JSON for `rubric-grader`; **`validation_method` MUST include a binary Go / No-Go criterion**. |
| `SAVE_FOR_LATER` | **No (Discard from queue)** | Keep inside the report's `⚡ Adoption Intelligence` & `📚 知識庫收藏建議`; do **not** stage JSON or write to `suggestions_pending.md` / `suggestions_filtered.md`. |
| `AWARENESS_ONLY` | **No (Discard from queue)** | Keep concise explanation in the report; do **not** stage JSON. |
| `SKIP` | **No (Discard from queue)** | Keep skip note in the report; do **not** stage JSON. |

> **Discard Rule**: For `SAVE_FOR_LATER`, `AWARENESS_ONLY`, or `SKIP` (which supersede legacy `TAKEAWAY_ONLY`), **Discard. Do not stage a suggestion JSON**, do not call `rubric-grader`, and write nothing to `$DATA_REPO/data/suggestions_pending.md` or `$DATA_REPO/data/suggestions_filtered.md`.

### Axis 2: 4 Actionable Archetypes (Execution Target for `ADOPT_NOW` / `EXPERIMENT`)

Every staged `ADOPT_NOW` or `EXPERIMENT` suggestion must declare exactly one execution archetype at the start of `suggestion` (`[ARCHETYPE] ...`) and in the `archetype` JSON field:

1. `JIRA_BACKLOG`:
   - **Use when**: Concrete engineering improvements, workflow upgrades, architecture changes, or tracked experiments targeting a configured Jira project (see `$DATA_REPO/data/integrations.md` for project key & parent Domain Epics).
   - **Lifecycle**: Appears in `$DATA_REPO/data/suggestions_pending.md` as a proposal; upon user acceptance in `review-suggestions`, the agent invokes Atlassian MCP (`createJiraIssue`).
2. `ADR_DOC`:
   - **Use when**: A named pending design decision in an active repository with clear options and trade-offs (saved under `$DATA_REPO/docs/decisions/` or the target skill's `README.md` ADR section).
   - **Restriction**: Lower-priority fallback — allowed only when no Priority-1 archetype fits AND a real pending local decision is named. Third-party case studies or infrastructure the user does not operate belong in `SAVE_FOR_LATER` / `AWARENESS_ONLY`.
3. `PROMPT_TEMPLATE`:
   - **Use when**: Strictly limited to reusable interactive tools (interview evaluators, negotiation coaches, LLM-as-a-Judge rubrics, style-review prompts) saved under `$DATA_REPO/data/prompts/`.
   - **Hard Prohibition (Forced Prompt Wrapping)**: Never wrap macro news, policy, industry commentary, or abstract architecture essays into a `$DATA_REPO/data/prompts/` template (triggers hard-veto in `rubric-grader`).
4. `TEST_FIXTURE`:
   - **Use when**: Concrete edge cases, concurrency races, failure regressions, or format boundary tests added to an existing `tests/` suite or skill `evals/evals.json`.

### Archetype Priority (One Staged Suggestion Per Source Item)

Each source item may stage **at most one** suggestion JSON. When multiple `ADOPT_NOW` / `EXPERIMENT` candidates qualify, select the highest-priority archetype and discard lower-priority candidates:

| Priority | Action Archetype |
|---|---|
| 1 (Highest — pick best fit) | `JIRA_BACKLOG`, `PROMPT_TEMPLATE`, `TEST_FIXTURE` |
| 2 (Fallback — requires named pending local decision) | `ADR_DOC` |
| Not staged (Report-only verdicts) | `SAVE_FOR_LATER`, `AWARENESS_ONLY`, `SKIP` |

---

## Fields Required for Staged Suggestion JSON

When staging an `ADOPT_NOW` or `EXPERIMENT` item to `SuggestionOutputPath`, emit valid JSON containing:

- `date`: `YYYY-MM-DD`
- `source_type`: `Newsletter` | `Threads` | `Website` | `YouTube`
- `title`: Original source title
- `source_url`: Valid `http://`, `https://`, or `mailto:` URL
- `category`（分類，擇一）: `技術` | `商業` | `職涯` | `心態` | `靈感` | `其他`
- `decision`: `ADOPT_NOW` | `EXPERIMENT`
- `archetype`: `JIRA_BACKLOG` | `ADR_DOC` | `PROMPT_TEMPLATE` | `TEST_FIXTURE`
- `target_system`: Concrete repository, skill, or workflow (verified against `system_context.md`)
- `problem_solved`: Concrete problem or improvement opportunity addressed
- `suggestion`: `[ARCHETYPE] [Concrete change: what to add/modify/remove/test + bounded scope]`
  > ⚠️ Ban vague verbs (`研究看看`, `了解一下`, `look into`) and ban passive learning/note-taking drills (`口述`, `存入筆記`, `整理重點`).
  > ⚠️ Strictly forbid Forced Prompt Wrapping.
- `prerequisites`: Required resources, dependencies, or risks
- `validation_method`: How to verify improvement; **for `EXPERIMENT`, MUST include an explicit binary Go / No-Go criterion**
- `report_path`: Relative path to the generated `.md` report (ending in `.md`)

---

## Rubric Grading Delegation

After generating the report and staging any eligible `ADOPT_NOW` / `EXPERIMENT` JSON:
- If the report has no `ADOPT_NOW` / `EXPERIMENT` opportunity (`SAVE_FOR_LATER`, `AWARENESS_ONLY`, or `SKIP`): **Discard. Do not stage a suggestion JSON**, do not call `rubric-grader`, and write nothing to `$DATA_REPO/data/suggestions_pending.md` or `$DATA_REPO/data/suggestions_filtered.md`.
- If an eligible `ADOPT_NOW` / `EXPERIMENT` JSON is staged: `rubric-grader` (Grade mode) scores all 5 dimensions (`A`, `P`, `G`, `S`, `N` — total `/10`) and checks hard vetoes:
  - **Pass** ($\ge 7/10$, no hard veto, and $A \ge 1, S \ge 1$): appends to `$DATA_REPO/data/suggestions_pending.md`.
  - **Fail** ($< 7/10$, hard veto, or $A=0$ / $S=0$): appends to `$DATA_REPO/data/suggestions_filtered.md`.
- Do not write directly to `suggestions_pending.md` inside ingestion workers.
