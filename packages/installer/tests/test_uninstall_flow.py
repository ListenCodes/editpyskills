import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from editpyskills_installer.install_flow import install_repo_assets
from editpyskills_installer.manifest import load_manifest, write_manifest
from editpyskills_installer.models import InstallManifest, InstalledAsset
from editpyskills_installer.paths import manifest_path_for
from editpyskills_installer.uninstall_flow import uninstall_repo_assets
from fixture_builder import build_installer_repo_fixture, seed_default_home_claude_state


class UninstallFlowTests(unittest.TestCase):
    def test_uninstall_removes_only_manifest_managed_assets(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        default_opencode_root = Path(tempfile.mkdtemp())

        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_opencode_root):
            install_result = install_repo_assets(
                repo_root=repo_root,
                install_root=install_root,
                claude_user_root=claude_user_root,
            )
        self.assertTrue(install_result.success)
        user_file = install_root / "user-file.txt"
        user_file.write_text("keep me", encoding="utf-8")
        assets_user_file = install_root / "assets/user-not-managed.txt"
        assets_user_file.parent.mkdir(parents=True, exist_ok=True)
        assets_user_file.write_text("keep me too", encoding="utf-8")
        default_plugin = default_opencode_root / "plugins/editpyskills.js"
        default_plugin.parent.mkdir(parents=True, exist_ok=True)
        default_plugin.write_text("user-owned plugin", encoding="utf-8")
        default_bridge = default_opencode_root / "editpyskills-bridge.json"
        default_bridge.write_text("{}", encoding="utf-8")

        result = uninstall_repo_assets(install_root=install_root)

        self.assertTrue(result.success)
        self.assertEqual(len(result.removed_assets), 16)
        self.assertTrue(user_file.exists())
        self.assertTrue(assets_user_file.exists())
        self.assertFalse(manifest_path_for(install_root).exists())
        self.assertFalse((claude_user_root / "skills/python-safe-editing/SKILL.md").exists())
        self.assertTrue(default_plugin.exists())
        self.assertTrue(default_bridge.exists())

    def test_uninstall_warns_when_managed_file_is_missing(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        default_opencode_root = Path(tempfile.mkdtemp())

        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_opencode_root):
            install_result = install_repo_assets(
                repo_root=repo_root,
                install_root=install_root,
                claude_user_root=claude_user_root,
            )
        self.assertTrue(install_result.success)
        missing_path = install_root / "assets/packages/plugin/claude-code/manifest.json"
        missing_path.unlink()
        default_plugin = default_opencode_root / "plugins/editpyskills.js"
        default_plugin.parent.mkdir(parents=True, exist_ok=True)
        default_plugin.write_text("user-owned plugin", encoding="utf-8")
        default_bridge = default_opencode_root / "editpyskills-bridge.json"
        default_bridge.write_text("{}", encoding="utf-8")

        result = uninstall_repo_assets(install_root=install_root)

        self.assertTrue(result.success)
        self.assertIn("missing", result.message.lower())
        self.assertFalse(manifest_path_for(install_root).exists())
        self.assertFalse((claude_user_root / "skills/host-routing/SKILL.md").exists())
        self.assertTrue(default_plugin.exists())
        self.assertTrue(default_bridge.exists())

    def test_uninstall_fails_when_manifest_target_escapes_install_root(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        default_opencode_root = Path(tempfile.mkdtemp())
        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_opencode_root):
            install_result = install_repo_assets(
                repo_root=repo_root,
                install_root=install_root,
                claude_user_root=claude_user_root,
            )
        self.assertTrue(install_result.success)
        external_dir = Path(tempfile.mkdtemp())
        external_file = external_dir / "outside.txt"
        external_file.write_text("do not delete", encoding="utf-8")

        manifest = load_manifest(manifest_path_for(install_root))
        write_manifest(
            manifest_path_for(install_root),
            InstallManifest(
                manifest_version=manifest.manifest_version,
                tool=manifest.tool,
                install_mode=manifest.install_mode,
                install_root=manifest.install_root,
                source_root=manifest.source_root,
                assets=(
                    InstalledAsset(
                        source=manifest.assets[0].source,
                        target="../outside.txt",
                        kind=manifest.assets[0].kind,
                        host=manifest.assets[0].host,
                        root=manifest.assets[0].root,
                    ),
                    *manifest.assets[1:],
                ),
                managed_roots=manifest.managed_roots,
                hosts=manifest.hosts,
            ),
        )

        result = uninstall_repo_assets(install_root=install_root)

        self.assertFalse(result.success)
        self.assertIn("outside", result.message.lower())
        self.assertTrue(external_file.exists())
        self.assertTrue(manifest_path_for(install_root).exists())

    def test_uninstall_fails_when_claude_settings_target_escapes_root_without_partial_removal(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        default_opencode_root = Path(tempfile.mkdtemp())
        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_opencode_root):
            install_result = install_repo_assets(
                repo_root=repo_root,
                install_root=install_root,
                claude_user_root=claude_user_root,
            )
        self.assertTrue(install_result.success)

        manifest = load_manifest(manifest_path_for(install_root))
        claude_settings_index = next(
            index for index, asset in enumerate(manifest.assets) if asset.kind == "claude-settings"
        )
        escaped_settings_asset = InstalledAsset(
            source=manifest.assets[claude_settings_index].source,
            target="../settings.json",
            kind=manifest.assets[claude_settings_index].kind,
            host=manifest.assets[claude_settings_index].host,
            root=manifest.assets[claude_settings_index].root,
        )
        write_manifest(
            manifest_path_for(install_root),
            InstallManifest(
                manifest_version=manifest.manifest_version,
                tool=manifest.tool,
                install_mode=manifest.install_mode,
                install_root=manifest.install_root,
                source_root=manifest.source_root,
                assets=(
                    *manifest.assets[:claude_settings_index],
                    escaped_settings_asset,
                    *manifest.assets[claude_settings_index + 1 :],
                ),
                managed_roots=manifest.managed_roots,
                hosts=manifest.hosts,
                host_integration_states=manifest.host_integration_states,
            ),
        )

        managed_asset = next(asset for asset in manifest.assets if asset.root == "install-root")
        managed_asset_path = install_root / managed_asset.target
        managed_claude_skill = claude_user_root / "skills/python-safe-editing/SKILL.md"

        result = uninstall_repo_assets(install_root=install_root)

        self.assertFalse(result.success)
        self.assertIn("settings.json", result.message.lower())
        self.assertTrue(managed_asset_path.exists())
        self.assertTrue(managed_claude_skill.exists())
        self.assertTrue(manifest_path_for(install_root).exists())

    def test_uninstall_succeeds_without_claude_user_root_when_manifest_has_no_claude_assets(self):
        install_root = Path(tempfile.mkdtemp())
        opencode_config_dir = Path(tempfile.mkdtemp())
        plugin_path = opencode_config_dir / "plugins/editpyskills.js"
        plugin_path.parent.mkdir(parents=True, exist_ok=True)
        plugin_path.write_text("managed", encoding="utf-8")
        bridge_path = opencode_config_dir / "editpyskills-bridge.json"
        bridge_path.write_text("{}", encoding="utf-8")
        write_manifest(
            manifest_path_for(install_root),
            InstallManifest(
                manifest_version=1,
                tool="editpyskills",
                install_mode="global",
                install_root=str(install_root),
                source_root=str(install_root),
                assets=(
                    InstalledAsset(
                        source="packages/plugin/opencode/plugin.js",
                        target="plugins/editpyskills.js",
                        kind="opencode-plugin",
                        host="opencode",
                        root="opencode-config-dir",
                    ),
                    InstalledAsset(
                        source="packages/plugin/opencode/bridge.json",
                        target="editpyskills-bridge.json",
                        kind="opencode-bridge-config",
                        host="opencode",
                        root="opencode-config-dir",
                    ),
                ),
                managed_roots={
                    "install-root": str(install_root),
                    "opencode-config-dir": str(opencode_config_dir),
                },
                hosts=("opencode",),
                host_integration_states={"opencode": "verified-explicit-config-dir"},
            ),
        )

        result = uninstall_repo_assets(install_root=install_root, opencode_config_dir=opencode_config_dir)

        self.assertTrue(result.success)
        self.assertFalse(plugin_path.exists())
        self.assertFalse(bridge_path.exists())
        self.assertFalse(manifest_path_for(install_root).exists())

    def test_uninstall_removes_only_managed_hook_groups_and_managed_claude_skills(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        default_opencode_root = Path(tempfile.mkdtemp())
        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_opencode_root):
            install_result = install_repo_assets(
                repo_root=repo_root,
                install_root=install_root,
                claude_user_root=claude_user_root,
            )
        self.assertTrue(install_result.success)
        settings_path = claude_user_root / "settings.json"
        settings = json.loads(settings_path.read_text(encoding="utf-8"))
        settings["unrelated"] = True
        settings["hooks"]["UserPromptSubmit"].insert(0, {"hooks": [{"type": "command", "command": "python keep.py"}]})
        settings["hooks"]["PreToolUse"].insert(0, {"matcher": "Read", "hooks": [{"type": "command", "command": "python keep-read.py"}]})
        settings_path.write_text(json.dumps(settings), encoding="utf-8")
        unrelated_skill = claude_user_root / "skills/unrelated/SKILL.md"
        unrelated_skill.parent.mkdir(parents=True, exist_ok=True)
        unrelated_skill.write_text("keep me", encoding="utf-8")

        result = uninstall_repo_assets(install_root=install_root)

        self.assertTrue(result.success)
        self.assertTrue(unrelated_skill.exists())
        cleaned = json.loads(settings_path.read_text(encoding="utf-8"))
        self.assertTrue(cleaned["unrelated"])
        self.assertEqual(cleaned["hooks"]["UserPromptSubmit"], [{"hooks": [{"type": "command", "command": "python keep.py"}]}])
        self.assertEqual(
            cleaned["hooks"]["PreToolUse"],
            [{"matcher": "Read", "hooks": [{"type": "command", "command": "python keep-read.py"}]}],
        )
        self.assertFalse((claude_user_root / "skills/python-safe-editing/SKILL.md").exists())
        self.assertFalse((claude_user_root / "skills/host-routing/SKILL.md").exists())

    def test_uninstall_preserves_unrelated_empty_hook_events(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        default_opencode_root = Path(tempfile.mkdtemp())
        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_opencode_root):
            install_result = install_repo_assets(
                repo_root=repo_root,
                install_root=install_root,
                claude_user_root=claude_user_root,
            )
        self.assertTrue(install_result.success)
        settings_path = claude_user_root / "settings.json"
        settings = json.loads(settings_path.read_text(encoding="utf-8"))
        settings["hooks"]["CustomEvent"] = []
        settings_path.write_text(json.dumps(settings), encoding="utf-8")

        result = uninstall_repo_assets(install_root=install_root)

        self.assertTrue(result.success)
        cleaned = json.loads(settings_path.read_text(encoding="utf-8"))
        self.assertIn("hooks", cleaned)
        self.assertEqual(cleaned["hooks"]["CustomEvent"], [])

    def test_uninstall_fails_when_explicit_claude_user_root_differs_from_manifest(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        recorded_claude_root = Path(tempfile.mkdtemp())
        requested_claude_root = Path(tempfile.mkdtemp())
        default_opencode_root = Path(tempfile.mkdtemp())
        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_opencode_root):
            install_result = install_repo_assets(
                repo_root=repo_root,
                install_root=install_root,
                claude_user_root=recorded_claude_root,
            )
        self.assertTrue(install_result.success)

        result = uninstall_repo_assets(install_root=install_root, claude_user_root=requested_claude_root)

        self.assertFalse(result.success)
        self.assertIn("claude user root", result.message.lower())
        self.assertTrue((recorded_claude_root / "skills/python-safe-editing/SKILL.md").exists())
        self.assertTrue(manifest_path_for(install_root).exists())

    def test_uninstall_leaves_malformed_claude_settings_unchanged(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        default_opencode_root = Path(tempfile.mkdtemp())
        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_opencode_root):
            install_result = install_repo_assets(
                repo_root=repo_root,
                install_root=install_root,
                claude_user_root=claude_user_root,
            )
        self.assertTrue(install_result.success)
        settings_path = claude_user_root / "settings.json"
        settings_path.write_text("not json", encoding="utf-8")

        result = uninstall_repo_assets(install_root=install_root)

        self.assertTrue(result.success)
        self.assertIn("settings unchanged", result.message.lower())
        self.assertEqual(settings_path.read_text(encoding="utf-8"), "not json")
        self.assertFalse((claude_user_root / "skills/python-safe-editing/SKILL.md").exists())
        self.assertFalse(manifest_path_for(install_root).exists())

    def test_uninstall_leaves_non_object_claude_settings_unchanged(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        default_opencode_root = Path(tempfile.mkdtemp())
        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_opencode_root):
            install_result = install_repo_assets(
                repo_root=repo_root,
                install_root=install_root,
                claude_user_root=claude_user_root,
            )
        self.assertTrue(install_result.success)
        settings_path = claude_user_root / "settings.json"
        settings_path.write_text("[]", encoding="utf-8")

        result = uninstall_repo_assets(install_root=install_root)

        self.assertTrue(result.success)
        self.assertIn("settings unchanged", result.message.lower())
        self.assertEqual(settings_path.read_text(encoding="utf-8"), "[]")
        self.assertFalse((claude_user_root / "skills/host-routing/SKILL.md").exists())
        self.assertFalse(manifest_path_for(install_root).exists())

    def test_uninstall_removes_only_installer_managed_opencode_config_dir_files(self):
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
        unrelated_plugin = opencode_config_dir / "plugins/unrelated.js"
        unrelated_plugin.parent.mkdir(parents=True, exist_ok=True)
        unrelated_plugin.write_text("keep me", encoding="utf-8")
        unrelated_root_file = opencode_config_dir / "user-owned.json"
        unrelated_root_file.write_text("{}", encoding="utf-8")
        settings_path = opencode_config_dir / "settings.json"
        settings_path.write_text("not json", encoding="utf-8")

        result = uninstall_repo_assets(
            install_root=install_root,
            claude_user_root=claude_user_root,
            opencode_config_dir=opencode_config_dir,
        )

        self.assertTrue(result.success)
        self.assertFalse((opencode_config_dir / "plugins/editpyskills.js").exists())
        self.assertFalse((opencode_config_dir / "editpyskills-bridge.json").exists())
        self.assertTrue(unrelated_plugin.exists())
        self.assertTrue(unrelated_root_file.exists())
        self.assertTrue(settings_path.exists())
        self.assertFalse(manifest_path_for(install_root).exists())

    def test_uninstall_fails_when_explicit_opencode_config_dir_differs_from_manifest(self):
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

        result = uninstall_repo_assets(
            install_root=install_root,
            claude_user_root=claude_user_root,
            opencode_config_dir=requested_opencode_config_dir,
        )

        self.assertFalse(result.success)
        self.assertIn("opencode config dir", result.message.lower())
        self.assertTrue((recorded_opencode_config_dir / "plugins/editpyskills.js").exists())
        self.assertTrue((recorded_opencode_config_dir / "editpyskills-bridge.json").exists())
        self.assertTrue(manifest_path_for(install_root).exists())

    def test_uninstall_default_home_preserves_unrelated_claude_settings_and_custom_skill(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        fake_home = Path(tempfile.mkdtemp())
        settings_path, custom_skill_path = seed_default_home_claude_state(fake_home)

        with patch("pathlib.Path.home", return_value=fake_home):
            install_repo_assets(repo_root=repo_root, install_root=install_root)
            result = uninstall_repo_assets(install_root=install_root)

        self.assertTrue(result.success)
        cleaned = json.loads(settings_path.read_text(encoding="utf-8"))
        self.assertEqual(cleaned, {"theme": "dark"})
        self.assertTrue(custom_skill_path.exists())
        self.assertFalse((fake_home / ".claude/skills/python-safe-editing/SKILL.md").exists())
        self.assertFalse((fake_home / ".claude/skills/host-routing/SKILL.md").exists())
        self.assertFalse(manifest_path_for(install_root).exists())

    def test_uninstall_default_opencode_root_preserves_unrelated_settings(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        default_root = Path(tempfile.mkdtemp())
        settings_path = default_root / "settings.json"
        settings_path.write_text(json.dumps({"theme": "dark", "telemetry": False}), encoding="utf-8")
        plugin_path = default_root / "plugins/editpyskills.js"
        plugin_path.parent.mkdir(parents=True, exist_ok=True)
        plugin_path.write_text("user-owned plugin", encoding="utf-8")
        bridge_path = default_root / "editpyskills-bridge.json"
        bridge_path.write_text("{}", encoding="utf-8")

        with patch("editpyskills_installer.opencode._verified_default_opencode_user_root", return_value=default_root):
            install_repo_assets(
                repo_root=repo_root,
                install_root=install_root,
                claude_user_root=claude_user_root,
            )
            result = uninstall_repo_assets(install_root=install_root, claude_user_root=claude_user_root)

        self.assertTrue(result.success)
        self.assertEqual(
            json.loads(settings_path.read_text(encoding="utf-8")),
            {"theme": "dark", "telemetry": False},
        )
        self.assertTrue(plugin_path.exists())
        self.assertTrue(bridge_path.exists())
        self.assertFalse(manifest_path_for(install_root).exists())

    def test_uninstall_removes_poisoned_explicit_opencode_assets_when_all_opencode_asset_records_are_missing(self):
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
        launcher_path = install_root / "assets/packages/plugin/opencode/scaffold/launcher.py"
        plugin_manifest_path = install_root / "assets/packages/plugin/opencode/manifest.json"
        template_path = install_root / "assets/packages/plugin/opencode/templates/README.txt"
        manifest = json.loads(manifest_path_for(install_root).read_text(encoding="utf-8"))
        manifest["host_integration_states"]["opencode"] = "verified-explicit-config-dir"
        manifest["assets"] = [asset for asset in manifest["assets"] if asset.get("host") != "opencode"]
        manifest_path_for(install_root).write_text(json.dumps(manifest), encoding="utf-8")

        self.assertTrue(plugin_path.exists())
        self.assertTrue(bridge_path.exists())
        self.assertTrue(launcher_path.exists())
        self.assertTrue(plugin_manifest_path.exists())
        self.assertTrue(template_path.exists())

        result = uninstall_repo_assets(
            install_root=install_root,
            claude_user_root=claude_user_root,
            opencode_config_dir=opencode_config_dir,
        )

        self.assertTrue(result.success)
        self.assertEqual(result.message, "Uninstalled repo-managed assets.")
        self.assertFalse(plugin_path.exists())
        self.assertFalse(bridge_path.exists())
        self.assertFalse(launcher_path.exists())
        self.assertFalse(plugin_manifest_path.exists())
        self.assertFalse(template_path.exists())
        self.assertFalse(manifest_path_for(install_root).exists())

if __name__ == "__main__":
    unittest.main()
