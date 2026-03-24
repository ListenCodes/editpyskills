import unittest
from pathlib import Path


class PythonSafeEditingSkillAssetTests(unittest.TestCase):
    def test_skill_documents_supported_operations_and_boundaries(self):
        repo_root = Path(__file__).resolve().parents[3]
        text = (repo_root / "skills" / "python-safe-editing" / "SKILL.md").read_text(
            encoding="utf-8"
        )

        for required_heading in (
            "## Use this when",
            "## Supported operations",
            "## Routing rules",
            "## Boundary",
        ):
            self.assertIn(required_heading, text)

        for required_text in (
            "insert-before-main",
            "insert-after-marker",
            "replace-symbol",
            "snippet-file",
            "marker",
            "symbol",
            "helper-module",
            "skill-handoff",
            "installer-managed",
            "does not claim verified host wiring",
        ):
            self.assertIn(required_text, text)


if __name__ == "__main__":
    unittest.main()
