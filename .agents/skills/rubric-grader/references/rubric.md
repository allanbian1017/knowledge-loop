# Rubric Definition (v2.0 — 5-Dimension Recalibrated Scoring)

This document defines the **5 active quality dimensions** (`0–2` each, total `0–10`) used to score staged `ADOPT_NOW` and `EXPERIMENT` adoption suggestions.

**Pass Threshold**: Composite score **$\ge 7$ out of 10**, with **$A \ge 1$**, **$S \ge 1$**, and **zero hard vetoes**.

> **Why 5 dimensions?** Historical audit of 554 passed suggestions showed 97.1% scoring `6/6` on the legacy 3-dimension rubric while 32.0% of `6/6` items were still rejected by the user — primarily because suggestions proposed already-implemented capabilities, ungrounded target systems, or passive study drills. Activating **Adoption Grounding (`S`)** and **Novelty & Non-Redundancy (`N`)** fixes score saturation directly.

---

## Active Quality Dimensions

### 1. Actionability (`A`)
Measures how concrete, bounded, and execution-ready the proposed change is.

- **0 (Fail — Auto-Fail)**: Abstract, vague, uses banned ambiguity verbs (`研究看看`, `了解一下`, `look into`), OR proposes a passive learning/note-taking drill (`口述`, `存入筆記`, `寫閱讀心得`) disguised as adoption.
- **1 (Pass)**: Specific action and target object are named, but lacks clear scope or archetype precision.
- **2 (Strong)**: Specific action, target object, and concrete bounded scope are defined for one of the 4 actionable archetypes (`JIRA_BACKLOG`, `ADR_DOC`, `PROMPT_TEMPLATE`, `TEST_FIXTURE`):
  - `JIRA_BACKLOG`: Concrete ticket proposal for the configured Jira project (see `$DATA_REPO/data/integrations.md`) with clear acceptance boundary.
  - `ADR_DOC`: Concrete technical decision record for a named pending local decision (saved under `$DATA_REPO/docs/decisions/` or a skill's `README.md` ADR section).
  - `PROMPT_TEMPLATE`: Reusable interactive prompt tool saved under `$DATA_REPO/data/prompts/` with explicit inputs and outputs.
  - `TEST_FIXTURE`: Concrete boundary or regression test fixture added to `tests/` or a skill's `evals/evals.json`.

### 2. Preference Alignment & Archetype-Content Fit (`P`)
Measures alignment with `$DATA_REPO/data/user_preferences.md` and strict **Archetype-Content Fit**.

- **0 (Fail)**: Matches avoided/rejected patterns, violates **Forced Prompt Wrapping** (packaging macro news, policy, or abstract architecture into `$DATA_REPO/data/prompts/`), OR violates Archetype Priority by proposing `ADR_DOC` when a Priority-1 archetype (`JIRA_BACKLOG`, `PROMPT_TEMPLATE`, `TEST_FIXTURE`) fits.
- **1 (Pass)**: Moderate topic fit or borderline archetype alignment (including `ADR_DOC` without a clearly named pending local decision).
- **2 (Strong)**: High-interest topic AND exact **Archetype-Content Fit**:
  - Concrete workflow/system engineering improvements → `JIRA_BACKLOG`
  - `ADR_DOC` is a lower-priority fallback (see Archetype Priority in `content-summary/references/ai_analysis.md`): score `P = 2` only when it names a pending design decision in an active repo; otherwise cap `P` at `1` (or `0` on priority violation).
  - Interactive interview / negotiation / judge / review tools → `PROMPT_TEMPLATE`
  - Edge cases / failure modes / structural contracts → `TEST_FIXTURE`
  - General news / awareness / long-term reference → `SAVE_FOR_LATER` / `AWARENESS_ONLY` / `SKIP` (discarded by the worker before grading; never staged).

### 3. Goal Relevance (`G`)
Measures contribution to goals in `$DATA_REPO/data/goals.md` and active focus areas in `$DATA_REPO/data/system_context.md`.

- **0 (Fail)**: No clear link to any active goal or focus area.
- **1 (Pass)**: Indirect or thematic connection only (e.g., general AI/productivity topic without direct leverage).
- **2 (Strong)**: Directly advances a specific active goal or documented pain point.

### 4. Adoption Grounding (`S`)
Measures whether the proposal is grounded in a real target system, real source evidence, and a falsifiable verification method.

- **0 (Fail — Auto-Fail)**: Invents a nonexistent system/problem, cites metrics unsupported by the source, OR proposes `EXPERIMENT` without a concrete binary **Go / No-Go criterion** in `validation_method`.
- **1 (Pass)**: Grounded in the source and a plausible target system, but context freshness is uncertain (e.g., `system_context.md` missing/stale) or verification criteria are only partially observable.
- **2 (Strong)**: Verified target system in `$DATA_REPO/data/system_context.md` (or inspected repository), faithful to source evidence without exaggeration, realistic prerequisites, and an explicit observable verification / binary Go-No-Go criterion.

### 5. Novelty & Non-Redundancy (`N`)
Measures whether the proposal adds genuinely new value instead of re-proposing already-implemented capabilities or previously rejected patterns.

- **0 (Fail)**: Duplicates an already-implemented capability listed in `$DATA_REPO/data/system_context.md`, violates an Explicit Non-Goal (e.g., re-introducing a local Markdown backlog), or repeats a recently rejected pattern in `$DATA_REPO/data/user_preferences.md`.
- **1 (Pass)**: Incremental refinement of an existing capability with modest differentiation.
- **2 (Strong)**: Introduces a genuinely new, non-redundant improvement, test guardrail, or validated alternative not yet built or tried.

---

## Hard Vetoes (Immediate Reject Regardless of Score)

1. **Topic Blocks** in `$DATA_REPO/data/rubric_blocklist.md` (including **Forced Prompt Wrapping** and **Passive Learning / Note-Taking Drills Disguised as Adoption**).
2. **Ambiguity Blocklist** phrases in `$DATA_REPO/data/rubric_blocklist.md`.
3. **Invalid Verdict**: Any staged JSON whose `decision` is not `ADOPT_NOW` or `EXPERIMENT`.
4. **Missing Go / No-Go on `EXPERIMENT`**: Any `EXPERIMENT` proposal without an explicit binary Go / No-Go criterion in `validation_method`.
