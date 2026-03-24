import importlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from editpyskills_installer.opencode import (
    OPENCODE_BRIDGE_CONFIG_NAME,
    OPENCODE_CONFIG_DIR_ROOT,
    OPENCODE_EXPLICIT_SCOPE_STATES,
    build_opencode_bridge_payload,
    is_explicit_opencode_host_state,
    opencode_bridge_config_path,
    opencode_command,
    opencode_launcher_path,
    opencode_plugins_dir,
    opencode_scaffold_dir,
    resolve_opencode_config_dir,
    resolve_opencode_user_root,
    serialize_opencode_bridge_payload,
)
from fixture_builder import build_installer_repo_fixture


class OpenCodeConfigDirHelperTests(unittest.TestCase):
    def test_resolve_opencode_config_dir_uses_explicit_root(self):
        root = Path(tempfile.mkdtemp())

        self.assertEqual(resolve_opencode_config_dir(str(root)), root)

    def test_resolve_opencode_config_dir_has_no_implicit_fallback(self):
        self.assertIsNone(resolve_opencode_config_dir(None))

    def test_resolve_opencode_config_dir_rejects_empty_string(self):
        with self.assertRaisesRegex(ValueError, "must not be empty"):
            resolve_opencode_config_dir("")

    def test_resolve_opencode_user_root_prefers_explicit_root_over_verified_default(self):
        fake_home = Path(tempfile.mkdtemp())
        explicit_root = Path(tempfile.mkdtemp())

        with patch("editpyskills_installer.opencode.Path.home", return_value=fake_home):
            self.assertEqual(resolve_opencode_user_root(str(explicit_root)), explicit_root)

    def test_verified_default_opencode_user_root_is_public_helper(self):
        fake_home = Path(tempfile.mkdtemp())
        helper = getattr(importlib.import_module("editpyskills_installer.opencode"), "verified_default_opencode_user_root", lambda: None)

        with patch("editpyskills_installer.opencode.Path.home", return_value=fake_home):
            self.assertEqual(helper(), fake_home / ".config" / "opencode")

    def test_opencode_config_dir_helpers_anchor_paths_under_root(self):
        config_dir = Path("/tmp/opencode-config")

        self.assertEqual(opencode_plugins_dir(config_dir), config_dir / "plugins")
        self.assertEqual(opencode_bridge_config_path(config_dir), config_dir / OPENCODE_BRIDGE_CONFIG_NAME)

    def test_opencode_explicit_scope_contract_is_shared(self):
        self.assertEqual(OPENCODE_CONFIG_DIR_ROOT, "opencode-config-dir")
        self.assertEqual(
            OPENCODE_EXPLICIT_SCOPE_STATES,
            frozenset({"explicit-config-dir-candidate", "verified-explicit-config-dir"}),
        )
        self.assertTrue(is_explicit_opencode_host_state("explicit-config-dir-candidate"))
        self.assertTrue(is_explicit_opencode_host_state("verified-explicit-config-dir"))
        self.assertFalse(is_explicit_opencode_host_state("host-global-candidate"))

    def test_opencode_host_state_claim_contract_is_shared(self):
        module = importlib.import_module("editpyskills_installer.opencode")
        host_global_candidate = getattr(module, "OPENCODE_HOST_GLOBAL_CANDIDATE_STATE", None)
        claim_helper = getattr(module, "opencode_host_state_claim", None)

        self.assertEqual(host_global_candidate, "host-global-candidate")
        self.assertIsNotNone(claim_helper)
        self.assertEqual(claim_helper(None), "missing")
        self.assertEqual(claim_helper(host_global_candidate), "assumed")
        self.assertEqual(claim_helper("explicit-config-dir-candidate"), "assumed")
        self.assertEqual(claim_helper("verified-explicit-config-dir"), "verified")
        self.assertEqual(claim_helper("unsupported-opencode-build"), "unsupported")
        self.assertIsNone(claim_helper("unexpected-state"))


class OpenCodeBridgePayloadTests(unittest.TestCase):
    def test_build_opencode_bridge_payload_uses_repo_root_and_managed_launcher(self):
        repo_root = Path("/repo")
        install_root = Path("/install")

        self.assertEqual(
            build_opencode_bridge_payload(repo_root=repo_root, install_root=install_root),
            {
                "core_src": str(repo_root / "packages" / "core" / "src"),
                "launcher_path": str(opencode_launcher_path(install_root)),
                "python_executable": sys.executable,
            },
        )

    def test_serialize_opencode_bridge_payload_is_deterministic_json(self):
        payload = {
            "python_executable": "/python",
            "core_src": "/repo/packages/core/src",
            "launcher_path": "/install/assets/packages/plugin/opencode/scaffold/launcher.py",
        }

        serialized = serialize_opencode_bridge_payload(payload)

        self.assertEqual(
            serialized,
            """{
  \"core_src\": \"/repo/packages/core/src\",
  \"launcher_path\": \"/install/assets/packages/plugin/opencode/scaffold/launcher.py\",
  \"python_executable\": \"/python\"
}
""",
        )
        self.assertEqual(json.loads(serialized), payload)


class OpenCodeRuntimeHelperTests(unittest.TestCase):
    def test_opencode_scaffold_dir_uses_install_assets_root(self):
        repo_root = build_installer_repo_fixture()
        install_root = Path(tempfile.mkdtemp())

        self.assertTrue((repo_root / "packages" / "plugin" / "opencode" / "scaffold" / "launcher.py").exists())
        self.assertTrue((repo_root / "packages" / "plugin" / "opencode" / "scaffold" / "runtime" / "__init__.py").exists())
        self.assertTrue((repo_root / "packages" / "plugin" / "opencode" / "scaffold" / "runtime" / "opencode_scaffold.py").exists())
        self.assertTrue((repo_root / "packages" / "plugin" / "opencode" / "scaffold" / "runtime" / "contracts.py").exists())
        self.assertTrue((repo_root / "packages" / "plugin" / "opencode" / "templates" / "README.txt").exists())
        self.assertEqual(
            opencode_scaffold_dir(install_root),
            install_root / "assets" / "packages" / "plugin" / "opencode" / "scaffold",
        )

    def test_opencode_command_points_to_managed_launcher(self):
        install_root = Path("/tmp/install-root")

        self.assertEqual(
            opencode_launcher_path(install_root),
            opencode_scaffold_dir(install_root) / "launcher.py",
        )
        self.assertEqual(
            opencode_command(install_root),
            f'"{sys.executable}" "{opencode_launcher_path(install_root)}"',
        )

    def test_opencode_command_quotes_python_executable_with_spaces(self):
        install_root = Path("C:/install root")

        with patch("editpyskills_installer.opencode.sys.executable", "C:/Program Files/Python313/python.exe"):
            self.assertEqual(
                opencode_command(install_root),
                f'"C:/Program Files/Python313/python.exe" "{opencode_launcher_path(install_root)}"',
            )

    def test_only_verified_user_root_helper_is_exported_from_legacy_surface(self):
        module = importlib.import_module("editpyskills_installer.opencode")

        self.assertTrue(hasattr(module, "resolve_opencode_user_root"))
        self.assertFalse(hasattr(module, "opencode_settings_path"))
        self.assertFalse(hasattr(module, "merge_managed_opencode_settings"))
        self.assertFalse(hasattr(module, "remove_managed_opencode_settings"))


if __name__ == "__main__":
    unittest.main()
