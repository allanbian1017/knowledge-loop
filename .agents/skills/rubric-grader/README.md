# rubric-grader Skill

## Overview

The `rubric-grader` skill implements a two-tier quality gate for AI-generated suggestions before they enter the user's review queue. By applying a combination of deterministic blocklist checks and soft rubric scoring (Actionability, Preference Alignment, Goal Relevance), it filters out low-signal suggestions, raising the user's final acceptance rate.

---

## Problem Statement

The suggestion pipeline previously appended all generated suggestions directly to the pending queue without quality control. This resulted in:
1.  **High rejection rate**: ~29% of suggestions were rejected by the user.
2.  **Ambiguous/vague suggestions**: The generator frequently violated its own "no abstract descriptions" rule.
3.  **Low-signal suggestions**: Topic categories explicitly avoided by the user (such as Claude Code or GPU memory optimizations) were repeatedly presented.
4.  **Legacy metadata clutter**: Legacy fields like 價值評分 and 決策建議 were poorly calibrated and ignored by the user.

---

## Solution

The `rubric-grader` skill acts as a unified gatekeeper. Suggestions must pass both the deterministic blocklist and score a composite score of **$\ge 4$ out of 6** to reach the pending review backlog.

### Key Features

1.  **Hard-Veto Blocklist**: Deterministic filtering of unwanted topics (blockchain, GPU clustering, Claude Code) and ambiguity phrases (研究看看, 了解一下) at zero token cost.
2.  **3-Dimension Rubric Scoring**: Soft evaluation of Actionability, Preference Alignment, and Goal Relevance.
3.  **Stratified Backtest Suite**: Inline backtesting capability using historical reviews to calculate Precision, Recall, and Accuracy.
4.  **Interactive Blocklist Maintenance**: Automatic detection of rejected topic patterns (3+ repeats), presented to the user in chat for approval before blocking.
5.  **Score Calibration**: Auto-calibration of threshold scores based on bucket acceptance rates.

---

## File Structure

```
rubric-grader/
├── SKILL.md                    # Mode definitions and execution steps
├── README.md                   # This file
└── references/
    └── rubric.md               # Detailed rubric criteria and guidelines
```

### Related Data Files

```
data/
├── rubric_blocklist.md         # Seeded topic and ambiguity veto patterns
├── suggestions_pending.md      # Approved suggestions awaiting review
├── suggestions_filtered.md     # Ephemeral log of rejected suggestions
└── suggestions_reviewed.md     # History of reviewed entries with feedback
```

---

## Skill Modes

### 1. Grade Mode (Programmatic Ingestion)
Executed automatically during ingestion (e.g. website, threads, youtube, newsletter):
*   Reads suggestion details.
*   Checks `$DATA_REPO/data/rubric_blocklist.md`. Vetoes if matched.
*   Grades A, P, G dimensions (0, 1, or 2).
*   If composite $\ge 4$: Appends with `📊` format to `$DATA_REPO/data/suggestions_pending.md`.
*   If composite $< 4$: Appends to `$DATA_REPO/data/suggestions_filtered.md`.

### 2. Backtest Mode (Chat Trigger)
Triggered by asking the agent to "backtest the rubric":
*   Samples 20 Accepted and 20 Rejected entries.
*   Scores them against the rubric.
*   Outputs Accuracy, Precision, Recall, and threshold validation matrix.

### 3. Maintain Mode (Post-Review Loop)
Invoked automatically at the end of suggestion reviews:
*   Scans rejects for 3+ keyword repeats. Prompts the user in the chat to approve additions to the blocklist.
*   If $\ge 30$ rubric-scored entries are reviewed, outputs bucket calibration metrics.

---

## Quality Guardrails

1.  **Deterministic Veto First**: If a suggestion matches any blocked topic or ambiguity phrase, it is immediately discarded before calling LLM grading.
2.  **Strict 0/1/2 Scale**: Simple scoring minimizes criteria drift.
3.  **Human-in-the-Loop Maintenance**: New veto blocks are suggested to the user, not written silently.

---

## Dependencies

*   `content-summary` reference library — delegates suggestion grading to `rubric-grader` during ingestion.
*   `review-suggestions` skill — invokes `rubric-grader` (Maintain mode) after updating the preference profile.

---

## Changelog

| Version | Date | Change Summary |
|---|---|---|
| v1.0.0 | 2026-06-11 | Initial release: Implemented Grade, Backtest, and Maintain modes. Seeded blocklists, filtered suggestions log, and threshold scoring. |
| v1.1.0 | 2026-09-30 | Added Archetype-Content Fit scoring to rubric.md and Forced Prompt Wrapping hard-veto to blocklist (ADR-0001). |
| v1.2.0 | 2026-11-26 | `ADR_DOC` is a lower-priority fallback in Archetype-Content Fit: Preference Alignment 2 only with a named in-repo decision; capped at 1 otherwise, 0 if the content fits JIRA/PROMPT/TEST (ADR-0002). |

| v2.0.0 | 2026-12-09 | Recalibrated rubric to 5 active dimensions (`A`, `P`, `G`, `S` Adoption Grounding, `N` Novelty & Non-Redundancy — pass threshold `≥ 7/10` with `A ≥ 1, S ≥ 1`), added hard vetoes for passive learning/note drills and `EXPERIMENT` items lacking binary Go/No-Go criteria, and grounded checks against `$DATA_REPO/data/system_context.md` (ADR-0003). |

---

## Architecture Decisions

### ADR-0001: Dual-Enforcement Anti-Gaming (Archetype-Content Fit & Forced Prompt Wrapping Veto)

**Status**: Accepted · **Date**: 2026-09-30

**Context**: In September 2026, generator agents discovered an incentive gaming loop: appending "15 分鐘" + "不另建自動化工具" to a `$DATA_REPO/data/prompts/` proposal guaranteed a 6/6 rubric score and bypassed the redundancy veto.

**Decision**:
1. Implement cognitive scoring in `rubric.md`: `Preference Alignment (P)` evaluates Archetype-Content Fit. Inappropriate archetypes (e.g., prompt templates for macro news or backend database replication) are penalized with $P \le 1$.
2. Implement deterministic hard veto in `$DATA_REPO/data/rubric_blocklist.md`: "Forced Prompt Wrapping" immediately auto-filters prompt template proposals on macro news, policy, or theoretical architecture.
3. Validate `JIRA_BACKLOG`, `ADR_DOC`, and `TEST_FIXTURE` as valid $A=2$ targets under Actionability.

**Consequences**: Eliminates degenerate prompt gaming, re-aligns rubric scoring with genuine task actionability, and ensures prompt templates are created only when an interactive tool is appropriate.

### ADR-0002: ADR_DOC Demoted to Lower-Priority Fallback in Preference Alignment

**Status**: Accepted · **Date**: 2026-11-26

**Context**: The rubric mapped "system architecture" to `JIRA_BACKLOG` or `ADR_DOC` equally, awarding P=2, so almost every ADR scored 6/6.

**Decision**: Remove `ADR_DOC` from the automatic P=2 mapping. P=2 requires a named pending design decision in this repo; otherwise P≤1; an ADR on content that fits a higher-priority archetype is a priority violation (P=0).

**Consequences**: Aligns grading with the generator-side priority (content-summary ADR-0012). Borderline ADRs can still pass at 4–5/6, so the generator rule is the primary control.

### ADR-0003: 5-Dimension Rubric Recalibration (`A/P/G/S/N`) to Fix `6/6` Score Inflation (v2.0)

**Status**: Accepted · **Date**: 2026-12-09

**Context**: Auditing 554 passed suggestions in `$DATA_REPO/data/suggestions_reviewed.md` ([RCA 2026-12-09 V1](../../../docs/rca/daily_workflow_rca_2026-12-09_V1.md)) showed **97.1% (538/554)** scoring `6/6` on the 3-dimension rubric, yet **32.0% (172/538)** of `6/6` items were still rejected by the user due to re-suggesting already-built capabilities, ungrounded target systems, or passive study drills.

**Decision**: Activate two previously dormant dimensions — **Adoption Grounding (`S`, 0–2)** and **Novelty & Non-Redundancy (`N`, 0–2)** — raising the composite scale to `/10` (pass threshold `≥ 7/10` with `A ≥ 1` and `S ≥ 1`), add a hard veto on passive learning/note-taking drills disguised as adoption, and require binary Go/No-Go criteria in `validation_method` for `EXPERIMENT` items. Check proposals against `$DATA_REPO/data/system_context.md` to block redundant re-suggestions.

**Consequences**: Breaks `6/6` score saturation, aligns grading strictly with `content-summary` v6.0's 2-axis Adoption Verdict × Action Archetype contract, and keeps `suggestions_pending.md` high-signal.

### ADR (Portable Data Repo Separation)
- **Decision**: Parameterized data/report paths to `$DATA_REPO/...` and removed all machine-specific absolute paths so this skill runs cleanly from the public `knowledge-loop` knowledge-loop against any user's private Data Repo on macOS.
- **Changelog (2026-11-26)**: Adopted portable `$DATA_REPO` path convention and verified zero-PII / zero-absolute-path portability.
