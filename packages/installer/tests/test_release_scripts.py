import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch


def _load_build_release_module():
    repo_root = Path(__file__).resolve().parents[3]
    script_path = repo_root / "scripts/release/build_release.py"
    spec = importlib.util.spec_from_file_location("build_release_under_test", script_path)
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    spec.loader.exec_module(module)
    return module


class ReleaseScriptTests(unittest.TestCase):
    def _run_python_release(self) -> subprocess.CompletedProcess[str]:
        repo_root = Path(__file__).resolve().parents[3]
        script_path = repo_root / "scripts/release/build_release.py"
        return subprocess.run(
            [sys.executable, str(script_path), "--json"],
            capture_output=True,
            text=True,
        )

    def _run_node_release(self) -> subprocess.CompletedProcess[str]:
        repo_root = Path(__file__).resolve().parents[3]
        script_path = repo_root / "scripts/release/build_release.mjs"
        return subprocess.run(
            ["node", str(script_path), "--json"],
            capture_output=True,
            text=True,
        )

    def _cleanup_artifact(self, artifact_path: Path) -> None:
        artifact_path.unlink(missing_ok=True)
        if artifact_path.parent.exists() and not any(artifact_path.parent.iterdir()):
            artifact_path.parent.rmdir()

    def _assert_release_payload(self, result: subprocess.CompletedProcess[str]) -> None:
        self.assertEqual(result.returncode, 0, msg=result.stderr or result.stdout)
        self.assertEqual(result.stderr, "")
        payload = json.loads(result.stdout)
        self.assertTrue(payload["success"])
        self.assertTrue(payload["local_only"])
        self.assertFalse(payload["published"])
        self.assertEqual(payload["included_paths"], [
            "README.md",
            "DESIGN.md",
            "packages/core",
            "packages/installer",
            "packages/plugin",
            "skills",
            "scripts/install",
            "scripts/uninstall",
            "scripts/doctor",
            "scripts/release",
            "evals",
        ])
        self.assertEqual(payload["evals"]["routing"]["failed"], 0)
        self.assertEqual(payload["evals"]["skills"]["failed"], 0)

        artifact_path = Path(payload["artifact_path"])
        try:
            self.assertTrue(artifact_path.exists())
            self.assertEqual(artifact_path.suffix, ".zip")
            with zipfile.ZipFile(artifact_path) as archive:
                names = set(archive.namelist())
            self.assertIn("README.md", names)
            self.assertIn("DESIGN.md", names)
            self.assertIn("packages/core/src/editpyskills/adapters/opencode.py", names)
            self.assertIn("packages/installer/src/editpyskills_installer/cli.py", names)
            self.assertIn("packages/plugin/opencode/manifest.json", names)
            self.assertIn("skills/python-safe-editing/SKILL.md", names)
            self.assertIn("scripts/release/run_evals.py", names)
            self.assertIn("evals/routing/opencode-routing-cases.json", names)
        finally:
            self._cleanup_artifact(artifact_path)

    def test_python_release_script_emits_local_artifact_json(self):
        result = self._run_python_release()
        self._assert_release_payload(result)

    def test_node_release_wrapper_emits_local_artifact_json(self):
        result = self._run_node_release()
        self._assert_release_payload(result)

    def test_main_reports_unsuccessful_release_when_any_eval_fails(self):
        module = _load_build_release_module()
        stdout = io.StringIO()
        failing_summary = {"suite": "skills", "total": 1, "passed": 0, "failed": 1, "cases": []}
        passing_summary = {"suite": "routing", "total": 1, "passed": 1, "failed": 0, "cases": []}

        with tempfile.TemporaryDirectory() as temp_dir:
            artifact_path = Path(temp_dir) / "release.zip"
            with patch.object(module, "ARTIFACT_PATH", artifact_path):
                with patch.object(module, "DIST_ROOT", artifact_path.parent):
                    with patch.object(module, "_run_eval_suite", side_effect=[passing_summary, failing_summary]):
                        with redirect_stdout(stdout):
                            exit_code = module.main(["--json"])

        payload = json.loads(stdout.getvalue())
        self.assertEqual(exit_code, 1)
        self.assertFalse(payload["success"])
        self.assertTrue(payload["local_only"])
        self.assertFalse(payload["published"])
        self.assertEqual(payload["evals"]["routing"]["failed"], 0)
        self.assertEqual(payload["evals"]["skills"]["failed"], 1)


if __name__ == "__main__":
    unittest.main()
