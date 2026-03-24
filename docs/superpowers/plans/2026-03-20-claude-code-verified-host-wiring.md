# Claude Code Verified Host Wiring Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a Claude Code user-scope wiring milestone that validates documented `settings.json` and `skills/` surfaces in explicit test Claude roots, installs managed hook launchers and skills, merges only installer-owned hook entries into `~/.claude/settings.json`, and extends doctor/uninstall so healthy versus partial wiring is explicit without claiming broader managed-policy or plugin-install surfaces.

**Architecture:** Keep OpenCode unchanged. Extend the installer to manage two roots: the existing explicit `install_root` for repo-managed assets and an explicit/default Claude user root for `settings.json` plus `skills/`. Hook launcher scripts and a minimal hook runtime are copied under the managed install root, Claude settings point to those launchers with documented command hooks, and this milestone validates only the documented `UserPromptSubmit` and `PreToolUse` surfaces in explicit temp roots before docs are updated.

**Tech Stack:** Python stdlib (`json`, `pathlib`, `dataclasses`, `subprocess`, `unittest`, `typing`)

---

## File map

**Create**
- `packages/core/src/editpyskills/hosts/__init__.py`
- `packages/core/src/editpyskills/hosts/claude_code_hooks.py`
- `packages/core/tests/test_claude_code_hooks.py`
- `packages/installer/src/editpyskills_installer/claude_code.py`
- `packages/installer/tests/test_claude_code.py`
- `packages/plugin/claude-code/hooks/_bootstrap.py`
- `packages/plugin/claude-code/hooks/user_prompt_submit.py`
- `packages/plugin/claude-code/hooks/pre_tool_use.py`
- `packages/plugin/claude-code/runtime/__init__.py`
- `packages/plugin/claude-code/runtime/claude_code_hooks.py`

**Modify**
- `packages/installer/src/editpyskills_installer/models.py`
- `packages/installer/src/editpyskills_installer/manifest.py`
- `packages/installer/src/editpyskills_installer/assets.py`
- `packages/installer/src/editpyskills_installer/install_flow.py`
- `packages/installer/src/editpyskills_installer/uninstall_flow.py`
- `packages/installer/src/editpyskills_installer/doctor.py`
- `packages/installer/src/editpyskills_installer/cli.py`
- `packages/installer/src/editpyskills_installer/paths.py`
- `packages/installer/tests/fixture_builder.py`
- `packages/installer/tests/test_install_flow.py`
- `packages/installer/tests/test_uninstall_flow.py`
- `packages/installer/tests/test_doctor.py`
- `packages/installer/tests/test_cli.py`
- `packages/plugin/claude-code/manifest.json`
- `skills/python-safe-editing/SKILL.md`
- `skills/host-routing/SKILL.md`
- `README.md`
- `DESIGN.md`
- `CLAUDE.md`
- `docs/plans/2026-03-19-plugin-plan.md`
- `docs/compatibility/claude-code.md`

**Responsibilities**
- `editpyskills_installer/claude_code.py`: verified Claude user-root paths, hook-group builders, safe settings merge/remove helpers.
- `editpyskills/hosts/claude_code_hooks.py`: source-of-truth hook runtime logic for `UserPromptSubmit` and `PreToolUse`.
- `packages/plugin/claude-code/runtime/claude_code_hooks.py`: installer-managed runtime copy consumed by launcher scripts from the managed install tree.
- `packages/plugin/claude-code/hooks/*.py`: thin launcher scripts copied into the managed install root; they locate sibling runtime files inside the same managed tree and dispatch into the shared hook runtime without depending on the original repo checkout.
- installer `models.py` / `manifest.py`: support multiple managed roots and host-managed targets without allowing arbitrary outside-root writes, while keeping backward-compatible loading for existing manifest v1 installs.
- installer flows/tests/docs: install, doctor, uninstall, CLI, and docs must all reflect explicit test-root validation of Claude user-scope wiring only.

## Chunk 1: Verified Claude host contract

### Task 1: Add Claude Code path and settings helpers

**Files:**
- Create: `packages/installer/src/editpyskills_installer/claude_code.py`
- Test: `packages/installer/tests/test_claude_code.py`

- [ ] **Step 1: Write the failing tests**

```python
class ClaudeCodeInstallerHelpersTests(unittest.TestCase):
    def test_explicit_claude_user_root_wins_over_home_default(self):
        root = resolve_claude_user_root("/tmp/claude-home")
        self.assertEqual(root, Path("/tmp/claude-home"))

    def test_default_claude_paths_match_documented_user_scope_layout(self):
        root = Path("/tmp/claude-home")
        install_root = Path("/tmp/install-root")
        self.assertEqual(claude_settings_path(root), root / "settings.json")
        self.assertEqual(claude_skill_dir(root, "python-safe-editing"), root / "skills/python-safe-editing")
        self.assertEqual(claude_hooks_dir(install_root), install_root / "assets/packages/plugin/claude-code/hooks")

    def test_hook_group_builders_emit_documented_command_shapes(self):
        user_prompt_group = build_user_prompt_submit_group("/managed/user_prompt_submit.py")
        pre_tool_group = build_pre_tool_use_group("/managed/pre_tool_use.py")
        self.assertEqual(user_prompt_group, {"hooks": [{"type": "command", "command": "/managed/user_prompt_submit.py"}]})
        self.assertEqual(pre_tool_group, {"matcher": "Edit|Write", "hooks": [{"type": "command", "command": "/managed/pre_tool_use.py"}]})

    def test_settings_merge_adds_only_managed_hook_groups(self):
        existing = {"theme": "dark", "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "keep.sh"}]}]}}
        merged = merge_managed_hooks(existing, user_prompt_command="/managed/user_prompt_submit.py", pre_tool_command="/managed/pre_tool_use.py")
        self.assertEqual(merged["theme"], "dark")
        self.assertTrue(any(group.get("matcher") == "Edit|Write" for group in merged["hooks"]["PreToolUse"]))
        self.assertTrue(any(hook.get("command") == "/managed/user_prompt_submit.py" for group in merged["hooks"]["UserPromptSubmit"] for hook in group["hooks"]))

    def test_settings_merge_is_idempotent_and_preserves_unrelated_groups(self):
        existing = {
            "hooks": {
                "PreToolUse": [
                    {"matcher": "Bash", "hooks": [{"type": "command", "command": "keep.sh"}]},
                    {"matcher": "Edit|Write", "hooks": [{"type": "command", "command": "/managed/pre_tool_use.py"}]},
                ]
            }
        }
        merged = merge_managed_hooks(existing, user_prompt_command="/managed/user_prompt_submit.py", pre_tool_command="/managed/pre_tool_use.py")
        merged_again = merge_managed_hooks(merged, user_prompt_command="/managed/user_prompt_submit.py", pre_tool_command="/managed/pre_tool_use.py")
        self.assertEqual(merged, merged_again)
        self.assertTrue(any(group.get("matcher") == "Bash" for group in merged_again["hooks"]["PreToolUse"]))

    def test_remove_managed_hooks_removes_only_matching_command_groups(self):
        existing = {
            "theme": "dark",
            "hooks": {
                "UserPromptSubmit": [{"hooks": [{"type": "command", "command": "/managed/user_prompt_submit.py"}]}],
                "PreToolUse": [
                    {"matcher": "Edit|Write", "hooks": [{"type": "command", "command": "/managed/pre_tool_use.py"}]},
                    {"matcher": "Bash", "hooks": [{"type": "command", "command": "keep.sh"}]},
                ],
            },
        }
        cleaned = remove_managed_hooks(existing, user_prompt_command="/managed/user_prompt_submit.py", pre_tool_command="/managed/pre_tool_use.py")
        self.assertEqual(cleaned["theme"], "dark")
        self.assertEqual(cleaned["hooks"]["PreToolUse"], [{"matcher": "Bash", "hooks": [{"type": "command", "command": "keep.sh"}]}])
        self.assertFalse(cleaned["hooks"].get("UserPromptSubmit"))
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_claude_code.py" -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'editpyskills_installer.claude_code'`

- [ ] **Step 3: Write the minimal implementation**

```python
def resolve_claude_user_root(explicit_root: str | None) -> Path:
    return Path(explicit_root) if explicit_root else Path.home() / ".claude"

def claude_settings_path(root: Path) -> Path:
    return root / "settings.json"

def claude_skill_dir(root: Path, skill_name: str) -> Path:
    return root / "skills" / skill_name
```

Also implement exact helpers:
- `claude_hooks_dir(install_root: Path) -> Path`
- `build_user_prompt_submit_group(command: str) -> dict[str, object]`
- `build_pre_tool_use_group(command: str) -> dict[str, object]` with matcher `"Edit|Write"`
- `merge_managed_hooks(...) -> dict[str, object]`
- `remove_managed_hooks(...) -> dict[str, object]`

Rules:
- preserve unrelated settings keys and unrelated hook groups
- add only exact managed groups if absent
- identify managed groups by exact command path, not undocumented marker keys
- never claim a universal deep-merge for unrelated settings

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_claude_code.py" -v`
Expected: PASS for helper and merge/remove tests

- [ ] **Step 5: Commit checkpoint**

Run: `git rev-parse --is-inside-work-tree && git add "packages/installer/src/editpyskills_installer/claude_code.py" "packages/installer/tests/test_claude_code.py" && git commit -m "feat: add claude code installer helpers"`
Expected: if git is initialized, commit succeeds; otherwise skip.

### Task 2: Add shared Claude hook runtime and launcher assets

**Files:**
- Create: `packages/core/src/editpyskills/hosts/__init__.py`
- Create: `packages/core/src/editpyskills/hosts/claude_code_hooks.py`
- Create: `packages/core/tests/test_claude_code_hooks.py`
- Create: `packages/plugin/claude-code/hooks/_bootstrap.py`
- Create: `packages/plugin/claude-code/hooks/user_prompt_submit.py`
- Create: `packages/plugin/claude-code/hooks/pre_tool_use.py`
- Create: `packages/plugin/claude-code/runtime/__init__.py`
- Create: `packages/plugin/claude-code/runtime/claude_code_hooks.py`

- [ ] **Step 1: Write the failing tests**

```python
class ClaudeCodeHookRuntimeTests(unittest.TestCase):
    def test_user_prompt_submit_returns_additional_context_for_structural_python_prompt(self):
        payload = {"hook_event_name": "UserPromptSubmit", "cwd": "/repo", "prompt": "Refactor src/app.py into helper classes"}
        result = handle_user_prompt_submit(payload)
        self.assertEqual(result["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")
        self.assertIn("python-safe-editing", result["hookSpecificOutput"]["additionalContext"])

    def test_user_prompt_submit_returns_none_for_non_python_prompt(self):
        payload = {"hook_event_name": "UserPromptSubmit", "cwd": "/repo", "prompt": "Summarize the release notes"}
        self.assertIsNone(handle_user_prompt_submit(payload))

    def test_pre_tool_use_allows_small_python_edit(self):
        payload = {"hook_event_name": "PreToolUse", "tool_name": "Edit", "tool_input": {"file_path": "/repo/app.py", "old_string": "typo", "new_string": "type", "replace_all": False}}
        result = handle_pre_tool_use(payload)
        self.assertEqual(result["hookSpecificOutput"]["permissionDecision"], "allow")

    def test_pre_tool_use_asks_before_structural_python_write(self):
        payload = {"hook_event_name": "PreToolUse", "tool_name": "Write", "tool_input": {"file_path": "/repo/app.py", "content": "\n".join(["def a(): pass"] * 80)}}
        result = handle_pre_tool_use(payload)
        self.assertEqual(result["hookSpecificOutput"]["hookEventName"], "PreToolUse")
        self.assertEqual(result["hookSpecificOutput"]["permissionDecision"], "ask")

    def test_pre_tool_use_returns_none_for_non_python_target(self):
        payload = {"hook_event_name": "PreToolUse", "tool_name": "Write", "tool_input": {"file_path": "/repo/README.md", "content": "docs"}}
        self.assertIsNone(handle_pre_tool_use(payload))

    def test_main_dispatch_reads_stdin_and_emits_json(self):
        payload = {"hook_event_name": "UserPromptSubmit", "cwd": "/repo", "prompt": "Rewrite src/app.py"}
        stdout = invoke_hook_main(payload)
        parsed = json.loads(stdout)
        self.assertEqual(parsed["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")

    def test_launcher_smoke_test_runs_without_source_root_checkout(self):
        stdout = invoke_launcher_from_managed_tree(
            script_name="user_prompt_submit.py",
            payload={"hook_event_name": "UserPromptSubmit", "cwd": "/repo", "prompt": "Refactor src/app.py"},
        )
        parsed = json.loads(stdout)
        self.assertEqual(parsed["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_claude_code_hooks.py" -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'editpyskills.hosts'`

- [ ] **Step 3: Write the minimal implementation**

```python
def handle_user_prompt_submit(payload: dict[str, object]) -> dict[str, object] | None:
    prompt = str(payload.get("prompt", ""))
    lowered = prompt.lower()
    if ".py" in prompt and any(word in lowered for word in ("refactor", "rewrite", "restructure", "replace symbol")):
        return {
            "hookSpecificOutput": {
                "hookEventName": "UserPromptSubmit",
                "additionalContext": "Complex Python edits should prefer the installer-managed python-safe-editing workflow."
            }
        }
    return None
```

Also implement:
- `handle_pre_tool_use(payload)` returning only documented `permissionDecision`, `permissionDecisionReason`, and optional `additionalContext`
- `main(argv)` that reads stdin JSON and dispatches by exact event name
- copy the runtime module from `packages/core/src/editpyskills/hosts/claude_code_hooks.py` into `packages/plugin/claude-code/runtime/claude_code_hooks.py` as an installer-managed artifact during this milestone, so launchers can import from the managed tree
- launcher bootstrap that imports the shared hook runtime from files copied under the same managed install tree, not from `source_root`
- a runtime smoke test that executes `packages/plugin/claude-code/hooks/user_prompt_submit.py` with sample stdin and asserts valid JSON output without requiring the original repo checkout

Rules:
- emit only documented `UserPromptSubmit` and `PreToolUse` JSON shapes
- do not invent `MultiEdit` or undocumented hook fields
- keep `UserPromptSubmit` narrow: attach additional context only for structural Python requests, not every prompt that merely mentions `.py`
- keep `PreToolUse` conservative: allow small non-structural Python edits, `ask` for large `Write` or structural `Edit` activity, leave non-Python files untouched

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_claude_code_hooks.py" -v`
Expected: PASS for hook runtime tests

- [ ] **Step 5: Commit checkpoint**

Run: `git rev-parse --is-inside-work-tree && git add "packages/core/src/editpyskills/hosts/__init__.py" "packages/core/src/editpyskills/hosts/claude_code_hooks.py" "packages/core/tests/test_claude_code_hooks.py" "packages/plugin/claude-code/hooks/_bootstrap.py" "packages/plugin/claude-code/hooks/user_prompt_submit.py" "packages/plugin/claude-code/hooks/pre_tool_use.py" "packages/plugin/claude-code/runtime/__init__.py" "packages/plugin/claude-code/runtime/claude_code_hooks.py" && git commit -m "feat: add claude code hook runtime"`
Expected: if git is initialized, commit succeeds; otherwise skip.

## Chunk 2: Installer-managed Claude wiring

### Task 3: Extend manifest contracts for managed Claude roots

**Files:**
- Modify: `packages/installer/src/editpyskills_installer/models.py`
- Modify: `packages/installer/src/editpyskills_installer/manifest.py`
- Modify: `packages/installer/src/editpyskills_installer/paths.py`
- Modify: `packages/installer/tests/test_manifest.py`
- Modify: `packages/installer/tests/test_paths.py`

- [ ] **Step 1: Write the failing tests**

```python
def test_manifest_round_trip_preserves_managed_roots_and_asset_root_kind(self):
    manifest = InstallManifest(..., managed_roots={"install-root": "/tmp/install", "claude-user": "/tmp/claude"}, assets=(InstalledAsset(..., root="claude-user"),))
    write_manifest(path, manifest)
    loaded = load_manifest(path)
    self.assertEqual(loaded.managed_roots["claude-user"], "/tmp/claude")
    self.assertEqual(loaded.assets[0].root, "claude-user")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_manifest.py" -v`
Expected: FAIL because `InstalledAsset.root` and `InstallManifest.managed_roots` do not exist

- [ ] **Step 3: Write the minimal implementation**

```python
@dataclass(slots=True)
class InstalledAsset:
    source: str
    target: str
    kind: str
    host: str | None = None
    root: str = "install-root"

@dataclass(slots=True)
class InstallManifest:
    ...
    managed_roots: dict[str, str] = field(default_factory=dict)
```

Update manifest validation and target resolution so:
- every `InstalledAsset.root` must exist in `managed_roots`
- installer-managed file targets remain relative paths only
- manifest v1 remains backward-compatible by defaulting missing `managed_roots` to `{"install-root": manifest.install_root}` and missing asset `root` to `"install-root"`
- keep `MANIFEST_VERSION = 1` for this milestone; extend the schema compatibly instead of introducing a breaking migration
- install, doctor, and uninstall must all resolve `install-root` and `claude-user`, and must reject traversal outside the mapped root

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_manifest.py" -v && PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_paths.py" -v`
Expected: PASS for manifest + path resolution tests

- [ ] **Step 5: Commit checkpoint**

Run: `git rev-parse --is-inside-work-tree && git add "packages/installer/src/editpyskills_installer/models.py" "packages/installer/src/editpyskills_installer/manifest.py" "packages/installer/src/editpyskills_installer/paths.py" "packages/installer/tests/test_manifest.py" "packages/installer/tests/test_paths.py" && git commit -m "feat: add managed claude root manifest support"`
Expected: if git is initialized, commit succeeds; otherwise skip.

### Task 4: Install, doctor, and uninstall Claude Code wiring safely

**Files:**
- Modify: `packages/installer/src/editpyskills_installer/assets.py`
- Modify: `packages/installer/src/editpyskills_installer/install_flow.py`
- Modify: `packages/installer/src/editpyskills_installer/uninstall_flow.py`
- Modify: `packages/installer/src/editpyskills_installer/doctor.py`
- Modify: `packages/installer/src/editpyskills_installer/cli.py`
- Modify: `packages/installer/tests/fixture_builder.py`
- Modify: `packages/installer/tests/test_install_flow.py`
- Modify: `packages/installer/tests/test_uninstall_flow.py`
- Modify: `packages/installer/tests/test_doctor.py`
- Modify: `packages/installer/tests/test_cli.py`
- Modify: `packages/plugin/claude-code/manifest.json`
- Modify: `packages/plugin/claude-code/runtime/__init__.py`
- Modify: `packages/plugin/claude-code/runtime/claude_code_hooks.py`
- Modify: `skills/python-safe-editing/SKILL.md`
- Modify: `skills/host-routing/SKILL.md`

- [ ] **Step 1: Write the failing tests**

```python
class ClaudeCodeWiringFlowTests(unittest.TestCase):
    def test_install_with_explicit_claude_user_root_merges_settings_and_installs_skills(self):
        result = install_repo_assets(repo_root=repo_root, install_root=install_root, claude_user_root=claude_root)
        self.assertTrue((claude_root / "settings.json").exists())
        self.assertTrue((claude_root / "skills/python-safe-editing/SKILL.md").exists())
        self.assertTrue(any(asset.root == "claude-user" for asset in result.installed_assets))

    def test_doctor_warns_when_runtime_missing_but_launchers_exist(self):
        install_repo_assets(repo_root=repo_root, install_root=install_root, claude_user_root=claude_root)
        self.assertTrue((install_root / "assets/packages/plugin/claude-code/hooks/user_prompt_submit.py").exists())
        (install_root / "assets/packages/plugin/claude-code/runtime/claude_code_hooks.py").unlink()
        report = run_doctor(install_root=install_root, claude_user_root=claude_root)
        self.assertNotEqual(report.status, "ok")
        self.assertTrue(any(check.name == "claude-hook-runtime-present" and check.status == "warn" for check in report.checks))

    def test_uninstall_removes_only_managed_hook_groups_and_skills(self):
        (claude_root / "settings.json").write_text('{"theme":"dark"}', encoding="utf-8")
        install_repo_assets(...)
        uninstall_repo_assets(install_root=install_root)
        self.assertEqual(json.loads((claude_root / "settings.json").read_text(encoding="utf-8")), {"theme": "dark"})
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_install_flow.py" -v && PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_uninstall_flow.py" -v && PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_doctor.py" -v`
Expected: FAIL because install, uninstall, and doctor do not yet support `claude_user_root` wiring or managed Claude runtime health checks

- [ ] **Step 3: Write the minimal implementation**

Implement these exact changes:
- extend `collect_repo_assets()` to include `packages/plugin/claude-code/hooks/_bootstrap.py`, `user_prompt_submit.py`, `pre_tool_use.py`, `packages/plugin/claude-code/runtime/__init__.py`, and `packages/plugin/claude-code/runtime/claude_code_hooks.py` under `root="install-root"`
- during install, copy launcher assets under `assets/packages/plugin/claude-code/hooks/` and runtime assets under `assets/packages/plugin/claude-code/runtime/`
- add an explicit root-aware destination resolver so install flow maps each asset to the correct managed root before copying
- make overwrite ownership root-aware by tracking ownership as `(root, target)` rather than `target` alone
- copy `skills/python-safe-editing/SKILL.md` and `skills/host-routing/SKILL.md` into `root="claude-user"` targets under `skills/<name>/SKILL.md`
- merge managed `UserPromptSubmit` and `PreToolUse` hook groups into `claude_user_root/settings.json`
- add CLI flag `--claude-user-root` to `install`, `doctor`, and `uninstall`
- doctor must report distinct checks for `claude-settings-hooked`, `claude-skills-present`, `claude-hook-launchers-present`, and `claude-hook-runtime-present` so missing managed runtime files cannot be reported as fully healthy wiring
- uninstall must remove only installer-managed hook groups plus installer-managed Claude skill files, leaving unrelated settings keys and unrelated skill directories intact

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_install_flow.py" -v && PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_uninstall_flow.py" -v && PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_doctor.py" -v && PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_cli.py" -v`
Expected: PASS for install/uninstall/doctor/CLI Claude wiring cases

- [ ] **Step 5: Commit checkpoint**

Run: `git rev-parse --is-inside-work-tree && git add "packages/installer/src/editpyskills_installer/assets.py" "packages/installer/src/editpyskills_installer/install_flow.py" "packages/installer/src/editpyskills_installer/uninstall_flow.py" "packages/installer/src/editpyskills_installer/doctor.py" "packages/installer/src/editpyskills_installer/cli.py" "packages/installer/tests/fixture_builder.py" "packages/installer/tests/test_install_flow.py" "packages/installer/tests/test_uninstall_flow.py" "packages/installer/tests/test_doctor.py" "packages/installer/tests/test_cli.py" "packages/plugin/claude-code/manifest.json" "packages/plugin/claude-code/runtime/__init__.py" "packages/plugin/claude-code/runtime/claude_code_hooks.py" "skills/python-safe-editing/SKILL.md" "skills/host-routing/SKILL.md" && git commit -m "feat: wire verified claude code host surfaces"`
Expected: if git is initialized, commit succeeds; otherwise skip.

## Chunk 3: Docs and milestone verification

### Task 5: Sync docs and run milestone verification

**Files:**
- Modify: `README.md`
- Modify: `DESIGN.md`
- Modify: `CLAUDE.md`
- Modify: `docs/plans/2026-03-19-plugin-plan.md`
- Modify: `docs/compatibility/claude-code.md`

- [ ] **Step 1: Update docs to explicit test-root verified wording only**

Document only verified facts from this milestone:
- installer now supports explicit `--claude-user-root` for safe test verification against the documented Claude user-scope layout
- the milestone validates managed `settings.json` hook groups for `UserPromptSubmit` and `PreToolUse` in explicit temp Claude roots
- the milestone validates installer-managed Claude skill files under `skills/<skill-name>/SKILL.md` in explicit temp Claude roots
- docs must keep real host-global rollout claims conservative and must not imply managed policy, registry, or native plugin installation was verified
- OpenCode remains metadata-only-unverified

- [ ] **Step 2: Run the full automated suites**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_*.py" -v && PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_*.py" -v`
Expected: PASS

- [ ] **Step 3: Run Claude wiring smoke flow in explicit temp roots**

Run:
```bash
python "scripts/install/install.py" install --repo-root "<repo-root>" --install-root "<temp-install-root>" --claude-user-root "<temp-claude-root>" --json
python "scripts/doctor/doctor.py" doctor --install-root "<temp-install-root>" --claude-user-root "<temp-claude-root>" --json
python "scripts/uninstall/uninstall.py" uninstall --install-root "<temp-install-root>" --claude-user-root "<temp-claude-root>" --json
python "scripts/doctor/doctor.py" doctor --install-root "<temp-install-root>" --claude-user-root "<temp-claude-root>" --json
```
Before install, seed `<temp-claude-root>/settings.json` with an unrelated key such as `{"theme":"dark"}` and create an unrelated skill directory such as `<temp-claude-root>/skills/custom-skill/SKILL.md`.
Expected:
- install/first doctor/uninstall all exit `0`
- first doctor reports `ok`
- post-uninstall doctor reports `warn` because managed wiring was removed
- `<temp-claude-root>/settings.json` still contains the unrelated `theme` key
- `<temp-claude-root>/skills/custom-skill/SKILL.md` still exists

- [ ] **Step 4: Run repository verification gates**

Run: `@verify-change` when the skill is available in the active session; otherwise skip this step.
Expected: doc sync and host-wiring file set are detected correctly.

Run: `@verify-quality` when the skill is available in the active session; otherwise skip this step.
Expected: no blocking complexity or duplication regressions.

- [ ] **Step 5: Commit checkpoint**

Run: `git rev-parse --is-inside-work-tree && git add "README.md" "DESIGN.md" "CLAUDE.md" "docs/plans/2026-03-19-plugin-plan.md" "docs/compatibility/claude-code.md" "docs/superpowers/plans/2026-03-20-claude-code-verified-host-wiring.md" && git commit -m "docs: record verified claude code wiring milestone"`
Expected: if git is initialized, commit succeeds; otherwise skip.

## Final verification

- Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_*.py" -v`
- Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_*.py" -v`
- Re-run the explicit temp-root smoke flow with the same seeded unrelated `settings.json` key and unrelated custom skill described in Task 5 Step 3, then verify again that install returns `0`, the first doctor reports `ok`, uninstall returns `0`, the second doctor reports `warn`, the unrelated `theme` key remains in `<temp-claude-root>/settings.json`, and `<temp-claude-root>/skills/custom-skill/SKILL.md` still exists.
- Read `docs/compatibility/claude-code.md`, `README.md`, `DESIGN.md`, and `CLAUDE.md`; if any sentence still overclaims plugin loading, managed settings, registry usage, or undocumented hook behavior, fix it in the same session.

## Execution notes

- Use `@superpowers:test-driven-development` for Tasks 1-4.
- Use `@python-safe-editing` when editing existing Python files with nested JSON/dict structures or brittle indentation.
- Use `@superpowers:requesting-code-review` after Chunk 2 and again after final verification.
- Use `@superpowers:verification-before-completion` before claiming the milestone is done.
- Do not claim native Claude plugin installation or managed OS policy wiring in this milestone.
- Do not change OpenCode behavior in this plan.
