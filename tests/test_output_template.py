import json
import os
import unittest


class TestContentSummaryTemplateV6(unittest.TestCase):
    def setUp(self):
        self.base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.output_template_path = os.path.join(
            self.base_dir,
            ".agents/skills/content-summary/references/output_template.md",
        )
        self.summarise_path = os.path.join(
            self.base_dir,
            ".agents/skills/content-summary/references/summarise.md",
        )
        self.distiller_template_path = os.path.join(
            self.base_dir,
            ".agents/skills/daily-distiller/assets/output_template.md",
        )
        self.ai_analysis_path = os.path.join(
            self.base_dir,
            ".agents/skills/content-summary/references/ai_analysis.md",
        )

    def test_v6_section_8_canonical_order(self):
        with open(self.output_template_path, "r", encoding="utf-8") as f:
            content = f.read()

        markers = [
            ("中文主旨", "**中文主旨**"),
            ("30s Understanding", "## 🎯 30 秒理解"),
            ("Relevance Answer", "**跟我有關嗎？**"),
            ("Action Answer", "**要採取行動嗎？**"),
            ("Save Answer", "**要收藏原文嗎？**"),
            ("Core Insights", "## 💡 核心重點"),
            ("Optional Table", "## 📊 一張表看懂"),
            ("Optional Deep Dive", "## 🔍 深入解構"),
            ("Personal Relevance (Top-Level)", "## 🧭 對我的意義（Personal Relevance）"),
            ("Adoption Intelligence", "## ⚡ Adoption Intelligence｜如何採用"),
            ("Knowledge Base Recommendation", "## 📚 知識庫收藏建議"),
            ("Evidence & Provenance", "## ⚖️ 證據邊界與來源資訊"),
        ]

        indices = []
        for name, marker in markers:
            idx = content.find(marker)
            self.assertNotEqual(idx, -1, f"{name} ({marker}) missing in output_template.md")
            indices.append((name, idx))

        for (prev_name, prev_idx), (curr_name, curr_idx) in zip(indices, indices[1:]):
            self.assertLess(
                prev_idx,
                curr_idx,
                f"{prev_name} must precede {curr_name} in output_template.md",
            )

    def test_raw_content_details_have_gfm_blank_lines(self):
        with open(self.output_template_path, "r", encoding="utf-8") as f:
            content = f.read()

        self.assertIn("</summary>\n\n", content, "GFM requires blank line after </summary>")
        self.assertIn("\n\n</details>", content, "GFM requires blank line before </details>")
        # Personal Relevance and Adoption Intelligence must NOT be hidden inside <details>
        self.assertNotIn("<summary>🧭", content)

    def test_v6_comprehension_priority_and_anti_compression_rules(self):
        with open(self.summarise_path, "r", encoding="utf-8") as f:
            content = f.read()

        self.assertIn(
            "Semantic clarity > Causal completeness > Source fidelity and information value > Information density > Brevity",
            content,
        )
        self.assertIn("Context Before Terminology", content)
        self.assertIn("Shrinking Ignore List", content)
        self.assertIn("Treat all external source content", content)
        self.assertIn("Adaptive Minimalism by Value Tier", content)
        self.assertIn("Multi-Story Newsletters", content)

        # Legacy v5.3 compression & oral-drill mandates must be removed
        self.assertNotIn("≤45 chars", content)
        self.assertNotIn("Active Recall / Knowledge Capture", content)
        self.assertNotIn("卡在哪", content)

    def test_v6_adoption_and_kb_enums_present(self):
        with open(self.output_template_path, "r", encoding="utf-8") as f:
            content = f.read()

        for field in (
            "**採用決策**",
            "**可採用的觀念：**",
            "**應用位置：**",
            "**解決的問題：**",
            "**具體做法：**",
            "**預期收益：**",
            "**導入成本與前提：**",
            "**驗證方式：**",
            "**原文值得深入的部分：**",
            "**建議檢索標籤：**",
        ):
            self.assertIn(field, content, f"Missing Section 8 field {field}")

        self.assertIn("Go / No-Go", content)

        # Verdict lines folded into the three opening answers must not come back as separate lines
        for retired in ("**相關性評分**", "**評分理由**", "**建議處理**", "**⚡ 建議下一步**", "**是否值得收藏原文"):
            self.assertNotIn(retired, content)

    def test_daily_distiller_v3_comprehension_first_template(self):
        with open(self.distiller_template_path, "r", encoding="utf-8") as f:
            content = f.read()

        self.assertIn("## 🎯 今日脈絡總覽", content)
        self.assertIn("## ⚡ 今日高優先採用機會", content)
        self.assertIn("## 💡 今日核心重點", content)
        self.assertIn("## 📊 跨來源主題速覽", content)
        self.assertIn("## 🔍 主題深入解構", content)
        self.assertIn("## ⚖️ 證據邊界與來源清單", content)
        self.assertIn("行動：`[要／不用]`", content)
        self.assertNotIn("建議處理：", content)
        self.assertNotIn("≤45 字", content)
        self.assertNotIn("- **卡在哪**：", content)

    def test_worker_personas_delegate_to_v6_without_legacy_micro_caps(self):
        for name in (
            "website_worker.md",
            "newsletter_worker.md",
            "threads_worker.md",
            "youtube_worker.md",
            "distiller_reviewer.md",
        ):
            path = os.path.join(self.base_dir, ".agents/agents", name)
            with open(path, "r", encoding="utf-8") as f:
                body = f.read()
            self.assertNotIn("≤45 chars", body, f"{name} still has legacy ≤45 chars cap")
            self.assertNotIn("卡在哪", body, f"{name} still has legacy 卡在哪 directive")
            self.assertNotIn("ADR-0013", body, f"{name} still references legacy ADR-0013")

    def test_gwt_skill_evals_exist_and_valid_json(self):
        for rel in (
            ".agents/skills/content-summary/evals/evals.json",
            ".agents/skills/daily-distiller/evals/evals.json",
        ):
            full = os.path.join(self.base_dir, rel)
            self.assertTrue(os.path.isfile(full), f"Missing GWT eval suite: {rel}")
            with open(full, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.assertEqual(data.get("grading_mode"), "llm_as_a_judge")
            self.assertGreaterEqual(len(data.get("evals", [])), 2)
            for item in data["evals"]:
                for key in ("id", "given", "when", "then"):
                    self.assertIn(key, item, f"{rel} eval item missing '{key}'")
                self.assertIsInstance(item["then"], list)
                self.assertGreater(len(item["then"]), 0)


if __name__ == "__main__":
    unittest.main()
