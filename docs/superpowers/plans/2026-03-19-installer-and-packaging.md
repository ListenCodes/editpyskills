# Installer and Packaging Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add the first usable installer baseline so `editpyskills` can install repo-managed assets into a test environment, record a manifest, run doctor checks, and uninstall only managed files.

**Architecture:** Keep installer logic separate from `packages/core`. Put Python business logic in `packages/installer/src/editpyskills_installer/`, use manifest-driven install/uninstall/doctor flows, and make Node entrypoints thin wrappers that delegate to Python instead of duplicating logic. Claude Code assets may only include verified repo-local artifacts; OpenCode assets must stay metadata-only until host integration points are verified.

**Tech Stack:** Python stdlib (`argparse`, `dataclasses`, `json`, `pathlib`, `shutil`, `tempfile`, `unittest`), Node.js (`child_process`, `process`, `path`)

---

## File map

**Create**
- `packages/installer/src/editpyskills_installer/__init__.py`
- `packages/installer/src/editpyskills_installer/models.py`
- `packages/installer/src/editpyskills_installer/paths.py`
- `packages/installer/src/editpyskills_installer/manifest.py`
- `packages/installer/src/editpyskills_installer/assets.py`
- `packages/installer/src/editpyskills_installer/install_flow.py`
- `packages/installer/src/editpyskills_installer/uninstall_flow.py`
- `packages/installer/src/editpyskills_installer/doctor.py`
- `packages/installer/src/editpyskills_installer/cli.py`
- `packages/installer/tests/fixture_builder.py`
- `packages/installer/tests/test_manifest.py`
- `packages/installer/tests/test_paths.py`
- `packages/installer/tests/test_install_flow.py`
- `packages/installer/tests/test_uninstall_flow.py`
- `packages/installer/tests/test_doctor.py`
- `packages/installer/tests/test_cli.py`
- `scripts/install/install.py`
- `scripts/uninstall/uninstall.py`
- `scripts/doctor/doctor.py`
- `scripts/install/install.mjs`
- `scripts/uninstall/uninstall.mjs`
- `scripts/doctor/doctor.mjs`
- `packages/plugin/claude-code/manifest.json`
- `packages/plugin/opencode/manifest.json`
- `packages/plugin/claude-code/templates/README.txt`
- `skills/python-safe-editing/SKILL.md`
- `skills/host-routing/SKILL.md`

**Modify**
- `README.md`
- `DESIGN.md`
- `CLAUDE.md`
- `docs/plans/2026-03-19-plugin-plan.md`
- `docs/compatibility/claude-code.md`
- `docs/compatibility/opencode.md`

**Responsibilities**
- `models.py`: installer dataclasses and result contracts.
- `paths.py`: install-root and managed-path resolution.
- `manifest.py`: manifest read/write/validation.
- `assets.py`: repo-managed asset inventory and copy planning.
- `install_flow.py`: manifest-driven install orchestration.
- `uninstall_flow.py`: safe uninstall using manifest only.
- `doctor.py`: baseline health checks and report aggregation.
- `cli.py`: Python CLI for install/uninstall/doctor with `--json`.
- `scripts/*.py`: thin Python wrappers.
- `scripts/*.mjs`: thin Node wrappers that delegate to Python.
- `packages/plugin/*/manifest.json`: repo-local plugin metadata only.
- `skills/*/SKILL.md`: repo-managed skill assets copied by installer.

## Chunk 1: Installer core state

### Task 1: Define installer models and manifest contract

**Files:**
- Create: `packages/installer/src/editpyskills_installer/__init__.py`
- Create: `packages/installer/src/editpyskills_installer/models.py`
- Test: `packages/installer/tests/test_manifest.py`

- [ ] **Step 1: Write the failing tests**

```python
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from editpyskills_installer.models import InstallManifest, InstalledAsset


class InstallerModelTests(unittest.TestCase):
    def test_manifest_round_trip_fields_are_exposed(self):
        asset = InstalledAsset(
            source="repo/skills/python-safe-editing/SKILL.md",
            target="/tmp/install-root/skills/python-safe-editing/SKILL.md",
            kind="skill",
            host="claude-code",
        )
        manifest = InstallManifest(
            manifest_version=1,
            tool="editpyskills",
            install_mode="repo-local-test",
            install_root="/tmp/install-root",
            source_root="/repo",
            assets=(asset,),
            hosts=("claude-code",),
        )
        self.assertEqual(manifest.manifest_version, 1)
        self.assertEqual(manifest.assets[0].kind, "skill")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_manifest.py" -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'editpyskills_installer'`

- [ ] **Step 3: Write minimal implementation**

```python
from dataclasses import dataclass


@dataclass(slots=True)
class InstalledAsset:
    source: str
    target: str
    kind: str
    host: str | None = None


@dataclass(slots=True)
class InstallManifest:
    manifest_version: int
    tool: str
    install_mode: str
    install_root: str
    source_root: str
    assets: tuple[InstalledAsset, ...]
    hosts: tuple[str, ...]
```

Also expose uninstall/doctor result dataclasses in this file so later tasks reuse one shared contract.

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_manifest.py" -v`
Expected: PASS for `InstallerModelTests`

- [ ] **Step 5: Commit checkpoint**

```bash
git add "packages/installer/src/editpyskills_installer/__init__.py" "packages/installer/src/editpyskills_installer/models.py" "packages/installer/tests/test_manifest.py"
git commit -m "feat: add installer manifest models"
```

### Task 2: Add install-root path resolution

**Files:**
- Create: `packages/installer/src/editpyskills_installer/paths.py`
- Create: `packages/installer/tests/test_paths.py`

- [ ] **Step 1: Write the failing tests**

```python
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from editpyskills_installer.paths import assets_root_for, manifest_path_for


class InstallerPathTests(unittest.TestCase):
    def test_manifest_path_is_anchored_under_install_root(self):
        root = Path(tempfile.mkdtemp())
        manifest_path = manifest_path_for(root)
        self.assertEqual(manifest_path, root / "manifest.json")

    def test_assets_root_uses_managed_assets_directory(self):
        root = Path(tempfile.mkdtemp())
        self.assertEqual(assets_root_for(root), root / "assets")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_paths.py" -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'editpyskills_installer.paths'`

- [ ] **Step 3: Write minimal implementation**

Implement exact helpers:
- `manifest_path_for(root: Path) -> Path`
- `assets_root_for(root: Path) -> Path`
- `host_root_for(root: Path, host: str) -> Path`
- `resolve_install_root(explicit_root: str | None) -> Path`

Use only explicit `--install-root` or a deterministic repo-local fallback for tests. Do not hardcode real user-global host directories yet.

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_paths.py" -v`
Expected: PASS

- [ ] **Step 5: Commit checkpoint**

```bash
git add "packages/installer/src/editpyskills_installer/paths.py" "packages/installer/tests/test_paths.py"
git commit -m "feat: add installer path resolution"
```

### Task 3: Implement manifest read/write/validation

**Files:**
- Create: `packages/installer/src/editpyskills_installer/manifest.py`
- Modify: `packages/installer/tests/test_manifest.py`

- [ ] **Step 1: Write the failing tests**

Add tests for:
- writing a manifest to disk and loading it back
- rejecting malformed JSON
- rejecting unsupported `manifest_version`

```python
def test_write_and_load_manifest_round_trip(self):
    ...
    write_manifest(path, manifest)
    loaded = load_manifest(path)
    self.assertEqual(loaded.install_root, manifest.install_root)


def test_load_manifest_rejects_unsupported_version(self):
    ...
    with self.assertRaisesRegex(ValueError, "Unsupported manifest version"):
        load_manifest(path)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_manifest.py" -v`
Expected: FAIL because `load_manifest` / `write_manifest` do not exist

- [ ] **Step 3: Write minimal implementation**

Implement:
- `write_manifest(path: Path, manifest: InstallManifest) -> None`
- `load_manifest(path: Path) -> InstallManifest`
- `validate_manifest(manifest: InstallManifest) -> None`

Use `json.dumps` / `json.loads` and explicit dataclass reconstruction. Keep schema version at `1`.

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_manifest.py" -v`
Expected: PASS

- [ ] **Step 5: Commit checkpoint**

```bash
git add "packages/installer/src/editpyskills_installer/manifest.py" "packages/installer/tests/test_manifest.py"
git commit -m "feat: add installer manifest io"
```

## Chunk 2: Install, uninstall, and doctor flows

### Task 4: Add repo-managed asset inventory

**Files:**
- Create: `packages/installer/src/editpyskills_installer/assets.py`
- Create: `packages/installer/tests/fixture_builder.py`
- Modify: `packages/installer/tests/test_install_flow.py`
- Create: `packages/plugin/claude-code/manifest.json`
- Create: `packages/plugin/opencode/manifest.json`
- Create: `packages/plugin/claude-code/templates/README.txt`
- Create: `skills/python-safe-editing/SKILL.md`
- Create: `skills/host-routing/SKILL.md`

- [ ] **Step 1: Write the failing tests**

Add a test that builds a temporary repo fixture and expects the asset collector to return explicit repo-managed assets only.

```python
def test_collect_repo_assets_returns_verified_claude_assets_and_unverified_opencode_metadata(self):
    repo_root = build_installer_repo_fixture()
    assets = collect_repo_assets(repo_root)
    targets = {(asset.kind, asset.host, asset.source.name) for asset in assets}
    self.assertIn(("plugin-manifest", "claude-code", "manifest.json"), targets)
    self.assertIn(("plugin-manifest", "opencode", "manifest.json"), targets)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_install_flow.py" -v`
Expected: FAIL because `collect_repo_assets` does not exist

- [ ] **Step 3: Write minimal implementation**

Implement `collect_repo_assets(repo_root: Path)` and keep it explicit:
- include repo-local `skills/python-safe-editing/SKILL.md`
- include repo-local `skills/host-routing/SKILL.md`
- include `packages/plugin/claude-code/manifest.json`
- include `packages/plugin/claude-code/templates/*`
- include `packages/plugin/opencode/manifest.json`

Do not scan arbitrary directories or invent OpenCode host config artifacts.

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_install_flow.py" -v`
Expected: PASS for asset inventory tests

- [ ] **Step 5: Commit checkpoint**

```bash
git add "packages/installer/src/editpyskills_installer/assets.py" "packages/installer/tests/fixture_builder.py" "packages/installer/tests/test_install_flow.py" "packages/plugin/claude-code/manifest.json" "packages/plugin/opencode/manifest.json" "packages/plugin/claude-code/templates/README.txt" "skills/python-safe-editing/SKILL.md" "skills/host-routing/SKILL.md"
git commit -m "feat: add repo-managed installer assets"
```

### Task 5: Implement install flow baseline

**Files:**
- Create: `packages/installer/src/editpyskills_installer/install_flow.py`
- Modify: `packages/installer/tests/test_install_flow.py`

- [ ] **Step 1: Write the failing tests**

Add a temporary-install-root test:

```python
def test_install_into_test_root_copies_assets_and_writes_manifest(self):
    repo_root = build_installer_repo_fixture()
    install_root = Path(tempfile.mkdtemp())
    result = install_repo_assets(repo_root=repo_root, install_root=install_root)
    self.assertTrue(result.success)
    self.assertTrue((install_root / "manifest.json").exists())
    self.assertGreater(result.installed_count, 0)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_install_flow.py" -v`
Expected: FAIL because `install_repo_assets` does not exist

- [ ] **Step 3: Write minimal implementation**

Implement manifest-driven install orchestration:
1. resolve install root
2. collect repo assets
3. copy each file into a managed location under install root
4. write manifest
5. return `InstallResult`

Make repeated installs deterministic. Overwrite only installer-managed targets.

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_install_flow.py" -v`
Expected: PASS

- [ ] **Step 5: Commit checkpoint**

```bash
git add "packages/installer/src/editpyskills_installer/install_flow.py" "packages/installer/tests/test_install_flow.py"
git commit -m "feat: add installer baseline flow"
```

### Task 6: Implement uninstall flow baseline

**Files:**
- Create: `packages/installer/src/editpyskills_installer/uninstall_flow.py`
- Create: `packages/installer/tests/test_uninstall_flow.py`

- [ ] **Step 1: Write the failing tests**

```python
def test_uninstall_removes_only_manifest_managed_assets(self):
    repo_root = build_installer_repo_fixture()
    install_root = Path(tempfile.mkdtemp())
    install_repo_assets(repo_root=repo_root, install_root=install_root)
    (install_root / "user-file.txt").write_text("keep me", encoding="utf-8")
    result = uninstall_repo_assets(install_root=install_root)
    self.assertTrue(result.success)
    self.assertTrue((install_root / "user-file.txt").exists())
    self.assertFalse((install_root / "manifest.json").exists())
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_uninstall_flow.py" -v`
Expected: FAIL because `uninstall_repo_assets` does not exist

- [ ] **Step 3: Write minimal implementation**

Implement uninstall strictly from manifest contents. Delete only recorded managed files and the manifest itself. Missing managed files should produce warnings, not fatal failure.

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_uninstall_flow.py" -v`
Expected: PASS

- [ ] **Step 5: Commit checkpoint**

```bash
git add "packages/installer/src/editpyskills_installer/uninstall_flow.py" "packages/installer/tests/test_uninstall_flow.py"
git commit -m "feat: add uninstall baseline flow"
```

### Task 7: Implement doctor baseline

**Files:**
- Create: `packages/installer/src/editpyskills_installer/doctor.py`
- Create: `packages/installer/tests/test_doctor.py`

- [ ] **Step 1: Write the failing tests**

```python
def test_doctor_reports_ok_for_valid_install_root(self):
    repo_root = build_installer_repo_fixture()
    install_root = Path(tempfile.mkdtemp())
    install_repo_assets(repo_root=repo_root, install_root=install_root)
    report = run_doctor(install_root=install_root)
    self.assertEqual(report.status, "ok")
    self.assertTrue(any(check.name == "manifest-present" for check in report.checks))


def test_doctor_reports_warn_for_missing_manifest(self):
    install_root = Path(tempfile.mkdtemp())
    report = run_doctor(install_root=install_root)
    self.assertEqual(report.status, "warn")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_doctor.py" -v`
Expected: FAIL because `run_doctor` does not exist

- [ ] **Step 3: Write minimal implementation**

Implement doctor checks for:
- manifest present
- manifest parseable
- manifest schema valid
- recorded assets present
- Python runtime available
- OpenCode status remains `unverified` unless only metadata exists

Aggregate checks into `DoctorReport` with `ok` / `warn` / `fail`.

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_doctor.py" -v`
Expected: PASS

- [ ] **Step 5: Commit checkpoint**

```bash
git add "packages/installer/src/editpyskills_installer/doctor.py" "packages/installer/tests/test_doctor.py"
git commit -m "feat: add installer doctor baseline"
```

## Chunk 3: CLI, wrappers, and docs

### Task 8: Add installer CLI

**Files:**
- Create: `packages/installer/src/editpyskills_installer/cli.py`
- Create: `packages/installer/tests/test_cli.py`

- [ ] **Step 1: Write the failing tests**

Add tests mirroring `packages/core/src/editpyskills/cli.py` style:
- JSON success for `install`
- JSON error contract for malformed arguments
- text output for `doctor`

```python
def test_cli_install_json_returns_success_payload(self):
    exit_code, stdout = invoke_cli([...])
    self.assertEqual(exit_code, 0)
    payload = json.loads(stdout)
    self.assertTrue(payload["success"])
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_cli.py" -v`
Expected: FAIL because installer CLI does not exist

- [ ] **Step 3: Write minimal implementation**

Implement subcommands:
- `install --repo-root --install-root [--json]`
- `uninstall --install-root [--json]`
- `doctor --install-root [--json]`

Return codes:
- `0` success
- `1` business failure
- `2` argument error

Keep payload contracts simple and explicit.

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_cli.py" -v`
Expected: PASS

- [ ] **Step 5: Commit checkpoint**

```bash
git add "packages/installer/src/editpyskills_installer/cli.py" "packages/installer/tests/test_cli.py"
git commit -m "feat: add installer cli"
```

### Task 9: Add thin Python wrappers

**Files:**
- Create: `scripts/install/install.py`
- Create: `scripts/uninstall/uninstall.py`
- Create: `scripts/doctor/doctor.py`

- [ ] **Step 1: Write the failing smoke checks**

Run wrapper help commands first and confirm they fail because files do not exist.

- [ ] **Step 2: Run smoke checks to verify they fail**

Run:
- `python "scripts/install/install.py" --help`
- `python "scripts/uninstall/uninstall.py" --help`
- `python "scripts/doctor/doctor.py" --help`
Expected: file not found errors

- [ ] **Step 3: Write minimal implementation**

Each wrapper should:
- prepend `packages/installer/src` to `sys.path`
- import `editpyskills_installer.cli.main`
- call `raise SystemExit(main())`

Do not add business logic here.

- [ ] **Step 4: Run smoke checks to verify they pass**

Run:
- `python "scripts/install/install.py" --help`
- `python "scripts/uninstall/uninstall.py" --help`
- `python "scripts/doctor/doctor.py" --help`
Expected: usage text prints, exit code `0`

- [ ] **Step 5: Commit checkpoint**

```bash
git add "scripts/install/install.py" "scripts/uninstall/uninstall.py" "scripts/doctor/doctor.py"
git commit -m "feat: add python installer wrappers"
```

### Task 10: Add thin Node wrappers

**Files:**
- Create: `scripts/install/install.mjs`
- Create: `scripts/uninstall/uninstall.mjs`
- Create: `scripts/doctor/doctor.mjs`

- [ ] **Step 1: Write the failing smoke checks**

Run wrapper help commands first and confirm they fail because files do not exist.

- [ ] **Step 2: Run smoke checks to verify they fail**

Run:
- `node "scripts/install/install.mjs" --help`
- `node "scripts/uninstall/uninstall.mjs" --help`
- `node "scripts/doctor/doctor.mjs" --help`
Expected: file not found errors

- [ ] **Step 3: Write minimal implementation**

Each wrapper should:
- resolve repo root from `import.meta.url`
- locate the sibling Python wrapper path
- spawn `python` with forwarded argv
- mirror stdout/stderr and exit code

Keep Node logic purely as delegation.

- [ ] **Step 4: Run smoke checks to verify they pass**

Run:
- `node "scripts/install/install.mjs" --help`
- `node "scripts/uninstall/uninstall.mjs" --help`
- `node "scripts/doctor/doctor.mjs" --help`
Expected: usage text prints through Python CLI

- [ ] **Step 5: Commit checkpoint**

```bash
git add "scripts/install/install.mjs" "scripts/uninstall/uninstall.mjs" "scripts/doctor/doctor.mjs"
git commit -m "feat: add node installer wrappers"
```

### Task 11: Sync docs to installer baseline

**Files:**
- Modify: `README.md`
- Modify: `DESIGN.md`
- Modify: `CLAUDE.md`
- Modify: `docs/plans/2026-03-19-plugin-plan.md`
- Modify: `docs/compatibility/claude-code.md`
- Modify: `docs/compatibility/opencode.md`

- [ ] **Step 1: Read the docs and mark outdated installer statements**

Verify that docs still describe installer/plugin/scripts as planned only.

- [ ] **Step 2: Update docs to reflect baseline reality**

Document only verified facts:
- Python installer baseline exists
- Node wrappers delegate to Python
- install/uninstall/doctor operate on explicit test install roots
- Claude Code assets are repo-local baseline artifacts
- OpenCode still has unverified host integration details

- [ ] **Step 3: Run change verification**

Run: `node ~/.claude/skills/run_skill.js verify-change`
Expected: no missing doc-sync warnings

- [ ] **Step 4: Run quality verification**

Run: `node ~/.claude/skills/run_skill.js verify-quality`
Expected: no new blocking warnings from installer changes

- [ ] **Step 5: Commit checkpoint**

```bash
git add "README.md" "DESIGN.md" "CLAUDE.md" "docs/plans/2026-03-19-plugin-plan.md" "docs/compatibility/claude-code.md" "docs/compatibility/opencode.md"
git commit -m "docs: sync installer baseline status"
```

### Task 12: Run full validation for the first installer milestone

**Files:**
- Test: `packages/installer/tests/test_*.py`
- Test: `packages/core/tests/test_*.py`

- [ ] **Step 1: Run installer test suite**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_*.py" -v`
Expected: PASS

- [ ] **Step 2: Run existing core regression suite**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_*.py" -v`
Expected: PASS

- [ ] **Step 3: Run install → doctor → uninstall smoke flow in a temp root**

Run:
```bash
python "scripts/install/install.py" install --repo-root "E:/Projects/code/editpyskills" --install-root "<temp-root>" --json
python "scripts/doctor/doctor.py" doctor --install-root "<temp-root>" --json
python "scripts/uninstall/uninstall.py" uninstall --install-root "<temp-root>" --json
```
Expected: all exit code `0`; doctor reports `ok` or explicit `warn` only for unverified OpenCode details.

- [ ] **Step 4: Re-run quality verification**

Run: `node ~/.claude/skills/run_skill.js verify-quality`
Expected: no new blocking warnings

- [ ] **Step 5: Commit checkpoint**

```bash
git add "packages/installer" "packages/plugin" "scripts" "skills"
git commit -m "feat: add installer baseline milestone"
```

## Final verification

- Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_*.py" -v`
- Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_*.py" -v`
- Run: `node ~/.claude/skills/run_skill.js verify-change`
- Run: `node ~/.claude/skills/run_skill.js verify-quality`
- Read `README.md`, `DESIGN.md`, `CLAUDE.md`, and `docs/compatibility/*.md` one last time; if any text overclaims real host integration, fix it in the same session.

## Execution notes

- Use `@superpowers:test-driven-development` for Tasks 1-10.
- Use `@python-safe-editing` only when editing an existing `.py` file becomes brittle.
- Use `@superpowers:verification-before-completion` before claiming the installer milestone is complete.
- Do not implement real host hook/settings merge logic in this plan.
- Do not claim one-liner GitHub install is complete in this plan.
