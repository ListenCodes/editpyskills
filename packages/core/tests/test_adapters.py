import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import editpyskills.adapters as adapters
from editpyskills.adapters.base import build_helper_argv
from editpyskills.adapters.claude_code import ClaudeCodeContext, build_claude_code_action
from editpyskills.adapters.opencode import OpenCodeContext, build_opencode_action
from editpyskills.router.classifier import RoutingRequest


class AdapterPackageExportsTests(unittest.TestCase):
    def test_package_exports_opencode_adapter_symbols(self):
        self.assertTrue(hasattr(adapters, "OpenCodeContext"))
        self.assertTrue(hasattr(adapters, "build_opencode_action"))


class HelperArgvBuilderTests(unittest.TestCase):
    def test_replace_symbol_requires_symbol_and_snippet_file(self):
        request = RoutingRequest(
            host="claude-code",
            instruction="Replace the helper symbol with this snippet.",
            target_path="/tmp/sample.py",
            operation_hint="replace-symbol",
            symbol="helper",
        )

        with self.assertRaisesRegex(ValueError, "replace-symbol requires symbol and snippet_file"):
            build_helper_argv(request, "replace-symbol")

    def test_unknown_operation_is_rejected(self):
        request = RoutingRequest(
            host="claude-code",
            instruction="Do something unsupported.",
            target_path="/tmp/sample.py",
        )

        with self.assertRaisesRegex(ValueError, "Unsupported helper operation: rename-symbol"):
            build_helper_argv(request, "rename-symbol")


class ClaudeCodeAdapterTests(unittest.TestCase):
    def test_explicit_replace_symbol_builds_helper_module_invocation(self):
        action = build_claude_code_action(
            ClaudeCodeContext(
                instruction="Replace the helper symbol with this snippet.",
                target_path="/tmp/sample.py",
                operation_hint="replace-symbol",
                symbol="helper",
                snippet_file="/tmp/snippet.py",
            )
        )

        self.assertEqual(action.strategy, "safe-edit")
        self.assertEqual(action.execution, "helper-module")
        self.assertIsNotNone(action.helper)
        self.assertEqual(action.helper.module, "editpyskills.cli")
        self.assertEqual(
            action.helper.argv,
            (
                "--json",
                "replace-symbol",
                "--path",
                "/tmp/sample.py",
                "--symbol",
                "helper",
                "--snippet-file",
                "/tmp/snippet.py",
            ),
        )

    def test_freeform_complex_request_does_not_fabricate_helper_args(self):
        action = build_claude_code_action(
            ClaudeCodeContext(
                instruction="Refactor this Python file into smaller helpers.",
                target_path="/tmp/sample.py",
                selection_line_count=30,
            )
        )

        self.assertEqual(action.execution, "skill-handoff")
        self.assertIsNone(action.helper)


class OpenCodeAdapterTests(unittest.TestCase):
    def test_explicit_marker_insert_can_still_plan_helper_module(self):
        action = build_opencode_action(
            OpenCodeContext(
                instruction="Insert after marker.",
                target_path="/tmp/sample.py",
                operation_hint="insert-after-marker",
                marker="# SAFE-EDIT-HOOK",
                snippet_file="/tmp/snippet.py",
            )
        )

        self.assertEqual(action.strategy, "safe-edit")
        self.assertEqual(action.execution, "helper-module")
        self.assertIn("integration-point-assumed", action.reasons)
        self.assertIn("host-verification-missing", action.reasons)
        self.assertIsNotNone(action.helper)
        self.assertEqual(action.helper.module, "editpyskills.cli")
        self.assertEqual(
            action.helper.argv,
            (
                "--json",
                "insert-after-marker",
                "--path",
                "/tmp/sample.py",
                "--marker",
                "# SAFE-EDIT-HOOK",
                "--snippet-file",
                "/tmp/snippet.py",
            ),
        )

    def test_low_risk_python_request_uses_direct_edit_with_unverified_reason(self):
        action = build_opencode_action(
            OpenCodeContext(
                instruction="Fix this docstring typo.",
                target_path="/tmp/sample.py",
                selection_line_count=1,
            )
        )

        self.assertEqual(action.strategy, "direct-edit")
        self.assertEqual(action.execution, "direct-edit")
        self.assertIsNone(action.helper)
        self.assertIn("integration-point-assumed", action.reasons)
        self.assertIn("host-verification-missing", action.reasons)

    def test_freeform_risky_python_request_keeps_unverified_surface_explicit(self):
        action = build_opencode_action(
            OpenCodeContext(
                instruction="Rewrite this Python workflow.",
                target_path="/tmp/sample.py",
                selection_line_count=50,
            )
        )

        self.assertEqual(action.execution, "skill-handoff")
        self.assertIsNone(action.helper)
        self.assertIn("integration-point-assumed", action.reasons)
        self.assertIn("host-verification-missing", action.reasons)


if __name__ == "__main__":
    unittest.main()
