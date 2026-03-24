# OpenCode Plugin-First Rebuild Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rebuild OpenCode on an explicit `OPENCODE_CONFIG_DIR` with installer-managed `plugins/` as the authoritative repo-owned execution surface, while the first verified custom-tool bridge flows through repo-managed JS assets and the existing Python runtime. Keep old settings/commands wording as historical context only and make no host-global/default-root OpenCode claims.

**Architecture:** Installer stops mutating OpenCode `settings.json` and instead manages one explicit config-dir tree plus one generated bridge-config file. Repo-managed JS assets under `packages/plugin/opencode/config-dir/**` install into installer-managed `plugins/` first and expose the first plugin/custom-tool bridge contract without inventing a new command surface, while the existing Python `launcher.py` / runtime contract remains the internal execution bridge. Doctor and CLI may report explicit-config-dir operational evidence such as `explicit-config-dir-candidate` or `verified-explicit-config-dir`, while `packages/plugin/opencode/manifest.json` remains conservative at `status: unverified` / `integration_state: assumed-partial`. Old `settings.json` / `commands` assumptions survive only as frozen historical context.

**Tech Stack:** Python stdlib, existing `editpyskills` adapters/router, JS local plugin assets, installer-owned internal bridge config, `unittest`, OpenCode explicit config-dir loading

---

## Scope check

This plan covers one subsystem: the OpenCode plugin/custom-tool-first rebuild. Keep default-root / host-global verification out of scope until this explicit config-dir slice is implemented and smoke-backed.

## Status note

Tasks 1-6 in this plan now map to the landed rebuild slices that were implemented under task records `#127` through `#132`. The remaining planning work is to keep this document aligned with the current codebase reality, especially around residual legacy OpenCode helper/test cleanup and any follow-up migration guardrails.

## File structure

**Create**
- `packages/plugin/opencode/config-dir/plugins/editpyskills.js` — repo-managed plugin entry that later exports the first custom-tool bridge contract
- `docs/superpowers/plans/2026-03-21-opencode-plugin-first-rebuild-plan.md` — this implementation plan

**Create if verification proves required**
- `packages/plugin/opencode/config-dir/package.json` — repo-local config-dir package manifest, but only if implementation-time verification shows plugin loading or local dependency resolution actually requires it

**Modify**
- `packages/installer/src/editpyskills_installer/opencode.py` — add explicit config-dir / plugin / installer-internal bridge-config path helpers while keeping legacy settings helpers only until later caller migration removes them
- `packages/installer/src/editpyskills_installer/assets.py` — inventory config-dir assets on an `opencode-config-dir` root instead of assuming settings mutation
- `packages/installer/src/editpyskills_installer/install_flow.py` — install explicit config-dir assets under the explicit root and generate bridge config instead of mutating OpenCode settings
- `packages/installer/src/editpyskills_installer/uninstall_flow.py` — remove only manifest-recorded config-dir/plugin/bridge files and preserve unrelated user content
- `packages/installer/src/editpyskills_installer/doctor.py` — rewrite OpenCode checks and rollout-gating logic around explicit config-dir evidence plus plugin-bridge smoke
- `packages/installer/src/editpyskills_installer/cli.py` — rename OpenCode explicit-root argument/output wording to config-dir language and keep mismatch detection aligned with manifest roots
- `packages/installer/tests/fixture_builder.py` — include the new config-dir assets in fixture repos
- `packages/installer/tests/test_opencode.py` — explicit config-dir helper unit tests
- `packages/installer/tests/test_install_flow.py` — asset inventory, explicit config-dir install, idempotence, and ownership tests
- `packages/installer/tests/test_uninstall_flow.py` — exact cleanup and explicit config-dir mismatch tests for the new payload
- `packages/installer/tests/test_doctor.py` — explicit config-dir doctor and plugin-bridge smoke-gating tests
- `packages/installer/tests/test_cli.py` — JSON/text contract tests for the new OpenCode argument names, states, and check names
- `packages/plugin/opencode/config-dir/plugins/editpyskills.js` — replace the thin shell with bridge-config-backed plugin/custom-tool wiring once install flow can generate `editpyskills-bridge.json`
- `packages/plugin/opencode/manifest.json` — keep claim state conservative while describing the plugin-first rebuild reality
- `packages/plugin/opencode/templates/README.txt` — remove stale command-first wording
- `README.md`
- `DESIGN.md`
- `docs/compatibility/opencode.md`
- `docs/plans/2026-03-19-plugin-plan.md`
- `docs/superpowers/specs/2026-03-20-opencode-assumption-first-parity-design.md`
- `docs/superpowers/plans/2026-03-20-opencode-host-verification-plan.md`
- `docs/superpowers/plans/2026-03-21-opencode-plugin-first-rebuild-plan.md` — record review-driven plan corrections in the canonical rebuild plan

> **Execution note:** the current working copy reports `Is a git repository: false`. Treat each Step 5 below as “repeat the passing command and record a checkpoint note.” If execution later happens inside a git repo, use the listed `git add` / `git commit` commands instead.

## Chunk 1: Explicit config-dir model and repo-managed assets

### Task 1: Replace the old settings-based helper surface with explicit config-dir helpers

**Files:**
- Modify: `packages/installer/src/editpyskills_installer/opencode.py`
- Test: `packages/installer/tests/test_opencode.py`

- [ ] **Step 1: Write the failing test**

```python
class OpenCodeConfigDirHelperTests(unittest.TestCase):
    def test_resolve_opencode_config_dir_uses_explicit_root(self):
        root = Path(tempfile.mkdtemp())
        self.assertEqual(resolve_opencode_config_dir(str(root)), root)

    def test_resolve_opencode_config_dir_has_no_implicit_fallback(self):
        self.assertIsNone(resolve_opencode_config_dir(None))

    def test_opencode_config_dir_helpers_anchor_paths_under_root(self):
        config_dir = Path("/tmp/opencode-config")
        self.assertEqual(opencode_plugins_dir(config_dir), config_dir / "plugins")
        self.assertEqual(opencode_bridge_config_path(config_dir), config_dir / "editpyskills-bridge.json")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_opencode.py" -v`
Expected: FAIL because the new config-dir helpers do not exist and the file still centers `settings.json` + managed `commands`.

- [ ] **Step 3: Write minimal implementation**

```python
def resolve_opencode_config_dir(explicit_root: str | None) -> Path | None: ...
def opencode_plugins_dir(config_dir: Path) -> Path: ...
def opencode_bridge_config_path(config_dir: Path) -> Path: ...
```

Rules:
- keep “no implicit fallback before verification” behavior
- do not treat the explicit root as “a directory containing `settings.json`”
- keep any legacy settings helpers only until all callers are removed in later tasks
- do not switch install/doctor/CLI callers in this task; introduce config-dir path helpers first, then migrate callers in later tasks

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_opencode.py" -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add packages/installer/src/editpyskills_installer/opencode.py packages/installer/tests/test_opencode.py
git commit -m "refactor: model opencode explicit config dir"
```

### Task 2: Add repo-managed config-dir package and plugin assets

**Files:**
- Create: `packages/plugin/opencode/config-dir/plugins/editpyskills.js`
- Create if verification proves required: `packages/plugin/opencode/config-dir/package.json`
- Modify: `packages/installer/src/editpyskills_installer/assets.py`
- Modify: `packages/installer/tests/fixture_builder.py`
- Test: `packages/installer/tests/test_install_flow.py`

- [ ] **Step 1: Write the failing test**

```python
def test_collect_repo_assets_includes_opencode_config_dir_plugin_assets(self):
    assets = collect_repo_assets(build_installer_repo_fixture())
    targets = {(asset.kind, asset.host, asset.root, asset.target) for asset in assets}
    self.assertIn(("config-dir-plugin", "opencode", "opencode-config-dir", "plugins/editpyskills.js"), targets)
    self.assertIn(("scaffold-launcher", "opencode", "install-root", "packages/plugin/opencode/scaffold/launcher.py"), targets)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_install_flow.py" -v`
Expected: FAIL because the asset inventory and fixture repo do not yet include any OpenCode config-dir assets.

- [ ] **Step 3: Write minimal implementation**

```json
{
  "name": "editpyskills-opencode-local",
  "private": true,
  "type": "module"
}
```

```js
export const EditPySkillsPlugin = async () => ({})
```

Rules:
- ship the config-dir assets on a dedicated `opencode-config-dir` root
- treat `package.json` as conditional repo-local metadata: only keep fields that implementation-time verification proves necessary for plugin loading or local dependency resolution
- keep the plugin shell intentionally thin in this task; the bridge-backed execution contract is wired in Task 3
- do not invent a separate repo-managed `tools/` asset until implementation-time verification proves one exact file layout for custom-tool registration
- update the fixture repo and asset-inventory expectations additively in this task; preserve the currently recorded scaffold baseline expectations until later migration tasks deliberately remove them

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_install_flow.py" -v`
Expected: PASS for asset-inventory coverage.

- [ ] **Step 5: Commit**

If Task 2 verification proved `package.json` is required, stage it with the rest of the asset changes.

```bash
git add packages/plugin/opencode/config-dir/plugins/editpyskills.js packages/installer/src/editpyskills_installer/assets.py packages/installer/tests/fixture_builder.py packages/installer/tests/test_install_flow.py
git commit -m "feat: add opencode config-dir plugin assets"
```

## Chunk 2: Install / uninstall flow and bridge config

### Task 3: Rebuild install flow around explicit config-dir and generated bridge config

**Files:**
- Modify: `packages/installer/src/editpyskills_installer/install_flow.py`
- Modify: `packages/installer/src/editpyskills_installer/opencode.py`
- Modify: `packages/plugin/opencode/config-dir/plugins/editpyskills.js`
- Test: `packages/installer/tests/test_install_flow.py`

- [ ] **Step 1: Write the failing test**

```python
def test_install_with_explicit_opencode_config_dir_writes_bridge_config(self):
    result = install_repo_assets(
        repo_root=repo_root,
        install_root=install_root,
        claude_user_root=claude_user_root,
        opencode_config_dir=opencode_config_dir,
    )
    manifest = load_manifest(manifest_path_for(install_root))
    bridge_path = opencode_config_dir / "editpyskills-bridge.json"
    bridge = json.loads(bridge_path.read_text(encoding="utf-8"))

    self.assertEqual(manifest.managed_roots["opencode-config-dir"], str(opencode_config_dir))
    self.assertEqual(manifest.host_integration_states["opencode"], "explicit-config-dir-candidate")
    self.assertEqual(bridge["python_executable"], sys.executable)
    self.assertTrue((opencode_config_dir / "plugins/editpyskills.js").exists())
    self.assertIn(("opencode-config-dir", "editpyskills-bridge.json"), {(asset.root, asset.target) for asset in manifest.assets})
    self.assertFalse((opencode_config_dir / "settings.json").exists())


def test_install_fails_when_bridge_target_exists_without_manifest_ownership(self):
    bridge_path = opencode_config_dir / "editpyskills-bridge.json"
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_install_flow.py" -v`
Expected: FAIL because install still writes `settings.json`, records `opencode-user`, and emits `assumed-complete`.

- [ ] **Step 3: Write minimal implementation**

```python
bridge_payload = {
    "python_executable": sys.executable,
    "launcher_path": str(opencode_launcher_path(install_root)),
    "core_src": str(Path(repo_root) / "packages" / "core" / "src"),
}
opencode_bridge_config_path(opencode_config_dir).write_text(
    json.dumps(bridge_payload, sort_keys=True, indent=2) + "\n",
    encoding="utf-8",
)
```

Rules:
- rename the OpenCode explicit root concept to `opencode_config_dir` in install-flow code, helper calls, and manifest roots
- record `explicit-config-dir-candidate` instead of `assumed-complete`
- treat `editpyskills-bridge.json` as installer-owned internal bridge state consumed by repo-managed assets, not as an OpenCode-documented config surface
- make `plugins/editpyskills.js` read `editpyskills-bridge.json` and call the existing launcher/runtime contract without mutating shared user config
- record `editpyskills-bridge.json` in `manifest.assets` as an installer-managed file under root `opencode-config-dir` so reinstall ownership checks and uninstall remain manifest-driven
- preserve repeated-install determinism and existing installer ownership checks from `packages/installer/tests/test_install_flow.py`
- apply overwrite-ownership protection to every managed `opencode-config-dir` target, including the generated bridge config
- reject install when the caller provides an `opencode_config_dir` that conflicts with an existing manifest-recorded config-dir root unless a dedicated legacy migration path is being executed
- reject or explicitly migrate manifests that still record legacy OpenCode `opencode-user` / `opencode-settings` ownership; do not silently strand old managed state
- write the bridge config with deterministic JSON serialization so repeated installs are byte-stable
- do not mutate shared user `settings.json`

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_install_flow.py" -v`
Expected: PASS, including deterministic reinstall assertions and ownership-protection coverage for generated bridge state.

- [ ] **Step 5: Commit**

```bash
git add packages/installer/src/editpyskills_installer/install_flow.py packages/installer/src/editpyskills_installer/opencode.py packages/plugin/opencode/config-dir/plugins/editpyskills.js packages/installer/tests/test_install_flow.py
git commit -m "feat: install opencode explicit config dir"
```

### Task 4: Rebuild uninstall flow to remove only manifest-recorded config-dir assets

**Files:**
- Modify: `packages/installer/src/editpyskills_installer/uninstall_flow.py`
- Test: `packages/installer/tests/test_uninstall_flow.py`

- [ ] **Step 1: Write the failing test**

```python
def test_uninstall_removes_only_installer_managed_opencode_config_dir_files(self):
    (opencode_config_dir / "plugins/user-owned.js").write_text("export const UserPlugin = async () => ({})", encoding="utf-8")
    result = uninstall_repo_assets(
        install_root=install_root,
        claude_user_root=claude_user_root,
        opencode_config_dir=opencode_config_dir,
    )

    self.assertTrue(result.success)
    self.assertFalse((opencode_config_dir / "plugins/editpyskills.js").exists())
    self.assertFalse((opencode_config_dir / "editpyskills-bridge.json").exists())
    self.assertTrue((opencode_config_dir / "plugins/user-owned.js").exists())
    self.assertFalse(any(asset.root == "opencode-config-dir" and asset.target == "package.json" for asset in result.removed_assets))


def test_uninstall_fails_when_explicit_opencode_config_dir_differs_from_manifest(self):
    result = uninstall_repo_assets(
        install_root=install_root,
        claude_user_root=claude_user_root,
        opencode_config_dir=other_config_dir,
    )

    self.assertFalse(result.success)
    self.assertIn("opencode config dir", result.message.lower())
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_uninstall_flow.py" -v`
Expected: FAIL because uninstall still targets `opencode-settings` cleanup and old managed-command semantics.

- [ ] **Step 3: Write minimal implementation**

```python
for asset in manifest.assets:
    if asset.host == "opencode" and asset.root == "opencode-config-dir":
        target = resolve_managed_destination(manifest.managed_roots, asset.root, asset.target)
        if target.exists():
            target.unlink()
```

Rules:
- remove only manifest-recorded files under `opencode-config-dir`
- preserve explicit config-dir mismatch detection by rejecting uninstall when the provided `opencode_config_dir` does not match `managed_roots["opencode-config-dir"]`
- prune only empty directories after file removal
- never parse or rewrite `settings.json` during the new flow
- preserve unrelated plugin files and any other user-owned config-dir content that is not manifest-owned
- fully replace the old OpenCode `settings.json` cleanup path in this flow rather than keeping a fallback rewrite path

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_uninstall_flow.py" -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add packages/installer/src/editpyskills_installer/uninstall_flow.py packages/installer/tests/test_uninstall_flow.py
git commit -m "fix: uninstall opencode config-dir assets precisely"
```

## Chunk 3: Doctor / CLI / residual cleanup / docs synchronization

### Task 5: Reconfirm doctor and CLI alignment with explicit-config-dir evidence

**Files:**
- Modify if drift is found: `packages/installer/src/editpyskills_installer/doctor.py`
- Modify if drift is found: `packages/installer/src/editpyskills_installer/cli.py`
- Modify if drift is found: `packages/installer/src/editpyskills_installer/opencode.py`
- Test: `packages/installer/tests/test_doctor.py`
- Test: `packages/installer/tests/test_cli.py`

> **Status:** This slice already landed under task record `#132`. Keep it in the canonical plan as the regression checkpoint for OpenCode doctor/CLI operational vocabulary; only edit code here if the verification below exposes fresh drift.

- [ ] **Step 1: Write the failing test**

```python
def test_doctor_promotes_verified_explicit_config_dir_after_bridge_smoke(self):
    report = run_doctor(
        install_root=install_root,
        claude_user_root=claude_user_root,
        opencode_config_dir=opencode_config_dir,
    )
    checks = {check.name: check for check in report.checks}

    self.assertEqual(report.host_states["opencode"], "verified-explicit-config-dir")
    self.assertEqual(checks["opencode-config-dir-recorded"].status, "ok")
    self.assertEqual(checks["opencode-plugin-assets-present"].status, "ok")
    self.assertEqual(checks["opencode-bridge-config-present"].status, "ok")
    self.assertEqual(checks["opencode-launcher-smoke"].status, "ok")
    self.assertEqual(checks["opencode-explicit-config-dir-rollout-gated"].status, "ok")
```

```python
def test_cli_json_and_text_output_use_explicit_config_dir_wording(self):
    self.assertIn("host state opencode: verified-explicit-config-dir", result.stdout)
    self.assertIn("opencode-config-dir-recorded: ok", result.stdout)
    self.assertIn("opencode-launcher-smoke: ok", result.stdout)
    self.assertEqual(payload["opencode_config_dir"], str(opencode_config_dir))
    self.assertNotIn("opencode_user_root", payload)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_doctor.py" -v && python -m unittest discover -s "packages/installer/tests" -p "test_cli.py" -v`
Expected: PASS if the landed doctor/CLI slice still matches current repo reality; FAIL only if fresh drift reintroduces stale OpenCode state names, stale check names, or old CLI wording.

- [ ] **Step 3: Write minimal implementation**

```python
new_checks = (
    "opencode-config-dir-recorded",
    "opencode-plugin-assets-present",
    "opencode-bridge-config-present",
    "opencode-launcher-smoke",
    "opencode-explicit-config-dir-rollout-gated",
)
```

Rules:
- accept `--opencode-config-dir` instead of `--opencode-user-root`, and rename the JSON/text payload fields plus mismatch checks to match the new manifest root key
- migrate remaining doctor/CLI callers off `resolve_opencode_user_root` and old `opencode-user` naming in this task
- update `run_doctor(..., opencode_config_dir=...)`, CLI handler arguments, JSON payload key `opencode_config_dir`, text output wording, mismatch check naming, and manifest root references together in one slice
- keep OpenCode claims limited to explicit config-dir evidence
- only derive `verified-explicit-config-dir` after config-dir recording, plugin assets, bridge config, and launcher smoke checks all pass
- keep the implementation slice consistent with the current conservative plugin manifest state; doctor/CLI operational vocabulary may advance without prematurely promoting `packages/plugin/opencode/manifest.json`
- do not change `packages/plugin/opencode/manifest.json` claim state in this task; operational host states may move while the plugin manifest remains `status: unverified` / `integration_state: assumed-partial`
- do not revive host-global or default-root wording in this slice

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_doctor.py" -v && python -m unittest discover -s "packages/installer/tests" -p "test_cli.py" -v`
Expected: PASS.

- [ ] **Step 5: Commit only if drift required code changes**

If Step 2 passed without edits, repeat the passing command and record a no-drift checkpoint note instead of creating an empty commit.

```bash
git add packages/installer/src/editpyskills_installer/doctor.py packages/installer/src/editpyskills_installer/cli.py packages/installer/src/editpyskills_installer/opencode.py packages/installer/tests/test_doctor.py packages/installer/tests/test_cli.py
git commit -m "feat: gate opencode explicit config-dir verification"
```

### Task 6: Remove residual legacy OpenCode helper and stale test surface

**Files:**
- Modify: `packages/installer/src/editpyskills_installer/opencode.py`
- Modify: `packages/installer/tests/test_opencode.py`
- Modify: `packages/installer/tests/test_uninstall_flow.py`
- Modify: `docs/superpowers/plans/2026-03-21-opencode-plugin-first-rebuild-plan.md`

- [ ] **Step 1: Write the failing test**

```python
import editpyskills_installer.opencode as opencode_module


class OpenCodeConfigDirHelperTests(unittest.TestCase):
    def test_bridge_payload_serialization_is_deterministic(self):
        payload = {
            "launcher_path": "C:/launcher.py",
            "python_executable": "C:/Python/python.exe",
            "core_src": "C:/repo/packages/core/src",
        }

        self.assertEqual(
            serialize_opencode_bridge_payload(payload),
            '{\n  "core_src": "C:/repo/packages/core/src",\n  "launcher_path": "C:/launcher.py",\n  "python_executable": "C:/Python/python.exe"\n}\n',
        )


class OpenCodeLegacySurfaceTests(unittest.TestCase):
    def test_legacy_settings_helpers_are_no_longer_exported(self):
        self.assertFalse(hasattr(opencode_module, "resolve_opencode_user_root"))
        self.assertFalse(hasattr(opencode_module, "opencode_settings_path"))
        self.assertFalse(hasattr(opencode_module, "merge_managed_opencode_settings"))
        self.assertFalse(hasattr(opencode_module, "remove_managed_opencode_settings"))
```

```python
def test_uninstall_succeeds_without_claude_user_root_when_manifest_has_no_claude_assets(self):
    ...
    self.assertEqual(manifest.host_integration_states["opencode"], "verified-explicit-config-dir")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_opencode.py" -v && python -m unittest discover -s "packages/installer/tests" -p "test_uninstall_flow.py" -v`
Expected: FAIL because `packages/installer/src/editpyskills_installer/opencode.py` still exports the old settings-based helper surface and one uninstall fixture still uses stale OpenCode state naming.

- [ ] **Step 3: Write minimal implementation**

```python
def build_opencode_bridge_payload(*, repo_root: Path, install_root: Path) -> dict[str, str]: ...
def serialize_opencode_bridge_payload(payload: dict[str, str]) -> str: ...
```

Rules:
- remove `resolve_opencode_user_root`, `opencode_settings_path`, `merge_managed_opencode_settings`, and `remove_managed_opencode_settings` from the current runtime helper surface
- keep `opencode_scaffold_dir`, `opencode_launcher_path`, `opencode_command`, bridge helpers, and config-dir helpers because they remain part of the current internal bridge contract
- keep legacy-manifest detection in `packages/installer/src/editpyskills_installer/install_flow.py` as a migration guardrail; this task only removes stale helper exports/tests, not manifest migration protection
- update `packages/installer/tests/test_opencode.py` so it validates only the current config-dir/plugin-first helper surface plus deterministic bridge serialization
- update the stale OpenCode fixture in `packages/installer/tests/test_uninstall_flow.py` from `verified-explicit-root` to `verified-explicit-config-dir` so the test data matches current installer operational vocabulary
- do not reintroduce any OpenCode `settings.json` mutation helper in another module

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_opencode.py" -v && python -m unittest discover -s "packages/installer/tests" -p "test_uninstall_flow.py" -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add packages/installer/src/editpyskills_installer/opencode.py packages/installer/tests/test_opencode.py packages/installer/tests/test_uninstall_flow.py docs/superpowers/plans/2026-03-21-opencode-plugin-first-rebuild-plan.md
git commit -m "refactor: remove opencode legacy helper surface"
```

### Task 7: Sync manifest, template, spec, and docs with the plugin-first rebuild

**Files:**
- Modify: `packages/plugin/opencode/manifest.json`
- Modify: `packages/plugin/opencode/templates/README.txt`
- Modify: `README.md`
- Modify: `DESIGN.md`
- Modify: `docs/compatibility/opencode.md`
- Modify: `docs/plans/2026-03-19-plugin-plan.md`
- Modify: `docs/superpowers/specs/2026-03-20-opencode-assumption-first-parity-design.md`
- Modify: `docs/superpowers/plans/2026-03-20-opencode-host-verification-plan.md`
- Modify: `docs/superpowers/plans/2026-03-21-opencode-plugin-first-rebuild-plan.md`

- [ ] **Step 1: Write the failing verification checks**

```python
spec = Path("docs/superpowers/specs/2026-03-20-opencode-assumption-first-parity-design.md").read_text(encoding="utf-8")
compat = Path("docs/compatibility/opencode.md").read_text(encoding="utf-8")
readme = Path("README.md").read_text(encoding="utf-8")
manifest = json.loads(Path("packages/plugin/opencode/manifest.json").read_text(encoding="utf-8"))
assert "plugin/custom-tool-first" in spec
assert "installer-managed `plugins/`" in compat
assert "explicit-config-dir-candidate" in readme
assert manifest["status"] == "unverified"
assert manifest["integration_state"] == "assumed-partial"
# If README retains legacy settings/commands wording, that wording must be explicitly marked as frozen historical context.
```

- [ ] **Step 2: Run the checks to verify they fail**

Run: `python -c "from pathlib import Path; spec=Path('docs/superpowers/specs/2026-03-20-opencode-assumption-first-parity-design.md').read_text(encoding='utf-8'); assert 'plugin/custom-tool-first' in spec"`
Expected: FAIL because the current spec and supporting docs still need to be rewritten around the plugin-first rebuild vocabulary.

- [ ] **Step 3: Write minimal implementation**

```text
- freeze old settings/commands wording as historical context only
- describe the first rebuilt OpenCode surface as explicit OPENCODE_CONFIG_DIR + installer-managed plugins/ + generated bridge config
- keep plugin-manifest claim state conservative at unverified / assumed-partial until fresh evidence supports promotion
- state explicitly in README.md, DESIGN.md, and docs/compatibility/opencode.md that installer/doctor may report `explicit-config-dir-candidate` or `verified-explicit-config-dir` operational states while `packages/plugin/opencode/manifest.json` remains conservative at `status: unverified` / `integration_state: assumed-partial`
- update README.md, DESIGN.md, and docs/compatibility/opencode.md only where they describe current OpenCode behavior; preserve legacy settings/commands wording when explicitly marked as frozen historical context
- mark the 2026-03-20 host-verification plan as superseded by this plugin-first rebuild plan
```

- [ ] **Step 4: Run verification to prove the whole slice is aligned**

Run: `python -m unittest discover -s "packages/installer/tests" -v && python -m unittest discover -s "packages/core/tests" -v`
Expected: PASS.

Run: `node ~/.claude/skills/run_skill.js verify-change`
Expected: PASS or actionable findings only.

Run: `node ~/.claude/skills/run_skill.js verify-quality`
Expected: PASS or actionable findings only.

- [ ] **Step 5: Commit**

```bash
git add packages/plugin/opencode/manifest.json packages/plugin/opencode/templates/README.txt README.md DESIGN.md docs/compatibility/opencode.md docs/plans/2026-03-19-plugin-plan.md docs/superpowers/specs/2026-03-20-opencode-assumption-first-parity-design.md docs/superpowers/plans/2026-03-20-opencode-host-verification-plan.md docs/superpowers/plans/2026-03-21-opencode-plugin-first-rebuild-plan.md
git commit -m "docs: align opencode with plugin-first rebuild"
```

## Exit criteria

- installer no longer mutates OpenCode `settings.json`
- OpenCode managed assets install under an explicit `OPENCODE_CONFIG_DIR` tree
- repo-managed `plugins/` assets and the generated bridge config exist under the explicit config-dir and are tracked by the manifest
- the generated bridge config points the JS custom tool at the existing Python launcher/runtime contract
- doctor and CLI use `explicit-config-dir-candidate` / `verified-explicit-config-dir` instead of the old OpenCode state names
- docs and spec describe command-first wording only as frozen historical context
- default-root / host-global OpenCode work remains blocked until this explicit slice is verified
