import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch


def _load_run_evals_module():
    repo_root = Path(__file__).resolve().parents[3]
    script_path = repo_root / "scripts/release/run_evals.py"
    spec = importlib.util.spec_from_file_location("run_evals_under_test", script_path)
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    spec.loader.exec_module(module)
    return module


class EvalRunnerTests(unittest.TestCase):
    def test_routing_suite_returns_json_summary(self):
        repo_root = Path(__file__).resolve().parents[3]
        script_path = repo_root / "scripts/release/run_evals.py"

        result = subprocess.run(
            [sys.executable, str(script_path), "--suite", "routing", "--json"],
            capture_output=True,
            text=True,
        )

        self.assertEqual(result.returncode, 0, msg=result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["suite"], "routing")
        self.assertEqual(payload["total"], 3)
        self.assertEqual(payload["passed"], 3)
        self.assertEqual(payload["failed"], 0)
        self.assertEqual([case["name"] for case in payload["cases"]], [
            "opencode-direct-edit-low-risk-python",
            "opencode-helper-module-explicit-marker",
            "opencode-skill-handoff-freeform-risky-python",
        ])
        self.assertTrue(all(case["passed"] for case in payload["cases"]))

    def test_skill_suite_returns_json_summary(self):
        repo_root = Path(__file__).resolve().parents[3]
        script_path = repo_root / "scripts/release/run_evals.py"

        result = subprocess.run(
            [sys.executable, str(script_path), "--suite", "skills", "--json"],
            capture_output=True,
            text=True,
        )

        self.assertEqual(result.returncode, 0, msg=result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["suite"], "skills")
        self.assertEqual(payload["total"], 2)
        self.assertEqual(payload["passed"], 2)
        self.assertEqual(payload["failed"], 0)
        self.assertEqual([case["name"] for case in payload["cases"]], [
            "python-safe-editing-skill-baseline",
            "host-routing-skill-baseline",
        ])
        self.assertTrue(all(case["passed"] for case in payload["cases"]))

    def test_python_safe_editing_skill_case_tracks_current_contract_terms(self):
        module = _load_run_evals_module()
        cases = json.loads(
            (module.REPO_ROOT / "evals/skills/opencode-skill-cases.json").read_text(encoding="utf-8")
        )

        skill_case = next(case for case in cases if case["name"] == "python-safe-editing-skill-baseline")

        self.assertEqual(
            skill_case["contains"],
            [
                "Python Safe Editing",
                "helper-module",
                "skill-handoff",
                "installer-managed",
            ],
        )

    def test_main_returns_failed_summary_when_skill_file_is_missing(self):
        module = _load_run_evals_module()
        original_cases = json.loads(
            (module.REPO_ROOT / "evals/skills/opencode-skill-cases.json").read_text(encoding="utf-8")
        )
        missing_case = {
            "name": "missing-skill-file",
            "path": "skills/does-not-exist/SKILL.md",
            "contains": ["missing marker"],
        }
        stdout = io.StringIO()

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_cases_path = Path(temp_dir) / "skill-cases.json"
            temp_cases_path.write_text(json.dumps([*original_cases, missing_case]), encoding="utf-8")

            with patch.object(module, "_load_cases", return_value=json.loads(temp_cases_path.read_text(encoding="utf-8"))):
                with redirect_stdout(stdout):
                    exit_code = module.main(["--suite", "skills", "--json"])

        payload = json.loads(stdout.getvalue())
        self.assertEqual(exit_code, 1)
        self.assertEqual(payload["suite"], "skills")
        self.assertEqual(payload["total"], 3)
        self.assertEqual(payload["passed"], 2)
        self.assertEqual(payload["failed"], 1)
        failed_case = next(case for case in payload["cases"] if case["name"] == "missing-skill-file")
        self.assertFalse(failed_case["passed"])
        self.assertEqual(
            failed_case["details"]["path"],
            str(module.REPO_ROOT / "skills/does-not-exist/SKILL.md"),
        )
        self.assertEqual(failed_case["details"]["contains"], ["missing marker"])


if __name__ == "__main__":
    unittest.main()
