import os
import unittest


class TestSuggestionArchetypesV6(unittest.TestCase):
    def setUp(self):
        self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.ai_analysis_path = os.path.join(
            self.base_dir,
            ".agents/skills/content-summary/references/ai_analysis.md",
        )
        self.rubric_path = os.path.join(
            self.base_dir,
            ".agents/skills/rubric-grader/references/rubric.md",
        )
        self.blocklist_path = os.path.join(
            self.base_dir,
            "examples/data/rubric_blocklist.md",
        )

    def test_ai_analysis_defines_two_axis_verdicts_and_4_actionable_archetypes(self):
        with open(self.ai_analysis_path, "r", encoding="utf-8") as f:
            content = f.read()

        for verdict in ("ADOPT_NOW", "EXPERIMENT", "SAVE_FOR_LATER", "AWARENESS_ONLY", "SKIP"):
            self.assertIn(verdict, content, f"ai_analysis.md must define verdict {verdict}")

        for archetype in ("JIRA_BACKLOG", "ADR_DOC", "PROMPT_TEMPLATE", "TEST_FIXTURE"):
            self.assertIn(archetype, content, f"ai_analysis.md must define archetype {archetype}")

        self.assertIn("Forced Prompt Wrapping", content)
        self.assertIn("Go / No-Go", content)
        self.assertIn("system_context.md", content)
        self.assertIn("Discard. Do not stage a suggestion JSON", content)
        self.assertIn("suggestions_filtered.md", content)
        # Stale legacy references removed
        self.assertNotIn("PROJ-3", content)
        self.assertNotIn("Layers 4-5", content)
        self.assertNotIn("docs/adr/", content)

    def test_rubric_v2_five_dimensions_and_vetoes(self):
        with open(self.rubric_path, "r", encoding="utf-8") as f:
            content = f.read()

        for expected in (
            "Actionability (`A`)",
            "Preference Alignment & Archetype-Content Fit (`P`)",
            "Goal Relevance (`G`)",
            "Adoption Grounding (`S`)",
            "Novelty & Non-Redundancy (`N`)",
            "Archetype-Content Fit",
            "Forced Prompt Wrapping",
            "Passive Learning / Note-Taking Drills",
            "Go / No-Go",
            "lower-priority fallback",
            "system_context.md",
        ):
            self.assertIn(expected, content, f"rubric.md missing '{expected}'")

        for archetype in ("JIRA_BACKLOG", "ADR_DOC", "PROMPT_TEMPLATE", "TEST_FIXTURE"):
            self.assertIn(archetype, content)

    def test_rubric_blocklist_has_forced_prompt_and_passive_drill_vetoes(self):
        with open(self.blocklist_path, "r", encoding="utf-8") as f:
            content = f.read()

        self.assertIn("Forced Prompt Wrapping", content)
        self.assertIn("Passive Learning / Note-Taking Drills", content)

    def test_simulation_non_actionable_verdicts_discarded_from_queue(self):
        """Only ADOPT_NOW and EXPERIMENT are staged; SAVE_FOR_LATER / AWARENESS_ONLY / SKIP bypass the queue."""

        def stage_target(decision: str, archetype: str):
            if decision not in {"ADOPT_NOW", "EXPERIMENT"}:
                return None
            if archetype not in {"JIRA_BACKLOG", "ADR_DOC", "PROMPT_TEMPLATE", "TEST_FIXTURE"}:
                return None
            return "data/suggestions_pending.md"

        self.assertIsNone(stage_target("SAVE_FOR_LATER", "JIRA_BACKLOG"))
        self.assertIsNone(stage_target("AWARENESS_ONLY", "ADR_DOC"))
        self.assertIsNone(stage_target("SKIP", "PROMPT_TEMPLATE"))
        self.assertEqual(stage_target("ADOPT_NOW", "JIRA_BACKLOG"), "data/suggestions_pending.md")
        self.assertEqual(stage_target("EXPERIMENT", "TEST_FIXTURE"), "data/suggestions_pending.md")

    def test_simulation_archetype_priority(self):
        top_tier = {"JIRA_BACKLOG", "PROMPT_TEMPLATE", "TEST_FIXTURE"}

        def select(cands, best_top=None):
            tops = [c for c in cands if c in top_tier]
            if tops:
                return best_top if best_top in tops else sorted(tops)[0]
            if "ADR_DOC" in cands:
                return "ADR_DOC"
            return None

        self.assertEqual(select({"ADR_DOC", "JIRA_BACKLOG"}), "JIRA_BACKLOG")
        self.assertEqual(select({"ADR_DOC", "PROMPT_TEMPLATE"}), "PROMPT_TEMPLATE")
        self.assertEqual(select({"ADR_DOC"}), "ADR_DOC")
        self.assertIsNone(select(set()))

    def test_ai_analysis_defines_archetype_priority_order(self):
        with open(self.ai_analysis_path, "r", encoding="utf-8") as f:
            content = f.read()

        self.assertIn("Archetype Priority", content)
        section = content.split("Archetype Priority", 1)[1].split("## Fields Required", 1)[0]
        adr_idx = section.index("`ADR_DOC`")
        for high_p in ("`JIRA_BACKLOG`", "`PROMPT_TEMPLATE`", "`TEST_FIXTURE`"):
            self.assertLess(section.index(high_p), adr_idx)


if __name__ == "__main__":
    unittest.main()
