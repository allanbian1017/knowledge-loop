### Related Tickets

<!-- List a ticket here when this PR implements its requirements or presents a plan to deliver them.
Use one bullet per ticket, by ID only. Cite background tickets in "What was happening" when they help explain the change.
Omit this section if no tickets qualify.
- PROJECT-123
- PROJECT-456
-->

## TL;DR

<!-- 1–3 sentences summarizing the primary outcome and why it matters. -->

## What was happening

<!-- Brief context or problem statement before this change. Link any approved RFC/Plan/RCA/Issue. -->

## What this changes

<!-- Concise bullet list of key behavioral or structural changes (not a file-by-file changelog). -->
<!-- For assigned feature ACs, include concise before/after behavior here. -->

## Heads-up

<!-- Risk level (Low / Medium / High), breaking changes, migrations, rollout/rollback notes, or "Low risk. No breaking changes, migrations, or new dependencies." -->
<!-- Skill changed? Update its README.md with an ADR and a changelog row. -->
<!-- This repo is public: no personal data, private report content, or machine-specific paths, here or in the diff. -->

## Tests

<!-- Paste the result next to each command, and give the tested head SHA. Add any other checks you ran. -->
<!-- For assigned feature ACs, map each ID to its proving check and observed status; list Deviations or None. -->

- `python3 scripts/audit_public_repo.py`:
- `python3 scripts/validate_skill.py`:
- `python3 -m pytest -p no:recording tests/ -v`:
