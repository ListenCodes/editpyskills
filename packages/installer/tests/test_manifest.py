import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from editpyskills_installer.manifest import load_manifest, validate_manifest, write_manifest
from editpyskills_installer.models import DoctorCheck, DoctorResult, InstallManifest, InstalledAsset


_DEFAULT_MANAGED_ROOTS = {"install-root": "/tmp/install"}


class InstallManifestTests(unittest.TestCase):
    def test_manifest_contract_supports_core_fields(self):
        manifest = InstallManifest(
            manifest_version=1,
            tool="claude-code",
            install_mode="global",
            install_root="/tmp/install",
            source_root="/tmp/source",
            assets=(
                InstalledAsset(
                    source="/tmp/source/skill",
                    target="skill",
                    kind="skill",
                    host=None,
                ),
            ),
            managed_roots=_DEFAULT_MANAGED_ROOTS,
            hosts=("claude-code",),
        )

        self.assertEqual(manifest.manifest_version, 1)
        self.assertEqual(manifest.assets[0].kind, "skill")
        self.assertEqual(manifest.assets[0].root, "install-root")
        self.assertEqual(manifest.managed_roots, _DEFAULT_MANAGED_ROOTS)

    def test_manifest_round_trip_preserves_tuple_contract(self):
        manifest = InstallManifest(
            manifest_version=1,
            tool="claude-code",
            install_mode="global",
            install_root="/tmp/install",
            source_root="/tmp/source",
            assets=(
                InstalledAsset(
                    source="/tmp/source/skill",
                    target="skills/skill.md",
                    kind="skill",
                    host=None,
                    root="claude-user",
                ),
            ),
            managed_roots={
                "install-root": "/tmp/install",
                "claude-user": "/tmp/claude",
            },
            hosts=("claude-code",),
            host_integration_states={"claude-code": "verified-complete", "opencode": "assumed-partial"},
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "manifest.json"
            write_manifest(path, manifest)
            loaded = load_manifest(path)

        self.assertEqual(loaded, manifest)
        self.assertIsInstance(loaded.assets, tuple)
        self.assertIsInstance(loaded.hosts, tuple)
        self.assertIsInstance(loaded.assets[0], InstalledAsset)
        self.assertEqual(loaded.assets[0].root, "claude-user")
        self.assertEqual(loaded.managed_roots["claude-user"], "/tmp/claude")
        self.assertEqual(loaded.host_integration_states["opencode"], "assumed-partial")

    def test_manifest_round_trip_preserves_host_integration_states(self):
        manifest = InstallManifest(
            manifest_version=1,
            tool="editpyskills-installer",
            install_mode="repo-managed",
            install_root="/tmp/install",
            source_root="/tmp/source",
            assets=(),
            managed_roots=_DEFAULT_MANAGED_ROOTS,
            hosts=("claude-code", "opencode"),
            host_integration_states={"claude-code": "verified-complete", "opencode": "assumed-partial"},
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "manifest.json"
            write_manifest(path, manifest)
            loaded = load_manifest(path)

        self.assertEqual(loaded.host_integration_states["opencode"], "assumed-partial")
        self.assertEqual(loaded.host_integration_states["claude-code"], "verified-complete")

    def test_doctor_models_support_claim_state_separately_from_status(self):
        check = DoctorCheck(name="opencode-manifest-state-recorded", status="warn", state="assumed-partial")
        result = DoctorResult(
            success=True,
            status="warn",
            checks=[check],
            host_states={"opencode": "assumed-partial"},
        )

        self.assertEqual(check.status, "warn")
        self.assertEqual(check.state, "assumed-partial")
        self.assertEqual(result.status, "warn")
        self.assertEqual(result.host_states["opencode"], "assumed-partial")

    def test_load_manifest_rejects_malformed_json(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "manifest.json"
            path.write_text("not json", encoding="utf-8")

            with self.assertRaises(ValueError):
                load_manifest(path)

    def test_load_manifest_rejects_missing_required_top_level_field(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "manifest.json"
            path.write_text(
                json.dumps(
                    {
                        "manifest_version": 1,
                        "tool": "claude-code",
                        "install_mode": "global",
                        "install_root": "/tmp/install",
                        "assets": [],
                        "hosts": [],
                    }
                ),
                encoding="utf-8",
            )

            with self.assertRaises(ValueError):
                load_manifest(path)

    def test_load_manifest_rejects_non_list_assets(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "manifest.json"
            path.write_text(
                json.dumps(
                    {
                        "manifest_version": 1,
                        "tool": "claude-code",
                        "install_mode": "global",
                        "install_root": "/tmp/install",
                        "source_root": "/tmp/source",
                        "assets": {},
                        "hosts": [],
                    }
                ),
                encoding="utf-8",
            )

            with self.assertRaises(ValueError):
                load_manifest(path)

    def test_load_manifest_rejects_non_list_hosts(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "manifest.json"
            path.write_text(
                json.dumps(
                    {
                        "manifest_version": 1,
                        "tool": "claude-code",
                        "install_mode": "global",
                        "install_root": "/tmp/install",
                        "source_root": "/tmp/source",
                        "assets": [],
                        "hosts": {},
                    }
                ),
                encoding="utf-8",
            )

            with self.assertRaises(ValueError):
                load_manifest(path)

    def test_load_manifest_rejects_malformed_asset_entry(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "manifest.json"
            path.write_text(
                json.dumps(
                    {
                        "manifest_version": 1,
                        "tool": "claude-code",
                        "install_mode": "global",
                        "install_root": "/tmp/install",
                        "source_root": "/tmp/source",
                        "assets": [{"source": "/tmp/source/skill", "target": "skills/skill.md"}],
                        "hosts": [],
                    }
                ),
                encoding="utf-8",
            )

            with self.assertRaises(ValueError):
                load_manifest(path)

    def test_load_manifest_rejects_absolute_asset_target(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "manifest.json"
            path.write_text(
                json.dumps(
                    {
                        "manifest_version": 1,
                        "tool": "claude-code",
                        "install_mode": "global",
                        "install_root": "/tmp/install",
                        "source_root": "/tmp/source",
                        "assets": [
                            {
                                "source": "/tmp/source/skill",
                                "target": "/tmp/install/skill",
                                "kind": "skill",
                                "host": None,
                                "root": "install-root",
                            }
                        ],
                        "managed_roots": _DEFAULT_MANAGED_ROOTS,
                        "hosts": [],
                    }
                ),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "manifest target must be relative"):
                load_manifest(path)

    def test_load_manifest_rejects_non_string_asset_target(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "manifest.json"
            path.write_text(
                json.dumps(
                    {
                        "manifest_version": 1,
                        "tool": "claude-code",
                        "install_mode": "global",
                        "install_root": "/tmp/install",
                        "source_root": "/tmp/source",
                        "assets": [
                            {
                                "source": "/tmp/source/skill",
                                "target": ["skills/skill.md"],
                                "kind": "skill",
                                "host": None,
                                "root": "install-root",
                            }
                        ],
                        "managed_roots": _DEFAULT_MANAGED_ROOTS,
                        "hosts": [],
                    }
                ),
                encoding="utf-8",
            )

            with self.assertRaises(ValueError):
                load_manifest(path)

    def test_load_manifest_rejects_non_string_asset_root(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "manifest.json"
            path.write_text(
                json.dumps(
                    {
                        "manifest_version": 1,
                        "tool": "claude-code",
                        "install_mode": "global",
                        "install_root": "/tmp/install",
                        "source_root": "/tmp/source",
                        "assets": [
                            {
                                "source": "/tmp/source/skill",
                                "target": "skills/skill.md",
                                "kind": "skill",
                                "host": None,
                                "root": ["install-root"],
                            }
                        ],
                        "managed_roots": _DEFAULT_MANAGED_ROOTS,
                        "hosts": [],
                    }
                ),
                encoding="utf-8",
            )

            with self.assertRaises(ValueError):
                load_manifest(path)

    def test_validate_manifest_rejects_unsupported_version(self):
        manifest = InstallManifest(
            manifest_version=2,
            tool="claude-code",
            install_mode="global",
            install_root="/tmp/install",
            source_root="/tmp/source",
            managed_roots=_DEFAULT_MANAGED_ROOTS,
            assets=(),
            hosts=(),
        )

        with self.assertRaises(ValueError):
            validate_manifest(manifest)

    def test_load_manifest_adds_backward_compatible_root_defaults(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "manifest.json"
            path.write_text(
                json.dumps(
                    {
                        "manifest_version": 1,
                        "tool": "claude-code",
                        "install_mode": "global",
                        "install_root": "/tmp/install",
                        "source_root": "/tmp/source",
                        "assets": [
                            {
                                "source": "/tmp/source/skill",
                                "target": "skills/skill.md",
                                "kind": "skill",
                                "host": None,
                            }
                        ],
                        "hosts": ["claude-code"],
                    }
                ),
                encoding="utf-8",
            )

            loaded = load_manifest(path)

        self.assertEqual(loaded.managed_roots, {"install-root": "/tmp/install"})
        self.assertEqual(loaded.assets[0].root, "install-root")

    def test_validate_manifest_rejects_asset_root_missing_from_managed_roots(self):
        manifest = InstallManifest(
            manifest_version=1,
            tool="claude-code",
            install_mode="global",
            install_root="/tmp/install",
            source_root="/tmp/source",
            assets=(
                InstalledAsset(
                    source="/tmp/source/skill",
                    target="skills/skill.md",
                    kind="skill",
                    root="claude-user",
                ),
            ),
            managed_roots={"install-root": "/tmp/install"},
            hosts=(),
        )

        with self.assertRaises(ValueError):
            validate_manifest(manifest)


if __name__ == "__main__":
    unittest.main()
