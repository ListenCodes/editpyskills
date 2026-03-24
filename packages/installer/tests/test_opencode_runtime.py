from __future__ import annotations

import io
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

_REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_REPO_ROOT / "packages" / "installer" / "src"))
sys.path.insert(0, str(_REPO_ROOT / "packages" / "core" / "src"))
sys.path.insert(0, str(_REPO_ROOT / "packages" / "plugin" / "opencode" / "scaffold"))

from editpyskills.adapters.base import AdapterAction, HelperModuleInvocation
from editpyskills.adapters.opencode import OpenCodeContext
from runtime.contracts import action_to_payload, error_payload, payload_to_context
from runtime.opencode_scaffold import main


class OpenCodeRuntimeContractTests(unittest.TestCase):
    def test_payload_to_context_maps_known_fields_only(self):
        context = payload_to_context(
            {
                "instruction": "replace function body",
                "target_path": "src/app.py",
                "operation_hint": "replace-symbol",
                "symbol": "main",
                "selection_line_count": 12,
                "unknown_field": "ignored",
            }
        )

        self.assertEqual(
            context,
            OpenCodeContext(
                instruction="replace function body",
                target_path="src/app.py",
                operation_hint="replace-symbol",
                symbol="main",
                selection_line_count=12,
            ),
        )
        self.assertFalse(hasattr(context, "unknown_field"))

    def test_payload_to_context_requires_instruction_and_target_path(self):
        with self.assertRaisesRegex(ValueError, "instruction"):
            payload_to_context({"target_path": "src/app.py"})

        with self.assertRaisesRegex(ValueError, "target_path"):
            payload_to_context({"instruction": "add logging"})

    def test_payload_to_context_rejects_non_mapping_input_with_value_error(self):
        with self.assertRaisesRegex(ValueError, "mapping"):
            payload_to_context(["not", "a", "mapping"])

    def test_payload_to_context_rejects_malformed_known_optional_fields(self):
        malformed_payloads = [
            ({"instruction": "do it", "target_path": "src/app.py", "operation_hint": 3}, "operation_hint"),
            ({"instruction": "do it", "target_path": "src/app.py", "marker": ""}, "marker"),
            ({"instruction": "do it", "target_path": "src/app.py", "symbol": None}, "symbol"),
            ({"instruction": "do it", "target_path": "src/app.py", "snippet_file": []}, "snippet_file"),
            ({"instruction": "do it", "target_path": "src/app.py", "selection_line_count": "12"}, "selection_line_count"),
        ]

        for payload, field_name in malformed_payloads:
            with self.subTest(field_name=field_name):
                with self.assertRaisesRegex(ValueError, field_name):
                    payload_to_context(payload)

    def test_action_to_payload_serializes_helper_module_fields_explicitly(self):
        payload = action_to_payload(
            AdapterAction(
                host="opencode",
                strategy="safe-edit",
                execution="helper-module",
                reasons=("needs-structured-edit",),
                helper=HelperModuleInvocation(
                    module="editpyskills.cli",
                    argv=("--json", "replace-symbol", "--path", "src/app.py"),
                ),
            )
        )

        self.assertEqual(
            payload,
            {
                "host": "opencode",
                "strategy": "safe-edit",
                "execution": "helper-module",
                "reasons": ["needs-structured-edit"],
                "helper_module": "editpyskills.cli",
                "helper_argv": ["--json", "replace-symbol", "--path", "src/app.py"],
            },
        )

    def test_action_to_payload_omits_helper_fields_when_helper_is_absent(self):
        payload = action_to_payload(
            AdapterAction(
                host="opencode",
                strategy="direct-edit",
                execution="direct-edit",
                reasons=("small-change",),
                helper=None,
            )
        )

        self.assertEqual(
            payload,
            {
                "host": "opencode",
                "strategy": "direct-edit",
                "execution": "direct-edit",
                "reasons": ["small-change"],
            },
        )

    def test_error_payload_uses_stable_error_shape(self):
        self.assertEqual(
            error_payload("invalid-payload", "instruction is required"),
            {
                "kind": "invalid-payload",
                "message": "instruction is required",
            },
        )


class OpenCodeRuntimeMainTests(unittest.TestCase):
    def test_main_with_payload_json_returns_action_payload(self):
        exit_code, stdout = invoke_main(
            [
                "--payload-json",
                json.dumps(
                    {
                        "instruction": "fix typo in src/app.py",
                        "target_path": "src/app.py",
                        "selection_line_count": 1,
                    }
                ),
            ]
        )

        payload = json.loads(stdout)

        self.assertEqual(exit_code, 0)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["action"]["execution"], "direct-edit")

    def test_main_with_invalid_payload_json_returns_exit_code_2(self):
        exit_code, stdout = invoke_main(["--payload-json", "{not-json"])
        payload = json.loads(stdout)

        self.assertEqual(exit_code, 2)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["kind"], "invalid-argument")

    def test_main_with_unknown_argument_returns_json_error_contract(self):
        exit_code, stdout = invoke_main(["--unexpected"])
        payload = json.loads(stdout)

        self.assertEqual(exit_code, 2)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["kind"], "invalid-argument")
        self.assertIn("--unexpected", payload["error"]["message"])

    def test_main_reads_payload_from_stdin_when_argument_is_absent(self):
        exit_code, stdout = invoke_main(
            [],
            stdin_text=json.dumps(
                {
                    "instruction": "fix typo in src/app.py",
                    "target_path": "src/app.py",
                    "selection_line_count": 1,
                }
            ),
        )
        payload = json.loads(stdout)

        self.assertEqual(exit_code, 0)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["action"]["host"], "opencode")

    def test_main_returns_exit_code_2_for_payload_contract_error(self):
        exit_code, stdout = invoke_main(
            [
                "--payload-json",
                json.dumps(
                    {
                        "target_path": "src/app.py",
                    }
                ),
            ]
        )
        payload = json.loads(stdout)

        self.assertEqual(exit_code, 2)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["kind"], "invalid-payload")
        self.assertIn("instruction", payload["error"]["message"])

    def test_main_returns_exit_code_1_for_unexpected_runtime_failure(self):
        with patch("runtime.opencode_scaffold.build_opencode_action", side_effect=RuntimeError("boom")):
            exit_code, stdout = invoke_main(
                [
                    "--payload-json",
                    json.dumps(
                        {
                            "instruction": "fix typo in src/app.py",
                            "target_path": "src/app.py",
                            "selection_line_count": 1,
                        }
                    ),
                ]
            )

        payload = json.loads(stdout)

        self.assertEqual(exit_code, 1)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["kind"], "runtime-failure")
        self.assertIn("boom", payload["error"]["message"])

    def test_main_treats_value_error_from_action_builder_as_runtime_failure(self):
        with patch("runtime.opencode_scaffold.build_opencode_action", side_effect=ValueError("router broke")):
            exit_code, stdout = invoke_main(
                [
                    "--payload-json",
                    json.dumps(
                        {
                            "instruction": "fix typo in src/app.py",
                            "target_path": "src/app.py",
                            "selection_line_count": 1,
                        }
                    ),
                ]
            )

        payload = json.loads(stdout)

        self.assertEqual(exit_code, 1)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["kind"], "runtime-failure")
        self.assertIn("router broke", payload["error"]["message"])

    def test_main_treats_action_serialization_failure_as_runtime_failure(self):
        with patch("runtime.opencode_scaffold.action_to_payload", side_effect=ValueError("serialize broke")):
            exit_code, stdout = invoke_main(
                [
                    "--payload-json",
                    json.dumps(
                        {
                            "instruction": "fix typo in src/app.py",
                            "target_path": "src/app.py",
                            "selection_line_count": 1,
                        }
                    ),
                ]
            )

        payload = json.loads(stdout)

        self.assertEqual(exit_code, 1)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["kind"], "runtime-failure")
        self.assertIn("serialize broke", payload["error"]["message"])


def invoke_main(argv: list[str], stdin_text: str = "") -> tuple[int, str]:
    stdout = io.StringIO()
    with patch("sys.stdin", io.StringIO(stdin_text)), patch("sys.stdout", stdout):
        exit_code = main(argv)
    return exit_code, stdout.getvalue().strip()


if __name__ == "__main__":
    unittest.main()
