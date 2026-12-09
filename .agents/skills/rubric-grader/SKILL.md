---
name: rubric-grader
description: "Score AI-generated adoption suggestions against a 5-dimension rubric (A/P/G/S/N), check hard-vetos, and route to pending or filtered backlog. Run backtest accuracy analyses, and interactively maintain the blocklist and calibration metrics."
---

# rubric-grader

Owns all suggestion quality gates, hard-veto checks, and preference calibration for staged `ADOPT_NOW` / `EXPERIMENT` proposals.

## Mode 1: Grade (Self-Grading Pipeline)

When grading a staged suggestion JSON (`$DATA_REPO/data/suggestions_pending/suggestion_*.json`):

1. **Read References**:
   - Read [references/rubric.md](references/rubric.md)
   - Read `$DATA_REPO/data/rubric_blocklist.md`
   - Read `$DATA_REPO/data/system_context.md` (when present) and `$DATA_REPO/data/user_preferences.md`

2. **Eligibility & Hard-Veto Check**:
   - **Verdict Gate**: Reject if `decision` is not `ADOPT_NOW` or `EXPERIMENT`, or if `EXPERIMENT` lacks a concrete binary Go / No-Go criterion in `validation_method`.
   - **Topic & Pattern Hard-Veto**: Compare title, `suggestion`, and `archetype` against `$DATA_REPO/data/rubric_blocklist.md` (`## Topic Blocks`), including **Forced Prompt Wrapping** and **Passive Learning / Note-Taking Drills Disguised as Adoption** (oral recall, note summarization, reading reminders).
   - If matched → **VETO**. Append entry to `$DATA_REPO/data/suggestions_filtered.md` with reason `Hard-veto: {Rule}`. Exit.

3. **Ambiguity Check**:
   - Check if `suggestion` contains any phrase in `## Ambiguity Blocklist` of `$DATA_REPO/data/rubric_blocklist.md`.
   - If matched → **VETO**. Append entry to `$DATA_REPO/data/suggestions_filtered.md` with reason `Ambiguity blocklist: {Phrase}`. Exit.

4. **5-Dimension Rubric Scoring (`0–10`)**:
   - Score all 5 active dimensions defined in [references/rubric.md](references/rubric.md) (each `0`, `1`, or `2`):
     - `A`: Actionability
     - `P`: Preference Alignment & Archetype-Content Fit
     - `G`: Goal Relevance
     - `S`: Adoption Grounding (real target system, non-fabricated need, verifiable validation/Go-No-Go)
     - `N`: Novelty & Non-Redundancy (not already implemented in `system_context.md` and not duplicating rejected patterns)
   - Calculate composite score $total = A + P + G + S + N$.

5. **Pass/Fail Routing**:
   - **Pass**: $total \ge 7$ AND $A \ge 1$ AND $S \ge 1$ AND no hard veto → format with `🏷️ {category} | 🎯 {decision} | 🧩 {archetype} | 📊 {total}/10 (A:{a} P:{p} G:{g} S:{s} N:{n})` plus `📍 應用位置`, `📋 建議`, `🧪 驗證／Go-No-Go`, `📄 [報告]` and append to `$DATA_REPO/data/suggestions_pending.md`.
   - **Fail**: $total < 7$, or $A = 0$, or $S = 0$, or vetoed → append to `$DATA_REPO/data/suggestions_filtered.md` with explicit failure reason.

---

## Mode 2: Backtest

When requested to "backtest the rubric":

1. **Read History**: Read `$DATA_REPO/data/suggestions_reviewed.md`.
2. **Sample Data**: Stratified sample up to $N$ (default 20) accepted entries (`Feedback: ✅ Accept`) and $N$ (default 20) rejected entries (`Feedback: ❌ Reject`).
3. **Evaluate Sample**: Score each sample under Mode 1 (`A`, `P`, `G`, `S`, `N` + hard-vetos; Pass = $total \ge 7 \land A \ge 1 \land S \ge 1 \land \text{no veto}$).
4. **Compute Metrics**: True Positive (TP), False Positive (FP), True Negative (TN), False Negative (FN), Accuracy, Precision, Recall.
5. **Generate Report**: Write report to `.tmp/rubric_backtest_report.md` and output summary metrics and calibration recommendations.

---

## Mode 3: Maintain

When invoked by `review-suggestions` at the end of Step 6:

1. **Interactive Blocklist Proposal**:
   - Scan `$DATA_REPO/data/suggestions_reviewed.md` for `Feedback: ❌ Reject` entries.
   - Identify repeating keywords, phrases, or topics appearing $\ge 3$ times not yet in `$DATA_REPO/data/rubric_blocklist.md`.
   - Prompt the user in chat before adding any new entry; never mutate `$DATA_REPO/data/rubric_blocklist.md` without confirmation.

2. **Rubric Score Calibration**:
   - Count entries in `$DATA_REPO/data/suggestions_reviewed.md` carrying a `📊 {total}/10` score (reporting legacy `/6` counts separately if fewer than 30 `/10` entries exist).
   - Once $\ge 30$ `/10` entries are reviewed, compute acceptance rates per score bucket (`7`, `8`, `9`, `10`) and recommend threshold tuning if low buckets show `< 60%` acceptance.
   - If $< 30$, output `📊 Rubric calibration (v2 /10): {N}/30 — collecting more data.`
