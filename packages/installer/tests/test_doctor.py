from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from editpyskills_installer import doctor
from editpyskills_installer.doctor import run_doctor
from editpyskills_installer.install_flow import install_repo_assets
from editpyskills_installer.paths import assets_root_for, manifest_path_for
from fixture_builder import build_installer_repo_fixture


class DoctorTests(unittest.TestCase):
    def _install_real_claude_launchers(self, install_root: Path) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        source_root = repo_root / "packages/plugin/claude-code"
        target_root = assets_root_for(install_root) / "packages/plugin/claude-code"
        for relative_path in (
            "hooks/_bootstrap.py",
            "hooks/user_prompt_submit.py",
            "hooks/pre_tool_use.py",
            "runtime/__init__.py",
            "runtime/claude_code_hooks.py",
        ):
            target_path = target_root / relative_path
            target_path.write_text((source_root / relative_path).read_text(encoding="utf-8"), encoding="utf-8")

    def _install_real_opencode_scaffold(self, install_root: Path, opencode_config_dir: Path) -> None:
        repo_root = Path(__file__).resolve().parents[3]
        source_root = repo_root / "packages/plugin/opencode/scaffold"
        target_root = assets_root_for(install_root) / "packages/plugin/opencode/scaffold"
        for relative_path in (
            "launcher.py",
            "runtime/__init__.py",
            "runtime/opencode_scaffold.py",
            "runtime/contracts.py",
        ):
            target_path = target_root / relative_path
            target_path.write_text((source_root / relative_path).read_text(encoding="utf-8"), encoding="utf-8")

        bridge_path = opencode_config_dir / "editpyskills-bridge.json"
        bridge = json.loads(bridge_path.read_text(encoding="utf-8"))
        bridge["core_src"] = str(repo_root / "packages/core/src")
        bridge_path.write_text(json.dumps(bridge, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    def test_doctor_reports_warn_for_valid_install_root_without_explicit_opencode_config_dir(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        default_root = Path(tempfile.mkdtemp())

        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_root):
            install_repo_assets(repo_root=repo_root, install_root=install_root, claude_user_root=claude_user_root)
            report = run_doctor(install_root=install_root, claude_user_root=claude_user_root)

        checks = {check.name: check for check in report.checks}
        self.assertEqual(report.status, "warn")
        self.assertEqual(report.host_states.get("claude-code"), "verified-explicit-root")
        self.assertNotIn("opencode", report.host_states)
        self.assertEqual(checks["manifest-present"].status, "ok")
        self.assertEqual(checks["recorded-assets-present"].status, "ok")
        self.assertEqual(checks["claude-settings-hooked"].status, "ok")
        self.assertEqual(checks["claude-skills-present"].status, "ok")
        self.assertEqual(checks["claude-hook-launchers-present"].status, "ok")
        self.assertEqual(checks["claude-hook-runtime-present"].status, "ok")
        self.assertEqual(checks["python-runtime-available"].status, "ok")
        self.assertEqual(checks["opencode-config-dir-recorded"].status, "ok")
        self.assertEqual(checks["opencode-manifest-state-recorded"].status, "ok")
        self.assertEqual(checks["opencode-root-scope-recorded"].status, "warn")
        self.assertEqual(checks["opencode-host-global-rollout-gated"].status, "ok")

    def test_doctor_does_not_report_opencode_host_state_without_explicit_config_dir(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        default_root = Path(tempfile.mkdtemp())

        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_root):
            install_repo_assets(repo_root=repo_root, install_root=install_root, claude_user_root=claude_user_root)
            report = run_doctor(install_root=install_root, claude_user_root=claude_user_root)

        self.assertEqual(report.host_states.get("claude-code"), "verified-explicit-root")
        self.assertNotIn("opencode", report.host_states)

    def test_doctor_attaches_missing_state_to_opencode_checks_without_explicit_config_dir(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        default_root = Path(tempfile.mkdtemp())

        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_root):
            install_repo_assets(repo_root=repo_root, install_root=install_root, claude_user_root=claude_user_root)
            report = run_doctor(install_root=install_root, claude_user_root=claude_user_root)

        opencode_checks = [check for check in report.checks if check.name == "opencode-manifest-state-recorded"]
        self.assertEqual(len(opencode_checks), 1)
        self.assertEqual(opencode_checks[0].status, "ok")
        self.assertEqual(opencode_checks[0].state, "missing")

    def test_doctor_reports_warn_for_missing_manifest(self):
        install_root = Path(tempfile.mkdtemp())

        report = run_doctor(install_root=install_root)

        self.assertEqual(report.status, "warn")
        self.assertTrue(any(check.name == "manifest-present" and check.status == "warn" for check in report.checks))

    def test_doctor_reports_fail_for_invalid_manifest_schema(self):
        install_root = Path(tempfile.mkdtemp())
        manifest_path_for(install_root).write_text(json.dumps({"tool": "editpyskills-installer"}), encoding="utf-8")

        report = run_doctor(install_root=install_root)

        self.assertEqual(report.status, "fail")
        self.assertTrue(any(check.name == "manifest-schema-valid" and check.status == "fail" for check in report.checks))

    def test_doctor_reports_fail_for_manifest_target_outside_install_root(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        install_repo_assets(repo_root=repo_root, install_root=install_root)
        manifest_path_for(install_root).write_text(
            json.dumps(
                {
                    "manifest_version": 1,
                    "tool": "editpyskills-installer",
                    "install_mode": "repo-managed",
                    "install_root": str(install_root),
                    "source_root": str(repo_root),
                    "assets": [
                        {
                            "source": str(repo_root / "skills/python-safe-editing/SKILL.md"),
                            "target": "../outside.txt",
                            "kind": "skill",
                            "host": None,
                            "root": "install-root",
                        }
                    ],
                    "managed_roots": {"install-root": str(install_root), "claude-user": str(Path(tempfile.mkdtemp()))},
                    "hosts": [],
                }
            ),
            encoding="utf-8",
        )

        report = run_doctor(install_root=install_root)

        self.assertEqual(report.status, "fail")
        self.assertTrue(any(check.name == "recorded-assets-present" and check.status == "fail" for check in report.checks))

    def test_doctor_warns_when_non_metadata_opencode_assets_use_metadata_only_status(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        default_root = Path(tempfile.mkdtemp())

        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_root):
            install_result = install_repo_assets(repo_root=repo_root, install_root=install_root, claude_user_root=claude_user_root)
            self.assertTrue(install_result.success)
        opencode_manifest_path = install_root / "assets/packages/plugin/opencode/manifest.json"
        opencode_manifest_path.write_text(
            json.dumps(
                {
                    "name": "editpyskills-opencode",
                    "status": "metadata-only-unverified",
                }
            ),
            encoding="utf-8",
        )
        manifest_path_for(install_root).write_text(
            json.dumps(
                {
                    "manifest_version": 1,
                    "tool": "editpyskills-installer",
                    "install_mode": "repo-managed",
                    "install_root": str(install_root),
                    "source_root": str(repo_root),
                    "assets": [
                        {
                            "source": str(repo_root / "packages/plugin/opencode/manifest.json"),
                            "target": "assets/packages/plugin/opencode/manifest.json",
                            "kind": "plugin-manifest",
                            "host": "opencode",
                            "root": "install-root",
                        },
                        {
                            "source": str(repo_root / "skills/python-safe-editing/SKILL.md"),
                            "target": "assets/packages/plugin/opencode/runtime.txt",
                            "kind": "runtime",
                            "host": "opencode",
                            "root": "install-root",
                        },
                    ],
                    "managed_roots": {"install-root": str(install_root)},
                    "hosts": [],
                }
            ),
            encoding="utf-8",
        )
        (install_root / "assets/packages/plugin/opencode/runtime.txt").write_text("runtime", encoding="utf-8")

        report = run_doctor(install_root=install_root)

        self.assertNotEqual(report.status, "ok")
        self.assertTrue(any(check.name == "opencode-manifest-state-recorded" and check.status == "warn" for check in report.checks))

    def test_doctor_warns_when_runtime_missing_but_launchers_exist(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        default_root = Path(tempfile.mkdtemp())

        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_root):
            install_result = install_repo_assets(repo_root=repo_root, install_root=install_root, claude_user_root=claude_user_root)
            self.assertTrue(install_result.success)
        (assets_root_for(install_root) / "packages/plugin/claude-code/runtime/claude_code_hooks.py").unlink()

        report = run_doctor(install_root=install_root, claude_user_root=claude_user_root)

        self.assertEqual(report.status, "warn")
        self.assertTrue(any(check.name == "claude-hook-launchers-present" and check.status == "ok" for check in report.checks))
        self.assertTrue(any(check.name == "claude-hook-runtime-present" and check.status == "warn" for check in report.checks))

    def test_doctor_warns_when_hook_events_exist_without_installer_managed_groups(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        default_root = Path(tempfile.mkdtemp())

        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_root):
            install_result = install_repo_assets(repo_root=repo_root, install_root=install_root, claude_user_root=claude_user_root)
            self.assertTrue(install_result.success)
        settings_path = claude_user_root / "settings.json"
        settings_path.write_text(
            json.dumps(
                {
                    "hooks": {
                        "UserPromptSubmit": [{"hooks": [{"type": "command", "command": "python keep.py"}]}],
                        "PreToolUse": [{"matcher": "Read", "hooks": [{"type": "command", "command": "python keep-read.py"}]}],
                    }
                }
            ),
            encoding="utf-8",
        )

        report = run_doctor(install_root=install_root, claude_user_root=claude_user_root)

        self.assertEqual(report.status, "warn")
        self.assertTrue(any(check.name == "claude-settings-hooked" and check.status == "warn" for check in report.checks))

    def test_doctor_warns_when_explicit_claude_user_root_differs_from_manifest(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        recorded_claude_root = Path(tempfile.mkdtemp())
        requested_claude_root = Path(tempfile.mkdtemp())
        default_root = Path(tempfile.mkdtemp())

        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_root):
            install_result = install_repo_assets(repo_root=repo_root, install_root=install_root, claude_user_root=recorded_claude_root)
            self.assertTrue(install_result.success)

        report = run_doctor(install_root=install_root, claude_user_root=requested_claude_root)

        self.assertEqual(report.status, "warn")
        self.assertTrue(any(check.name == "claude-user-root-match" and check.status == "warn" for check in report.checks))

    def test_doctor_promotes_default_home_claude_candidate_after_launcher_smoke(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        fake_home = Path(tempfile.mkdtemp())
        claude_user_root = fake_home / ".claude"

        with patch("editpyskills_installer.claude_code.Path.home", return_value=fake_home):
            install_repo_assets(repo_root=repo_root, install_root=install_root)
            self._install_real_claude_launchers(install_root)
            report = run_doctor(install_root=install_root)

        self.assertEqual(report.host_states.get("claude-code"), "verified-host-global")
        checks = {check.name: check for check in report.checks}
        self.assertEqual(checks["claude-root-scope-recorded"].status, "ok")
        self.assertEqual(checks["claude-launcher-user-prompt-smoke"].status, "ok")
        self.assertEqual(checks["claude-launcher-pre-tool-smoke"].status, "ok")
        self.assertEqual(checks["claude-host-global-rollout-gated"].status, "ok")

    def test_doctor_keeps_host_global_candidate_when_launcher_smoke_fails(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        fake_home = Path(tempfile.mkdtemp())

        with patch("editpyskills_installer.claude_code.Path.home", return_value=fake_home):
            install_repo_assets(repo_root=repo_root, install_root=install_root)
            self._install_real_claude_launchers(install_root)
            (assets_root_for(install_root) / "packages/plugin/claude-code/hooks/user_prompt_submit.py").unlink()
            report = run_doctor(install_root=install_root)

        self.assertEqual(report.host_states.get("claude-code"), "host-global-candidate")
        checks = {check.name: check for check in report.checks}
        self.assertEqual(checks["claude-root-scope-recorded"].status, "ok")
        self.assertEqual(checks["claude-launcher-user-prompt-smoke"].status, "warn")
        self.assertEqual(checks["claude-launcher-pre-tool-smoke"].status, "ok")
        self.assertEqual(checks["claude-host-global-rollout-gated"].status, "warn")

    def test_doctor_keeps_host_global_candidate_when_launcher_smoke_times_out(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        fake_home = Path(tempfile.mkdtemp())

        with patch("editpyskills_installer.claude_code.Path.home", return_value=fake_home):
            install_repo_assets(repo_root=repo_root, install_root=install_root)
            self._install_real_claude_launchers(install_root)
            with patch.object(doctor.subprocess, "run", side_effect=doctor.subprocess.TimeoutExpired(cmd="hook", timeout=1)):
                report = run_doctor(install_root=install_root)

        self.assertEqual(report.host_states.get("claude-code"), "host-global-candidate")
        checks = {check.name: check for check in report.checks}
        self.assertEqual(checks["claude-launcher-user-prompt-smoke"].status, "warn")
        self.assertIn("timed out", checks["claude-launcher-user-prompt-smoke"].message.lower())
        self.assertEqual(checks["claude-launcher-pre-tool-smoke"].status, "warn")
        self.assertIn("timed out", checks["claude-launcher-pre-tool-smoke"].message.lower())
        self.assertEqual(checks["claude-host-global-rollout-gated"].status, "warn")

    def test_doctor_records_explicit_claude_root_without_launcher_smoke(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        default_root = Path(tempfile.mkdtemp())

        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_root):
            install_result = install_repo_assets(repo_root=repo_root, install_root=install_root, claude_user_root=claude_user_root)
            self.assertTrue(install_result.success)

        report = run_doctor(install_root=install_root, claude_user_root=claude_user_root)

        self.assertEqual(report.host_states.get("claude-code"), "verified-explicit-root")
        checks = {check.name: check for check in report.checks}
        self.assertEqual(checks["claude-root-scope-recorded"].status, "ok")
        self.assertEqual(checks["claude-launcher-user-prompt-smoke"].status, "ok")
        self.assertEqual(checks["claude-launcher-pre-tool-smoke"].status, "ok")
        self.assertIn("not attempted", checks["claude-launcher-user-prompt-smoke"].message.lower())
        self.assertIn("not attempted", checks["claude-launcher-pre-tool-smoke"].message.lower())
        self.assertEqual(checks["claude-host-global-rollout-gated"].status, "ok")

    def test_doctor_promotes_verified_explicit_config_dir_after_bridge_smoke_succeeds(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        opencode_config_dir = Path(tempfile.mkdtemp())

        try:
            install_repo_assets(
                repo_root=repo_root,
                install_root=install_root,
                claude_user_root=claude_user_root,
                opencode_config_dir=opencode_config_dir,
            )
            self._install_real_opencode_scaffold(install_root, opencode_config_dir)
            report = run_doctor(
                install_root=install_root,
                claude_user_root=claude_user_root,
                opencode_config_dir=opencode_config_dir,
            )
        except TypeError as exc:
            self.fail(str(exc))

        checks = {check.name: check for check in report.checks}
        self.assertEqual(report.host_states.get("opencode"), "verified-explicit-config-dir")
        self.assertEqual(checks["opencode-config-dir-recorded"].status, "ok")
        self.assertEqual(checks["opencode-plugin-assets-present"].status, "ok")
        self.assertEqual(checks["opencode-bridge-config-present"].status, "ok")
        self.assertEqual(checks["opencode-launcher-smoke"].status, "ok")
        self.assertEqual(checks["opencode-explicit-config-dir-rollout-gated"].status, "ok")

    def test_doctor_keeps_explicit_config_dir_candidate_when_opencode_launcher_smoke_fails(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        opencode_config_dir = Path(tempfile.mkdtemp())

        try:
            install_repo_assets(
                repo_root=repo_root,
                install_root=install_root,
                claude_user_root=claude_user_root,
                opencode_config_dir=opencode_config_dir,
            )
            self._install_real_opencode_scaffold(install_root, opencode_config_dir)
            (assets_root_for(install_root) / "packages/plugin/opencode/scaffold/runtime/opencode_scaffold.py").unlink()
            report = run_doctor(
                install_root=install_root,
                claude_user_root=claude_user_root,
                opencode_config_dir=opencode_config_dir,
            )
        except TypeError as exc:
            self.fail(str(exc))

        checks = {check.name: check for check in report.checks}
        self.assertEqual(report.host_states.get("opencode"), "explicit-config-dir-candidate")
        self.assertEqual(checks["opencode-config-dir-recorded"].status, "ok")
        self.assertEqual(checks["opencode-plugin-assets-present"].status, "ok")
        self.assertEqual(checks["opencode-bridge-config-present"].status, "ok")
        self.assertEqual(checks["opencode-launcher-smoke"].status, "warn")
        self.assertEqual(checks["opencode-explicit-config-dir-rollout-gated"].status, "warn")

    def test_doctor_promotes_verified_explicit_config_dir_even_when_manifest_state_warns(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        opencode_config_dir = Path(tempfile.mkdtemp())

        install_repo_assets(
            repo_root=repo_root,
            install_root=install_root,
            claude_user_root=claude_user_root,
            opencode_config_dir=opencode_config_dir,
        )
        self._install_real_opencode_scaffold(install_root, opencode_config_dir)
        opencode_manifest_path = assets_root_for(install_root) / "packages/plugin/opencode/manifest.json"
        opencode_manifest = json.loads(opencode_manifest_path.read_text(encoding="utf-8"))
        opencode_manifest["status"] = "metadata-only-unverified"
        opencode_manifest_path.write_text(json.dumps(opencode_manifest), encoding="utf-8")

        report = run_doctor(
            install_root=install_root,
            claude_user_root=claude_user_root,
            opencode_config_dir=opencode_config_dir,
        )

        checks = {check.name: check for check in report.checks}
        self.assertEqual(report.status, "warn")
        self.assertEqual(report.host_states.get("opencode"), "verified-explicit-config-dir")
        self.assertEqual(checks["opencode-manifest-state-recorded"].status, "warn")
        self.assertEqual(checks["opencode-launcher-smoke"].status, "ok")
        self.assertEqual(checks["opencode-explicit-config-dir-rollout-gated"].status, "ok")


    def test_doctor_warns_when_opencode_plugin_manifest_record_is_missing_but_other_assets_pass(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        opencode_config_dir = Path(tempfile.mkdtemp())

        install_repo_assets(
            repo_root=repo_root,
            install_root=install_root,
            claude_user_root=claude_user_root,
            opencode_config_dir=opencode_config_dir,
        )
        self._install_real_opencode_scaffold(install_root, opencode_config_dir)
        manifest = json.loads(manifest_path_for(install_root).read_text(encoding="utf-8"))
        manifest["assets"] = [
            asset
            for asset in manifest["assets"]
            if not (asset.get("host") == "opencode" and asset.get("kind") == "plugin-manifest")
        ]
        manifest_path_for(install_root).write_text(json.dumps(manifest), encoding="utf-8")

        report = run_doctor(
            install_root=install_root,
            claude_user_root=claude_user_root,
            opencode_config_dir=opencode_config_dir,
        )

        checks = {check.name: check for check in report.checks}
        self.assertEqual(report.status, "warn")
        self.assertEqual(report.host_states.get("opencode"), "verified-explicit-config-dir")
        self.assertEqual(checks["opencode-manifest-state-recorded"].status, "warn")
        self.assertEqual(
            checks["opencode-manifest-state-recorded"].message,
            "OpenCode assets are recorded without a managed plugin manifest.",
        )
        self.assertEqual(checks["opencode-launcher-smoke"].status, "ok")
        self.assertEqual(checks["opencode-explicit-config-dir-rollout-gated"].status, "ok")

    def test_doctor_does_not_emit_opencode_host_global_state_when_default_root_smoke_succeeds(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        default_root = Path(tempfile.mkdtemp())

        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_root):
            install_repo_assets(
                repo_root=repo_root,
                install_root=install_root,
                claude_user_root=claude_user_root,
                opencode_config_dir=default_root,
            )
            self._install_real_opencode_scaffold(install_root, default_root)
            manifest = json.loads(manifest_path_for(install_root).read_text(encoding="utf-8"))
            manifest["host_integration_states"]["opencode"] = "host-global-candidate"
            manifest_path_for(install_root).write_text(json.dumps(manifest), encoding="utf-8")
            report = run_doctor(install_root=install_root, claude_user_root=claude_user_root)

        checks = {check.name: check for check in report.checks}
        self.assertEqual(checks["opencode-launcher-smoke"].status, "ok")
        self.assertNotIn("opencode", report.host_states)

    def test_doctor_does_not_emit_verified_host_global_opencode_state_when_manifest_is_poisoned(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        default_root = Path(tempfile.mkdtemp())

        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_root):
            install_repo_assets(
                repo_root=repo_root,
                install_root=install_root,
                claude_user_root=claude_user_root,
                opencode_config_dir=default_root,
            )
            self._install_real_opencode_scaffold(install_root, default_root)
            manifest = json.loads(manifest_path_for(install_root).read_text(encoding="utf-8"))
            manifest["host_integration_states"]["opencode"] = "verified-host-global"
            manifest_path_for(install_root).write_text(json.dumps(manifest), encoding="utf-8")
            report = run_doctor(install_root=install_root, claude_user_root=claude_user_root)

        self.assertNotIn("opencode", report.host_states)

    def test_doctor_marks_poisoned_verified_host_global_opencode_checks_as_warn(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        default_root = Path(tempfile.mkdtemp())

        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_root):
            install_repo_assets(
                repo_root=repo_root,
                install_root=install_root,
                claude_user_root=claude_user_root,
                opencode_config_dir=default_root,
            )
            self._install_real_opencode_scaffold(install_root, default_root)
            manifest = json.loads(manifest_path_for(install_root).read_text(encoding="utf-8"))
            manifest["host_integration_states"]["opencode"] = "verified-host-global"
            manifest_path_for(install_root).write_text(json.dumps(manifest), encoding="utf-8")
            report = run_doctor(install_root=install_root, claude_user_root=claude_user_root)

        checks = {check.name: check for check in report.checks}
        self.assertEqual(checks["opencode-root-scope-recorded"].status, "warn")
        self.assertEqual(checks["opencode-host-global-rollout-gated"].status, "warn")


    def test_doctor_downgrades_poisoned_verified_explicit_config_dir_when_bridge_config_is_missing(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        opencode_config_dir = Path(tempfile.mkdtemp())

        install_repo_assets(
            repo_root=repo_root,
            install_root=install_root,
            claude_user_root=claude_user_root,
            opencode_config_dir=opencode_config_dir,
        )
        self._install_real_opencode_scaffold(install_root, opencode_config_dir)
        manifest = json.loads(manifest_path_for(install_root).read_text(encoding="utf-8"))
        manifest["host_integration_states"]["opencode"] = "verified-explicit-config-dir"
        manifest_path_for(install_root).write_text(json.dumps(manifest), encoding="utf-8")
        (opencode_config_dir / "editpyskills-bridge.json").unlink()

        report = run_doctor(
            install_root=install_root,
            claude_user_root=claude_user_root,
            opencode_config_dir=opencode_config_dir,
        )

        checks = {check.name: check for check in report.checks}
        self.assertEqual(report.host_states.get("opencode"), "explicit-config-dir-candidate")
        self.assertEqual(checks["opencode-explicit-config-dir-rollout-gated"].status, "warn")
        self.assertEqual(checks["opencode-launcher-smoke"].status, "warn")


    def test_doctor_revalidates_poisoned_verified_explicit_config_dir_with_launcher_smoke(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        opencode_config_dir = Path(tempfile.mkdtemp())

        install_repo_assets(
            repo_root=repo_root,
            install_root=install_root,
            claude_user_root=claude_user_root,
            opencode_config_dir=opencode_config_dir,
        )
        self._install_real_opencode_scaffold(install_root, opencode_config_dir)
        manifest = json.loads(manifest_path_for(install_root).read_text(encoding="utf-8"))
        manifest["host_integration_states"]["opencode"] = "verified-explicit-config-dir"
        manifest_path_for(install_root).write_text(json.dumps(manifest), encoding="utf-8")

        report = run_doctor(
            install_root=install_root,
            claude_user_root=claude_user_root,
            opencode_config_dir=opencode_config_dir,
        )

        checks = {check.name: check for check in report.checks}
        self.assertEqual(report.host_states.get("opencode"), "verified-explicit-config-dir")
        self.assertEqual(checks["opencode-launcher-smoke"].status, "ok")
        self.assertEqual(
            checks["opencode-launcher-smoke"].message,
            "OpenCode launcher returned the expected direct-edit action contract.",
        )
        self.assertEqual(checks["opencode-explicit-config-dir-rollout-gated"].status, "ok")
        self.assertEqual(
            checks["opencode-explicit-config-dir-rollout-gated"].message,
            "OpenCode explicit-config-dir candidate passed config-dir, plugin assets, bridge config, and launcher smoke checks.",
        )


    def test_doctor_downgrades_poisoned_verified_explicit_config_dir_when_all_opencode_asset_records_are_missing(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        opencode_config_dir = Path(tempfile.mkdtemp())

        install_repo_assets(
            repo_root=repo_root,
            install_root=install_root,
            claude_user_root=claude_user_root,
            opencode_config_dir=opencode_config_dir,
        )
        self._install_real_opencode_scaffold(install_root, opencode_config_dir)
        manifest = json.loads(manifest_path_for(install_root).read_text(encoding="utf-8"))
        manifest["host_integration_states"]["opencode"] = "verified-explicit-config-dir"
        manifest["assets"] = [
            asset
            for asset in manifest["assets"]
            if asset.get("host") != "opencode"
        ]
        manifest_path_for(install_root).write_text(json.dumps(manifest), encoding="utf-8")

        report = run_doctor(
            install_root=install_root,
            claude_user_root=claude_user_root,
            opencode_config_dir=opencode_config_dir,
        )

        checks = {check.name: check for check in report.checks}
        self.assertEqual(report.status, "warn")
        self.assertEqual(report.host_states.get("opencode"), "explicit-config-dir-candidate")
        self.assertEqual(checks["opencode-plugin-assets-present"].status, "warn")
        self.assertEqual(
            checks["opencode-plugin-assets-present"].message,
            "OpenCode assets are recorded without managed plugin assets in the explicit config dir.",
        )
        self.assertEqual(checks["opencode-bridge-config-present"].status, "warn")
        self.assertEqual(
            checks["opencode-bridge-config-present"].message,
            "OpenCode assets are recorded without a managed bridge config in the explicit config dir.",
        )
        self.assertEqual(checks["opencode-launcher-smoke"].status, "ok")
        self.assertEqual(
            checks["opencode-launcher-smoke"].message,
            "OpenCode launcher returned the expected direct-edit action contract.",
        )
        self.assertEqual(checks["opencode-explicit-config-dir-rollout-gated"].status, "warn")
        self.assertEqual(
            checks["opencode-explicit-config-dir-rollout-gated"].message,
            "OpenCode explicit-config-dir candidate remains gated until config-dir, plugin assets, bridge config, and launcher smoke checks all pass.",
        )


    def test_doctor_downgrades_poisoned_verified_explicit_config_dir_when_config_dir_mismatches(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        recorded_opencode_config_dir = Path(tempfile.mkdtemp())
        requested_opencode_config_dir = Path(tempfile.mkdtemp())

        install_repo_assets(
            repo_root=repo_root,
            install_root=install_root,
            claude_user_root=claude_user_root,
            opencode_config_dir=recorded_opencode_config_dir,
        )
        self._install_real_opencode_scaffold(install_root, recorded_opencode_config_dir)
        manifest = json.loads(manifest_path_for(install_root).read_text(encoding="utf-8"))
        manifest["host_integration_states"]["opencode"] = "verified-explicit-config-dir"
        manifest_path_for(install_root).write_text(json.dumps(manifest), encoding="utf-8")

        report = run_doctor(
            install_root=install_root,
            claude_user_root=claude_user_root,
            opencode_config_dir=requested_opencode_config_dir,
        )

        checks = {check.name: check for check in report.checks}
        self.assertEqual(report.status, "warn")
        self.assertEqual(report.host_states.get("opencode"), "explicit-config-dir-candidate")
        self.assertEqual(checks["opencode-config-dir-match"].status, "warn")
        self.assertEqual(
            checks["opencode-config-dir-match"].message,
            "OpenCode config dir does not match manifest managed_roots: "
            f"{requested_opencode_config_dir} != {recorded_opencode_config_dir}",
        )
        self.assertEqual(checks["opencode-launcher-smoke"].status, "ok")
        self.assertIn(
            "not eligible for launcher smoke verification",
            checks["opencode-launcher-smoke"].message,
        )
        self.assertEqual(checks["opencode-explicit-config-dir-rollout-gated"].status, "warn")

    def test_doctor_keeps_host_global_opencode_candidate_when_launcher_smoke_fails(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        default_root = Path(tempfile.mkdtemp())

        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_root):
            install_repo_assets(
                repo_root=repo_root,
                install_root=install_root,
                claude_user_root=claude_user_root,
                opencode_config_dir=default_root,
            )
            self._install_real_opencode_scaffold(install_root, default_root)
            manifest = json.loads(manifest_path_for(install_root).read_text(encoding="utf-8"))
            manifest["host_integration_states"]["opencode"] = "host-global-candidate"
            manifest_path_for(install_root).write_text(json.dumps(manifest), encoding="utf-8")
            (assets_root_for(install_root) / "packages/plugin/opencode/scaffold/runtime/opencode_scaffold.py").unlink()
            report = run_doctor(install_root=install_root, claude_user_root=claude_user_root)

        checks = {check.name: check for check in report.checks}
        self.assertNotIn("opencode", report.host_states)
        self.assertEqual(checks["opencode-root-scope-recorded"].status, "ok")
        self.assertEqual(checks["opencode-launcher-smoke"].status, "warn")
        self.assertEqual(checks["opencode-host-global-rollout-gated"].status, "warn")

    def test_doctor_treats_explicit_opencode_config_dir_at_default_path_as_explicit_scope(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        default_root = Path(tempfile.mkdtemp())

        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_root):
            install_repo_assets(
                repo_root=repo_root,
                install_root=install_root,
                claude_user_root=claude_user_root,
                opencode_config_dir=default_root,
            )
            self._install_real_opencode_scaffold(install_root, default_root)
            report = run_doctor(
                install_root=install_root,
                claude_user_root=claude_user_root,
                opencode_config_dir=default_root,
            )

        checks = {check.name: check for check in report.checks}
        self.assertEqual(report.host_states.get("opencode"), "verified-explicit-config-dir")
        self.assertEqual(checks["opencode-root-scope-recorded"].status, "ok")
        self.assertIn("explicit-config-dir", checks["opencode-root-scope-recorded"].message)

    def test_doctor_uses_missing_config_dir_wording_without_explicit_opencode_config_dir(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        default_root = Path(tempfile.mkdtemp())

        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_root):
            install_repo_assets(repo_root=repo_root, install_root=install_root, claude_user_root=claude_user_root)
            report = run_doctor(install_root=install_root, claude_user_root=claude_user_root)

        checks = {check.name: check for check in report.checks}
        self.assertNotIn("opencode", report.host_states)
        self.assertEqual(
            checks["opencode-config-dir-recorded"].message,
            "OpenCode config dir is not recorded in managed_roots.",
        )
        self.assertEqual(
            checks["opencode-plugin-assets-present"].message,
            "No OpenCode plugin assets are recorded.",
        )
        self.assertEqual(checks["opencode-bridge-config-present"].status, "ok")
        self.assertEqual(
            checks["opencode-bridge-config-present"].message,
            "OpenCode bridge config is not expected because no config dir is recorded.",
        )


    def test_doctor_uses_default_root_wording_when_no_opencode_plugin_assets_are_recorded(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        default_root = Path(tempfile.mkdtemp())

        manifest_path_for(install_root).write_text(
            json.dumps(
                {
                    "manifest_version": 1,
                    "tool": "editpyskills-installer",
                    "install_mode": "repo-managed",
                    "install_root": str(install_root),
                    "source_root": str(repo_root),
                    "assets": [
                        {
                            "source": str(repo_root / "packages/plugin/opencode/manifest.json"),
                            "target": "assets/packages/plugin/opencode/manifest.json",
                            "kind": "plugin-manifest",
                            "host": "opencode",
                            "root": "install-root",
                        },
                        {
                            "source": str(repo_root / "packages/plugin/opencode/scaffold/launcher.py"),
                            "target": "assets/packages/plugin/opencode/scaffold/launcher.py",
                            "kind": "scaffold-launcher",
                            "host": "opencode",
                            "root": "install-root",
                        },
                    ],
                    "managed_roots": {
                        "install-root": str(install_root),
                        "claude-user": str(Path(tempfile.mkdtemp())),
                        "opencode-config-dir": str(default_root),
                    },
                    "hosts": ["opencode"],
                    "host_integration_states": {"opencode": "host-global-candidate"},
                }
            ),
            encoding="utf-8",
        )
        opencode_manifest_path = install_root / "assets/packages/plugin/opencode/manifest.json"
        opencode_manifest_path.parent.mkdir(parents=True, exist_ok=True)
        opencode_manifest_path.write_text(
            json.dumps(
                {
                    "name": "editpyskills-opencode",
                    "status": "unverified",
                }
            ),
            encoding="utf-8",
        )

        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_root):
            report = run_doctor(install_root=install_root)

        checks = {check.name: check for check in report.checks}
        self.assertNotIn("opencode", report.host_states)
        self.assertEqual(checks["opencode-plugin-assets-present"].status, "warn")
        self.assertEqual(
            checks["opencode-plugin-assets-present"].message,
            "OpenCode assets are recorded without managed plugin assets in the default root.",
        )


    def test_doctor_uses_default_root_wording_for_launcher_smoke_bridge_config_failure(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        default_root = Path(tempfile.mkdtemp())

        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_root):
            install_repo_assets(
                repo_root=repo_root,
                install_root=install_root,
                claude_user_root=claude_user_root,
                opencode_config_dir=default_root,
            )
            self._install_real_opencode_scaffold(install_root, default_root)
            manifest = json.loads(manifest_path_for(install_root).read_text(encoding="utf-8"))
            manifest["host_integration_states"]["opencode"] = "host-global-candidate"
            manifest_path_for(install_root).write_text(json.dumps(manifest), encoding="utf-8")
            (default_root / "editpyskills-bridge.json").unlink()
            report = run_doctor(install_root=install_root, claude_user_root=claude_user_root)

        checks = {check.name: check for check in report.checks}
        self.assertNotIn("opencode", report.host_states)
        self.assertEqual(checks["opencode-bridge-config-present"].status, "warn")
        self.assertEqual(
            checks["opencode-bridge-config-present"].message,
            f"OpenCode bridge config missing in the default root at {default_root / 'editpyskills-bridge.json'}.",
        )
        self.assertEqual(checks["opencode-launcher-smoke"].status, "warn")
        self.assertEqual(
            checks["opencode-launcher-smoke"].message,
            f"OpenCode launcher smoke requires bridge config in the default root at {default_root / 'editpyskills-bridge.json'}.",
        )
        self.assertNotIn("explicit", checks["opencode-launcher-smoke"].message)


    def test_doctor_uses_generic_bridge_config_wording_when_opencode_config_dir_is_not_recorded(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())

        manifest_path_for(install_root).write_text(
            json.dumps(
                {
                    "manifest_version": 1,
                    "tool": "editpyskills-installer",
                    "install_mode": "repo-managed",
                    "install_root": str(install_root),
                    "source_root": str(repo_root),
                    "assets": [
                        {
                            "source": str(repo_root / "packages/plugin/opencode/manifest.json"),
                            "target": "assets/packages/plugin/opencode/manifest.json",
                            "kind": "plugin-manifest",
                            "host": "opencode",
                            "root": "install-root",
                        },
                        {
                            "source": str(repo_root / "skills/python-safe-editing/SKILL.md"),
                            "target": "assets/packages/plugin/opencode/runtime.txt",
                            "kind": "runtime",
                            "host": "opencode",
                            "root": "install-root",
                        },
                    ],
                    "managed_roots": {"install-root": str(install_root)},
                    "hosts": [],
                }
            ),
            encoding="utf-8",
        )
        opencode_manifest_path = install_root / "assets/packages/plugin/opencode/manifest.json"
        opencode_manifest_path.parent.mkdir(parents=True, exist_ok=True)
        opencode_manifest_path.write_text(
            json.dumps(
                {
                    "name": "editpyskills-opencode",
                    "status": "unverified",
                }
            ),
            encoding="utf-8",
        )
        (install_root / "assets/packages/plugin/opencode/runtime.txt").write_text("runtime", encoding="utf-8")

        report = run_doctor(install_root=install_root)

        checks = {check.name: check for check in report.checks}
        self.assertEqual(checks["opencode-bridge-config-present"].status, "ok")
        self.assertNotIn("explicit", checks["opencode-bridge-config-present"].message)
        self.assertIn("not expected", checks["opencode-bridge-config-present"].message)


    def test_doctor_uses_generic_opencode_launcher_smoke_skip_wording_for_config_dir_mismatch(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        default_root = Path(tempfile.mkdtemp())
        requested_opencode_config_dir = Path(tempfile.mkdtemp())

        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_root):
            install_repo_assets(repo_root=repo_root, install_root=install_root, claude_user_root=claude_user_root)
            report = run_doctor(
                install_root=install_root,
                claude_user_root=claude_user_root,
                opencode_config_dir=requested_opencode_config_dir,
            )

        checks = {check.name: check for check in report.checks}
        self.assertNotIn("opencode", report.host_states)
        self.assertEqual(checks["opencode-config-dir-match"].status, "warn")
        self.assertEqual(
            checks["opencode-config-dir-match"].message,
            "Manifest did not record an OpenCode config dir to match against.",
        )
        self.assertEqual(checks["opencode-launcher-smoke"].status, "ok")
        self.assertIn(
            "not eligible for launcher smoke verification",
            checks["opencode-launcher-smoke"].message,
        )
        self.assertNotIn(
            "explicit-config-dir verification is not required",
            checks["opencode-launcher-smoke"].message,
        )

    def test_doctor_keeps_explicit_config_dir_candidate_when_opencode_plugin_asset_records_are_missing(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        opencode_config_dir = Path(tempfile.mkdtemp())

        install_repo_assets(
            repo_root=repo_root,
            install_root=install_root,
            claude_user_root=claude_user_root,
            opencode_config_dir=opencode_config_dir,
        )
        self._install_real_opencode_scaffold(install_root, opencode_config_dir)
        manifest = json.loads(manifest_path_for(install_root).read_text(encoding="utf-8"))
        manifest["assets"] = [
            asset
            for asset in manifest["assets"]
            if not (asset.get("host") == "opencode" and asset.get("root") == "opencode-config-dir")
        ]
        manifest_path_for(install_root).write_text(json.dumps(manifest), encoding="utf-8")

        report = run_doctor(
            install_root=install_root,
            claude_user_root=claude_user_root,
            opencode_config_dir=opencode_config_dir,
        )

        checks = {check.name: check for check in report.checks}
        self.assertEqual(report.status, "warn")
        self.assertEqual(report.host_states.get("opencode"), "explicit-config-dir-candidate")
        self.assertEqual(checks["opencode-plugin-assets-present"].status, "warn")
        self.assertEqual(
            checks["opencode-plugin-assets-present"].message,
            "OpenCode assets are recorded without managed plugin assets in the explicit config dir.",
        )
        self.assertEqual(checks["opencode-bridge-config-present"].status, "warn")
        self.assertEqual(
            checks["opencode-bridge-config-present"].message,
            "OpenCode assets are recorded without a managed bridge config in the explicit config dir.",
        )
        self.assertEqual(checks["opencode-launcher-smoke"].status, "ok")
        self.assertEqual(checks["opencode-explicit-config-dir-rollout-gated"].status, "warn")



    def test_doctor_keeps_host_global_candidate_when_opencode_plugin_asset_records_are_missing(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        default_root = Path(tempfile.mkdtemp())

        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_root):
            install_repo_assets(
                repo_root=repo_root,
                install_root=install_root,
                claude_user_root=claude_user_root,
                opencode_config_dir=default_root,
            )
            self._install_real_opencode_scaffold(install_root, default_root)
            manifest = json.loads(manifest_path_for(install_root).read_text(encoding="utf-8"))
            manifest["host_integration_states"]["opencode"] = "host-global-candidate"
            manifest["assets"] = [
                asset
                for asset in manifest["assets"]
                if not (asset.get("host") == "opencode" and asset.get("root") == "opencode-config-dir")
            ]
            manifest_path_for(install_root).write_text(json.dumps(manifest), encoding="utf-8")
            report = run_doctor(install_root=install_root, claude_user_root=claude_user_root)

        checks = {check.name: check for check in report.checks}
        self.assertEqual(report.status, "warn")
        self.assertNotIn("opencode", report.host_states)
        self.assertEqual(checks["opencode-plugin-assets-present"].status, "warn")
        self.assertEqual(
            checks["opencode-plugin-assets-present"].message,
            "OpenCode assets are recorded without managed plugin assets in the default root.",
        )
        self.assertEqual(checks["opencode-bridge-config-present"].status, "warn")
        self.assertEqual(
            checks["opencode-bridge-config-present"].message,
            "OpenCode assets are recorded without a managed bridge config in the default root.",
        )
        self.assertEqual(checks["opencode-launcher-smoke"].status, "ok")
        self.assertEqual(checks["opencode-host-global-rollout-gated"].status, "warn")


    def test_doctor_uses_explicit_config_dir_wording_when_explicit_plugin_asset_is_missing(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        opencode_config_dir = Path(tempfile.mkdtemp())

        install_repo_assets(
            repo_root=repo_root,
            install_root=install_root,
            claude_user_root=claude_user_root,
            opencode_config_dir=opencode_config_dir,
        )
        self._install_real_opencode_scaffold(install_root, opencode_config_dir)
        (opencode_config_dir / "plugins" / "editpyskills.js").unlink()

        report = run_doctor(
            install_root=install_root,
            claude_user_root=claude_user_root,
            opencode_config_dir=opencode_config_dir,
        )

        checks = {check.name: check for check in report.checks}
        self.assertEqual(report.host_states.get("opencode"), "explicit-config-dir-candidate")
        self.assertEqual(checks["opencode-plugin-assets-present"].status, "warn")
        self.assertIn("explicit config dir", checks["opencode-plugin-assets-present"].message)
        self.assertNotIn("default root", checks["opencode-plugin-assets-present"].message)
        self.assertNotIn("opencode-config-dir:", checks["opencode-plugin-assets-present"].message)
        self.assertIn("plugins/editpyskills.js", checks["opencode-plugin-assets-present"].message)


    def test_doctor_uses_default_root_wording_when_default_root_plugin_asset_is_missing(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        default_root = Path(tempfile.mkdtemp())

        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_root):
            install_repo_assets(
                repo_root=repo_root,
                install_root=install_root,
                claude_user_root=claude_user_root,
                opencode_config_dir=default_root,
            )
            self._install_real_opencode_scaffold(install_root, default_root)
            manifest = json.loads(manifest_path_for(install_root).read_text(encoding="utf-8"))
            manifest["host_integration_states"]["opencode"] = "host-global-candidate"
            manifest_path_for(install_root).write_text(json.dumps(manifest), encoding="utf-8")
            (default_root / "plugins" / "editpyskills.js").unlink()
            report = run_doctor(install_root=install_root, claude_user_root=claude_user_root)

        checks = {check.name: check for check in report.checks}
        self.assertNotIn("opencode", report.host_states)
        self.assertEqual(checks["opencode-plugin-assets-present"].status, "warn")
        self.assertIn("default root", checks["opencode-plugin-assets-present"].message)
        self.assertNotIn("explicit", checks["opencode-plugin-assets-present"].message)
        self.assertNotIn("opencode-config-dir:", checks["opencode-plugin-assets-present"].message)
        self.assertIn("plugins/editpyskills.js", checks["opencode-plugin-assets-present"].message)


    def test_doctor_keeps_explicit_config_dir_candidate_when_opencode_bridge_config_record_is_missing(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        opencode_config_dir = Path(tempfile.mkdtemp())

        install_repo_assets(
            repo_root=repo_root,
            install_root=install_root,
            claude_user_root=claude_user_root,
            opencode_config_dir=opencode_config_dir,
        )
        self._install_real_opencode_scaffold(install_root, opencode_config_dir)
        manifest = json.loads(manifest_path_for(install_root).read_text(encoding="utf-8"))
        manifest["assets"] = [
            asset
            for asset in manifest["assets"]
            if not (
                asset.get("host") == "opencode"
                and asset.get("root") == "opencode-config-dir"
                and asset.get("target") == "editpyskills-bridge.json"
            )
        ]
        manifest_path_for(install_root).write_text(json.dumps(manifest), encoding="utf-8")

        report = run_doctor(
            install_root=install_root,
            claude_user_root=claude_user_root,
            opencode_config_dir=opencode_config_dir,
        )

        checks = {check.name: check for check in report.checks}
        self.assertEqual(report.status, "warn")
        self.assertEqual(report.host_states.get("opencode"), "explicit-config-dir-candidate")
        self.assertEqual(checks["opencode-bridge-config-present"].status, "warn")
        self.assertEqual(
            checks["opencode-bridge-config-present"].message,
            "OpenCode assets are recorded without a managed bridge config in the explicit config dir.",
        )
        self.assertEqual(checks["opencode-launcher-smoke"].status, "ok")
        self.assertEqual(checks["opencode-explicit-config-dir-rollout-gated"].status, "warn")


    def test_doctor_keeps_host_global_candidate_when_opencode_bridge_config_record_is_missing(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        default_root = Path(tempfile.mkdtemp())

        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_root):
            install_repo_assets(
                repo_root=repo_root,
                install_root=install_root,
                claude_user_root=claude_user_root,
                opencode_config_dir=default_root,
            )
            self._install_real_opencode_scaffold(install_root, default_root)
            manifest = json.loads(manifest_path_for(install_root).read_text(encoding="utf-8"))
            manifest["host_integration_states"]["opencode"] = "host-global-candidate"
            manifest["assets"] = [
                asset
                for asset in manifest["assets"]
                if not (
                    asset.get("host") == "opencode"
                    and asset.get("root") == "opencode-config-dir"
                    and asset.get("target") == "editpyskills-bridge.json"
                )
            ]
            manifest_path_for(install_root).write_text(json.dumps(manifest), encoding="utf-8")
            report = run_doctor(install_root=install_root, claude_user_root=claude_user_root)

        checks = {check.name: check for check in report.checks}
        self.assertEqual(report.status, "warn")
        self.assertNotIn("opencode", report.host_states)
        self.assertEqual(checks["opencode-bridge-config-present"].status, "warn")
        self.assertEqual(
            checks["opencode-bridge-config-present"].message,
            "OpenCode assets are recorded without a managed bridge config in the default root.",
        )
        self.assertEqual(checks["opencode-launcher-smoke"].status, "ok")
        self.assertEqual(checks["opencode-host-global-rollout-gated"].status, "warn")


    def test_doctor_uses_shared_explicit_root_state_constant_in_scope_check(self):
        manifest = doctor.InstallManifest(
            manifest_version=1,
            tool="editpyskills-installer",
            install_mode="user",
            install_root="/tmp/install-root",
            source_root="/tmp/source-root",
            managed_roots={"claude-user": "/tmp/custom-claude"},
            host_integration_states={"claude-code": "sentinel-explicit-state"},
        )

        with patch.object(doctor, "CLAUDE_VERIFIED_EXPLICIT_ROOT_STATE", "sentinel-explicit-state"):
            check, scope = doctor._check_claude_root_scope_recorded(manifest)

        self.assertEqual(scope, "explicit-root")
        self.assertEqual(check.status, "ok")
        self.assertEqual(check.message, "Claude root scope explicit-root is recorded as sentinel-explicit-state.")


    def test_doctor_user_prompt_skip_message_uses_shared_host_global_candidate_constant(self):
        manifest = doctor.InstallManifest(
            manifest_version=1,
            tool="editpyskills-installer",
            install_mode="user",
            install_root="/tmp/install-root",
            source_root="/tmp/source-root",
        )

        with patch.object(doctor, "CLAUDE_HOST_GLOBAL_CANDIDATE_STATE", "sentinel-candidate-state"):
            check, attempted = doctor._check_claude_launcher_user_prompt_smoke(manifest, False)

        self.assertFalse(attempted)
        self.assertEqual(check.status, "ok")
        self.assertEqual(
            check.message,
            "User prompt smoke not attempted because Claude state is not sentinel-candidate-state.",
        )


    def test_doctor_pre_tool_skip_message_uses_shared_host_global_candidate_constant(self):
        manifest = doctor.InstallManifest(
            manifest_version=1,
            tool="editpyskills-installer",
            install_mode="user",
            install_root="/tmp/install-root",
            source_root="/tmp/source-root",
        )

        with patch.object(doctor, "CLAUDE_HOST_GLOBAL_CANDIDATE_STATE", "sentinel-candidate-state"):
            check, attempted = doctor._check_claude_launcher_pre_tool_smoke(manifest, False)

        self.assertFalse(attempted)
        self.assertEqual(check.status, "ok")
        self.assertEqual(
            check.message,
            "Pre-tool smoke not attempted because Claude state is not sentinel-candidate-state.",
        )


    def test_doctor_host_global_promotion_uses_shared_verified_host_global_constant(self):
        manifest = doctor.InstallManifest(
            manifest_version=1,
            tool="editpyskills-installer",
            install_mode="user",
            install_root="/tmp/install-root",
            source_root="/tmp/source-root",
            host_integration_states={"claude-code": doctor.CLAUDE_HOST_GLOBAL_CANDIDATE_STATE},
        )

        with patch.object(
            doctor,
            "CLAUDE_VERIFIED_HOST_GLOBAL_STATE",
            "sentinel-verified-host-global",
            create=True,
        ):
            check, resulting_state = doctor._check_claude_host_global_rollout_gated(
                manifest,
                claude_checks_ok=True,
                user_prompt_ok=True,
                pre_tool_ok=True,
            )

        self.assertEqual(check.status, "ok")
        self.assertEqual(resulting_state, "sentinel-verified-host-global")

    def test_doctor_user_prompt_smoke_uses_shared_hook_event_constant(self):
        manifest = doctor.InstallManifest(
            manifest_version=1,
            tool="editpyskills-installer",
            install_mode="user",
            install_root="/tmp/install-root",
            source_root="/tmp/source-root",
            managed_roots={"install-root": "/tmp/install-root"},
        )
        captured_payload: dict[str, object] = {}

        def fake_run(launcher_path, payload, *, env=None, use_payload_arg=False):
            captured_payload["hook_event_name"] = payload.get("hook_event_name")
            return True, {
                "hookSpecificOutput": {
                    "hookEventName": "SentinelUserPromptSubmit",
                    "additionalContext": "managed context",
                }
            }

        with patch.object(doctor, "CLAUDE_USER_PROMPT_SUBMIT_EVENT", "SentinelUserPromptSubmit", create=True):
            with patch.object(doctor, "_run_launcher_smoke", side_effect=fake_run):
                check, attempted = doctor._check_claude_launcher_user_prompt_smoke(manifest, True)

        self.assertTrue(attempted)
        self.assertEqual(captured_payload["hook_event_name"], "SentinelUserPromptSubmit")
        self.assertEqual(check.status, "ok")

    def test_doctor_pre_tool_smoke_uses_shared_hook_event_constant(self):
        manifest = doctor.InstallManifest(
            manifest_version=1,
            tool="editpyskills-installer",
            install_mode="user",
            install_root="/tmp/install-root",
            source_root="/tmp/source-root",
            managed_roots={"install-root": "/tmp/install-root"},
        )
        captured_payload: dict[str, object] = {}

        def fake_run(launcher_path, payload, *, env=None, use_payload_arg=False):
            captured_payload["hook_event_name"] = payload.get("hook_event_name")
            return True, {
                "hookSpecificOutput": {
                    "hookEventName": "SentinelPreToolUse",
                    "permissionDecision": "allow",
                }
            }

        with patch.object(doctor, "CLAUDE_PRE_TOOL_USE_EVENT", "SentinelPreToolUse", create=True):
            with patch.object(doctor, "_run_launcher_smoke", side_effect=fake_run):
                check, attempted = doctor._check_claude_launcher_pre_tool_smoke(manifest, True)

        self.assertTrue(attempted)
        self.assertEqual(captured_payload["hook_event_name"], "SentinelPreToolUse")
        self.assertEqual(check.status, "ok")


if __name__ == "__main__":
    unittest.main()
