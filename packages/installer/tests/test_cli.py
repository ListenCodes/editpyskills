from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from editpyskills_installer import cli
from editpyskills_installer.install_flow import install_repo_assets
from editpyskills_installer.paths import assets_root_for, manifest_path_for
from fixture_builder import build_installer_repo_fixture, seed_default_home_claude_state


class CliTests(unittest.TestCase):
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

    def _default_home_env(self, fake_home: Path) -> dict[str, str]:
        return {
            "HOME": str(fake_home),
            "USERPROFILE": str(fake_home),
            "HOMEDRIVE": fake_home.drive or "C:",
            "HOMEPATH": fake_home.anchor.replace(fake_home.drive, "")
            + fake_home.relative_to(fake_home.anchor).as_posix().replace("/", "\\"),
        }

    def _run_cli(self, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
        src_root = Path(__file__).resolve().parents[1] / "src"
        merged_env = os.environ.copy()
        if env is not None:
            merged_env.update(env)
        merged_env["PYTHONPATH"] = str(src_root) + os.pathsep + merged_env.get("PYTHONPATH", "")
        return subprocess.run(
            [sys.executable, "-m", "editpyskills_installer.cli", *args],
            capture_output=True,
            text=True,
            env=merged_env,
            check=False,
        )

    def _run_wrapper(self, wrapper_path: Path, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
        src_root = Path(__file__).resolve().parents[1] / "src"
        merged_env = os.environ.copy()
        if env is not None:
            merged_env.update(env)
        merged_env["PYTHONPATH"] = str(src_root) + os.pathsep + merged_env.get("PYTHONPATH", "")
        return subprocess.run(
            [sys.executable, str(wrapper_path), *args],
            capture_output=True,
            text=True,
            env=merged_env,
            check=False,
        )

    def _run_default_home_wrapper_smoke(self, repo_root: Path, install_root: Path, fake_home: Path) -> tuple[dict[str, object], dict[str, object], dict[str, object]]:
        env = self._default_home_env(fake_home)
        install_result = self._run_wrapper(
            Path(__file__).resolve().parents[3] / "scripts/install/install.py",
            "install",
            "--repo-root",
            str(repo_root),
            "--install-root",
            str(install_root),
            "--json",
            env=env,
        )
        self.assertEqual(install_result.returncode, 0, install_result.stdout + install_result.stderr)
        doctor_result = self._run_wrapper(
            Path(__file__).resolve().parents[3] / "scripts/doctor/doctor.py",
            "doctor",
            "--install-root",
            str(install_root),
            "--json",
            env=env,
        )
        uninstall_result = self._run_wrapper(
            Path(__file__).resolve().parents[3] / "scripts/uninstall/uninstall.py",
            "uninstall",
            "--install-root",
            str(install_root),
            "--json",
            env=env,
        )
        self.assertEqual(doctor_result.returncode, 0, doctor_result.stdout + doctor_result.stderr)
        self.assertEqual(uninstall_result.returncode, 0, uninstall_result.stdout + uninstall_result.stderr)
        return (
            json.loads(install_result.stdout),
            json.loads(doctor_result.stdout),
            json.loads(uninstall_result.stdout),
        )

    def test_install_json_success_payload(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        fake_home = Path(tempfile.mkdtemp())
        claude_user_root = fake_home / ".claude"

        result = self._run_cli(
            "install",
            "--repo-root",
            str(repo_root),
            "--install-root",
            str(install_root),
            "--json",
            env=self._default_home_env(fake_home),
        )

        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, "")
        payload = json.loads(result.stdout)
        self.assertEqual(payload["command"], "install")
        self.assertTrue(payload["success"])
        self.assertEqual(payload["message"], "Installed repo-managed assets.")
        self.assertEqual(payload["install_root"], str(install_root))
        self.assertEqual(payload["claude_user_root"], str(claude_user_root))
        self.assertIsNone(payload["opencode_config_dir"])
        self.assertIsInstance(payload["installed_count"], int)
        self.assertGreater(payload["installed_count"], 0)
        self.assertCountEqual(payload["hosts"], ["claude-code"])
        self.assertNotIn("opencode", payload["host_integration_states"])

    def test_malformed_arguments_emit_json_error_contract(self):
        install_root = Path(tempfile.mkdtemp())

        result = self._run_cli("install", "--install-root", str(install_root), "--json")

        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stderr, "")
        payload = json.loads(result.stdout)
        self.assertEqual(payload["command"], "install")
        self.assertFalse(payload["success"])
        self.assertEqual(payload["kind"], "argument-error")
        self.assertIn("repo-root", payload["error"])

    def test_install_rejects_relative_repo_root_as_argument_error(self):
        install_root = Path(tempfile.mkdtemp())

        result = self._run_cli(
            "install",
            "--repo-root",
            "relative-repo",
            "--install-root",
            str(install_root),
            "--json",
        )

        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stderr, "")
        payload = json.loads(result.stdout)
        self.assertEqual(payload["command"], "install")
        self.assertFalse(payload["success"])
        self.assertEqual(payload["kind"], "argument-error")
        self.assertIn("repo-root", payload["error"])
        self.assertIn("absolute", payload["error"])

    def test_install_rejects_relative_claude_user_root_before_running_handler(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())

        with patch.object(cli, "install_repo_assets", side_effect=AssertionError("handler should not run")), patch(
            "sys.stdout"
        ) as stdout:
            exit_code = cli.main(
                [
                    "install",
                    "--repo-root",
                    str(repo_root),
                    "--install-root",
                    str(install_root),
                    "--claude-user-root",
                    "relative-claude",
                    "--json",
                ]
            )

        self.assertEqual(exit_code, 2)
        payload = json.loads("".join(call.args[0] for call in stdout.write.call_args_list))
        self.assertEqual(payload["command"], "install")
        self.assertFalse(payload["success"])
        self.assertEqual(payload["kind"], "argument-error")
        self.assertIn("claude-user-root", payload["error"])
        self.assertIn("absolute", payload["error"])

    def test_install_rejects_relative_install_root_before_running_handler(self):
        repo_root = build_installer_repo_fixture()

        with patch.object(cli, "install_repo_assets", side_effect=AssertionError("handler should not run")), patch(
            "sys.stdout"
        ) as stdout:
            exit_code = cli.main(
                [
                    "install",
                    "--repo-root",
                    str(repo_root),
                    "--install-root",
                    "relative-install-root",
                    "--json",
                ]
            )

        self.assertEqual(exit_code, 2)
        payload = json.loads("".join(call.args[0] for call in stdout.write.call_args_list))
        self.assertEqual(payload["command"], "install")
        self.assertFalse(payload["success"])
        self.assertEqual(payload["kind"], "argument-error")
        self.assertIn("install-root", payload["error"])
        self.assertIn("absolute", payload["error"])

    def test_doctor_rejects_relative_opencode_config_dir_before_running_handler(self):
        install_root = Path(tempfile.mkdtemp())

        with patch.object(cli, "run_doctor", side_effect=AssertionError("handler should not run")), patch("sys.stdout") as stdout:
            exit_code = cli.main(
                [
                    "doctor",
                    "--install-root",
                    str(install_root),
                    "--opencode-config-dir",
                    "relative-opencode",
                    "--json",
                ]
            )

        self.assertEqual(exit_code, 2)
        payload = json.loads("".join(call.args[0] for call in stdout.write.call_args_list))
        self.assertEqual(payload["command"], "doctor")
        self.assertFalse(payload["success"])
        self.assertEqual(payload["kind"], "argument-error")
        self.assertIn("opencode-config-dir", payload["error"])
        self.assertIn("absolute", payload["error"])

    def test_doctor_text_output_uses_explicit_config_dir_wording(self):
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

        result = self._run_cli(
            "doctor",
            "--install-root",
            str(install_root),
            "--claude-user-root",
            str(claude_user_root),
            "--opencode-config-dir",
            str(opencode_config_dir),
        )

        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, "")
        self.assertIn("doctor status: ok", result.stdout)
        self.assertIn("host state claude-code: verified-explicit-root", result.stdout)
        self.assertIn("host state opencode: verified-explicit-config-dir", result.stdout)
        self.assertIn("manifest-present: ok", result.stdout)
        self.assertIn("claude-settings-hooked: ok", result.stdout)
        self.assertIn("opencode-config-dir-recorded: ok [assumed]", result.stdout)
        self.assertIn("opencode-plugin-assets-present: ok [assumed]", result.stdout)
        self.assertIn("opencode-bridge-config-present: ok [assumed]", result.stdout)
        self.assertIn("opencode-launcher-smoke: ok [assumed]", result.stdout)
        self.assertIn("opencode-explicit-config-dir-rollout-gated: ok [verified]", result.stdout)
        self.assertIn("python-runtime-available: ok", result.stdout)
        self.assertNotIn("opencode-user-root", result.stdout)
        self.assertNotIn("opencode-explicit-root-rollout-gated", result.stdout)

    def test_doctor_text_business_failure_stays_stable(self):
        with patch.object(cli, "run_doctor", side_effect=RuntimeError("doctor exploded")), patch("sys.stdout") as stdout:
            exit_code = cli.main(["doctor", "--install-root", str(Path(tempfile.mkdtemp()))])

        self.assertEqual(exit_code, 1)
        printed = "".join(call.args[0] for call in stdout.write.call_args_list)
        self.assertIn("doctor failed: doctor exploded", printed)

    def test_install_runtime_failure_emits_stable_json_without_traceback(self):
        missing_repo_root = Path(tempfile.mkdtemp()) / "does-not-exist"
        install_root = Path(tempfile.mkdtemp())

        result = self._run_cli(
            "install",
            "--repo-root",
            str(missing_repo_root),
            "--install-root",
            str(install_root),
            "--json",
        )

        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, "")
        self.assertNotIn("Traceback", result.stdout)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["command"], "install")
        self.assertFalse(payload["success"])
        if payload.get("kind") == "business-failure":
            self.assertIn("does-not-exist", payload["error"])
        else:
            self.assertIn("not installer-managed", payload["message"])

    def test_uninstall_and_doctor_accept_claude_user_root_with_stable_payloads(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        fake_home = Path(tempfile.mkdtemp())
        claude_user_root = fake_home / ".claude"
        env = self._default_home_env(fake_home)

        install_result = self._run_cli(
            "install",
            "--repo-root",
            str(repo_root),
            "--install-root",
            str(install_root),
            "--claude-user-root",
            str(claude_user_root),
            "--json",
            env=env,
        )
        self.assertEqual(install_result.returncode, 0)

        doctor_result = self._run_cli(
            "doctor",
            "--install-root",
            str(install_root),
            "--claude-user-root",
            str(claude_user_root),
            "--json",
            env=env,
        )
        self.assertEqual(doctor_result.returncode, 0)
        doctor_payload = json.loads(doctor_result.stdout)
        self.assertEqual(doctor_payload["command"], "doctor")
        self.assertTrue(doctor_payload["success"])
        self.assertEqual(doctor_payload["status"], "warn")
        self.assertEqual(doctor_payload["claude_user_root"], str(claude_user_root))
        self.assertIsNone(doctor_payload["opencode_config_dir"])
        self.assertEqual(doctor_payload["host_states"]["claude-code"], "verified-host-global")
        self.assertNotIn("opencode", doctor_payload["host_states"])

        uninstall_result = self._run_cli(
            "uninstall",
            "--install-root",
            str(install_root),
            "--claude-user-root",
            str(claude_user_root),
            "--json",
            env=env,
        )
        self.assertEqual(uninstall_result.returncode, 0)
        uninstall_payload = json.loads(uninstall_result.stdout)
        self.assertEqual(uninstall_payload["command"], "uninstall")
        self.assertTrue(uninstall_payload["success"])
        self.assertEqual(uninstall_payload["claude_user_root"], str(claude_user_root))
        self.assertIsNone(uninstall_payload["opencode_config_dir"])
        self.assertGreater(uninstall_payload["removed_count"], 0)

    def test_cli_json_doctor_reports_verified_host_global_for_default_home_claude(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        fake_home = Path(tempfile.mkdtemp())
        claude_user_root = fake_home / ".claude"

        env = self._default_home_env(fake_home)

        install_result = self._run_cli(
            "install",
            "--repo-root",
            str(repo_root),
            "--install-root",
            str(install_root),
            "--json",
            env=env,
        )
        self.assertEqual(install_result.returncode, 0)
        install_payload = json.loads(install_result.stdout)
        self.assertEqual(install_payload["claude_user_root"], str(claude_user_root))
        self.assertEqual(install_payload["host_integration_states"]["claude-code"], "host-global-candidate")

        result = self._run_cli("doctor", "--install-root", str(install_root), "--json", env=env)

        self.assertEqual(result.returncode, 0)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["claude_user_root"], str(claude_user_root))
        self.assertEqual(payload["host_states"]["claude-code"], "verified-host-global")

    def test_cli_doctor_uses_manifest_recorded_opencode_config_dir_when_flag_is_omitted(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        install_home = Path(tempfile.mkdtemp())
        doctor_home = Path(tempfile.mkdtemp())
        opencode_config_dir = Path(tempfile.mkdtemp())

        install_result = self._run_cli(
            "install",
            "--repo-root",
            str(repo_root),
            "--install-root",
            str(install_root),
            "--opencode-config-dir",
            str(opencode_config_dir),
            "--json",
            env=self._default_home_env(install_home),
        )
        self.assertEqual(install_result.returncode, 0)
        install_payload = json.loads(install_result.stdout)
        recorded_opencode_config_dir = install_payload["opencode_config_dir"]
        current_doctor_default_root = str(doctor_home / ".config" / "opencode")
        self.assertEqual(recorded_opencode_config_dir, str(opencode_config_dir))
        self.assertNotEqual(recorded_opencode_config_dir, current_doctor_default_root)

        doctor_result = self._run_cli(
            "doctor",
            "--install-root",
            str(install_root),
            "--json",
            env=self._default_home_env(doctor_home),
        )
        self.assertEqual(doctor_result.returncode, 0)
        doctor_payload = json.loads(doctor_result.stdout)
        checks = {check["name"]: check for check in doctor_payload["checks"]}

        self.assertIn("using manifest recorded value", checks["opencode-config-dir-match"]["message"])
        self.assertIn(recorded_opencode_config_dir, checks["opencode-config-dir-recorded"]["message"])
        self.assertEqual(doctor_payload["opencode_config_dir"], recorded_opencode_config_dir)

    def test_cli_uninstall_uses_manifest_recorded_opencode_config_dir_when_flag_is_omitted(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        install_home = Path(tempfile.mkdtemp())
        uninstall_home = Path(tempfile.mkdtemp())
        opencode_config_dir = Path(tempfile.mkdtemp())

        install_result = self._run_cli(
            "install",
            "--repo-root",
            str(repo_root),
            "--install-root",
            str(install_root),
            "--opencode-config-dir",
            str(opencode_config_dir),
            "--json",
            env=self._default_home_env(install_home),
        )
        self.assertEqual(install_result.returncode, 0)
        install_payload = json.loads(install_result.stdout)
        recorded_opencode_config_dir = install_payload["opencode_config_dir"]
        current_uninstall_default_root = str(uninstall_home / ".config" / "opencode")
        self.assertEqual(recorded_opencode_config_dir, str(opencode_config_dir))
        self.assertNotEqual(recorded_opencode_config_dir, current_uninstall_default_root)

        uninstall_result = self._run_cli(
            "uninstall",
            "--install-root",
            str(install_root),
            "--json",
            env=self._default_home_env(uninstall_home),
        )
        self.assertEqual(uninstall_result.returncode, 0)
        uninstall_payload = json.loads(uninstall_result.stdout)

        self.assertEqual(uninstall_payload["opencode_config_dir"], recorded_opencode_config_dir)

    def test_cli_uses_explicit_opencode_config_dir_in_stable_json_payloads(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        opencode_config_dir = Path(tempfile.mkdtemp())

        install_result = self._run_cli(
            "install",
            "--repo-root",
            str(repo_root),
            "--install-root",
            str(install_root),
            "--claude-user-root",
            str(claude_user_root),
            "--opencode-config-dir",
            str(opencode_config_dir),
            "--json",
        )
        self.assertEqual(install_result.returncode, 0)
        install_payload = json.loads(install_result.stdout)
        self.assertEqual(install_payload["host_integration_states"]["claude-code"], "verified-explicit-root")
        self.assertEqual(install_payload["opencode_config_dir"], str(opencode_config_dir))
        self.assertNotIn("opencode_user_root", install_payload)
        self.assertEqual(install_payload["host_integration_states"]["opencode"], "explicit-config-dir-candidate")
        self._install_real_opencode_scaffold(install_root, opencode_config_dir)

        doctor_result = self._run_cli(
            "doctor",
            "--install-root",
            str(install_root),
            "--claude-user-root",
            str(claude_user_root),
            "--opencode-config-dir",
            str(opencode_config_dir),
            "--json",
        )
        self.assertEqual(doctor_result.returncode, 0)
        doctor_payload = json.loads(doctor_result.stdout)
        self.assertEqual(doctor_payload["host_states"]["claude-code"], "verified-explicit-root")
        self.assertEqual(doctor_payload["opencode_config_dir"], str(opencode_config_dir))
        self.assertNotIn("opencode_user_root", doctor_payload)
        self.assertEqual(doctor_payload["host_states"]["opencode"], "verified-explicit-config-dir")
        checks = {check["name"]: check for check in doctor_payload["checks"]}
        self.assertEqual(checks["opencode-config-dir-recorded"]["state"], "assumed")
        self.assertEqual(checks["opencode-launcher-smoke"]["status"], "ok")
        self.assertEqual(checks["opencode-explicit-config-dir-rollout-gated"]["status"], "ok")

        uninstall_result = self._run_cli(
            "uninstall",
            "--install-root",
            str(install_root),
            "--claude-user-root",
            str(claude_user_root),
            "--opencode-config-dir",
            str(opencode_config_dir),
            "--json",
        )
        self.assertEqual(uninstall_result.returncode, 0)
        uninstall_payload = json.loads(uninstall_result.stdout)
        self.assertEqual(uninstall_payload["opencode_config_dir"], str(opencode_config_dir))
        self.assertNotIn("opencode_user_root", uninstall_payload)
        self.assertGreater(uninstall_payload["removed_count"], 0)

    def test_default_home_wrapper_smoke_preserves_unrelated_claude_state_and_verifies_host_global(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        fake_home = Path(tempfile.mkdtemp())
        settings_path, custom_skill_path = seed_default_home_claude_state(fake_home)

        install_payload, doctor_payload, uninstall_payload = self._run_default_home_wrapper_smoke(
            repo_root=repo_root,
            install_root=install_root,
            fake_home=fake_home,
        )

        self.assertEqual(install_payload["claude_user_root"], str(fake_home / ".claude"))
        self.assertEqual(install_payload["host_integration_states"]["claude-code"], "host-global-candidate")
        self.assertEqual(doctor_payload["host_states"]["claude-code"], "verified-host-global")
        self.assertEqual(uninstall_payload["claude_user_root"], str(fake_home / ".claude"))
        self.assertGreater(uninstall_payload["removed_count"], 0)
        self.assertEqual(json.loads(settings_path.read_text(encoding="utf-8")), {"theme": "dark"})
        self.assertTrue(custom_skill_path.exists())
        self.assertFalse((fake_home / ".claude/skills/python-safe-editing/SKILL.md").exists())
        self.assertFalse((fake_home / ".claude/skills/host-routing/SKILL.md").exists())


    def test_doctor_text_output_downgrades_poisoned_verified_explicit_config_dir_when_all_opencode_asset_records_are_missing(self):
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
        manifest["assets"] = [asset for asset in manifest["assets"] if asset.get("host") != "opencode"]
        manifest_path_for(install_root).write_text(json.dumps(manifest), encoding="utf-8")

        result = self._run_cli(
            "doctor",
            "--install-root",
            str(install_root),
            "--claude-user-root",
            str(claude_user_root),
            "--opencode-config-dir",
            str(opencode_config_dir),
        )

        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, "")
        self.assertIn("doctor status: warn", result.stdout)
        self.assertIn("host state claude-code: verified-explicit-root", result.stdout)
        self.assertIn("host state opencode: explicit-config-dir-candidate", result.stdout)
        self.assertNotIn("host state opencode: verified-explicit-config-dir", result.stdout)
        self.assertIn(
            "opencode-plugin-assets-present: warn [verified] - OpenCode assets are recorded without managed plugin assets in the explicit config dir.",
            result.stdout,
        )
        self.assertIn(
            "opencode-bridge-config-present: warn [verified] - OpenCode assets are recorded without a managed bridge config in the explicit config dir.",
            result.stdout,
        )
        self.assertIn(
            "opencode-launcher-smoke: ok [verified] - OpenCode launcher returned the expected direct-edit action contract.",
            result.stdout,
        )
        self.assertIn(
            "opencode-explicit-config-dir-rollout-gated: warn [verified] - OpenCode explicit-config-dir candidate remains gated until config-dir, plugin assets, bridge config, and launcher smoke checks all pass.",
            result.stdout,
        )


    def test_cli_json_doctor_downgrades_poisoned_verified_explicit_config_dir_when_all_opencode_asset_records_are_missing(self):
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
        manifest["assets"] = [asset for asset in manifest["assets"] if asset.get("host") != "opencode"]
        manifest_path_for(install_root).write_text(json.dumps(manifest), encoding="utf-8")

        result = self._run_cli(
            "doctor",
            "--install-root",
            str(install_root),
            "--claude-user-root",
            str(claude_user_root),
            "--opencode-config-dir",
            str(opencode_config_dir),
            "--json",
        )

        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, "")
        payload = json.loads(result.stdout)
        checks = {check["name"]: check for check in payload["checks"]}

        self.assertEqual(payload["command"], "doctor")
        self.assertTrue(payload["success"])
        self.assertEqual(payload["message"], "Doctor completed with status warn.")
        self.assertEqual(payload["status"], "warn")
        self.assertEqual(payload["host_states"]["claude-code"], "verified-explicit-root")
        self.assertEqual(payload["host_states"]["opencode"], "explicit-config-dir-candidate")
        self.assertEqual(payload["opencode_config_dir"], str(opencode_config_dir))
        self.assertEqual(checks["opencode-plugin-assets-present"]["status"], "warn")
        self.assertEqual(checks["opencode-plugin-assets-present"]["state"], "verified")
        self.assertEqual(
            checks["opencode-plugin-assets-present"]["message"],
            "OpenCode assets are recorded without managed plugin assets in the explicit config dir.",
        )
        self.assertEqual(checks["opencode-bridge-config-present"]["status"], "warn")
        self.assertEqual(checks["opencode-bridge-config-present"]["state"], "verified")
        self.assertEqual(
            checks["opencode-bridge-config-present"]["message"],
            "OpenCode assets are recorded without a managed bridge config in the explicit config dir.",
        )
        self.assertEqual(checks["opencode-launcher-smoke"]["status"], "ok")
        self.assertEqual(checks["opencode-launcher-smoke"]["state"], "verified")
        self.assertEqual(
            checks["opencode-launcher-smoke"]["message"],
            "OpenCode launcher returned the expected direct-edit action contract.",
        )
        self.assertEqual(checks["opencode-explicit-config-dir-rollout-gated"]["status"], "warn")
        self.assertEqual(checks["opencode-explicit-config-dir-rollout-gated"]["state"], "verified")
        self.assertEqual(
            checks["opencode-explicit-config-dir-rollout-gated"]["message"],
            "OpenCode explicit-config-dir candidate remains gated until config-dir, plugin assets, bridge config, and launcher smoke checks all pass.",
        )

    def test_uninstall_wrapper_removes_poisoned_explicit_opencode_assets_when_all_opencode_asset_records_are_missing(self):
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
        plugin_path = opencode_config_dir / "plugins/editpyskills.js"
        bridge_path = opencode_config_dir / "editpyskills-bridge.json"
        launcher_path = assets_root_for(install_root) / "packages/plugin/opencode/scaffold/launcher.py"
        plugin_manifest_path = assets_root_for(install_root) / "packages/plugin/opencode/manifest.json"
        template_path = assets_root_for(install_root) / "packages/plugin/opencode/templates/README.txt"
        manifest = json.loads(manifest_path_for(install_root).read_text(encoding="utf-8"))
        manifest["host_integration_states"]["opencode"] = "verified-explicit-config-dir"
        manifest["assets"] = [asset for asset in manifest["assets"] if asset.get("host") != "opencode"]
        manifest_path_for(install_root).write_text(json.dumps(manifest), encoding="utf-8")

        self.assertTrue(plugin_path.exists())
        self.assertTrue(bridge_path.exists())
        self.assertTrue(launcher_path.exists())
        self.assertTrue(plugin_manifest_path.exists())
        self.assertTrue(template_path.exists())

        result = self._run_wrapper(
            Path(__file__).resolve().parents[3] / "scripts/uninstall/uninstall.py",
            "uninstall",
            "--install-root",
            str(install_root),
            "--claude-user-root",
            str(claude_user_root),
            "--opencode-config-dir",
            str(opencode_config_dir),
            "--json",
        )

        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, "")
        payload = json.loads(result.stdout)
        self.assertEqual(payload["command"], "uninstall")
        self.assertTrue(payload["success"])
        self.assertEqual(payload["message"], "Uninstalled repo-managed assets.")
        self.assertEqual(payload["claude_user_root"], str(claude_user_root))
        self.assertEqual(payload["opencode_config_dir"], str(opencode_config_dir))
        self.assertFalse(plugin_path.exists())
        self.assertFalse(bridge_path.exists())
        self.assertFalse(launcher_path.exists())
        self.assertFalse(plugin_manifest_path.exists())
        self.assertFalse(template_path.exists())

if __name__ == "__main__":
    unittest.main()
