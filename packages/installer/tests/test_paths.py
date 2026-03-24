import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from editpyskills_installer.paths import (
    assets_root_for,
    host_root_for,
    manifest_path_for,
    resolve_install_root,
    resolve_managed_destination,
)


class InstallerPathTests(unittest.TestCase):
    def test_manifest_path_is_anchored_under_install_root(self):
        root = Path(tempfile.mkdtemp())
        self.assertEqual(manifest_path_for(root), root / "manifest.json")

    def test_assets_root_uses_managed_assets_directory(self):
        root = Path(tempfile.mkdtemp())
        self.assertEqual(assets_root_for(root), root / "assets")

    def test_host_root_is_nested_under_install_root(self):
        root = Path(tempfile.mkdtemp())
        self.assertEqual(host_root_for(root, "claude-code"), root / "claude-code")

    def test_resolve_install_root_uses_explicit_root_when_provided(self):
        explicit_root = Path(tempfile.mkdtemp())
        self.assertEqual(resolve_install_root(str(explicit_root)), explicit_root)

    def test_resolve_install_root_falls_back_to_repo_local_directory(self):
        expected_root = Path(__file__).resolve().parents[3] / ".editpyskills-install"
        original_cwd = Path.cwd()
        with tempfile.TemporaryDirectory() as temp_dir:
            os.chdir(temp_dir)
            try:
                self.assertEqual(resolve_install_root(None), expected_root)
            finally:
                os.chdir(original_cwd)

    def test_resolve_managed_destination_maps_install_root_and_claude_user(self):
        install_root = Path(tempfile.mkdtemp())
        claude_user_root = Path(tempfile.mkdtemp())
        managed_roots = {
            "install-root": str(install_root),
            "claude-user": str(claude_user_root),
        }

        self.assertEqual(
            resolve_managed_destination(managed_roots, "install-root", "assets/skill.md"),
            install_root / "assets" / "skill.md",
        )
        self.assertEqual(
            resolve_managed_destination(managed_roots, "claude-user", "hooks/config.json"),
            claude_user_root / "hooks" / "config.json",
        )

    def test_resolve_managed_destination_rejects_absolute_targets(self):
        managed_roots = {"install-root": tempfile.mkdtemp()}

        with self.assertRaises(ValueError):
            resolve_managed_destination(managed_roots, "install-root", "/absolute/path")

    def test_resolve_managed_destination_rejects_traversal_outside_root(self):
        managed_roots = {"install-root": tempfile.mkdtemp()}

        with self.assertRaises(ValueError):
            resolve_managed_destination(managed_roots, "install-root", "../escape.txt")

    def test_resolve_managed_destination_rejects_relative_managed_root(self):
        managed_roots = {"install-root": "relative/root"}

        with self.assertRaises(ValueError):
            resolve_managed_destination(managed_roots, "install-root", "assets/skill.md")


if __name__ == "__main__":
    unittest.main()
