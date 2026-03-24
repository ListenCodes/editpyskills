# OpenCode Host Verification Implementation Plan

> Superseded by `E:/Projects/code/editpyskills/docs/superpowers/plans/2026-03-21-opencode-plugin-first-rebuild-plan.md` for current implementation work. Keep this file as historical context plus prerequisite research notes only.

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rebuild the OpenCode host-verification path on top of official configuration-model evidence before any further explicit-root, default-root, or host-global claim work resumes.

**Architecture:** Keep the repo-managed OpenCode plugin manifest conservative and treat installer host state as the place for progressive verification. The repository's earlier OpenCode `settings.json` / `settings.commands` assumption model is now frozen after a mismatch with official OpenCode documentation; future runtime, installer, doctor, CLI, and host-state work must first re-establish the managed config surface against official host facts. This working copy is not currently a git repository, so each task ends with a verification checkpoint instead of a commit step.

**Tech Stack:** Python stdlib (`argparse`, `contextlib`, `dataclasses`, `io`, `json`, `pathlib`, `subprocess`, `sys`, `tempfile`, `unittest`), existing `editpyskills` core adapters/router, existing installer flows

> **Freeze note:** this plan was originally written around an assumption-first OpenCode model. A later config-model audit found that the earlier repo-specific `settings.json` / `settings.commands` assumptions diverge from official OpenCode documentation. Any remaining task text below that still references that older config shape is historical plan context and must not be resumed as-is before `#115 重建 OpenCode 官方配置模型基线` completes.

---

## Official configuration-model baseline established in Task #115

### Verified host facts

- Official global runtime config is `~/.config/opencode/opencode.json`.
- Official project runtime config is `opencode.json` at the project root.
- JSONC variants such as `opencode.jsonc` are documented.
- Project config discovery starts at the current working directory and walks upward until the nearest Git directory.
- `OPENCODE_CONFIG` inserts one custom config file between global config and project config.
- `OPENCODE_CONFIG_DIR` inserts one custom config directory with `.opencode`-style extension layout, including `commands/`.
- `OPENCODE_CONFIG_CONTENT` provides the final inline runtime-override layer.
- Documented merge order is: remote -> global -> `OPENCODE_CONFIG` -> project -> `.opencode` directories -> `OPENCODE_CONFIG_CONTENT`.
- OpenCode documents two command-definition surfaces: config `command` and Markdown command files under `commands/` directories.
- The documented config shape is singular `command`, implemented as an object keyed by command name, not a top-level `commands` array.
- Official global command directory is `~/.config/opencode/commands/`.
- Official project command directory is `.opencode/commands/`.
- Custom commands can override built-in commands with the same name.
- Official docs describe these command surfaces as prompt-template commands, not as an external executable registry.
- Official plugin docs describe plugins as JavaScript / TypeScript modules that can provide custom tools, hooks, and integrations; that is the documented executable extension surface.
- Current official docs do **not** state precedence between global and project command directories when both define the same command name.

### Working decision after Task #115 research

- The repository should stop treating OpenCode command config as a place to register `python launcher.py` executable entries.
- The safest next rebuild slice is plugin/custom-tool first, with the current repo-managed launcher/runtime retained only as an internal implementation detail if later verification proves a plugin can invoke it safely.
- Prompt commands may still remain useful as user-facing UX, but not as the authoritative installer-managed execution surface.

### Immediate consequences for this plan

- Treat the repository's `--opencode-user-root` + `settings.json` + top-level `commands` model as historical test scaffolding, not as the rebuilt official baseline.
- Do not resume any task text below that assumes installer ownership of a top-level `commands` array.
- The next implementation slice must choose exactly one documented installer-managed surface first: a custom config file via `OPENCODE_CONFIG`, a custom config directory via `OPENCODE_CONFIG_DIR`, or a verified default-home global config path.
- The first rebuild slice should avoid depending on undocumented precedence between global and project command directories.
- `#110` default-root helper work and `#111` host-global gating remain blocked until one deterministic official root/scope model is implemented and smoke-backed.

## File map

**Create**
- `packages/plugin/opencode/scaffold/runtime/contracts.py` — parse runtime input into `OpenCodeContext` and serialize `AdapterAction` into a stable JSON contract
- `packages/installer/tests/test_opencode_runtime.py` — runtime contract, launcher entry, and smoke-payload tests

**Modify**
- `packages/plugin/opencode/scaffold/launcher.py` — keep launcher as a thin `main()` entrypoint only
- `packages/plugin/opencode/scaffold/runtime/__init__.py` — export runtime main cleanly
- `packages/plugin/opencode/scaffold/runtime/opencode_scaffold.py` — implement CLI/runtime main, payload loading, and JSON result/error output
- `packages/installer/src/editpyskills_installer/assets.py` — ship the new OpenCode runtime contract file as installer-managed scaffold runtime
- `packages/installer/src/editpyskills_installer/opencode.py` — OpenCode root resolution, shared managed-command path helpers, and the config-model rebuild work required before any verified default-root helper can exist
- `packages/installer/src/editpyskills_installer/install_flow.py` — record conservative OpenCode host states and managed roots only after the managed config surface matches official host facts
- `packages/installer/src/editpyskills_installer/doctor.py` — keep OpenCode checks conservative until launcher smoke and host-state gating are rebuilt on the corrected config model
- `packages/installer/src/editpyskills_installer/cli.py` — surface only the conservative OpenCode host states supported by the rebuilt config model
- `packages/installer/src/editpyskills_installer/uninstall_flow.py` — preserve exact-path-managed cleanup semantics during and after the config-model rebuild
- `packages/installer/tests/fixture_builder.py` — include the runtime contract file in installer fixture repos
- `packages/installer/tests/test_opencode.py` — root-resolution and managed-command helper tests
- `packages/installer/tests/test_install_flow.py` — asset inventory, explicit-root, and conditional default-root install-state tests
- `packages/installer/tests/test_doctor.py` — explicit-root/default-root smoke-gating tests
- `packages/installer/tests/test_cli.py` — JSON/text contract coverage for OpenCode verification states
- `packages/installer/tests/test_uninstall_flow.py` — uninstall preservation tests after verified OpenCode flows
- `README.md` — sync verified OpenCode surface
- `DESIGN.md` — sync architecture and evidence boundary
- `docs/compatibility/opencode.md` — distinguish plugin-manifest claim state from installer host-state verification
- `docs/plans/2026-03-19-plugin-plan.md` — update remaining OpenCode milestone language

## Chunk 1: Runtime contract and launcher path

### Task 1: Add OpenCode runtime contract helpers

**Files:**
- Create: `packages/plugin/opencode/scaffold/runtime/contracts.py`
- Create: `packages/installer/tests/test_opencode_runtime.py`
- Modify: `packages/plugin/opencode/scaffold/runtime/__init__.py`

- [ ] **Step 1: Write the failing tests**

```python
class OpenCodeRuntimeContractTests(unittest.TestCase):
    def test_payload_to_context_maps_known_fields(self):
        context = payload_to_context(
            {
                "instruction": "Insert after marker.",
                "target_path": "/tmp/sample.py",
                "operation_hint": "insert-after-marker",
                "marker": "# SAFE-EDIT-HOOK",
                "snippet_file": "/tmp/snippet.py",
            }
        )
        self.assertEqual(context.marker, "# SAFE-EDIT-HOOK")

    def test_action_to_payload_serializes_helper_module(self):
        action = build_opencode_action(
            OpenCodeContext(
                instruction="Insert after marker.",
                target_path="/tmp/sample.py",
                operation_hint="insert-after-marker",
                marker="# SAFE-EDIT-HOOK",
                snippet_file="/tmp/snippet.py",
            )
        )
        payload = action_to_payload(action)
        self.assertEqual(payload["execution"], "helper-module")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_opencode_runtime.py" -v`
Expected: FAIL because `contracts.py` does not exist yet.

- [ ] **Step 3: Write minimal implementation**

```python
def payload_to_context(raw: dict[str, object]) -> OpenCodeContext: ...
def action_to_payload(action: AdapterAction) -> dict[str, object]: ...
def error_payload(kind: str, message: str) -> dict[str, object]: ...
```

Rules:
- require `instruction` and `target_path`
- pass through only known `OpenCodeContext` fields
- serialize `helper.module` and `helper.argv` only when present
- keep payload keys explicit and stable; do not leak dataclass internals

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_opencode_runtime.py" -v`
Expected: PASS.

- [ ] **Step 5: Checkpoint**

Re-read `packages/plugin/opencode/scaffold/runtime/contracts.py` and confirm it only serializes the existing adapter boundary; it must not invent new host behavior.

### Task 2: Implement runtime main and keep the launcher thin

**Files:**
- Modify: `packages/plugin/opencode/scaffold/launcher.py`
- Modify: `packages/plugin/opencode/scaffold/runtime/opencode_scaffold.py`
- Modify: `packages/plugin/opencode/scaffold/runtime/__init__.py`
- Modify: `packages/installer/tests/test_opencode_runtime.py`

- [ ] **Step 1: Write the failing tests**

```python
def test_main_reads_payload_json_and_prints_action_contract(self):
    exit_code, stdout = invoke_main(
        [
            "--payload-json",
            json.dumps(
                {
                    "instruction": "Fix this docstring typo.",
                    "target_path": "/tmp/sample.py",
                    "selection_line_count": 1,
                }
            ),
        ]
    )
    payload = json.loads(stdout)
    self.assertEqual(exit_code, 0)
    self.assertEqual(payload["action"]["execution"], "direct-edit")


def test_main_returns_argument_error_for_invalid_json(self):
    exit_code, stdout = invoke_main(["--payload-json", "{"])
    self.assertEqual(exit_code, 2)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_opencode_runtime.py" -v`
Expected: FAIL because `main()` still returns `0` without parsing or printing JSON.

- [ ] **Step 3: Write minimal implementation**

```python
def main(argv: list[str] | None = None) -> int:
    # load JSON from --payload-json or stdin
    # map payload -> OpenCodeContext
    # call build_opencode_action()
    # print {"ok": true, "action": ...}
```

Rules:
- accept `--payload-json` for deterministic tests and doctor smoke
- if `--payload-json` is absent, read stdin once
- return `2` for argument/input errors, `1` for unexpected runtime failures, `0` for valid action contracts
- keep `launcher.py` as `from runtime.opencode_scaffold import main` plus `SystemExit(main())`

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_opencode_runtime.py" -v`
Expected: PASS.

- [ ] **Step 5: Checkpoint**

Run: `python "packages/plugin/opencode/scaffold/launcher.py" --payload-json '{"instruction":"Fix this docstring typo.","target_path":"/tmp/sample.py","selection_line_count":1}'`
Expected: JSON on stdout with `execution: direct-edit`.

## Chunk 2: Installer asset inventory and command ownership

### Task 3: Ship the runtime contract file as an installer-managed asset

**Files:**
- Modify: `packages/installer/src/editpyskills_installer/assets.py`
- Modify: `packages/installer/tests/fixture_builder.py`
- Modify: `packages/installer/tests/test_install_flow.py`

- [ ] **Step 1: Write the failing tests**

```python
def test_collect_repo_assets_includes_opencode_runtime_contract(self):
    repo_root = build_installer_repo_fixture()

    assets = collect_repo_assets(repo_root)

    targets = {(asset.kind, asset.host, asset.target) for asset in assets}
    self.assertIn(
        (
            "scaffold-runtime",
            "opencode",
            "packages/plugin/opencode/scaffold/runtime/contracts.py",
        ),
        targets,
    )


def test_install_into_test_root_copies_opencode_runtime_contract(self):
    repo_root = build_installer_repo_fixture()
    install_root = Path(tempfile.mkdtemp())
    claude_user_root = Path(tempfile.mkdtemp())

    result = install_repo_assets(
        repo_root=repo_root,
        install_root=install_root,
        claude_user_root=claude_user_root,
    )

    self.assertTrue(
        (
            assets_root_for(install_root)
            / "packages/plugin/opencode/scaffold/runtime/contracts.py"
        ).exists()
    )
    self.assertEqual(result.installed_count, 16)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_install_flow.py" -v`
Expected: FAIL because the repo asset inventory and fixture repo still omit `runtime/contracts.py`.

- [ ] **Step 3: Write minimal implementation**

```python
# assets.py
_build_asset(
    repo_root,
    "packages/plugin/opencode/scaffold/runtime/contracts.py",
    "scaffold-runtime",
    host="opencode",
)

# fixture_builder.py
"packages/plugin/opencode/scaffold/runtime/contracts.py": (
    "from editpyskills.adapters.base import AdapterAction\n"
),
```

Rules:
- add `contracts.py` to the real installer asset inventory
- add `contracts.py` to the fixture repo so installer tests exercise the same runtime tree shape
- update the expected install asset count and target inventory only where the new file truly lands
- do not broaden asset collection beyond the exact repo-managed OpenCode scaffold runtime file

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_install_flow.py" -v`
Expected: PASS.

- [ ] **Step 5: Checkpoint**

Re-read `packages/installer/src/editpyskills_installer/assets.py` and `packages/installer/tests/fixture_builder.py` and confirm both copy exactly one new OpenCode runtime file: `packages/plugin/opencode/scaffold/runtime/contracts.py`.

### Task 4: Centralize the managed OpenCode launcher command helper

**Files:**
- Modify: `packages/installer/src/editpyskills_installer/opencode.py`
- Modify: `packages/installer/src/editpyskills_installer/install_flow.py`
- Modify: `packages/installer/src/editpyskills_installer/doctor.py`
- Modify: `packages/installer/src/editpyskills_installer/uninstall_flow.py`
- Modify: `packages/installer/tests/test_opencode.py`
- Modify: `packages/installer/tests/test_install_flow.py`
- Modify: `packages/installer/tests/test_uninstall_flow.py`

- [ ] **Step 1: Write the failing tests**

```python
def test_opencode_command_points_to_managed_launcher(self):
    install_root = Path("/tmp/install-root")

    self.assertEqual(
        opencode_command(install_root),
        f'{sys.executable} "{opencode_scaffold_dir(install_root) / "launcher.py"}"',
    )


def test_install_with_explicit_opencode_user_root_uses_helper_command_path(self):
    repo_root = build_installer_repo_fixture()
    install_root = Path(tempfile.mkdtemp())
    claude_user_root = Path(tempfile.mkdtemp())
    opencode_user_root = Path(tempfile.mkdtemp())

    install_repo_assets(
        repo_root=repo_root,
        install_root=install_root,
        claude_user_root=claude_user_root,
        opencode_user_root=opencode_user_root,
    )

    settings = json.loads((opencode_user_root / "settings.json").read_text(encoding="utf-8"))
    self.assertEqual(settings["commands"][-1]["command"], opencode_command(install_root))
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_opencode.py" -v && python -m unittest discover -s "packages/installer/tests" -p "test_install_flow.py" -v && python -m unittest discover -s "packages/installer/tests" -p "test_uninstall_flow.py" -v`
Expected: FAIL because the installer still rebuilds the OpenCode launcher command inline.

- [ ] **Step 3: Write minimal implementation**

```python
def opencode_launcher_path(install_root: Path) -> Path:
    return opencode_scaffold_dir(install_root) / "launcher.py"


def opencode_command(install_root: Path) -> str:
    return f'{sys.executable} "{opencode_launcher_path(install_root)}"'
```

Rules:
- keep the exact-path-managed ownership model unchanged
- replace duplicated inline launcher command construction in install / doctor / uninstall with the shared helper
- preserve the current `merge_managed_opencode_settings()` and `remove_managed_opencode_settings()` semantics: same managed group, same exact command match, no broader cleanup
- do not add implicit/default-root behavior in this task

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_opencode.py" -v && python -m unittest discover -s "packages/installer/tests" -p "test_install_flow.py" -v && python -m unittest discover -s "packages/installer/tests" -p "test_uninstall_flow.py" -v`
Expected: PASS.

- [ ] **Step 5: Checkpoint**

Re-read `packages/installer/src/editpyskills_installer/install_flow.py`, `doctor.py`, and `uninstall_flow.py` and confirm none of them rebuilds the OpenCode launcher command string inline anymore.

## Chunk 3: Historical explicit-root smoke verification and derived health reporting

### Task 5: Historical explicit-root smoke checks and derived `verified-explicit-root`

**Files:**
- Modify: `packages/installer/src/editpyskills_installer/doctor.py`
- Modify: `packages/installer/tests/test_doctor.py`

- [ ] **Step 1: Write the failing tests**

```python
def test_doctor_promotes_opencode_explicit_root_after_launcher_smoke(self):
    repo_root = build_installer_repo_fixture()
    install_root = Path(tempfile.mkdtemp())
    claude_user_root = Path(tempfile.mkdtemp())
    opencode_user_root = Path(tempfile.mkdtemp())

    install_repo_assets(
        repo_root=repo_root,
        install_root=install_root,
        claude_user_root=claude_user_root,
        opencode_user_root=opencode_user_root,
    )
    report = run_doctor(
        install_root=install_root,
        claude_user_root=claude_user_root,
        opencode_user_root=opencode_user_root,
    )

    checks = {check.name: check for check in report.checks}
    self.assertEqual(report.host_states.get("opencode"), "verified-explicit-root")
    self.assertEqual(checks["opencode-launcher-smoke"].status, "ok")
    self.assertEqual(checks["opencode-explicit-root-rollout-gated"].status, "ok")


def test_doctor_keeps_assumed_complete_when_opencode_launcher_smoke_fails(self):
    repo_root = build_installer_repo_fixture()
    install_root = Path(tempfile.mkdtemp())
    claude_user_root = Path(tempfile.mkdtemp())
    opencode_user_root = Path(tempfile.mkdtemp())

    install_repo_assets(
        repo_root=repo_root,
        install_root=install_root,
        claude_user_root=claude_user_root,
        opencode_user_root=opencode_user_root,
    )
    (assets_root_for(install_root) / "packages/plugin/opencode/scaffold/runtime/opencode_scaffold.py").unlink()

    report = run_doctor(
        install_root=install_root,
        claude_user_root=claude_user_root,
        opencode_user_root=opencode_user_root,
    )

    checks = {check.name: check for check in report.checks}
    self.assertEqual(report.host_states.get("opencode"), "assumed-complete")
    self.assertEqual(checks["opencode-launcher-smoke"].status, "warn")
    self.assertEqual(checks["opencode-explicit-root-rollout-gated"].status, "warn")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_doctor.py" -v`
Expected: FAIL because doctor does not yet smoke the OpenCode launcher or derive a stronger explicit-root host state.

- [ ] **Step 3: Write minimal implementation**

```python
_OPENCODE_SMOKE_PAYLOAD = {
    "instruction": "Fix this docstring typo.",
    "target_path": "/tmp/sample.py",
    "selection_line_count": 1,
}


def _check_opencode_launcher_smoke(manifest: InstallManifest) -> tuple[DoctorCheck, bool]: ...

def _check_opencode_explicit_root_rollout_gated(
    manifest: InstallManifest,
    wiring_checks_ok: bool,
    smoke_ok: bool,
) -> tuple[DoctorCheck, str]: ...
```

Rules:
- reuse the managed launcher path from `opencode_command()` / `opencode_launcher_path()` rather than inventing a new command string
- use a pinned smoke payload that must produce a stable `direct-edit` action contract
- only derive `verified-explicit-root` when the explicit OpenCode settings check, scaffold/runtime presence checks, manifest-state check, verification-evidence check, and launcher smoke all pass
- if smoke fails or runtime files are missing, keep the reported host state at `assumed-complete`
- do not infer host-global behavior in this task

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_doctor.py" -v`
Expected: PASS.

- [ ] **Step 5: Checkpoint**

Run: `python -m editpyskills_installer.cli doctor --install-root "<temp-install-root>" --claude-user-root "<temp-claude-root>" --opencode-user-root "<temp-opencode-root>" --json`
Expected: `host_states.opencode` becomes `verified-explicit-root` only when the managed launcher smoke succeeds.

## Chunk 4: CLI contract and uninstall preservation

### Task 6: Historical derived OpenCode verification states in stable CLI output

**Files:**
- Modify: `packages/installer/src/editpyskills_installer/cli.py`
- Modify: `packages/installer/tests/test_cli.py`

- [ ] **Step 1: Write the failing tests**

```python
def test_cli_json_doctor_reports_verified_explicit_root_for_opencode_after_smoke(self):
    repo_root = build_installer_repo_fixture()
    install_root = Path(tempfile.mkdtemp())
    claude_user_root = Path(tempfile.mkdtemp())
    opencode_user_root = Path(tempfile.mkdtemp())

    install_repo_assets(
        repo_root=repo_root,
        install_root=install_root,
        claude_user_root=claude_user_root,
        opencode_user_root=opencode_user_root,
    )

    result = self._run_cli(
        "doctor",
        "--install-root",
        str(install_root),
        "--claude-user-root",
        str(claude_user_root),
        "--opencode-user-root",
        str(opencode_user_root),
        "--json",
    )

    payload = json.loads(result.stdout)
    checks = {check["name"]: check for check in payload["checks"]}
    self.assertEqual(payload["host_states"]["opencode"], "verified-explicit-root")
    self.assertEqual(checks["opencode-launcher-smoke"]["status"], "ok")
    self.assertEqual(checks["opencode-explicit-root-rollout-gated"]["status"], "ok")


def test_doctor_text_output_reports_verified_explicit_root_for_opencode(self):
    repo_root = build_installer_repo_fixture()
    install_root = Path(tempfile.mkdtemp())
    claude_user_root = Path(tempfile.mkdtemp())
    opencode_user_root = Path(tempfile.mkdtemp())
    install_repo_assets(
        repo_root=repo_root,
        install_root=install_root,
        claude_user_root=claude_user_root,
        opencode_user_root=opencode_user_root,
    )

    result = self._run_cli(
        "doctor",
        "--install-root",
        str(install_root),
        "--claude-user-root",
        str(claude_user_root),
        "--opencode-user-root",
        str(opencode_user_root),
    )

    self.assertIn("host state opencode: verified-explicit-root", result.stdout)
    self.assertIn("opencode-launcher-smoke: ok", result.stdout)
    self.assertIn("opencode-explicit-root-rollout-gated: ok", result.stdout)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_cli.py" -v`
Expected: FAIL because CLI coverage still assumes the older OpenCode doctor contract and does not yet lock the derived explicit-root smoke state into stable JSON/text output.

- [ ] **Step 3: Write minimal implementation**

```python
def _doctor_payload(...):
    return {
        ...,
        "checks": [asdict(check) for check in result.checks],
        "host_states": dict(result.host_states),
    }


def _print_text(command: str, payload: dict[str, object]) -> None:
    ...
    for host_name, host_state in payload["host_states"].items():
        print(f"host state {host_name}: {host_state}")
    for check in payload["checks"]:
        ...
```

Rules:
- keep the existing JSON keys exactly stable; do not add an OpenCode-only payload fork
- derive OpenCode state only inside `run_doctor()`; CLI must serialize, not recompute
- text mode must print the new OpenCode smoke checks exactly the same way as every other doctor check
- do not change install / uninstall payload contracts in this task

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_cli.py" -v`
Expected: PASS.

- [ ] **Step 5: Checkpoint**

Run: `python -m editpyskills_installer.cli doctor --install-root "<temp-install-root>" --claude-user-root "<temp-claude-root>" --opencode-user-root "<temp-opencode-root>" --json`
Expected: JSON still uses the same top-level keys, but `host_states.opencode` is now `verified-explicit-root` and includes `opencode-launcher-smoke` plus `opencode-explicit-root-rollout-gated`.

### Task 7: Historical exact-path-managed OpenCode cleanup after verified explicit-root flows

**Files:**
- Modify: `packages/installer/src/editpyskills_installer/uninstall_flow.py`
- Modify: `packages/installer/tests/test_uninstall_flow.py`

- [ ] **Step 1: Write the failing tests**

```python
def test_uninstall_removes_only_exact_managed_opencode_command_after_verified_explicit_root_flow(self):
    repo_root = build_installer_repo_fixture()
    install_root = Path(tempfile.mkdtemp())
    claude_user_root = Path(tempfile.mkdtemp())
    opencode_user_root = Path(tempfile.mkdtemp())
    settings_path = opencode_user_root / "settings.json"
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    settings_path.write_text(
        json.dumps(
            {
                "profiles": {"default": {"theme": "dark"}},
                "commands": [{"name": "unrelated", "command": "python -m app"}],
            }
        ),
        encoding="utf-8",
    )

    install_repo_assets(
        repo_root=repo_root,
        install_root=install_root,
        claude_user_root=claude_user_root,
        opencode_user_root=opencode_user_root,
    )
    managed_command = json.loads(settings_path.read_text(encoding="utf-8"))["commands"][-1]["command"]
    settings_path.write_text(
        json.dumps(
            {
                "profiles": {"default": {"theme": "dark"}},
                "commands": [
                    {"name": "unrelated", "command": "python -m app"},
                    {"name": "editpyskills-managed", "command": managed_command, "group": "installer-managed"},
                    {"name": "editpyskills-managed", "command": managed_command + ".bak", "group": "installer-managed"},
                    {"name": "editpyskills-managed", "command": managed_command, "group": "user-managed"},
                ],
            }
        ),
        encoding="utf-8",
    )
    manifest = load_manifest(manifest_path_for(install_root))
    write_manifest(
        manifest_path_for(install_root),
        InstallManifest(
            manifest_version=manifest.manifest_version,
            tool=manifest.tool,
            install_mode=manifest.install_mode,
            install_root=manifest.install_root,
            source_root=manifest.source_root,
            assets=manifest.assets,
            managed_roots=manifest.managed_roots,
            hosts=manifest.hosts,
            host_integration_states={**manifest.host_integration_states, "opencode": "verified-explicit-root"},
        ),
    )

    result = uninstall_repo_assets(
        install_root=install_root,
        claude_user_root=claude_user_root,
        opencode_user_root=opencode_user_root,
    )

    cleaned = json.loads(settings_path.read_text(encoding="utf-8"))
    self.assertTrue(result.success)
    self.assertEqual(
        cleaned["commands"],
        [
            {"name": "unrelated", "command": "python -m app"},
            {"name": "editpyskills-managed", "command": managed_command + ".bak", "group": "installer-managed"},
            {"name": "editpyskills-managed", "command": managed_command, "group": "user-managed"},
        ],
    )


def test_uninstall_leaves_invalid_opencode_settings_unchanged_after_verified_explicit_root_flow(self):
    repo_root = build_installer_repo_fixture()
    install_root = Path(tempfile.mkdtemp())
    claude_user_root = Path(tempfile.mkdtemp())
    opencode_user_root = Path(tempfile.mkdtemp())

    install_repo_assets(
        repo_root=repo_root,
        install_root=install_root,
        claude_user_root=claude_user_root,
        opencode_user_root=opencode_user_root,
    )
    manifest = load_manifest(manifest_path_for(install_root))
    write_manifest(
        manifest_path_for(install_root),
        InstallManifest(
            manifest_version=manifest.manifest_version,
            tool=manifest.tool,
            install_mode=manifest.install_mode,
            install_root=manifest.install_root,
            source_root=manifest.source_root,
            assets=manifest.assets,
            managed_roots=manifest.managed_roots,
            hosts=manifest.hosts,
            host_integration_states={**manifest.host_integration_states, "opencode": "verified-explicit-root"},
        ),
    )
    settings_path = opencode_user_root / "settings.json"
    settings_path.write_text("not json", encoding="utf-8")

    result = uninstall_repo_assets(
        install_root=install_root,
        claude_user_root=claude_user_root,
        opencode_user_root=opencode_user_root,
    )

    self.assertTrue(result.success)
    self.assertIn("settings unchanged", result.message.lower())
    self.assertEqual(settings_path.read_text(encoding="utf-8"), "not json")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_uninstall_flow.py" -v`
Expected: FAIL because uninstall coverage does not yet prove that promoted OpenCode flows still remove only the exact installer-managed command path and still preserve malformed user-owned settings.

- [ ] **Step 3: Write minimal implementation**

```python
managed_command = opencode_command(resolved_install_root)
cleaned = remove_managed_opencode_settings(settings, command_path=managed_command)
```

Rules:
- OpenCode host-state promotion strings must not broaden uninstall scope
- remove only the exact installer-managed command path, even after `verified-explicit-root`
- keep malformed or non-object OpenCode settings untouched and report a note instead of forcing cleanup
- preserve unrelated commands and unrelated profile data

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_uninstall_flow.py" -v`
Expected: PASS.

- [ ] **Step 5: Checkpoint**

Re-read `packages/installer/src/editpyskills_installer/uninstall_flow.py` and confirm OpenCode cleanup still keys off the exact managed command path, not the recorded OpenCode host state string.

## Chunk 5: Conditional default-root and host-global verification

> Only execute this chunk if you first prove a deterministic OpenCode default user-root model on the current machine. If you cannot prove one, stop after Chunk 4, keep `resolve_opencode_user_root(None)` returning `None`, and carry Task 10 in explicit-root-only mode.

### Task 8: Add one verified default-root helper and record `host-global-candidate` conservatively

**Files:**
- Modify: `packages/installer/src/editpyskills_installer/opencode.py`
- Modify: `packages/installer/src/editpyskills_installer/install_flow.py`
- Modify: `packages/installer/tests/test_opencode.py`
- Modify: `packages/installer/tests/test_install_flow.py`

- [ ] **Step 1: Write the failing tests**

```python
def test_resolve_opencode_user_root_uses_verified_default_root_when_no_explicit_root(self):
    default_root = Path(tempfile.mkdtemp()) / ".opencode"

    with patch(
        "editpyskills_installer.opencode._verified_default_opencode_user_root",
        return_value=default_root,
    ):
        self.assertEqual(resolve_opencode_user_root(None), default_root)


def test_install_records_host_global_candidate_for_verified_default_opencode_root(self):
    repo_root = build_installer_repo_fixture()
    install_root = Path(tempfile.mkdtemp())
    claude_user_root = Path(tempfile.mkdtemp())
    default_root = Path(tempfile.mkdtemp()) / ".opencode"

    with patch(
        "editpyskills_installer.opencode._verified_default_opencode_user_root",
        return_value=default_root,
    ):
        result = install_repo_assets(
            repo_root=repo_root,
            install_root=install_root,
            claude_user_root=claude_user_root,
        )

    manifest = load_manifest(manifest_path_for(install_root))
    self.assertTrue(result.success)
    self.assertEqual(manifest.managed_roots.get("opencode-user"), str(default_root))
    self.assertEqual(manifest.host_integration_states.get("opencode"), "host-global-candidate")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_opencode.py" -v && python -m unittest discover -s "packages/installer/tests" -p "test_install_flow.py" -v`
Expected: FAIL because OpenCode still has no implicit/default-root helper and install still records only `assumed-partial` or explicit-root `assumed-complete`.

- [ ] **Step 3: Write minimal implementation**

```python
def _verified_default_opencode_user_root() -> Path | None:
    return None


def opencode_root_scope(explicit_root: str | None) -> str | None:
    if explicit_root is not None:
        return "explicit-root"
    return "default-home" if _verified_default_opencode_user_root() is not None else None


def opencode_host_state_for_scope(scope: str | None) -> str:
    if scope == "explicit-root":
        return "assumed-complete"
    if scope == "default-home":
        return "host-global-candidate"
    return "assumed-partial"


def resolve_opencode_user_root(explicit_root: str | None) -> Path | None:
    if explicit_root is None:
        return _verified_default_opencode_user_root()
    ...
```

Rules:
- `_verified_default_opencode_user_root()` must stay `None` until local implementation-time verification proves one exact OpenCode default root; do not guess, enumerate, or probe multiple candidates
- `resolve_opencode_user_root(None)` may only return the single verified helper path, never a heuristic fallback
- explicit `--opencode-user-root` must continue to override any verified default-root helper
- if the helper remains `None`, keep current explicit-root-only behavior and skip Task 9 entirely

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_opencode.py" -v && python -m unittest discover -s "packages/installer/tests" -p "test_install_flow.py" -v`
Expected: PASS.

- [ ] **Step 5: Checkpoint**

Re-read `packages/installer/src/editpyskills_installer/opencode.py` and confirm there is still exactly one implicit OpenCode root helper and it returns `None` until a single verified host path is intentionally encoded.

### Task 9: Gate `verified-host-global` on root-scope proof plus launcher smoke

**Files:**
- Modify: `packages/installer/src/editpyskills_installer/doctor.py`
- Modify: `packages/installer/src/editpyskills_installer/uninstall_flow.py`
- Modify: `packages/installer/tests/test_doctor.py`
- Modify: `packages/installer/tests/test_uninstall_flow.py`

- [ ] **Step 1: Write the failing tests**

```python
def test_doctor_promotes_opencode_host_global_candidate_after_launcher_smoke(self):
    repo_root = build_installer_repo_fixture()
    install_root = Path(tempfile.mkdtemp())
    claude_user_root = Path(tempfile.mkdtemp())
    default_root = Path(tempfile.mkdtemp()) / ".opencode"

    with patch(
        "editpyskills_installer.opencode._verified_default_opencode_user_root",
        return_value=default_root,
    ):
        install_repo_assets(
            repo_root=repo_root,
            install_root=install_root,
            claude_user_root=claude_user_root,
        )
        report = run_doctor(
            install_root=install_root,
            claude_user_root=claude_user_root,
        )

    checks = {check.name: check for check in report.checks}
    self.assertEqual(report.host_states.get("opencode"), "verified-host-global")
    self.assertEqual(checks["opencode-root-scope-recorded"].status, "ok")
    self.assertEqual(checks["opencode-launcher-smoke"].status, "ok")
    self.assertEqual(checks["opencode-host-global-rollout-gated"].status, "ok")


def test_doctor_keeps_opencode_host_global_candidate_when_launcher_smoke_fails(self):
    repo_root = build_installer_repo_fixture()
    install_root = Path(tempfile.mkdtemp())
    claude_user_root = Path(tempfile.mkdtemp())
    default_root = Path(tempfile.mkdtemp()) / ".opencode"

    with patch(
        "editpyskills_installer.opencode._verified_default_opencode_user_root",
        return_value=default_root,
    ):
        install_repo_assets(
            repo_root=repo_root,
            install_root=install_root,
            claude_user_root=claude_user_root,
        )
        (assets_root_for(install_root) / "packages/plugin/opencode/scaffold/runtime/opencode_scaffold.py").unlink()
        report = run_doctor(
            install_root=install_root,
            claude_user_root=claude_user_root,
        )

    checks = {check.name: check for check in report.checks}
    self.assertEqual(report.host_states.get("opencode"), "host-global-candidate")
    self.assertEqual(checks["opencode-launcher-smoke"].status, "warn")
    self.assertEqual(checks["opencode-host-global-rollout-gated"].status, "warn")


def test_uninstall_preserves_unrelated_default_root_opencode_settings_after_host_global_flow(self):
    repo_root = build_installer_repo_fixture()
    install_root = Path(tempfile.mkdtemp())
    claude_user_root = Path(tempfile.mkdtemp())
    default_root = Path(tempfile.mkdtemp()) / ".opencode"
    settings_path = default_root / "settings.json"
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    settings_path.write_text(
        json.dumps(
            {
                "profiles": {"default": {"theme": "dark"}},
                "commands": [{"name": "unrelated", "command": "python -m app"}],
            }
        ),
        encoding="utf-8",
    )

    with patch(
        "editpyskills_installer.opencode._verified_default_opencode_user_root",
        return_value=default_root,
    ):
        install_repo_assets(
            repo_root=repo_root,
            install_root=install_root,
            claude_user_root=claude_user_root,
        )
        result = uninstall_repo_assets(
            install_root=install_root,
            claude_user_root=claude_user_root,
        )

    cleaned = json.loads(settings_path.read_text(encoding="utf-8"))
    self.assertTrue(result.success)
    self.assertEqual(cleaned["commands"], [{"name": "unrelated", "command": "python -m app"}])
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_doctor.py" -v && python -m unittest discover -s "packages/installer/tests" -p "test_uninstall_flow.py" -v`
Expected: FAIL because doctor does not yet distinguish OpenCode default-root scope or gate `verified-host-global`, and uninstall coverage does not yet prove fake-home/default-root preservation.

- [ ] **Step 3: Write minimal implementation**

```python
def _check_opencode_root_scope_recorded(manifest: InstallManifest) -> tuple[DoctorCheck, str | None]: ...


def _check_opencode_host_global_rollout_gated(
    manifest: InstallManifest,
    opencode_checks_ok: bool,
    smoke_ok: bool,
) -> tuple[DoctorCheck, str]: ...
```

Rules:
- only run this task after Task 8 encodes one exact default-root model; otherwise skip it and keep OpenCode explicit-root-only
- derive `verified-host-global` only when the recorded OpenCode state is `host-global-candidate`, the recorded root matches the verified default-root helper, the existing OpenCode settings/runtime/manifest/evidence checks pass, and launcher smoke returns the pinned parseable contract
- if any root-scope, runtime, settings, or smoke check fails, keep the reported state at `host-global-candidate`
- uninstall must preserve the same exact command-path cleanup semantics at the default root as at explicit roots

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_doctor.py" -v && python -m unittest discover -s "packages/installer/tests" -p "test_uninstall_flow.py" -v`
Expected: PASS.

- [ ] **Step 5: Checkpoint**

Re-read `packages/installer/src/editpyskills_installer/doctor.py` and confirm OpenCode default-root rollout gating still depends on the same managed launcher/runtime path and does not widen plugin-manifest claims.

## Chunk 6: Docs synchronization

### Task 10: Sync repo docs to the verified OpenCode evidence boundary

**Files:**
- Modify: `README.md`
- Modify: `DESIGN.md`
- Modify: `docs/compatibility/opencode.md`
- Modify: `docs/plans/2026-03-19-plugin-plan.md`

- [ ] **Step 1: Write the failing text assertions**

```python
EXPLICIT_ONLY_CHECKS = {
    "README.md": [
        "`verified-explicit-root`",
        "`status: unverified`",
        "`integration_state: assumed-partial`",
    ],
    "DESIGN.md": [
        "`verified-explicit-root`",
        "`settings.commands -> launcher -> scaffold runtime -> shared router/helper`",
    ],
    "docs/compatibility/opencode.md": [
        "plugin-manifest claim state",
        "installer manifest operational state",
        "`verified-explicit-root`",
    ],
    "docs/plans/2026-03-19-plugin-plan.md": [
        "Verify OpenCode host integration points before upgrading its claim-state",
    ],
}

HOST_GLOBAL_CHECKS = {
    "README.md": [
        "`host-global-candidate`",
        "`verified-host-global`",
        "`status: unverified`",
        "`integration_state: assumed-partial`",
    ],
    "docs/compatibility/opencode.md": [
        "`host-global-candidate`",
        "`verified-host-global`",
        "deterministic OpenCode default root",
    ],
}
```

- [ ] **Step 2: Run text assertions to verify they fail**

Run: `python - <<'PY'
from pathlib import Path
HOST_GLOBAL = False  # set True only if Task 9 really shipped
checks = {
    "README.md": [
        "`verified-explicit-root`",
        "`status: unverified`",
        "`integration_state: assumed-partial`",
    ],
    "DESIGN.md": [
        "`verified-explicit-root`",
        "`settings.commands -> launcher -> scaffold runtime -> shared router/helper`",
    ],
    "docs/compatibility/opencode.md": [
        "plugin-manifest claim state",
        "installer manifest operational state",
        "`verified-explicit-root`",
    ],
    "docs/plans/2026-03-19-plugin-plan.md": [
        "Verify OpenCode host integration points before upgrading its claim-state",
    ],
}
if HOST_GLOBAL:
    checks = {
        "README.md": [
            "`host-global-candidate`",
            "`verified-host-global`",
            "`status: unverified`",
            "`integration_state: assumed-partial`",
        ],
        "docs/compatibility/opencode.md": [
            "`host-global-candidate`",
            "`verified-host-global`",
            "deterministic OpenCode default root",
        ],
    }
missing = []
for rel_path, phrases in checks.items():
    text = Path(rel_path).read_text(encoding="utf-8")
    for phrase in phrases:
        if phrase not in text:
            missing.append(f"{rel_path}: {phrase}")
if missing:
    raise SystemExit("\n".join(missing))
PY`
Expected: FAIL because the docs still describe the assumption-first scaffold baseline and do not yet match the verification surface delivered by Tasks 5-9.

- [ ] **Step 3: Write minimal implementation**

```md
- keep `packages/plugin/opencode/manifest.json` documented as `status: unverified` with `integration_state: assumed-partial` unless a separate synchronized manifest-claim promotion change is proven
- document installer-side `verified-explicit-root` once explicit `--opencode-user-root` install + doctor + launcher smoke are working
- document `host-global-candidate` / `verified-host-global` only if Tasks 8-9 shipped and only for the exact repo-managed `settings.commands -> launcher -> scaffold runtime -> shared router/helper` path
```

Rules:
- always distinguish plugin-manifest claim state from installer-side host-state reporting
- if Task 9 was skipped, keep README / DESIGN / compatibility docs explicit-root-only and state that default-root / host-global OpenCode behavior is still unverified
- if Task 9 passed, keep host-global wording limited to the one verified default root and the exact managed launcher/runtime surface; do not imply registry, marketplace, native plugin, or arbitrary settings merge behavior
- update all four docs in the same slice so README, DESIGN, compatibility notes, and the main project plan say the same thing

- [ ] **Step 4: Run verification to prove docs now match the implemented surface**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_doctor.py" -v && python -m unittest discover -s "packages/installer/tests" -p "test_cli.py" -v && python -m unittest discover -s "packages/installer/tests" -p "test_uninstall_flow.py" -v && python - <<'PY'
from pathlib import Path
HOST_GLOBAL = False  # set True only if Task 9 really shipped
checks = {
    "README.md": [
        "`verified-explicit-root`",
        "`status: unverified`",
        "`integration_state: assumed-partial`",
    ],
    "DESIGN.md": [
        "`verified-explicit-root`",
        "`settings.commands -> launcher -> scaffold runtime -> shared router/helper`",
    ],
    "docs/compatibility/opencode.md": [
        "plugin-manifest claim state",
        "installer manifest operational state",
        "`verified-explicit-root`",
    ],
    "docs/plans/2026-03-19-plugin-plan.md": [
        "Verify OpenCode host integration points before upgrading its claim-state",
    ],
}
if HOST_GLOBAL:
    checks = {
        "README.md": [
            "`host-global-candidate`",
            "`verified-host-global`",
            "`status: unverified`",
            "`integration_state: assumed-partial`",
        ],
        "docs/compatibility/opencode.md": [
            "`host-global-candidate`",
            "`verified-host-global`",
            "deterministic OpenCode default root",
        ],
    }
missing = []
for rel_path, phrases in checks.items():
    text = Path(rel_path).read_text(encoding="utf-8")
    for phrase in phrases:
        if phrase not in text:
            missing.append(f"{rel_path}: {phrase}")
if missing:
    raise SystemExit("\n".join(missing))
PY`
Expected: PASS for the exact surface actually implemented.

- [ ] **Step 5: Checkpoint**

Re-read `README.md`, `DESIGN.md`, `docs/compatibility/opencode.md`, and `docs/plans/2026-03-19-plugin-plan.md` and confirm they all describe the same verified OpenCode surface and the same unverified boundaries.

## Final verification gate

- [ ] Run: `python -m unittest discover -s "packages/core/tests" -p "test_*.py" -v`
  Expected: PASS.
- [ ] Run: `python -m unittest discover -s "packages/installer/tests" -p "test_*.py" -v`
  Expected: PASS.
- [ ] If Task 9 shipped, rerun the default-root-specific installer tests: `python -m unittest discover -s "packages/installer/tests" -p "test_install_flow.py" -v && python -m unittest discover -s "packages/installer/tests" -p "test_doctor.py" -v && python -m unittest discover -s "packages/installer/tests" -p "test_uninstall_flow.py" -v`
  Expected: PASS with the host-global gate still limited to the one verified default root.
- [ ] Run: `node ~/.claude/skills/run_skill.js verify-change`
  Expected: PASS with docs/code drift called out if anything is still unsynchronized.
- [ ] Run: `node ~/.claude/skills/run_skill.js verify-quality`
  Expected: PASS without new blocking quality regressions.
- [ ] Final checkpoint: only then update any outward-facing OpenCode claim language beyond the current scaffold baseline.
