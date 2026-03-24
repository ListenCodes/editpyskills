import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from editpyskills.router.classifier import RoutingRequest, classify_request
from editpyskills.router.policy import decide_route


class RequestClassificationTests(unittest.TestCase):
    def test_explicit_replace_symbol_marks_python_target_and_safe_edit_candidate(self):
        request = RoutingRequest(
            host="claude-code",
            instruction="Replace the helper symbol with a safer implementation.",
            target_path="/tmp/sample.py",
            operation_hint="replace-symbol",
            symbol="helper",
        )

        classification = classify_request(request)

        self.assertTrue(classification.is_python_target)
        self.assertTrue(classification.safe_edit_candidate)
        self.assertEqual(classification.requested_operation, "replace-symbol")
        self.assertIn("explicit-operation", classification.reasons)

    def test_simple_typo_docstring_fix_stays_simple_and_not_safe_edit_candidate(self):
        request = RoutingRequest(
            host="opencode",
            instruction="Fix the typo in the docstring and adjust whitespace.",
            target_path="/tmp/sample.py",
            selection_line_count=1,
        )

        classification = classify_request(request)

        self.assertTrue(classification.is_python_target)
        self.assertFalse(classification.safe_edit_candidate)
        self.assertEqual(classification.complexity, "simple")

    def test_multiline_typo_request_does_not_downgrade_to_simple(self):
        request = RoutingRequest(
            host="claude-code",
            instruction="Fix the typo in the docstring.\nAlso update the nearby comment.",
            target_path="/tmp/sample.py",
            selection_line_count=2,
        )

        classification = classify_request(request)

        self.assertTrue(classification.is_python_target)
        self.assertFalse(classification.safe_edit_candidate)
        self.assertNotEqual(classification.complexity, "simple")

    def test_unknown_line_span_does_not_downgrade_low_risk_request(self):
        request = RoutingRequest(
            host="claude-code",
            instruction="Fix the typo in the comment.",
            target_path="/tmp/Script.Py",
        )

        classification = classify_request(request)

        self.assertTrue(classification.is_python_target)
        self.assertFalse(classification.safe_edit_candidate)
        self.assertNotEqual(classification.complexity, "simple")

    def test_mixed_case_python_suffix_is_detected_as_python_target(self):
        request = RoutingRequest(
            host="opencode",
            instruction="Fix the typo in the docstring.",
            target_path="/tmp/SCRIPT.PY",
            selection_line_count=1,
        )

        classification = classify_request(request)

        self.assertTrue(classification.is_python_target)
        self.assertEqual(classification.complexity, "simple")


class RoutingPolicyTests(unittest.TestCase):
    def test_explicit_structured_operation_routes_to_safe_edit_with_complete_fields(self):
        decision = decide_route(
            RoutingRequest(
                host="claude-code",
                instruction="Replace the helper symbol with this snippet.",
                target_path="/tmp/sample.py",
                operation_hint="replace-symbol",
                symbol="helper",
                snippet_file="/tmp/snippet.py",
            )
        )

        self.assertEqual(decision.strategy, "safe-edit")
        self.assertEqual(decision.operation, "replace-symbol")
        self.assertTrue(decision.structured_fields_complete)

    def test_insert_before_main_without_snippet_marks_structured_fields_incomplete(self):
        decision = decide_route(
            RoutingRequest(
                host="claude-code",
                instruction="Insert this before main.",
                target_path="/tmp/sample.py",
                operation_hint="insert-before-main",
            )
        )

        self.assertEqual(decision.strategy, "safe-edit")
        self.assertEqual(decision.operation, "insert-before-main")
        self.assertFalse(decision.structured_fields_complete)

    def test_insert_after_marker_without_required_inputs_marks_structured_fields_incomplete(self):
        decision = decide_route(
            RoutingRequest(
                host="claude-code",
                instruction="Insert after the marker.",
                target_path="/tmp/sample.py",
                operation_hint="insert-after-marker",
                snippet_file="/tmp/snippet.py",
            )
        )

        self.assertEqual(decision.strategy, "safe-edit")
        self.assertEqual(decision.operation, "insert-after-marker")
        self.assertFalse(decision.structured_fields_complete)

    def test_replace_symbol_without_required_inputs_marks_structured_fields_incomplete(self):
        decision = decide_route(
            RoutingRequest(
                host="claude-code",
                instruction="Replace the helper symbol with this snippet.",
                target_path="/tmp/sample.py",
                operation_hint="replace-symbol",
                symbol="helper",
            )
        )

        self.assertEqual(decision.strategy, "safe-edit")
        self.assertEqual(decision.operation, "replace-symbol")
        self.assertFalse(decision.structured_fields_complete)

    def test_freeform_risky_python_edit_routes_to_safe_edit_without_operation(self):
        decision = decide_route(
            RoutingRequest(
                host="claude-code",
                instruction="Refactor this Python file to extract helper functions and reorder logic.",
                target_path="/tmp/sample.py",
                selection_line_count=40,
            )
        )

        self.assertEqual(decision.strategy, "safe-edit")
        self.assertIsNone(decision.operation)
        self.assertFalse(decision.structured_fields_complete)

    def test_low_risk_or_non_python_request_routes_to_direct_edit(self):
        low_risk_python = decide_route(
            RoutingRequest(
                host="claude-code",
                instruction="Fix the typo in the docstring.",
                target_path="/tmp/sample.py",
                selection_line_count=1,
            )
        )
        non_python = decide_route(
            RoutingRequest(
                host="claude-code",
                instruction="Refactor this configuration file.",
                target_path="/tmp/sample.txt",
                selection_line_count=40,
            )
        )

        self.assertEqual(low_risk_python.strategy, "direct-edit")
        self.assertEqual(non_python.strategy, "direct-edit")


if __name__ == "__main__":
    unittest.main()
