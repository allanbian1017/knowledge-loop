import re
from typing import Any, Dict, List
import unittest


REQUIRED_FIELDS = [
    "date",
    "source_type",
    "title",
    "source_url",
    "category",
    "decision",
    "archetype",
    "target_system",
    "problem_solved",
    "suggestion",
    "prerequisites",
    "validation_method",
    "report_path",
]

VALID_SOURCE_TYPES = {"Newsletter", "Threads", "Website", "YouTube"}
VALID_STAGED_DECISIONS = {"ADOPT_NOW", "EXPERIMENT"}
VALID_ARCHETYPES = {"JIRA_BACKLOG", "ADR_DOC", "PROMPT_TEMPLATE", "TEST_FIXTURE"}


def validate_suggestion_payload(payload: Dict[str, Any]) -> List[str]:
    """Validates a v6.0 staged suggestion JSON payload produced by subagents.

    Returns a list of validation error messages. An empty list indicates a valid payload.
    """
    errors: List[str] = []

    if not isinstance(payload, dict):
        return ["Payload must be a dictionary."]

    # 1. Required fields presence and non-empty check
    for field in REQUIRED_FIELDS:
        if field not in payload:
            errors.append(f"Missing required field: '{field}'")
        else:
            val = payload[field]
            if val is None or (isinstance(val, str) and not val.strip()):
                errors.append(f"Field '{field}' must not be empty.")

    if errors:
        return errors

    # 2. Date format check (YYYY-MM-DD)
    date_val = str(payload.get("date", "")).strip()
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", date_val):
        errors.append(f"Invalid date format '{date_val}', expected 'YYYY-MM-DD'.")

    # 3. Source type check
    source_type = payload.get("source_type", "")
    if source_type not in VALID_SOURCE_TYPES:
        errors.append(
            f"Invalid source_type '{source_type}', expected one of {sorted(VALID_SOURCE_TYPES)}."
        )

    # 4. Staged decision check (only ADOPT_NOW / EXPERIMENT may be staged)
    decision = payload.get("decision", "")
    if decision not in VALID_STAGED_DECISIONS:
        errors.append(
            f"Invalid decision '{decision}', only {sorted(VALID_STAGED_DECISIONS)} may be staged."
        )

    # 5. Archetype check
    archetype = payload.get("archetype", "")
    if archetype not in VALID_ARCHETYPES:
        errors.append(
            f"Invalid archetype '{archetype}', expected one of {sorted(VALID_ARCHETYPES)}."
        )

    # 6. Binary Go / No-Go criterion check for EXPERIMENT
    validation_method = str(payload.get("validation_method", "")).strip()
    if decision == "EXPERIMENT":
        lowered_val = validation_method.lower()
        if "go" not in lowered_val and "回退" not in validation_method and "放棄" not in validation_method:
            errors.append(
                "Field 'validation_method' for EXPERIMENT must include an explicit binary Go / No-Go criterion."
            )

    # 7. URL format check
    source_url = str(payload.get("source_url", "")).strip()
    if not (
        source_url.startswith("http://")
        or source_url.startswith("https://")
        or source_url.startswith("mailto:")
    ):
        errors.append(
            f"Invalid source_url '{source_url}', must start with http://, https://, or mailto:."
        )

    # 8. Report path check
    report_path = str(payload.get("report_path", "")).strip()
    if not report_path.endswith(".md"):
        errors.append(
            f"Field 'report_path' must point to a Markdown file ending in .md, got '{report_path}'."
        )

    return errors


def _make_valid_payload(**overrides: Any) -> Dict[str, Any]:
    base: Dict[str, Any] = {
        "date": "2026-12-09",
        "source_type": "YouTube",
        "title": "One Rule, One Throwaway Skill: Agent Migrations with ast-grep",
        "source_url": "https://youtube.com/watch?v=example123",
        "category": "技術",
        "decision": "EXPERIMENT",
        "archetype": "TEST_FIXTURE",
        "target_system": "knowledge-loop (daily-workflow Step 4)",
        "problem_solved": "Format drift and empty sections go undetected before Discord delivery",
        "suggestion": "[TEST_FIXTURE] Add structural report validation script and boundary tests",
        "prerequisites": "Stable v6.0 report schema",
        "validation_method": "Run on 16 samples; Go if 0 false positives on valid v6 reports and 100% catch rate on empty tables, No-Go otherwise",
        "report_path": "reports/YouTube_2026_12_09/Agent_Migrations.md",
    }
    base.update(overrides)
    return base


class TestSuggestionPayloadSchemaV6(unittest.TestCase):
    def test_valid_experiment_payload(self):
        errors = validate_suggestion_payload(_make_valid_payload())
        self.assertEqual(errors, [], f"Expected valid payload, got errors: {errors}")

    def test_valid_adopt_now_payload(self):
        payload = _make_valid_payload(
            source_type="Website",
            decision="ADOPT_NOW",
            archetype="JIRA_BACKLOG",
            validation_method="Verify pytest and validate_skill pass after migration",
            report_path="reports/Website_2026_12_09/example.md",
        )
        errors = validate_suggestion_payload(payload)
        self.assertEqual(errors, [], f"Expected valid payload, got errors: {errors}")

    def test_rejects_non_actionable_verdict_staging(self):
        for bad_decision in ("SAVE_FOR_LATER", "AWARENESS_ONLY", "SKIP"):
            errors = validate_suggestion_payload(_make_valid_payload(decision=bad_decision))
            self.assertTrue(
                any("Invalid decision" in e for e in errors),
                f"{bad_decision} must not be allowed in staged JSON",
            )

    def test_rejects_experiment_without_go_no_go_criterion(self):
        payload = _make_valid_payload(
            decision="EXPERIMENT",
            validation_method="Try it out for a few days and see how it feels",
        )
        errors = validate_suggestion_payload(payload)
        self.assertTrue(any("Go / No-Go" in e for e in errors))

    def test_rejects_retired_takeaway_only_archetype(self):
        errors = validate_suggestion_payload(_make_valid_payload(archetype="TAKEAWAY_ONLY"))
        self.assertTrue(any("Invalid archetype" in e for e in errors))

    def test_missing_required_field(self):
        payload = _make_valid_payload()
        del payload["source_url"]
        errors = validate_suggestion_payload(payload)
        self.assertTrue(any("Missing required field: 'source_url'" in e for e in errors))

    def test_empty_field(self):
        payload = _make_valid_payload(title="", suggestion="   ")
        errors = validate_suggestion_payload(payload)
        self.assertTrue(any("Field 'title' must not be empty" in e for e in errors))
        self.assertTrue(any("Field 'suggestion' must not be empty" in e for e in errors))

    def test_invalid_date_source_type_and_report_path(self):
        errors = validate_suggestion_payload(
            _make_valid_payload(date="2026/12/09", source_type="Podcast", report_path="reports/x.txt")
        )
        self.assertTrue(any("Invalid date format" in e for e in errors))
        self.assertTrue(any("Invalid source_type" in e for e in errors))
        self.assertTrue(any("must point to a Markdown file ending in .md" in e for e in errors))


if __name__ == "__main__":
    unittest.main()
