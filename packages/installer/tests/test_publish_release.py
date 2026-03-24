import hashlib
import importlib.util
import io
import json
import shlex
import subprocess
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


class CompletedProcess(SimpleNamespace):
    pass


class PublishReleaseScriptTests(unittest.TestCase):
    def _load_module(self):
        repo_root = Path(__file__).resolve().parents[3]
        script_path = repo_root / "scripts/release/publish_release.py"
        spec = importlib.util.spec_from_file_location("publish_release_under_test", script_path)
        if spec is None or spec.loader is None:
            raise ImportError(f"Unable to load publish_release module from {script_path}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def _invoke_main(self, module, argv):
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            exit_code = module.main(argv)
        return exit_code, stdout.getvalue()

    def _assert_argument_error(self, payload, *, message_fragment=None):
        self.assertEqual(payload["kind"], "argument-error")
        self.assertIn("message", payload)
        if message_fragment is not None:
            self.assertIn(message_fragment, payload["message"])

    def _assert_build_not_called_for_argument_error(self, mock_loader):
        self.assertEqual(mock_loader.call_count, 0)

    def _build_result(
        self,
        source_artifact: Path,
        success: bool,
        *,
        eval_failures: bool = False,
        message: str | None = None,
    ):
        routing = {"passed": 1, "failed": 0, "total": 1, "cases": []}
        skills = {"passed": 2, "failed": 0, "total": 2, "cases": []}
        if eval_failures:
            routing = {
                "passed": 0,
                "failed": 1,
                "total": 1,
                "cases": [{"id": "routing-case", "message": "routing mismatch for nested package edit"}],
            }
            skills = {
                "passed": 1,
                "failed": 1,
                "total": 2,
                "cases": [{"id": "skills-case", "message": "skill contract missing safe-edit handoff"}],
            }
        result = {
            "success": success,
            "local_only": True,
            "published": False,
            "artifact_path": str(source_artifact),
            "evals": {
                "routing": routing,
                "skills": skills,
            },
        }
        if message is not None:
            result["message"] = message
        return result

    def test_dry_run_json_payload_copies_artifact_into_publication_root(self):
        module = self._load_module()

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_dir = Path(temp_dir)
            source_artifact = temp_dir / "editpyskills-local-release.zip"
            publication_root = temp_dir / "dist" / "publication"
            with zipfile.ZipFile(source_artifact, "w") as archive:
                archive.writestr("README.md", "release contents")

            fake_build_module = SimpleNamespace(
                build_release=lambda: self._build_result(source_artifact, success=True)
            )

            stdout = io.StringIO()
            with patch.object(module, "REPO_ROOT", temp_dir), patch.object(
                module, "_load_build_release_module", return_value=fake_build_module
            ):
                with redirect_stdout(stdout):
                    exit_code = module.main(["--version", "0.1.0", "--json"])

            self.assertEqual(exit_code, 0)
            payload = json.loads(stdout.getvalue())
            expected_artifact = publication_root / "editpyskills-v0.1.0.zip"
            self.assertTrue(payload["success"])
            self.assertTrue(payload["prepared"])
            self.assertFalse(payload["published"])
            self.assertEqual(payload["version"], "0.1.0")
            self.assertEqual(payload["tag"], "v0.1.0")
            self.assertEqual(Path(payload["artifact_path"]), expected_artifact)
            self.assertTrue(expected_artifact.exists())
            with zipfile.ZipFile(expected_artifact) as archive:
                self.assertIn("README.md", archive.namelist())

    def test_dry_run_json_payload_preserves_failed_local_build_outcome(self):
        module = self._load_module()

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_dir = Path(temp_dir)
            source_artifact = temp_dir / "editpyskills-local-release.zip"
            publication_root = temp_dir / "dist" / "publication"
            with zipfile.ZipFile(source_artifact, "w") as archive:
                archive.writestr("README.md", "release contents")

            fake_build_module = SimpleNamespace(
                build_release=lambda: self._build_result(source_artifact, success=False)
            )

            stdout = io.StringIO()
            with patch.object(module, "REPO_ROOT", temp_dir), patch.object(
                module, "_load_build_release_module", return_value=fake_build_module
            ):
                with redirect_stdout(stdout):
                    exit_code = module.main(["--version", "0.1.0", "--json"])

            self.assertEqual(exit_code, 1)
            payload = json.loads(stdout.getvalue())
            expected_artifact = publication_root / "editpyskills-v0.1.0.zip"
            self.assertFalse(payload["success"])
            self.assertFalse(payload["prepared"])
            self.assertFalse(payload["published"])
            self.assertEqual(payload["version"], "0.1.0")
            self.assertEqual(payload["tag"], "v0.1.0")
            self.assertEqual(Path(payload["artifact_path"]), expected_artifact)
            self.assertTrue(expected_artifact.exists())
            manifest_path = Path(payload["manifest_path"])
            self.assertTrue(manifest_path.exists())
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertFalse(manifest["success"])
            self.assertFalse(manifest["prepared"])
            self.assertFalse(manifest["published"])
            self.assertEqual(manifest["tag"], payload["tag"])
            self.assertEqual(manifest["manifest_path"], payload["manifest_path"])

    def test_dry_run_writes_checksum_manifest_and_release_notes(self):
        module = self._load_module()

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_dir = Path(temp_dir)
            source_artifact = temp_dir / "editpyskills-local-release.zip"
            with zipfile.ZipFile(source_artifact, "w") as archive:
                archive.writestr("README.md", "release contents")

            fake_build_module = SimpleNamespace(
                build_release=lambda: self._build_result(source_artifact, success=True)
            )

            stdout = io.StringIO()
            with patch.object(module, "REPO_ROOT", temp_dir), patch.object(
                module, "_load_build_release_module", return_value=fake_build_module
            ):
                with redirect_stdout(stdout):
                    exit_code = module.main(["--version", "0.1.0", "--json"])

            self.assertEqual(exit_code, 0)
            payload = json.loads(stdout.getvalue())
            artifact_path = Path(payload["artifact_path"])
            checksum_path = Path(payload["checksum_path"])
            manifest_path = Path(payload["manifest_path"])
            release_notes_path = Path(payload["release_notes_path"])

            self.assertTrue(payload["success"])
            self.assertTrue(payload["prepared"])
            self.assertFalse(payload["published"])
            self.assertEqual(payload["version"], "0.1.0")
            self.assertEqual(payload["tag"], "v0.1.0")
            self.assertEqual(payload["evals"]["routing"]["failed"], 0)
            self.assertEqual(payload["evals"]["skills"]["failed"], 0)
            self.assertIn("gh release create", payload["gh_command"])
            self.assertTrue(artifact_path.exists())
            self.assertTrue(checksum_path.exists())
            self.assertTrue(manifest_path.exists())
            self.assertTrue(release_notes_path.exists())
            self.assertEqual(checksum_path.name, "editpyskills-v0.1.0.zip.sha256")
            self.assertEqual(manifest_path.name, "editpyskills-v0.1.0-manifest.json")
            self.assertEqual(release_notes_path.name, "editpyskills-v0.1.0-release-notes.md")
            self.assertEqual(
                checksum_path.read_text(encoding="utf-8").strip(),
                f"{hashlib.sha256(artifact_path.read_bytes()).hexdigest()}  {artifact_path.name}",
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(manifest["success"], payload["success"])
            self.assertEqual(manifest["prepared"], payload["prepared"])
            self.assertEqual(manifest["published"], payload["published"])
            self.assertEqual(manifest["evals"], payload["evals"])
            self.assertEqual(manifest["version"], payload["version"])
            self.assertEqual(manifest["tag"], payload["tag"])
            self.assertEqual(manifest["artifact_path"], str(artifact_path))
            self.assertEqual(manifest["checksum_path"], payload["checksum_path"])
            self.assertEqual(manifest["manifest_path"], payload["manifest_path"])
            self.assertEqual(manifest["release_notes_path"], payload["release_notes_path"])
            release_notes = release_notes_path.read_text(encoding="utf-8")
            self.assertIn("Release editpyskills v0.1.0", release_notes)
            self.assertIn("routing eval: 1/1 passed", release_notes)
            self.assertIn("skills eval: 2/2 passed", release_notes)

    def test_execute_requires_github_repo_and_tag(self):
        module = self._load_module()

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_dir = Path(temp_dir)
            with patch.object(module, "REPO_ROOT", temp_dir), patch.object(
                module, "_load_build_release_module"
            ) as mock_loader:
                exit_code, output = self._invoke_main(module, ["--version", "0.1.0", "--execute", "--json"])

            self.assertEqual(exit_code, 2)
            payload = json.loads(output)
            self._assert_argument_error(payload, message_fragment="--github-repo")
            self._assert_argument_error(payload, message_fragment="--tag")
            self._assert_build_not_called_for_argument_error(mock_loader)

    def test_execute_requires_tag_matching_version(self):
        module = self._load_module()

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_dir = Path(temp_dir)
            with patch.object(module, "REPO_ROOT", temp_dir), patch.object(
                module, "_load_build_release_module"
            ) as mock_loader:
                exit_code, output = self._invoke_main(
                    module,
                    [
                        "--version",
                        "0.1.0",
                        "--execute",
                        "--github-repo",
                        "owner/repo",
                        "--tag",
                        "v0.2.0",
                        "--json",
                    ],
                )

            self.assertEqual(exit_code, 2)
            payload = json.loads(output)
            self._assert_argument_error(payload, message_fragment="v0.1.0")
            self._assert_argument_error(payload, message_fragment="v0.2.0")
            self._assert_build_not_called_for_argument_error(mock_loader)

    def test_execute_rejects_invalid_github_repo_shape(self):
        module = self._load_module()

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_dir = Path(temp_dir)
            with patch.object(module, "REPO_ROOT", temp_dir), patch.object(
                module, "_load_build_release_module"
            ) as mock_loader:
                exit_code, output = self._invoke_main(
                    module,
                    [
                        "--version",
                        "0.1.0",
                        "--execute",
                        "--github-repo",
                        "owner",
                        "--tag",
                        "v0.1.0",
                        "--json",
                    ],
                )

            self.assertEqual(exit_code, 2)
            payload = json.loads(output)
            self._assert_argument_error(payload, message_fragment="owner/repo")
            self._assert_build_not_called_for_argument_error(mock_loader)

    def test_dry_run_validates_github_repo_before_build(self):
        module = self._load_module()

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_dir = Path(temp_dir)
            with patch.object(module, "REPO_ROOT", temp_dir), patch.object(
                module, "_load_build_release_module"
            ) as mock_loader:
                exit_code, output = self._invoke_main(
                    module,
                    ["--version", "0.1.0", "--github-repo", "owner", "--json"],
                )

            self.assertEqual(exit_code, 2)
            payload = json.loads(output)
            self._assert_argument_error(payload, message_fragment="owner/repo")
            self._assert_build_not_called_for_argument_error(mock_loader)

    def test_dry_run_validates_tag_before_build(self):
        module = self._load_module()

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_dir = Path(temp_dir)
            with patch.object(module, "REPO_ROOT", temp_dir), patch.object(
                module, "_load_build_release_module"
            ) as mock_loader:
                exit_code, output = self._invoke_main(
                    module,
                    ["--version", "0.1.0", "--tag", "v0.2.0", "--json"],
                )

            self.assertEqual(exit_code, 2)
            payload = json.loads(output)
            self._assert_argument_error(payload, message_fragment="v0.1.0")
            self._assert_argument_error(payload, message_fragment="v0.2.0")
            self._assert_build_not_called_for_argument_error(mock_loader)

    def test_dry_run_rejects_blank_version_before_build(self):
        module = self._load_module()

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_dir = Path(temp_dir)
            with patch.object(module, "REPO_ROOT", temp_dir), patch.object(
                module, "_load_build_release_module"
            ) as mock_loader:
                exit_code, output = self._invoke_main(
                    module,
                    ["--version", "   ", "--json"],
                )

            self.assertEqual(exit_code, 2)
            payload = json.loads(output)
            self._assert_argument_error(payload, message_fragment="--version")
            self._assert_build_not_called_for_argument_error(mock_loader)

    def test_dry_run_rejects_path_separator_version_before_build(self):
        module = self._load_module()

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_dir = Path(temp_dir)
            with patch.object(module, "REPO_ROOT", temp_dir), patch.object(
                module, "_load_build_release_module"
            ) as mock_loader:
                exit_code, output = self._invoke_main(
                    module,
                    ["--version", "0.1.0/rc1", "--json"],
                )

            self.assertEqual(exit_code, 2)
            payload = json.loads(output)
            self._assert_argument_error(payload, message_fragment="--version")
            self._assert_build_not_called_for_argument_error(mock_loader)

    def test_build_exception_returns_structured_publish_error(self):
        module = self._load_module()

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_dir = Path(temp_dir)
            fake_build_module = SimpleNamespace(
                build_release=lambda: (_ for _ in ()).throw(RuntimeError("eval suite returned invalid json: routing"))
            )

            with patch.object(module, "REPO_ROOT", temp_dir), patch.object(
                module, "_load_build_release_module", return_value=fake_build_module
            ), patch.object(module.subprocess, "run") as mock_run:
                exit_code, output = self._invoke_main(module, ["--version", "0.1.0", "--json"])

            self.assertEqual(exit_code, 1)
            payload = json.loads(output)
            self.assertEqual(payload["kind"], "publish-error")
            self.assertFalse(payload["success"])
            self.assertFalse(payload["prepared"])
            self.assertFalse(payload["published"])
            self.assertIn("eval suite returned invalid json: routing", payload["message"])
            self.assertEqual(mock_run.call_count, 0)

    def test_execute_publishes_after_release_not_found_precheck(self):
        module = self._load_module()

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_dir = Path(temp_dir)
            source_artifact = temp_dir / "editpyskills-local-release.zip"
            with zipfile.ZipFile(source_artifact, "w") as archive:
                archive.writestr("README.md", "release contents")

            fake_build_module = SimpleNamespace(
                build_release=lambda: self._build_result(source_artifact, success=True)
            )
            gh_calls = []

            def fake_run(command, check=False, capture_output=False, text=False):
                gh_calls.append(command)
                if command[:3] == ["gh", "release", "view"]:
                    return CompletedProcess(returncode=1, stdout="", stderr="release not found")
                if command[:3] == ["gh", "release", "create"]:
                    return CompletedProcess(returncode=0, stdout="created", stderr="")
                raise AssertionError(f"unexpected command: {command}")

            exit_code, output = None, None
            with patch.object(module, "REPO_ROOT", temp_dir), patch.object(
                module, "_load_build_release_module", return_value=fake_build_module
            ), patch.object(module.subprocess, "run", side_effect=fake_run):
                exit_code, output = self._invoke_main(
                    module,
                    [
                        "--version",
                        "0.1.0",
                        "--execute",
                        "--github-repo",
                        "owner/repo",
                        "--tag",
                        "v0.1.0",
                        "--json",
                    ],
                )

            self.assertEqual(exit_code, 0)
            payload = json.loads(output)
            self.assertTrue(payload["success"])
            self.assertTrue(payload["prepared"])
            self.assertTrue(payload["published"])
            self.assertEqual(gh_calls[0], ["gh", "release", "view", "v0.1.0", "--repo", "owner/repo"])
            self.assertEqual(
                gh_calls[1],
                [
                    "gh",
                    "release",
                    "create",
                    "v0.1.0",
                    str(Path(payload["artifact_path"])),
                    "--repo",
                    "owner/repo",
                    "--verify-tag",
                    "--notes-file",
                    str(Path(payload["release_notes_path"])),
                    "--title",
                    "editpyskills v0.1.0",
                ],
            )

    def test_execute_stops_when_release_already_exists(self):
        module = self._load_module()

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_dir = Path(temp_dir)
            source_artifact = temp_dir / "editpyskills-local-release.zip"
            with zipfile.ZipFile(source_artifact, "w") as archive:
                archive.writestr("README.md", "release contents")

            fake_build_module = SimpleNamespace(
                build_release=lambda: self._build_result(source_artifact, success=True)
            )
            gh_calls = []

            def fake_run(command, check=False, capture_output=False, text=False):
                gh_calls.append(command)
                if command[:3] == ["gh", "release", "view"]:
                    return CompletedProcess(returncode=0, stdout="exists", stderr="")
                raise AssertionError(f"unexpected command: {command}")

            with patch.object(module, "REPO_ROOT", temp_dir), patch.object(
                module, "_load_build_release_module", return_value=fake_build_module
            ), patch.object(module.subprocess, "run", side_effect=fake_run):
                exit_code, output = self._invoke_main(
                    module,
                    [
                        "--version",
                        "0.1.0",
                        "--execute",
                        "--github-repo",
                        "owner/repo",
                        "--tag",
                        "v0.1.0",
                        "--json",
                    ],
                )

            self.assertEqual(exit_code, 1)
            payload = json.loads(output)
            self.assertEqual(payload["kind"], "publish-error")
            self.assertIn("already exists", payload["message"])
            self.assertFalse(payload["published"])
            self.assertEqual(len(gh_calls), 1)
            manifest = json.loads(Path(payload["manifest_path"]).read_text(encoding="utf-8"))
            self.assertFalse(manifest["success"])
            self.assertTrue(manifest["prepared"])
            self.assertFalse(manifest["published"])
            self.assertEqual(manifest["kind"], "publish-error")
            self.assertEqual(manifest["message"], payload["message"])
            self.assertEqual(manifest["gh_command"], payload["gh_command"])

    def test_execute_returns_structured_error_for_gh_release_view_failure(self):
        module = self._load_module()

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_dir = Path(temp_dir)
            source_artifact = temp_dir / "editpyskills-local-release.zip"
            with zipfile.ZipFile(source_artifact, "w") as archive:
                archive.writestr("README.md", "release contents")

            fake_build_module = SimpleNamespace(
                build_release=lambda: self._build_result(source_artifact, success=True)
            )
            gh_calls = []

            def fake_run(command, check=False, capture_output=False, text=False):
                gh_calls.append(command)
                if command[:3] == ["gh", "release", "view"]:
                    return CompletedProcess(returncode=1, stdout="", stderr="authentication required")
                raise AssertionError(f"unexpected command: {command}")

            with patch.object(module, "REPO_ROOT", temp_dir), patch.object(
                module, "_load_build_release_module", return_value=fake_build_module
            ), patch.object(module.subprocess, "run", side_effect=fake_run):
                exit_code, output = self._invoke_main(
                    module,
                    [
                        "--version",
                        "0.1.0",
                        "--execute",
                        "--github-repo",
                        "owner/repo",
                        "--tag",
                        "v0.1.0",
                        "--json",
                    ],
                )

            self.assertEqual(exit_code, 1)
            payload = json.loads(output)
            self.assertEqual(payload["kind"], "publish-error")
            self.assertFalse(payload["success"])
            self.assertTrue(payload["prepared"])
            self.assertFalse(payload["published"])
            self.assertIn("gh release view failed", payload["message"])
            self.assertIn("authentication required", payload["message"])
            self.assertEqual(len(gh_calls), 1)
            self.assertTrue(Path(payload["artifact_path"]).exists())
            self.assertTrue(Path(payload["checksum_path"]).exists())
            self.assertTrue(Path(payload["manifest_path"]).exists())
            self.assertTrue(Path(payload["release_notes_path"]).exists())
            manifest = json.loads(Path(payload["manifest_path"]).read_text(encoding="utf-8"))
            self.assertFalse(manifest["success"])
            self.assertTrue(manifest["prepared"])
            self.assertFalse(manifest["published"])
            self.assertEqual(manifest["kind"], "publish-error")
            self.assertEqual(manifest["message"], payload["message"])
            self.assertEqual(manifest["gh_command"], payload["gh_command"])

    def test_execute_returns_structured_error_when_gh_release_view_raises_os_error(self):
        module = self._load_module()

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_dir = Path(temp_dir)
            source_artifact = temp_dir / "editpyskills-local-release.zip"
            with zipfile.ZipFile(source_artifact, "w") as archive:
                archive.writestr("README.md", "release contents")

            fake_build_module = SimpleNamespace(
                build_release=lambda: self._build_result(source_artifact, success=True)
            )
            gh_calls = []

            def fake_run(command, check=False, capture_output=False, text=False):
                gh_calls.append(command)
                if command[:3] == ["gh", "release", "view"]:
                    raise FileNotFoundError("gh not installed")
                raise AssertionError(f"unexpected command: {command}")

            with patch.object(module, "REPO_ROOT", temp_dir), patch.object(
                module, "_load_build_release_module", return_value=fake_build_module
            ), patch.object(module.subprocess, "run", side_effect=fake_run):
                exit_code, output = self._invoke_main(
                    module,
                    [
                        "--version",
                        "0.1.0",
                        "--execute",
                        "--github-repo",
                        "owner/repo",
                        "--tag",
                        "v0.1.0",
                        "--json",
                    ],
                )

            self.assertEqual(exit_code, 1)
            payload = json.loads(output)
            self.assertEqual(payload["kind"], "publish-error")
            self.assertFalse(payload["success"])
            self.assertTrue(payload["prepared"])
            self.assertFalse(payload["published"])
            self.assertIn("gh release view failed", payload["message"])
            self.assertIn("gh not installed", payload["message"])
            self.assertEqual(len(gh_calls), 1)
            self.assertTrue(Path(payload["artifact_path"]).exists())
            self.assertTrue(Path(payload["checksum_path"]).exists())
            self.assertTrue(Path(payload["manifest_path"]).exists())
            self.assertTrue(Path(payload["release_notes_path"]).exists())
            manifest = json.loads(Path(payload["manifest_path"]).read_text(encoding="utf-8"))
            self.assertEqual(manifest["kind"], "publish-error")
            self.assertEqual(manifest["message"], payload["message"])
            self.assertFalse(manifest["success"])
            self.assertTrue(manifest["prepared"])
            self.assertFalse(manifest["published"])

    def test_execute_returns_structured_error_when_gh_release_create_raises_os_error(self):
        module = self._load_module()

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_dir = Path(temp_dir)
            source_artifact = temp_dir / "editpyskills-local-release.zip"
            with zipfile.ZipFile(source_artifact, "w") as archive:
                archive.writestr("README.md", "release contents")

            fake_build_module = SimpleNamespace(
                build_release=lambda: self._build_result(source_artifact, success=True)
            )
            gh_calls = []

            def fake_run(command, check=False, capture_output=False, text=False):
                gh_calls.append(command)
                if command[:3] == ["gh", "release", "view"]:
                    return CompletedProcess(returncode=1, stdout="", stderr="release not found")
                if command[:3] == ["gh", "release", "create"]:
                    raise FileNotFoundError("gh not installed")
                raise AssertionError(f"unexpected command: {command}")

            with patch.object(module, "REPO_ROOT", temp_dir), patch.object(
                module, "_load_build_release_module", return_value=fake_build_module
            ), patch.object(module.subprocess, "run", side_effect=fake_run):
                exit_code, output = self._invoke_main(
                    module,
                    [
                        "--version",
                        "0.1.0",
                        "--execute",
                        "--github-repo",
                        "owner/repo",
                        "--tag",
                        "v0.1.0",
                        "--json",
                    ],
                )

            self.assertEqual(exit_code, 1)
            payload = json.loads(output)
            self.assertEqual(payload["kind"], "publish-error")
            self.assertFalse(payload["success"])
            self.assertTrue(payload["prepared"])
            self.assertFalse(payload["published"])
            self.assertIn("gh release create failed", payload["message"])
            self.assertIn("gh not installed", payload["message"])
            self.assertEqual(len(gh_calls), 2)
            self.assertTrue(Path(payload["artifact_path"]).exists())
            self.assertTrue(Path(payload["checksum_path"]).exists())
            self.assertTrue(Path(payload["manifest_path"]).exists())
            self.assertTrue(Path(payload["release_notes_path"]).exists())
            manifest = json.loads(Path(payload["manifest_path"]).read_text(encoding="utf-8"))
            self.assertEqual(manifest["kind"], "publish-error")
            self.assertEqual(manifest["message"], payload["message"])
            self.assertFalse(manifest["success"])
            self.assertTrue(manifest["prepared"])
            self.assertFalse(manifest["published"])

    def test_dry_run_never_invokes_gh_even_with_repo_and_tag(self):
        module = self._load_module()

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_dir = Path(temp_dir)
            source_artifact = temp_dir / "editpyskills-local-release.zip"
            with zipfile.ZipFile(source_artifact, "w") as archive:
                archive.writestr("README.md", "release contents")

            fake_build_module = SimpleNamespace(
                build_release=lambda: self._build_result(source_artifact, success=True)
            )

            stdout = io.StringIO()
            with patch.object(module, "REPO_ROOT", temp_dir), patch.object(
                module, "_load_build_release_module", return_value=fake_build_module
            ), patch.object(module.subprocess, "run") as mock_run:
                with redirect_stdout(stdout):
                    exit_code = module.main([
                        "--version",
                        "0.1.0",
                        "--github-repo",
                        "owner/repo",
                        "--tag",
                        "v0.1.0",
                        "--json",
                    ])

            self.assertEqual(exit_code, 0)
            payload = json.loads(stdout.getvalue())
            self.assertTrue(payload["prepared"])
            self.assertFalse(payload["published"])
            self.assertEqual(
                shlex.split(payload["gh_command"]),
                [
                    "gh",
                    "release",
                    "create",
                    "v0.1.0",
                    str(Path(payload["artifact_path"])),
                    "--repo",
                    "owner/repo",
                    "--verify-tag",
                    "--notes-file",
                    str(Path(payload["release_notes_path"])),
                    "--title",
                    "editpyskills v0.1.0",
                ],
            )
            self.assertEqual(mock_run.call_count, 0)

    def test_build_failure_blocks_publication_and_skips_gh(self):
        module = self._load_module()

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_dir = Path(temp_dir)
            source_artifact = temp_dir / "editpyskills-local-release.zip"
            with zipfile.ZipFile(source_artifact, "w") as archive:
                archive.writestr("README.md", "release contents")

            fake_build_module = SimpleNamespace(
                build_release=lambda: self._build_result(
                    source_artifact,
                    success=False,
                    message="wheel build failed: hatch build exited with status 1",
                )
            )

            with patch.object(module, "REPO_ROOT", temp_dir), patch.object(
                module, "_load_build_release_module", return_value=fake_build_module
            ), patch.object(module.subprocess, "run") as mock_run:
                exit_code, output = self._invoke_main(
                    module,
                    [
                        "--version",
                        "0.1.0",
                        "--execute",
                        "--github-repo",
                        "owner/repo",
                        "--tag",
                        "v0.1.0",
                        "--json",
                    ],
                )

            self.assertEqual(exit_code, 1)
            payload = json.loads(output)
            self.assertFalse(payload["success"])
            self.assertFalse(payload["prepared"])
            self.assertFalse(payload["published"])
            self.assertIn("wheel build failed", payload["message"])
            self.assertIn("hatch build exited with status 1", payload["message"])
            self.assertEqual(mock_run.call_count, 0)
            self.assertTrue(Path(payload["artifact_path"]).exists())
            self.assertTrue(Path(payload["manifest_path"]).exists())
            self.assertTrue(Path(payload["release_notes_path"]).exists())

    def test_eval_failures_block_publication_and_skip_gh(self):
        module = self._load_module()

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_dir = Path(temp_dir)
            source_artifact = temp_dir / "editpyskills-local-release.zip"
            with zipfile.ZipFile(source_artifact, "w") as archive:
                archive.writestr("README.md", "release contents")

            fake_build_module = SimpleNamespace(
                build_release=lambda: self._build_result(source_artifact, success=True, eval_failures=True)
            )

            with patch.object(module, "REPO_ROOT", temp_dir), patch.object(
                module, "_load_build_release_module", return_value=fake_build_module
            ), patch.object(module.subprocess, "run") as mock_run:
                exit_code, output = self._invoke_main(
                    module,
                    [
                        "--version",
                        "0.1.0",
                        "--execute",
                        "--github-repo",
                        "owner/repo",
                        "--tag",
                        "v0.1.0",
                        "--json",
                    ],
                )

            self.assertEqual(exit_code, 1)
            payload = json.loads(output)
            self.assertFalse(payload["success"])
            self.assertFalse(payload["prepared"])
            self.assertFalse(payload["published"])
            self.assertEqual(payload["evals"]["routing"]["failed"], 1)
            self.assertEqual(payload["evals"]["skills"]["failed"], 1)
            self.assertIn("routing", payload["message"])
            self.assertIn("routing mismatch for nested package edit", payload["message"])
            self.assertIn("skills", payload["message"])
            self.assertIn("skill contract missing safe-edit handoff", payload["message"])
            self.assertEqual(mock_run.call_count, 0)
            self.assertTrue(Path(payload["artifact_path"]).exists())
            self.assertTrue(Path(payload["manifest_path"]).exists())
            self.assertTrue(Path(payload["release_notes_path"]).exists())

    def test_gh_failure_preserves_prepared_assets(self):
        module = self._load_module()

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_dir = Path(temp_dir)
            source_artifact = temp_dir / "editpyskills-local-release.zip"
            with zipfile.ZipFile(source_artifact, "w") as archive:
                archive.writestr("README.md", "release contents")

            fake_build_module = SimpleNamespace(
                build_release=lambda: self._build_result(source_artifact, success=True)
            )
            gh_calls = []

            def fake_run(command, check=False, capture_output=False, text=False):
                gh_calls.append(command)
                if command[:3] == ["gh", "release", "view"]:
                    return CompletedProcess(returncode=1, stdout="", stderr="release not found")
                if command[:3] == ["gh", "release", "create"]:
                    return CompletedProcess(returncode=1, stdout="", stderr="tag verification failed")
                raise AssertionError(f"unexpected command: {command}")

            with patch.object(module, "REPO_ROOT", temp_dir), patch.object(
                module, "_load_build_release_module", return_value=fake_build_module
            ), patch.object(module.subprocess, "run", side_effect=fake_run):
                exit_code, output = self._invoke_main(
                    module,
                    [
                        "--version",
                        "0.1.0",
                        "--execute",
                        "--github-repo",
                        "owner/repo",
                        "--tag",
                        "v0.1.0",
                        "--json",
                    ],
                )

            self.assertEqual(exit_code, 1)
            payload = json.loads(output)
            self.assertTrue(payload["prepared"])
            self.assertFalse(payload["published"])
            self.assertFalse(payload["success"])
            self.assertIn("tag verification failed", payload["message"])
            self.assertEqual(payload["kind"], "publish-error")
            self.assertEqual(
                shlex.split(payload["gh_command"]),
                gh_calls[1],
            )
            self.assertTrue(Path(payload["artifact_path"]).exists())
            self.assertTrue(Path(payload["checksum_path"]).exists())
            self.assertTrue(Path(payload["manifest_path"]).exists())
            self.assertTrue(Path(payload["release_notes_path"]).exists())
            self.assertEqual(len(gh_calls), 2)
            manifest = json.loads(Path(payload["manifest_path"]).read_text(encoding="utf-8"))
            self.assertFalse(manifest["success"])
            self.assertTrue(manifest["prepared"])
            self.assertFalse(manifest["published"])
            self.assertEqual(manifest["kind"], "publish-error")
            self.assertEqual(manifest["message"], payload["message"])
            self.assertEqual(manifest["gh_command"], payload["gh_command"])

    def test_execute_success_rewrites_manifest_with_published_true(self):
        module = self._load_module()

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_dir = Path(temp_dir)
            source_artifact = temp_dir / "editpyskills-local-release.zip"
            with zipfile.ZipFile(source_artifact, "w") as archive:
                archive.writestr("README.md", "release contents")

            fake_build_module = SimpleNamespace(
                build_release=lambda: self._build_result(source_artifact, success=True)
            )

            def fake_run(command, check=False, capture_output=False, text=False):
                if command[:3] == ["gh", "release", "view"]:
                    return CompletedProcess(returncode=1, stdout="", stderr="HTTP 404: Not Found")
                if command[:3] == ["gh", "release", "create"]:
                    return CompletedProcess(returncode=0, stdout="created", stderr="")
                raise AssertionError(f"unexpected command: {command}")

            with patch.object(module, "REPO_ROOT", temp_dir), patch.object(
                module, "_load_build_release_module", return_value=fake_build_module
            ), patch.object(module.subprocess, "run", side_effect=fake_run):
                exit_code, output = self._invoke_main(
                    module,
                    [
                        "--version",
                        "0.1.0",
                        "--execute",
                        "--github-repo",
                        "owner/repo",
                        "--tag",
                        "v0.1.0",
                        "--json",
                    ],
                )

            self.assertEqual(exit_code, 0)
            payload = json.loads(output)
            self.assertTrue(payload["published"])
            manifest = json.loads(Path(payload["manifest_path"]).read_text(encoding="utf-8"))
            self.assertTrue(manifest["success"])
            self.assertTrue(manifest["prepared"])
            self.assertTrue(manifest["published"])
            self.assertEqual(manifest["gh_command"], payload["gh_command"])

    def test_release_view_not_found_accepts_http_404_wording(self):
        module = self._load_module()
        result = CompletedProcess(returncode=1, stdout="", stderr="HTTP 404: Not Found")
        self.assertTrue(module._release_view_is_not_found(result))

    def test_node_publish_release_wrapper_matches_python_dry_run_contract(self):
        repo_root = Path(__file__).resolve().parents[3]
        command = [
            "node",
            str(repo_root / "scripts" / "release" / "publish_release.mjs"),
            "--version",
            "0.1.0",
            "--json",
        ]

        completed = subprocess.run(command, capture_output=True, text=True, check=False)

        self.assertEqual(completed.returncode, 0)
        payload = json.loads(completed.stdout)
        self.assertTrue(payload["prepared"])
        self.assertFalse(payload["published"])


    def test_python_publish_release_script_emits_complete_dry_run_contract(self):
        repo_root = Path(__file__).resolve().parents[3]
        command = [
            sys.executable,
            str(repo_root / "scripts" / "release" / "publish_release.py"),
            "--version",
            "0.1.0",
            "--json",
        ]

        completed = subprocess.run(command, capture_output=True, text=True, check=False)

        self.assertEqual(completed.returncode, 0, completed.stderr or completed.stdout)
        self.assertEqual(completed.stderr, "")
        payload = json.loads(completed.stdout)
        self.assertTrue(payload["success"])
        self.assertTrue(payload["prepared"])
        self.assertFalse(payload["published"])
        self.assertEqual(payload["version"], "0.1.0")
        self.assertEqual(payload["tag"], "v0.1.0")
        artifact_path = Path(payload["artifact_path"])
        checksum_path = Path(payload["checksum_path"])
        manifest_path = Path(payload["manifest_path"])
        release_notes_path = Path(payload["release_notes_path"])
        self.assertTrue(artifact_path.exists())
        self.assertTrue(checksum_path.exists())
        self.assertTrue(manifest_path.exists())
        self.assertTrue(release_notes_path.exists())
        self.assertEqual(checksum_path.name, "editpyskills-v0.1.0.zip.sha256")
        self.assertEqual(manifest_path.name, "editpyskills-v0.1.0-manifest.json")
        self.assertEqual(release_notes_path.name, "editpyskills-v0.1.0-release-notes.md")
        self.assertEqual(
            checksum_path.read_text(encoding="utf-8").strip(),
            f"{hashlib.sha256(artifact_path.read_bytes()).hexdigest()}  {artifact_path.name}",
        )
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        self.assertEqual(manifest["success"], payload["success"])
        self.assertEqual(manifest["prepared"], payload["prepared"])
        self.assertEqual(manifest["published"], payload["published"])
        self.assertEqual(manifest["version"], payload["version"])
        self.assertEqual(manifest["tag"], payload["tag"])
        self.assertEqual(manifest["artifact_path"], payload["artifact_path"])
        self.assertEqual(manifest["checksum_path"], payload["checksum_path"])
        self.assertEqual(manifest["manifest_path"], payload["manifest_path"])
        self.assertEqual(manifest["release_notes_path"], payload["release_notes_path"])
        self.assertEqual(manifest["evals"], payload["evals"])
        self.assertEqual(manifest["gh_command"], payload["gh_command"])
        self.assertEqual(payload["evals"]["routing"]["failed"], 0)
        self.assertEqual(payload["evals"]["skills"]["failed"], 0)
        self.assertIn("gh release create", payload["gh_command"])

        artifact_path.unlink(missing_ok=True)
        checksum_path.unlink(missing_ok=True)
        manifest_path.unlink(missing_ok=True)
        release_notes_path.unlink(missing_ok=True)


    def test_staging_failure_uses_publication_artifact_path_contract(self):
        module = self._load_module()

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_dir = Path(temp_dir)
            source_artifact = temp_dir / "editpyskills-local-release.zip"
            with zipfile.ZipFile(source_artifact, "w") as archive:
                archive.writestr("README.md", "release contents")

            fake_build_module = SimpleNamespace(
                build_release=lambda: self._build_result(source_artifact, success=True)
            )
            expected_artifact = temp_dir / "dist" / "publication" / "editpyskills-v0.1.0.zip"

            with patch.object(module, "REPO_ROOT", temp_dir), patch.object(
                module, "_load_build_release_module", return_value=fake_build_module
            ), patch.object(module.shutil, "copy2", side_effect=OSError("disk full while staging artifact")):
                exit_code, output = self._invoke_main(module, ["--version", "0.1.0", "--json"])
                payload = json.loads(output)

                self.assertEqual(Path(payload["artifact_path"]), expected_artifact)
                self.assertFalse(expected_artifact.exists())
                self.assertIsNone(payload["checksum_path"])
                self.assertIsNone(payload["manifest_path"])
                self.assertIsNone(payload["release_notes_path"])

        self.assertEqual(exit_code, 1)

    def test_staging_failure_reports_publication_staging_error(self):
        module = self._load_module()

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_dir = Path(temp_dir)
            source_artifact = temp_dir / "editpyskills-local-release.zip"
            with zipfile.ZipFile(source_artifact, "w") as archive:
                archive.writestr("README.md", "release contents")

            fake_build_module = SimpleNamespace(
                build_release=lambda: self._build_result(source_artifact, success=True)
            )

            with patch.object(module, "REPO_ROOT", temp_dir), patch.object(
                module, "_load_build_release_module", return_value=fake_build_module
            ), patch.object(module.shutil, "copy2", side_effect=OSError("disk full while staging artifact")), patch.object(
                module.subprocess, "run"
            ) as mock_run:
                exit_code, output = self._invoke_main(module, ["--version", "0.1.0", "--json"])

        self.assertEqual(exit_code, 1)
        payload = json.loads(output)
        self.assertEqual(payload["kind"], "publish-error")
        self.assertFalse(payload["success"])
        self.assertFalse(payload["prepared"])
        self.assertFalse(payload["published"])
        self.assertIn("publication staging failed", payload["message"])
        self.assertIn("disk full while staging artifact", payload["message"])
        self.assertNotIn("local build failed", payload["message"])
        self.assertEqual(mock_run.call_count, 0)

if __name__ == "__main__":
    unittest.main()
