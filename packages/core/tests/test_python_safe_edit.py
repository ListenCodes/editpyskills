import json
import subprocess
import sys
import tempfile
import textwrap
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))

from fixture_builder import build_complex_fixture
from editpyskills.models import EditResult, SafeEditError
from editpyskills.helpers.python_safe_edit import (
    handle_insert_after_marker,
    handle_insert_before_main,
    handle_replace_symbol,
    insert_after_marker,
    module_insert_before_main,
    replace_symbol,
)
import editpyskills.helpers.python_safe_edit as python_safe_edit
from editpyskills.validation.compile_check import (
    assert_module_snippet,
    block_body_from_snippet,
    load_snippet,
    read_text,
    validate_python_path,
)
from editpyskills.validation.rollback import apply_validated_replace
from editpyskills.formatters.detect import (
    detect_formatter,
    find_project_root,
    formatter_from_config,
    run_formatter,
)

TESTS_DIR = Path(__file__).resolve().parent
DATA_DIR = TESTS_DIR / "data"


class PythonSafeEditValidationTests(unittest.TestCase):
    def test_safe_edit_error_is_runtime_error(self):
        self.assertTrue(issubclass(SafeEditError, RuntimeError))

    def test_edit_result_exposes_expected_fields(self):
        result = EditResult(
            operation="validate",
            path="sample.py",
            formatter="black",
            validated=True,
            changed=False,
            formatter_error=None,
            error=None,
        )

        self.assertEqual(result.operation, "validate")
        self.assertEqual(result.path, "sample.py")
        self.assertEqual(result.formatter, "black")
        self.assertTrue(result.validated)
        self.assertFalse(result.changed)
        self.assertIsNone(result.formatter_error)
        self.assertIsNone(result.error)

    def test_invalid_module_snippet_raises_safe_edit_error(self):
        with self.assertRaises(SafeEditError):
            assert_module_snippet("def broken(:\n    pass\n")

    def test_empty_snippet_raises_safe_edit_error(self):
        with self.assertRaises(SafeEditError):
            assert_module_snippet("")

    def test_block_body_from_snippet_accepts_valid_block_body_and_returns_original_text(self):
        snippet = "if True:\n    value = 1\n"

        self.assertEqual(block_body_from_snippet(snippet), snippet)

    def test_block_body_from_snippet_docstring_describes_return_contract(self):
        self.assertIn("return the original snippet text", block_body_from_snippet.__doc__)

    def test_block_body_from_snippet_rejects_empty_body(self):
        with self.assertRaises(SafeEditError):
            block_body_from_snippet("")

    def test_read_text_reads_file_content(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = Path(tmpdir) / "snippet.py"
            file_path.write_text("value = 1\n", encoding="utf-8")

            self.assertEqual(read_text(file_path), "value = 1\n")

    def test_load_snippet_reads_content_from_path(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = Path(tmpdir) / "snippet.py"
            file_path.write_text("return 1\n", encoding="utf-8")

            self.assertEqual(load_snippet(file_path), "return 1\n")

    def test_validate_python_path_accepts_valid_python_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = Path(tmpdir) / "sample.py"
            file_path.write_text(
                textwrap.dedent(
                    """
                    def add(a, b):
                        return a + b
                    """
                ).strip()
                + "\n",
                encoding="utf-8",
            )

            validate_python_path(file_path)

    def test_validate_python_path_rejects_invalid_python_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = Path(tmpdir) / "broken.py"
            file_path.write_text("def broken(:\n    pass\n", encoding="utf-8")

            with self.assertRaises(SafeEditError):
                validate_python_path(file_path)


class FormatterDetectionTests(unittest.TestCase):
    def test_find_project_root_recognizes_ruff_toml(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            project_root = Path(tmpdir)
            (project_root / "ruff.toml").write_text("line-length = 88\n", encoding="utf-8")
            target_path = project_root / "pkg" / "sample.py"
            target_path.parent.mkdir(parents=True)
            target_path.write_text("x=1\n", encoding="utf-8")

            self.assertEqual(find_project_root(target_path), project_root)

    def test_formatter_from_config_returns_black_for_pyproject_black(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            project_root = Path(tmpdir)
            (project_root / "pyproject.toml").write_text(
                "[tool.black]\nline-length = 88\n",
                encoding="utf-8",
            )
            target_path = project_root / "pkg" / "sample.py"
            target_path.parent.mkdir(parents=True)
            target_path.write_text("x=1\n", encoding="utf-8")

            self.assertEqual(formatter_from_config(target_path), "black")

    def test_formatter_from_config_returns_ruff_for_pyproject_ruff(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            project_root = Path(tmpdir)
            (project_root / "pyproject.toml").write_text(
                "[tool.ruff]\nline-length = 88\n",
                encoding="utf-8",
            )
            target_path = project_root / "pkg" / "sample.py"
            target_path.parent.mkdir(parents=True)
            target_path.write_text("x=1\n", encoding="utf-8")

            self.assertEqual(formatter_from_config(target_path), "ruff")

    def test_formatter_from_config_returns_ruff_for_ruff_toml(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            project_root = Path(tmpdir)
            (project_root / "ruff.toml").write_text("line-length = 88\n", encoding="utf-8")
            target_path = project_root / "pkg" / "sample.py"
            target_path.parent.mkdir(parents=True)
            target_path.write_text("x=1\n", encoding="utf-8")

            self.assertEqual(formatter_from_config(target_path), "ruff")

    def test_formatter_from_config_returns_ruff_for_dot_ruff_toml(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            project_root = Path(tmpdir)
            (project_root / ".ruff.toml").write_text("line-length = 88\n", encoding="utf-8")
            target_path = project_root / "pkg" / "sample.py"
            target_path.parent.mkdir(parents=True)
            target_path.write_text("x=1\n", encoding="utf-8")

            self.assertEqual(formatter_from_config(target_path), "ruff")

    def test_detect_formatter_prefers_declared_ruff_over_declared_black(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            project_root = Path(tmpdir)
            (project_root / "pyproject.toml").write_text(
                "[tool.black]\nline-length = 88\n",
                encoding="utf-8",
            )
            (project_root / "ruff.toml").write_text("line-length = 88\n", encoding="utf-8")
            target_path = project_root / "pkg" / "sample.py"
            target_path.parent.mkdir(parents=True)
            target_path.write_text("x=1\n", encoding="utf-8")

            with patch(
                "editpyskills.formatters.detect.command_on_path",
                side_effect=lambda command: command in {"ruff", "black"},
            ):
                self.assertEqual(detect_formatter(target_path), "ruff")

    def test_detect_formatter_prefers_declared_black_over_available_ruff(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            project_root = Path(tmpdir)
            (project_root / "pyproject.toml").write_text(
                "[tool.black]\nline-length = 88\n",
                encoding="utf-8",
            )
            target_path = project_root / "pkg" / "sample.py"
            target_path.parent.mkdir(parents=True)
            target_path.write_text("x=1\n", encoding="utf-8")

            with patch(
                "editpyskills.formatters.detect.command_on_path",
                side_effect=lambda command: command in {"ruff", "black"},
            ):
                self.assertEqual(detect_formatter(target_path), "black")

    def test_detect_formatter_falls_back_to_available_formatter_or_none(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target_path = Path(tmpdir) / "sample.py"
            target_path.write_text("x=1\n", encoding="utf-8")

            with patch(
                "editpyskills.formatters.detect.command_on_path",
                side_effect=lambda command: command == "ruff",
            ):
                self.assertEqual(detect_formatter(target_path), "ruff")

            with patch(
                "editpyskills.formatters.detect.command_on_path",
                side_effect=lambda command: command == "black",
            ):
                self.assertEqual(detect_formatter(target_path), "black")

            with patch(
                "editpyskills.formatters.detect.command_on_path",
                return_value=False,
            ):
                self.assertEqual(detect_formatter(target_path), "none")

    def test_run_formatter_none_returns_none_tuple(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target_path = Path(tmpdir) / "sample.py"
            target_path.write_text("x=1\n", encoding="utf-8")

            self.assertEqual(run_formatter(target_path, formatter="none"), ("none", None))

    def test_run_formatter_returns_error_tuple_when_explicit_formatter_is_missing(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target_path = Path(tmpdir) / "sample.py"
            target_path.write_text("x=1\n", encoding="utf-8")

            with patch(
                "editpyskills.formatters.detect.subprocess.run",
                side_effect=FileNotFoundError,
            ):
                formatter_name, formatter_error = run_formatter(target_path, formatter="black")

            self.assertEqual(formatter_name, "black")
            self.assertEqual(formatter_error, "black command not found")


class TransactionalReplaceTests(unittest.TestCase):
    def test_apply_validated_replace_keeps_original_file_when_validator_raises(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target_path = Path(tmpdir) / "sample.py"
            target_path.write_text("value = 1\n", encoding="utf-8")

            def failing_validator(path: Path) -> None:
                raise SafeEditError(f"invalid: {path.name}")

            with self.assertRaises(SafeEditError):
                apply_validated_replace(
                    target_path=target_path,
                    new_text="value = 2\n",
                    formatter="none",
                    validator=failing_validator,
                )

            self.assertEqual(target_path.read_text(encoding="utf-8"), "value = 1\n")

    def test_apply_validated_replace_replaces_target_on_validator_success(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target_path = Path(tmpdir) / "sample.py"
            target_path.write_text("value = 1\n", encoding="utf-8")
            validated_paths = []

            def passing_validator(path: Path) -> None:
                validated_paths.append(path)
                self.assertEqual(path.read_text(encoding="utf-8"), "value = 2\n")

            formatter_name, formatter_error = apply_validated_replace(
                target_path=target_path,
                new_text="value = 2\n",
                formatter="none",
                validator=passing_validator,
            )

            self.assertEqual((formatter_name, formatter_error), ("none", None))
            self.assertEqual(target_path.read_text(encoding="utf-8"), "value = 2\n")
            self.assertEqual(len(validated_paths), 1)
            self.assertNotEqual(validated_paths[0], target_path)


class CliWiringTests(unittest.TestCase):
    def _run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        root_dir = TESTS_DIR.parents[2]
        env = dict(subprocess.os.environ)
        env["PYTHONPATH"] = str(root_dir / "packages" / "core" / "src")
        return subprocess.run(
            [sys.executable, "-m", "editpyskills.cli", *args],
            capture_output=True,
            text=True,
            cwd=root_dir,
            env=env,
        )

    def test_cli_json_insert_before_main_returns_success_payload(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target = build_complex_fixture(Path(tmpdir) / "complex_fixture.py")
            snippet_path = DATA_DIR / "inserted_feature.py"

            completed = self._run_cli(
                "--json",
                "insert-before-main",
                "--path",
                str(target),
                "--snippet-file",
                str(snippet_path),
            )

            self.assertEqual(completed.returncode, 0, msg=completed.stderr)
            payload = json.loads(completed.stdout)
            self.assertEqual(payload["operation"], "insert-before-main")
            self.assertEqual(payload["path"], str(target))
            self.assertIn(payload["formatter"], {"none", "black", "ruff"})
            self.assertTrue(payload["validated"])
            self.assertTrue(payload["changed"])
            self.assertIn("def inserted_feature", target.read_text(encoding="utf-8"))
            self.assertIsNone(payload["error"])

    def test_cli_json_failure_returns_error_contract(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target = build_complex_fixture(Path(tmpdir) / "complex_fixture.py")
            snippet_path = Path(tmpdir) / "snippet.py"
            snippet_path.write_text("value = 1\n", encoding="utf-8")

            completed = self._run_cli(
                "--json",
                "insert-after-marker",
                "--path",
                str(target),
                "--marker",
                "# DOES-NOT-EXIST",
                "--snippet-file",
                str(snippet_path),
            )

            self.assertEqual(completed.returncode, 1)
            payload = json.loads(completed.stdout)
            self.assertEqual(payload["operation"], "insert-after-marker")
            self.assertEqual(payload["path"], str(target))
            self.assertEqual(payload["formatter"], "none")
            self.assertFalse(payload["validated"])
            self.assertFalse(payload["changed"])
            self.assertIsNone(payload["formatter_error"])
            self.assertIn("marker not found", payload["error"])

    def test_cli_json_replace_symbol_routes_to_replace_handler(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target = build_complex_fixture(Path(tmpdir) / "complex_fixture.py")
            snippet_path = Path(tmpdir) / "replacement.py"
            snippet_path.write_text(
                textwrap.dedent(
                    """
                    def helper_scale(value: int) -> int:
                        return value * 5
                    """
                ).strip()
                + "\n",
                encoding="utf-8",
            )

            completed = self._run_cli(
                "--json",
                "replace-symbol",
                "--path",
                str(target),
                "--symbol",
                "helper_scale",
                "--snippet-file",
                str(snippet_path),
            )

            self.assertEqual(completed.returncode, 0, msg=completed.stderr)
            payload = json.loads(completed.stdout)
            self.assertEqual(payload["operation"], "replace-symbol")
            self.assertEqual(payload["path"], str(target))
            self.assertTrue(payload["validated"])
            self.assertTrue(payload["changed"])
            self.assertIn("return value * 5", target.read_text(encoding="utf-8"))

    def test_cli_json_flag_after_subcommand_returns_success_payload(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target = build_complex_fixture(Path(tmpdir) / "complex_fixture.py")
            snippet_path = DATA_DIR / "inserted_feature.py"

            completed = self._run_cli(
                "insert-before-main",
                "--path",
                str(target),
                "--snippet-file",
                str(snippet_path),
                "--json",
            )

            self.assertEqual(completed.returncode, 0, msg=completed.stderr)
            payload = json.loads(completed.stdout)
            self.assertEqual(payload["operation"], "insert-before-main")
            self.assertEqual(payload["path"], str(target))
            self.assertTrue(payload["validated"])
            self.assertTrue(payload["changed"])

    def test_cli_json_parse_failure_returns_error_contract(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target = build_complex_fixture(Path(tmpdir) / "complex_fixture.py")
            snippet_path = DATA_DIR / "inserted_feature.py"

            completed = self._run_cli(
                "--json",
                "insert-after-marker",
                "--path",
                str(target),
                "--snippet-file",
                str(snippet_path),
            )

            self.assertEqual(completed.returncode, 1)
            payload = json.loads(completed.stdout)
            self.assertEqual(payload["operation"], "insert-after-marker")
            self.assertEqual(payload["path"], str(target))
            self.assertEqual(payload["formatter"], "none")
            self.assertFalse(payload["validated"])
            self.assertFalse(payload["changed"])
            self.assertIsNone(payload["formatter_error"])
            self.assertIn("required: --marker", payload["error"])
            self.assertEqual(completed.stderr, "")

    def test_cli_without_json_emits_text_success_output(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target = build_complex_fixture(Path(tmpdir) / "complex_fixture.py")
            snippet_path = DATA_DIR / "inserted_feature.py"

            completed = self._run_cli(
                "insert-before-main",
                "--path",
                str(target),
                "--snippet-file",
                str(snippet_path),
            )

            self.assertEqual(completed.returncode, 0, msg=completed.stderr)
            self.assertEqual(completed.stdout.strip(), f"insert-before-main succeeded: {target}")
            with self.assertRaises(json.JSONDecodeError):
                json.loads(completed.stdout)


class HelperOperationTests(unittest.TestCase):
    def test_insert_before_main_inserts_module_snippet_above_main_guard(self):
        original = (
            "from __future__ import annotations\n\n"
            "def existing() -> str:\n"
            "    return \"ok\"\n\n"
            "if __name__ == \"__main__\":\n"
            "    print(existing())\n"
        )
        snippet = load_snippet(DATA_DIR / "inserted_feature.py")

        updated = module_insert_before_main(original, snippet)

        self.assertIn("def inserted_feature(flag: bool) -> str:\n", updated)
        self.assertLess(updated.index("def inserted_feature"), updated.index("if __name__ == \"__main__\":"))

    def test_insert_before_main_reads_inserted_feature_from_portable_test_data_path(self):
        snippet_path = DATA_DIR / "inserted_feature.py"

        self.assertTrue(snippet_path.exists())
        self.assertIn("def inserted_feature", load_snippet(snippet_path))

    def test_module_insert_before_main_preserves_crlf_newlines(self):
        original = (
            "from __future__ import annotations\r\n\r\n"
            "def existing() -> str:\r\n"
            "    return \"ok\"\r\n\r\n"
            "if __name__ == \"__main__\":\r\n"
            "    print(existing())\r\n"
        )
        snippet = "def inserted_feature() -> str:\n    return \"ok\"\n"

        updated = module_insert_before_main(original, snippet)

        self.assertIn("def inserted_feature() -> str:\r\n    return \"ok\"\r\n", updated)
        self.assertIn("\r\n\r\nif __name__ == \"__main__\":", updated)
        self.assertNotIn("\n\nif __name__ == \"__main__\":", updated.replace("\r\n", ""))

    def test_insert_after_marker_reindents_nested_code(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target = build_complex_fixture(Path(tmpdir) / "complex_fixture.py")
            snippet = "hook_size = len(items)\nself.event_log.append(f\"hook:{hook_size}\")\n"

            updated = insert_after_marker(
                target.read_text(encoding="utf-8"),
                "# SAFE-EDIT-HOOK",
                snippet,
            )

            self.assertIn("                hook_size = len(items)", updated)
            self.assertIn('                self.event_log.append(f"hook:{hook_size}")', updated)

    def test_insert_after_marker_matches_only_exact_marker_line(self):
        original = (
            "def outer() -> None:\n"
            "    if True:\n"
            "        note = \"# SAFE-EDIT-HOOK inside string\"\n"
            "        # SAFE-EDIT-HOOK\n"
            "        return\n"
        )
        snippet = "value = 1\n"

        updated = insert_after_marker(original, "# SAFE-EDIT-HOOK", snippet)

        self.assertIn("        # SAFE-EDIT-HOOK\n        value = 1\n", updated)
        self.assertNotIn('note = "# SAFE-EDIT-HOOK inside string"\n        value = 1\n', updated)

    def test_replace_symbol_rewrites_method(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target = build_complex_fixture(Path(tmpdir) / "complex_fixture.py")
            replacement = (
                "def orchestrate(self, items: list[int]) -> dict[str, int]:\n"
                "    values = []\n"
                "    for item in items:\n"
                "        if item <= 0:\n"
                "            continue\n"
                "        values.append(item * 10)\n"
                '    self.metrics["processed"] += len(values)\n'
                '    return {"count": len(values), "summary": sum(values), "average": int(sum(values) / len(values)) if values else 0}\n'
            )

            updated = replace_symbol(
                target.read_text(encoding="utf-8"),
                "Orchestrator.orchestrate",
                replacement,
            )

            self.assertIn("values.append(item * 10)", updated)
            self.assertNotIn("prepared = self._prepare", updated)

    def test_replace_symbol_rejects_mismatched_replacement_symbol_name(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target = build_complex_fixture(Path(tmpdir) / "complex_fixture.py")
            replacement = (
                "def wrong_name(self, items: list[int]) -> dict[str, int]:\n"
                '    return {"count": 0, "summary": 0, "average": 0}\n'
            )

            with self.assertRaises(SafeEditError):
                replace_symbol(
                    target.read_text(encoding="utf-8"),
                    "Orchestrator.orchestrate",
                    replacement,
                )

    def test_replace_symbol_preserves_crlf_newlines(self):
        original = (
            "class Orchestrator:\r\n"
            "    def orchestrate(self, items: list[int]) -> dict[str, int]:\r\n"
            '        return {"count": len(items)}\r\n\r\n'
            "def helper() -> int:\r\n"
            "    return 1\r\n"
        )
        replacement = (
            "def orchestrate(self, items: list[int]) -> dict[str, int]:\n"
            '    return {"count": len(items), "summary": sum(items)}\n'
        )

        updated = replace_symbol(original, "Orchestrator.orchestrate", replacement)

        self.assertIn(
            "    def orchestrate(self, items: list[int]) -> dict[str, int]:\r\n"
            '        return {"count": len(items), "summary": sum(items)}\r\n',
            updated,
        )
        self.assertIn("\r\n\r\ndef helper() -> int:\r\n", updated)
        self.assertNotIn("\n", updated.replace("\r\n", ""))

    def test_handle_insert_before_main_uses_find_project_root(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target = build_complex_fixture(Path(tmpdir) / "complex_fixture.py")
            snippet_path = DATA_DIR / "inserted_feature.py"
            expected_root = Path(tmpdir)
            args = Namespace(path=str(target), snippet_file=str(snippet_path))

            with patch.object(python_safe_edit, "find_project_root", return_value=expected_root) as mocked_find_root, patch.object(
                python_safe_edit,
                "detect_formatter",
                return_value="none",
            ):
                result = handle_insert_before_main(args)

            mocked_find_root.assert_called_once_with(target)
            self.assertEqual(result["operation"], "insert-before-main")
            self.assertEqual(result["formatter"], "none")

    def test_handle_insert_before_main_keeps_original_file_when_validation_fails_after_replace_attempt(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            target = build_complex_fixture(Path(tmpdir) / "complex_fixture.py")
            snippet_path = Path(tmpdir) / "syntactically_valid_module_snippet.py"
            original = target.read_text(encoding="utf-8")
            snippet_path.write_text("await helper_scale(1)\n", encoding="utf-8")
            args = Namespace(
                path=str(target),
                snippet_file=str(snippet_path),
            )

            with self.assertRaises(SafeEditError):
                handle_insert_before_main(args)

            validate_python_path(target)
            self.assertEqual(target.read_text(encoding="utf-8"), original)


if __name__ == "__main__":
    unittest.main()
