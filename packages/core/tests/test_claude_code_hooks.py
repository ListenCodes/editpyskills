import contextlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from editpyskills.hosts.claude_code_hooks import handle_pre_tool_use, handle_user_prompt_submit


class ClaudeCodeHookRuntimeTests(unittest.TestCase):
    def test_runtime_copy_matches_shared_runtime(self):
        repo_root = Path(__file__).resolve().parents[3]
        shared_runtime = repo_root / "packages" / "core" / "src" / "editpyskills" / "hosts" / "claude_code_hooks.py"
        managed_runtime = repo_root / "packages" / "plugin" / "claude-code" / "runtime" / "claude_code_hooks.py"

        self.assertEqual(shared_runtime.read_text(encoding="utf-8"), managed_runtime.read_text(encoding="utf-8"))

    def test_user_prompt_submit_returns_additional_context_for_structural_python_prompt(self):
        payload = {
            "hook_event_name": "UserPromptSubmit",
            "cwd": "/repo",
            "prompt": "Refactor src/app.py into helper classes",
        }

        result = handle_user_prompt_submit(payload)
        additional_context = result["hookSpecificOutput"]["additionalContext"]

        self.assertEqual(result["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")
        self.assertIn("python-safe-editing", additional_context)
        self.assertIn("helper-module", additional_context)
        self.assertIn("skill-handoff", additional_context)
        self.assertIn("ad-hoc Edit/Write", additional_context)
        self.assertIn("supported operations", additional_context)
        self.assertIn("insert-before-main", additional_context)
        self.assertIn("insert-before-main", additional_context)
        self.assertIn("insert-after-marker", additional_context)
        self.assertIn("likely", additional_context)

    def test_user_prompt_submit_returns_additional_context_for_replace_symbol_python_prompt(self):
        payload = {
            "hook_event_name": "UserPromptSubmit",
            "cwd": "/repo",
            "prompt": "Replace symbol in src/app.py from OldName to NewName",
        }

        result = handle_user_prompt_submit(payload)
        additional_context = result["hookSpecificOutput"]["additionalContext"]

        self.assertEqual(result["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")
        self.assertIn("python-safe-editing", additional_context)
        self.assertIn("replace-symbol", additional_context)
        self.assertIn("likely", additional_context)
        self.assertIn("heuristic", additional_context)
        self.assertNotIn("must use", additional_context)

    def test_user_prompt_submit_returns_none_for_non_python_prompt(self):
        payload = {
            "hook_event_name": "UserPromptSubmit",
            "cwd": "/repo",
            "prompt": "Summarize the release notes",
        }

        self.assertIsNone(handle_user_prompt_submit(payload))

    def test_user_prompt_submit_ignores_cwd_and_other_path_like_fields_without_prompt_match(self):
        payload = {
            "hook_event_name": "UserPromptSubmit",
            "cwd": "/repo/src/app.py",
            "prompt": "Summarize the release notes",
            "file_path": "/repo/src/worker.py",
            "transcript_path": "/repo/logs/session.py",
        }

        self.assertIsNone(handle_user_prompt_submit(payload))

    def test_user_prompt_submit_uses_prompt_text_even_without_python_like_path_fields(self):
        payload = {
            "hook_event_name": "UserPromptSubmit",
            "cwd": "",
            "prompt": "Refactor src/app.py into helper functions",
            "file_path": "/repo/README.md",
            "transcript_path": "",
        }

        result = handle_user_prompt_submit(payload)
        additional_context = result["hookSpecificOutput"]["additionalContext"]

        self.assertEqual(result["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")
        self.assertIn("python-safe-editing", additional_context)
        self.assertIn("heuristic", additional_context)

    def test_pre_tool_use_allows_small_python_edit(self):
        payload = {
            "hook_event_name": "PreToolUse",
            "tool_name": "Edit",
            "tool_input": {
                "file_path": "/repo/app.py",
                "old_string": "typo",
                "new_string": "type",
                "replace_all": False,
            },
        }

        result = handle_pre_tool_use(payload)

        self.assertEqual(result["hookSpecificOutput"]["hookEventName"], "PreToolUse")
        self.assertEqual(result["hookSpecificOutput"]["permissionDecision"], "allow")

    def test_pre_tool_use_asks_before_structural_python_edit_with_shared_reroute_guidance(self):
        payload = {
            "hook_event_name": "PreToolUse",
            "tool_name": "Edit",
            "tool_input": {
                "file_path": "/repo/app.py",
                "old_string": "old_name",
                "new_string": "new_name",
                "replace_all": True,
            },
        }

        result = handle_pre_tool_use(payload)
        additional_context = result["hookSpecificOutput"]["additionalContext"]

        self.assertEqual(result["hookSpecificOutput"]["hookEventName"], "PreToolUse")
        self.assertEqual(result["hookSpecificOutput"]["permissionDecision"], "ask")
        self.assertIn("python-safe-editing", additional_context)
        self.assertIn("helper-module", additional_context)
        self.assertIn("skill-handoff", additional_context)
        self.assertIn("ad-hoc Edit/Write", additional_context)
        self.assertIn("supported operations", additional_context)
        self.assertIn("required structured fields", additional_context)
        self.assertIn("instead of inventing helper arguments", additional_context)

    def test_pre_tool_use_asks_before_structural_python_write_with_shared_reroute_guidance(self):
        payload = {
            "hook_event_name": "PreToolUse",
            "tool_name": "Write",
            "tool_input": {
                "file_path": "/repo/app.py",
                "content": "\n".join(["def a():\n    pass"] * 80),
            },
        }

        result = handle_pre_tool_use(payload)
        additional_context = result["hookSpecificOutput"]["additionalContext"]

        self.assertEqual(result["hookSpecificOutput"]["hookEventName"], "PreToolUse")
        self.assertEqual(result["hookSpecificOutput"]["permissionDecision"], "ask")
        self.assertIn("python-safe-editing", additional_context)
        self.assertIn("helper-module", additional_context)
        self.assertIn("skill-handoff", additional_context)
        self.assertIn("ad-hoc Edit/Write", additional_context)
        self.assertIn("supported operations", additional_context)
        self.assertIn("required structured fields", additional_context)
        self.assertIn("instead of inventing helper arguments", additional_context)

    def test_pre_tool_use_allows_small_python_write(self):
        payload = {
            "hook_event_name": "PreToolUse",
            "tool_name": "Write",
            "tool_input": {
                "file_path": "/repo/app.py",
                "content": "print('ok')\n",
            },
        }

        result = handle_pre_tool_use(payload)

        self.assertEqual(result["hookSpecificOutput"]["hookEventName"], "PreToolUse")
        self.assertEqual(result["hookSpecificOutput"]["permissionDecision"], "allow")

    def test_pre_tool_use_returns_none_for_non_python_target(self):
        payload = {
            "hook_event_name": "PreToolUse",
            "tool_name": "Write",
            "tool_input": {
                "file_path": "/repo/README.md",
                "content": "docs",
            },
        }

        self.assertIsNone(handle_pre_tool_use(payload))

    def test_main_dispatch_reads_stdin_and_emits_json_for_exact_event_name(self):
        payload = {
            "hook_event_name": "UserPromptSubmit",
            "cwd": "/repo",
            "prompt": "Rewrite src/app.py",
        }

        stdout = invoke_hook_main(payload)
        parsed = json.loads(stdout)

        self.assertEqual(parsed["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")

    def test_launcher_smoke_test_runs_without_source_root_checkout(self):
        stdout = invoke_launcher_from_managed_tree(
            script_name="user_prompt_submit.py",
            payload={
                "hook_event_name": "UserPromptSubmit",
                "cwd": "/repo",
                "prompt": "Refactor src/app.py",
            },
        )
        parsed = json.loads(stdout)

        self.assertEqual(parsed["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")

    def test_pre_tool_use_launcher_smoke_test_runs_from_managed_tree(self):
        stdout = invoke_launcher_from_managed_tree(
            script_name="pre_tool_use.py",
            payload={
                "hook_event_name": "PreToolUse",
                "tool_name": "Edit",
                "tool_input": {
                    "file_path": "/repo/app.py",
                    "old_string": "typo",
                    "new_string": "type",
                    "replace_all": False,
                },
            },
        )
        parsed = json.loads(stdout)

        self.assertEqual(parsed["hookSpecificOutput"]["hookEventName"], "PreToolUse")
        self.assertEqual(parsed["hookSpecificOutput"]["permissionDecision"], "allow")

    def test_managed_runtime_package_import_succeeds_without_top_level_runtime_module(self):
        stdout = invoke_runtime_package_import_from_managed_tree()
        parsed = json.loads(stdout)

        self.assertEqual(parsed["handle_user_prompt_submit"], "handle_user_prompt_submit")
        self.assertEqual(parsed["handle_pre_tool_use"], "handle_pre_tool_use")
        self.assertEqual(parsed["main"], "main")


def invoke_hook_main(payload: dict[str, object]) -> str:
    command = [
        sys.executable,
        "-c",
        (
            "from editpyskills.hosts.claude_code_hooks import main; "
            "raise SystemExit(main([]))"
        ),
    ]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
    result = subprocess.run(
        command,
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        env=env,
        check=False,
    )
    if result.returncode != 0:
        raise AssertionError(result.stderr or result.stdout)
    return result.stdout.strip()


def invoke_launcher_from_managed_tree(script_name: str, payload: dict[str, object]) -> str:
    with temporary_managed_tree() as managed_root:
        managed_hooks = managed_root / "hooks"
        command = [sys.executable, str(managed_hooks / script_name)]
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        result = subprocess.run(
            command,
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            cwd=managed_root.parent,
            env=env,
            check=False,
        )
        if result.returncode != 0:
            raise AssertionError(result.stderr or result.stdout)
        return result.stdout.strip()


def invoke_runtime_package_import_from_managed_tree() -> str:
    with temporary_managed_tree() as managed_root:
        command = [
            sys.executable,
            "-c",
            (
                "import json, sys; "
                "sys.path.insert(0, sys.argv[1]); "
                "import runtime; "
                "print(json.dumps({"
                "'handle_user_prompt_submit': runtime.handle_user_prompt_submit.__name__, "
                "'handle_pre_tool_use': runtime.handle_pre_tool_use.__name__, "
                "'main': runtime.main.__name__"
                "}))"
            ),
            str(managed_root),
        ]
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        result = subprocess.run(
            command,
            text=True,
            capture_output=True,
            cwd=managed_root.parent,
            env=env,
            check=False,
        )
        if result.returncode != 0:
            raise AssertionError(result.stderr or result.stdout)
        return result.stdout.strip()


@contextlib.contextmanager
def temporary_managed_tree():
    repo_root = Path(__file__).resolve().parents[3]
    hooks_root = repo_root / "packages" / "plugin" / "claude-code" / "hooks"
    runtime_root = repo_root / "packages" / "plugin" / "claude-code" / "runtime"

    with tempfile.TemporaryDirectory() as tmp:
        managed_root = Path(tmp) / "managed"
        managed_hooks = managed_root / "hooks"
        managed_runtime = managed_root / "runtime"
        managed_hooks.mkdir(parents=True)
        managed_runtime.mkdir(parents=True)

        for name in ("_bootstrap.py", "user_prompt_submit.py", "pre_tool_use.py"):
            shutil.copy2(hooks_root / name, managed_hooks / name)
        for name in ("__init__.py", "claude_code_hooks.py"):
            shutil.copy2(runtime_root / name, managed_runtime / name)

        yield managed_root


if __name__ == "__main__":
    unittest.main()
