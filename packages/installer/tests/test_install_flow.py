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

from editpyskills_installer.assets import collect_repo_assets
from editpyskills_installer.install_flow import _host_integration_states, install_repo_assets
from editpyskills_installer.opencode import opencode_bridge_config_path, opencode_launcher_path
from editpyskills_installer.manifest import MANIFEST_VERSION, load_manifest, write_manifest
from editpyskills_installer.models import InstallManifest, InstalledAsset
from editpyskills_installer.paths import assets_root_for, manifest_path_for
from fixture_builder import build_installer_repo_fixture


class InstallFlowAssetCollectionTests(unittest.TestCase):
    def test_collect_repo_assets_returns_explicit_repo_managed_assets_only(self):
        repo_root = build_installer_repo_fixture()

        assets = collect_repo_assets(repo_root)

        actual = {(asset.kind, asset.host, asset.root, asset.source, asset.target) for asset in assets}
        expected = {
            (
                "skill",
                None,
                "claude-user",
                str(repo_root / "skills/python-safe-editing/SKILL.md"),
                "skills/python-safe-editing/SKILL.md",
            ),
            (
                "skill",
                None,
                "claude-user",
                str(repo_root / "skills/host-routing/SKILL.md"),
                "skills/host-routing/SKILL.md",
            ),
            (
                "plugin-manifest",
                "claude-code",
                "install-root",
                str(repo_root / "packages/plugin/claude-code/manifest.json"),
                "packages/plugin/claude-code/manifest.json",
            ),
            (
                "template",
                "claude-code",
                "install-root",
                str(repo_root / "packages/plugin/claude-code/templates/README.txt"),
                "packages/plugin/claude-code/templates/README.txt",
            ),
            (
                "hook-launcher",
                "claude-code",
                "install-root",
                str(repo_root / "packages/plugin/claude-code/hooks/_bootstrap.py"),
                "packages/plugin/claude-code/hooks/_bootstrap.py",
            ),
            (
                "hook-launcher",
                "claude-code",
                "install-root",
                str(repo_root / "packages/plugin/claude-code/hooks/user_prompt_submit.py"),
                "packages/plugin/claude-code/hooks/user_prompt_submit.py",
            ),
            (
                "hook-launcher",
                "claude-code",
                "install-root",
                str(repo_root / "packages/plugin/claude-code/hooks/pre_tool_use.py"),
                "packages/plugin/claude-code/hooks/pre_tool_use.py",
            ),
            (
                "hook-runtime",
                "claude-code",
                "install-root",
                str(repo_root / "packages/plugin/claude-code/runtime/__init__.py"),
                "packages/plugin/claude-code/runtime/__init__.py",
            ),
            (
                "hook-runtime",
                "claude-code",
                "install-root",
                str(repo_root / "packages/plugin/claude-code/runtime/claude_code_hooks.py"),
                "packages/plugin/claude-code/runtime/claude_code_hooks.py",
            ),
            (
                "plugin-manifest",
                "opencode",
                "install-root",
                str(repo_root / "packages/plugin/opencode/manifest.json"),
                "packages/plugin/opencode/manifest.json",
            ),
            (
                "config-dir-plugin",
                "opencode",
                "opencode-config-dir",
                str(repo_root / "packages/plugin/opencode/config-dir/plugins/editpyskills.js"),
                "plugins/editpyskills.js",
            ),
            (
                "scaffold-launcher",
                "opencode",
                "install-root",
                str(repo_root / "packages/plugin/opencode/scaffold/launcher.py"),
                "packages/plugin/opencode/scaffold/launcher.py",
            ),
            (
                "scaffold-runtime",
                "opencode",
                "install-root",
                str(repo_root / "packages/plugin/opencode/scaffold/runtime/__init__.py"),
                "packages/plugin/opencode/scaffold/runtime/__init__.py",
            ),
            (
                "scaffold-runtime",
                "opencode",
                "install-root",
                str(repo_root / "packages/plugin/opencode/scaffold/runtime/opencode_scaffold.py"),
                "packages/plugin/opencode/scaffold/runtime/opencode_scaffold.py",
            ),
            (
                "scaffold-runtime",
                "opencode",
                "install-root",
                str(repo_root / "packages/plugin/opencode/scaffold/runtime/contracts.py"),
                "packages/plugin/opencode/scaffold/runtime/contracts.py",
            ),
            (
                "template",
                "opencode",
                "install-root",
                str(repo_root / "packages/plugin/opencode/templates/README.txt"),
                "packages/plugin/opencode/templates/README.txt",
            ),
        }

        self.assertEqual(actual, expected)

    def test_collect_repo_assets_real_repo_sources_exist(self):
        repo_root = Path(__file__).resolve().parents[3]

        assets = collect_repo_assets(repo_root)

        missing_sources = [asset.source for asset in assets if not Path(asset.source).exists()]

        self.assertEqual(missing_sources, [])


class InstallFlowExecutionTests(unittest.TestCase):
    def test_install_into_test_root_copies_assets_and_writes_manifest(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        fake_home = Path(tempfile.mkdtemp())
        implicit_opencode_root = fake_home / ".config" / "opencode"

        with patch("editpyskills_installer.opencode.Path.home", return_value=fake_home):
            result = install_repo_assets(repo_root=repo_root, install_root=install_root, claude_user_root=claude_user_root)

        self.assertTrue(result.success)
        self.assertEqual(result.installed_count, 16)
        self.assertEqual(result.install_root, install_root)
        self.assertTrue(manifest_path_for(install_root).exists())

        manifest = load_manifest(manifest_path_for(install_root))
        self.assertEqual(manifest.install_root, str(install_root))
        self.assertEqual(manifest.source_root, str(repo_root))
        self.assertEqual(manifest.hosts, ("claude-code",))
        self.assertEqual(manifest.host_integration_states["claude-code"], "verified-explicit-root")
        self.assertNotIn("opencode", manifest.host_integration_states)
        self.assertNotIn("opencode-config-dir", manifest.managed_roots)

        installed_targets = {(asset.root, asset.target) for asset in manifest.assets}
        self.assertEqual(
            installed_targets,
            {
                ("claude-user", "skills/python-safe-editing/SKILL.md"),
                ("claude-user", "skills/host-routing/SKILL.md"),
                ("install-root", "assets/packages/plugin/claude-code/manifest.json"),
                ("install-root", "assets/packages/plugin/claude-code/templates/README.txt"),
                ("install-root", "assets/packages/plugin/claude-code/hooks/_bootstrap.py"),
                ("install-root", "assets/packages/plugin/claude-code/hooks/user_prompt_submit.py"),
                ("install-root", "assets/packages/plugin/claude-code/hooks/pre_tool_use.py"),
                ("install-root", "assets/packages/plugin/claude-code/runtime/__init__.py"),
                ("install-root", "assets/packages/plugin/claude-code/runtime/claude_code_hooks.py"),
                ("install-root", "assets/packages/plugin/opencode/manifest.json"),
                ("install-root", "assets/packages/plugin/opencode/scaffold/launcher.py"),
                ("install-root", "assets/packages/plugin/opencode/scaffold/runtime/__init__.py"),
                ("install-root", "assets/packages/plugin/opencode/scaffold/runtime/opencode_scaffold.py"),
                ("install-root", "assets/packages/plugin/opencode/scaffold/runtime/contracts.py"),
                ("install-root", "assets/packages/plugin/opencode/templates/README.txt"),
                ("claude-user", "settings.json"),
            },
        )
        self.assertTrue(
            (assets_root_for(install_root) / "packages/plugin/opencode/scaffold/runtime/contracts.py").exists()
        )
        self.assertFalse((implicit_opencode_root / "plugins/editpyskills.js").exists())
        self.assertFalse(opencode_bridge_config_path(implicit_opencode_root).exists())
        self.assertEqual(
            (assets_root_for(install_root) / "packages/plugin/claude-code/hooks/_bootstrap.py").read_text(encoding="utf-8"),
            (repo_root / "packages/plugin/claude-code/hooks/_bootstrap.py").read_text(encoding="utf-8"),
        )
        opencode_plugin_manifest = json.loads(
            (assets_root_for(install_root) / "packages/plugin/opencode/manifest.json").read_text(encoding="utf-8")
        )
        self.assertEqual(opencode_plugin_manifest["status"], "unverified")
        self.assertEqual(opencode_plugin_manifest["integration_state"], "assumed-partial")

    def test_install_without_explicit_opencode_config_dir_skips_opencode_host_claims(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        fake_home = Path(tempfile.mkdtemp())

        with patch("editpyskills_installer.opencode.Path.home", return_value=fake_home):
            result = install_repo_assets(repo_root=repo_root, install_root=install_root, claude_user_root=claude_user_root)

        self.assertTrue(result.success)
        manifest = load_manifest(manifest_path_for(install_root))
        self.assertEqual(result.hosts, ("claude-code",))
        self.assertEqual(manifest.hosts, ("claude-code",))
        self.assertNotIn("opencode", result.host_integration_states)
        self.assertNotIn("opencode", manifest.host_integration_states)
        self.assertNotIn("opencode-config-dir", manifest.managed_roots)

    def test_host_integration_states_skips_opencode_without_recorded_config_dir(self):
        states = _host_integration_states(
            Path(tempfile.mkdtemp()),
            ("opencode",),
            opencode_config_dir=None,
            opencode_config_dir_was_explicit=False,
        )

        self.assertNotIn("opencode", states)

    def test_repeated_installs_are_deterministic(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        fake_home = Path(tempfile.mkdtemp())

        with patch("editpyskills_installer.opencode.Path.home", return_value=fake_home):
            first = install_repo_assets(repo_root=repo_root, install_root=install_root, claude_user_root=claude_user_root)
            first_manifest = load_manifest(manifest_path_for(install_root))
            second = install_repo_assets(repo_root=repo_root, install_root=install_root, claude_user_root=claude_user_root)
            second_manifest = load_manifest(manifest_path_for(install_root))

        self.assertTrue(first.success)
        self.assertTrue(second.success)
        self.assertEqual(first.installed_assets, second.installed_assets)
        self.assertEqual(first_manifest, second_manifest)
        self.assertEqual(first.hosts, ("claude-code",))
        self.assertEqual(second.hosts, ("claude-code",))
        self.assertNotIn("opencode", first.host_integration_states)
        self.assertNotIn("opencode", second.host_integration_states)

    def test_install_overwrites_only_manifest_managed_targets(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        fake_home = Path(tempfile.mkdtemp())
        managed_path = claude_user_root / "skills/python-safe-editing/SKILL.md"
        managed_path.parent.mkdir(parents=True, exist_ok=True)
        managed_path.write_text("stale managed content\n", encoding="utf-8")
        recorded_opencode_root = fake_home / ".config" / "opencode"

        write_manifest(
            manifest_path_for(install_root),
            InstallManifest(
                manifest_version=MANIFEST_VERSION,
                tool="editpyskills-installer",
                install_mode="repo-managed",
                install_root=str(install_root),
                source_root=str(repo_root),
                assets=(
                    InstalledAsset(
                        source=str(repo_root / "skills/python-safe-editing/SKILL.md"),
                        target="skills/python-safe-editing/SKILL.md",
                        kind="skill",
                        host=None,
                        root="claude-user",
                    ),
                    InstalledAsset(
                        source=str(repo_root / "packages/plugin/opencode/config-dir/plugins/editpyskills.js"),
                        target="plugins/editpyskills.js",
                        kind="config-dir-plugin",
                        host="opencode",
                        root="opencode-config-dir",
                    ),
                    InstalledAsset(
                        source=str(recorded_opencode_root / "editpyskills-bridge.json"),
                        target="editpyskills-bridge.json",
                        kind="opencode-bridge-config",
                        host="opencode",
                        root="opencode-config-dir",
                    ),
                ),
                managed_roots={
                    "install-root": str(install_root),
                    "claude-user": str(claude_user_root),
                    "opencode-config-dir": str(recorded_opencode_root),
                },
                hosts=("opencode",),
            ),
        )

        with patch("editpyskills_installer.opencode.Path.home", return_value=fake_home):
            result = install_repo_assets(
                repo_root=repo_root,
                install_root=install_root,
                claude_user_root=claude_user_root,
                opencode_config_dir=recorded_opencode_root,
            )

        self.assertTrue(result.success)
        self.assertEqual(
            managed_path.read_text(encoding="utf-8"),
            (repo_root / "skills/python-safe-editing/SKILL.md").read_text(encoding="utf-8"),
        )

    def test_install_fails_when_target_exists_without_manifest_ownership(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        conflicting_path = claude_user_root / "skills/python-safe-editing/SKILL.md"
        conflicting_path.parent.mkdir(parents=True, exist_ok=True)
        conflicting_path.write_text("user owned content\n", encoding="utf-8")

        result = install_repo_assets(repo_root=repo_root, install_root=install_root, claude_user_root=claude_user_root)

        self.assertFalse(result.success)
        self.assertIn("not installer-managed", result.message)
        self.assertFalse(manifest_path_for(install_root).exists())
        self.assertEqual(conflicting_path.read_text(encoding="utf-8"), "user owned content\n")

    def test_install_fails_when_existing_manifest_is_invalid(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        manifest_path_for(install_root).write_text(json.dumps({"tool": "editpyskills-installer"}), encoding="utf-8")

        result = install_repo_assets(repo_root=repo_root, install_root=install_root)

        self.assertFalse(result.success)
        self.assertIn("invalid manifest", result.message)
        self.assertFalse((assets_root_for(install_root) / "packages/plugin/claude-code/hooks/_bootstrap.py").exists())

    def test_install_with_explicit_claude_user_root_merges_settings_and_installs_claude_skills(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        fake_home = Path(tempfile.mkdtemp())
        settings_path = claude_user_root / "settings.json"
        settings_path.parent.mkdir(parents=True, exist_ok=True)
        settings_path.write_text(
            json.dumps(
                {
                    "theme": "dark",
                    "hooks": {
                        "UserPromptSubmit": [{"hooks": [{"type": "command", "command": "python custom.py"}]}],
                        "PreToolUse": [{"matcher": "Read", "hooks": [{"type": "command", "command": "python read.py"}]}],
                    },
                }
            ),
            encoding="utf-8",
        )

        with patch("editpyskills_installer.opencode.Path.home", return_value=fake_home):
            result = install_repo_assets(repo_root=repo_root, install_root=install_root, claude_user_root=claude_user_root)

        self.assertTrue(result.success)
        self.assertTrue((claude_user_root / "skills/python-safe-editing/SKILL.md").exists())
        self.assertTrue((claude_user_root / "skills/host-routing/SKILL.md").exists())
        settings = json.loads(settings_path.read_text(encoding="utf-8"))
        self.assertEqual(settings["theme"], "dark")
        self.assertEqual(len(settings["hooks"]["UserPromptSubmit"]), 2)
        self.assertEqual(len(settings["hooks"]["PreToolUse"]), 2)
        self.assertEqual(
            settings["hooks"]["UserPromptSubmit"][-1]["hooks"][0]["command"],
            f'{sys.executable} "{assets_root_for(install_root) / "packages/plugin/claude-code/hooks/user_prompt_submit.py"}"',
        )
        self.assertEqual(
            settings["hooks"]["PreToolUse"][-1]["hooks"][0]["command"],
            f'{sys.executable} "{assets_root_for(install_root) / "packages/plugin/claude-code/hooks/pre_tool_use.py"}"',
        )

    def test_install_fails_when_existing_claude_settings_is_invalid_json(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        fake_home = Path(tempfile.mkdtemp())
        settings_path = claude_user_root / "settings.json"
        settings_path.parent.mkdir(parents=True, exist_ok=True)
        settings_path.write_text("not json", encoding="utf-8")

        with patch("editpyskills_installer.opencode.Path.home", return_value=fake_home):
            result = install_repo_assets(repo_root=repo_root, install_root=install_root, claude_user_root=claude_user_root)

        self.assertFalse(result.success)
        self.assertIn("claude settings", result.message.lower())
        self.assertEqual(settings_path.read_text(encoding="utf-8"), "not json")
        self.assertFalse(manifest_path_for(install_root).exists())
        self.assertFalse((claude_user_root / "skills/python-safe-editing/SKILL.md").exists())
        self.assertFalse((assets_root_for(install_root) / "packages/plugin/claude-code/hooks/_bootstrap.py").exists())

    def test_install_failure_does_not_create_verified_default_opencode_root(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        fake_home = Path(tempfile.mkdtemp())
        expected_opencode_root = fake_home / ".config" / "opencode"
        settings_path = claude_user_root / "settings.json"
        settings_path.parent.mkdir(parents=True, exist_ok=True)
        settings_path.write_text("not json", encoding="utf-8")

        with patch("editpyskills_installer.opencode.Path.home", return_value=fake_home):
            result = install_repo_assets(repo_root=repo_root, install_root=install_root, claude_user_root=claude_user_root)

        self.assertFalse(result.success)
        self.assertIn("claude settings", result.message.lower())
        self.assertFalse(expected_opencode_root.exists())

    def test_install_fails_when_existing_claude_settings_is_non_object_json(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        fake_home = Path(tempfile.mkdtemp())
        settings_path = claude_user_root / "settings.json"
        settings_path.parent.mkdir(parents=True, exist_ok=True)
        settings_path.write_text("[]", encoding="utf-8")

        with patch("editpyskills_installer.opencode.Path.home", return_value=fake_home):
            result = install_repo_assets(repo_root=repo_root, install_root=install_root, claude_user_root=claude_user_root)

        self.assertFalse(result.success)
        self.assertIn("claude settings", result.message.lower())
        self.assertEqual(settings_path.read_text(encoding="utf-8"), "[]")
        self.assertFalse(manifest_path_for(install_root).exists())
        self.assertFalse((claude_user_root / "skills/host-routing/SKILL.md").exists())
        self.assertFalse((assets_root_for(install_root) / "packages/plugin/claude-code/runtime/__init__.py").exists())

    def test_install_fails_when_existing_claude_settings_has_invalid_hooks_shape(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        fake_home = Path(tempfile.mkdtemp())
        settings_path = claude_user_root / "settings.json"
        settings_path.parent.mkdir(parents=True, exist_ok=True)
        original_settings = {"theme": "dark", "hooks": []}
        settings_path.write_text(json.dumps(original_settings), encoding="utf-8")

        with patch("editpyskills_installer.opencode.Path.home", return_value=fake_home):
            result = install_repo_assets(repo_root=repo_root, install_root=install_root, claude_user_root=claude_user_root)

        self.assertFalse(result.success)
        self.assertIn("hooks", result.message.lower())
        self.assertEqual(json.loads(settings_path.read_text(encoding="utf-8")), original_settings)
        self.assertFalse(manifest_path_for(install_root).exists())
        self.assertFalse((claude_user_root / "skills/python-safe-editing/SKILL.md").exists())
        self.assertFalse((assets_root_for(install_root) / "packages/plugin/claude-code/hooks/_bootstrap.py").exists())

    def test_install_records_host_global_candidate_for_default_home_claude_root(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        fake_home = Path(tempfile.mkdtemp())
        claude_user_root = fake_home / ".claude"

        with patch("editpyskills_installer.claude_code.Path.home", return_value=fake_home):
            result = install_repo_assets(repo_root=repo_root, install_root=install_root)

        self.assertTrue(result.success)
        manifest = load_manifest(manifest_path_for(install_root))
        self.assertEqual(manifest.managed_roots.get("claude-user"), str(claude_user_root))
        self.assertEqual(manifest.host_integration_states.get("claude-code"), "host-global-candidate")
        self.assertEqual(result.host_integration_states.get("claude-code"), "host-global-candidate")

    def test_install_with_explicit_opencode_config_dir_writes_bridge_config(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        opencode_config_dir = Path(tempfile.mkdtemp())

        result = install_repo_assets(
            repo_root=repo_root,
            install_root=install_root,
            claude_user_root=claude_user_root,
            opencode_config_dir=opencode_config_dir,
        )

        self.assertTrue(result.success)
        manifest = load_manifest(manifest_path_for(install_root))
        bridge_path = opencode_bridge_config_path(opencode_config_dir)
        bridge = json.loads(bridge_path.read_text(encoding="utf-8"))

        self.assertEqual(manifest.managed_roots["opencode-config-dir"], str(opencode_config_dir))
        self.assertEqual(manifest.host_integration_states["claude-code"], "verified-explicit-root")
        self.assertEqual(manifest.host_integration_states["opencode"], "explicit-config-dir-candidate")
        self.assertEqual(bridge["python_executable"], sys.executable)
        self.assertEqual(bridge["launcher_path"], str(opencode_launcher_path(install_root)))
        self.assertEqual(bridge["core_src"], str(repo_root / "packages" / "core" / "src"))
        self.assertTrue((opencode_config_dir / "plugins/editpyskills.js").exists())
        self.assertIn(
            ("opencode-config-dir", "editpyskills-bridge.json"),
            {(asset.root, asset.target) for asset in manifest.assets},
        )
        self.assertFalse((opencode_config_dir / "settings.json").exists())

    def test_install_fails_when_bridge_target_exists_without_manifest_ownership(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        opencode_config_dir = Path(tempfile.mkdtemp())
        bridge_path = opencode_bridge_config_path(opencode_config_dir)
        bridge_path.parent.mkdir(parents=True, exist_ok=True)
        bridge_path.write_text('{"user_owned": true}\n', encoding="utf-8")

        result = install_repo_assets(
            repo_root=repo_root,
            install_root=install_root,
            claude_user_root=claude_user_root,
            opencode_config_dir=opencode_config_dir,
        )

        self.assertFalse(result.success)
        self.assertIn("not installer-managed", result.message)

    def test_reinstall_without_explicit_opencode_config_dir_fails_when_manifest_already_manages_it(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        opencode_config_dir = Path(tempfile.mkdtemp())

        first_result = install_repo_assets(
            repo_root=repo_root,
            install_root=install_root,
            claude_user_root=claude_user_root,
            opencode_config_dir=opencode_config_dir,
        )

        self.assertTrue(first_result.success)

        second_result = install_repo_assets(
            repo_root=repo_root,
            install_root=install_root,
            claude_user_root=claude_user_root,
        )

        self.assertFalse(second_result.success)
        self.assertIn("opencode config dir", second_result.message.lower())
        self.assertIn("explicit", second_result.message.lower())

    def test_reinstall_without_explicit_opencode_config_dir_fails_after_explicit_default_path_install(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        default_opencode_root = Path(tempfile.mkdtemp())

        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_opencode_root):
            first_result = install_repo_assets(
                repo_root=repo_root,
                install_root=install_root,
                claude_user_root=claude_user_root,
                opencode_config_dir=default_opencode_root,
            )

            self.assertTrue(first_result.success)
            self.assertEqual(first_result.host_integration_states.get("opencode"), "explicit-config-dir-candidate")

            second_result = install_repo_assets(
                repo_root=repo_root,
                install_root=install_root,
                claude_user_root=claude_user_root,
            )

        self.assertFalse(second_result.success)
        self.assertIn("opencode config dir", second_result.message.lower())
        self.assertIn("explicit", second_result.message.lower())

    def test_install_with_empty_opencode_config_dir_returns_structured_failure(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())

        try:
            result = install_repo_assets(
                repo_root=repo_root,
                install_root=install_root,
                claude_user_root=claude_user_root,
                opencode_config_dir="",
            )
        except ValueError as exc:
            self.fail(f"install_repo_assets raised ValueError instead of returning InstallResult: {exc}")

        self.assertFalse(result.success)
        self.assertIn("config dir", result.message.lower())

    def test_opencode_plugin_run_preserves_existing_pythonpath(self):
        build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        opencode_config_dir = Path(tempfile.mkdtemp())
        repo_root = Path(__file__).resolve().parents[3]

        result = install_repo_assets(
            repo_root=repo_root,
            install_root=install_root,
            claude_user_root=claude_user_root,
            opencode_config_dir=opencode_config_dir,
        )
        self.assertTrue(result.success)

        bridge_path = opencode_bridge_config_path(opencode_config_dir)
        bridge = json.loads(bridge_path.read_text(encoding="utf-8"))

        dummy_launcher = Path(tempfile.mkdtemp()) / "dummy_launcher.py"
        dummy_launcher.write_text(
            "import json\n"
            "import os\n"
            "import sys\n"
            "payload = json.loads(sys.stdin.read())\n"
            "json.dump({'pythonpath': os.environ.get('PYTHONPATH', ''), 'payload': payload}, sys.stdout)\n",
            encoding="utf-8",
        )
        bridge["launcher_path"] = str(dummy_launcher)
        bridge_path.write_text(json.dumps(bridge, indent=2, sort_keys=True) + "\n", encoding="utf-8")

        plugin_path = opencode_config_dir / "plugins" / "editpyskills.js"
        runner_path = Path(tempfile.mkdtemp()) / "run_plugin.mjs"
        runner_path.write_text(
            "import { EditPySkillsPlugin } from "
            f"{json.dumps(plugin_path.as_uri())};\n"
            "const plugin = await EditPySkillsPlugin();\n"
            "const result = await plugin.run({ hello: 'world' });\n"
            "process.stdout.write(JSON.stringify(result));\n",
            encoding="utf-8",
        )

        existing_pythonpath = os.pathsep.join(["USER_SITE", "EXTRA_SITE"])
        env = dict(os.environ)
        env["PYTHONPATH"] = existing_pythonpath

        completed = subprocess.run(
            ["node", str(runner_path)],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
        )

        self.assertEqual(completed.returncode, 0, msg=completed.stderr)
        launcher_result = json.loads(completed.stdout)
        pythonpath_entries = launcher_result["pythonpath"].split(os.pathsep)
        self.assertIn(bridge["core_src"], pythonpath_entries)
        self.assertIn("USER_SITE", pythonpath_entries)
        self.assertIn("EXTRA_SITE", pythonpath_entries)
        self.assertEqual(launcher_result["payload"], {"hello": "world"})


if __name__ == "__main__":
    unittest.main()
