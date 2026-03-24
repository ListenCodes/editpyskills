# Project Completion Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Finish the remaining `editpyskills` baseline by adding an installer-owned OpenCode scaffold for explicit temp-root workflows, then add local eval and release scripts without claiming verified host-global support.

**Architecture:** Track 1 extends installer, adapter, and docs for OpenCode with claim-gated state reporting. Track 2 adds stdlib-only eval and artifact scripts; no `python -m build`, registry, or marketplace claim is part of this baseline. This working copy is not currently a git repository, so tasks use verification checkpoints instead of commit steps.

**Tech Stack:** Python stdlib (`argparse`, `dataclasses`, `json`, `pathlib`, `shutil`, `tempfile`, `unittest`, `zipfile`, `subprocess`), Node.js (`child_process`, `fs`, `path`, `process`)

---

## File map

**Create**
- `packages/installer/src/editpyskills_installer/opencode.py`
- `packages/installer/tests/test_opencode.py`
- `packages/plugin/opencode/scaffold/launcher.py`
- `packages/plugin/opencode/scaffold/runtime/__init__.py`
- `packages/plugin/opencode/scaffold/runtime/opencode_scaffold.py`
- `packages/plugin/opencode/templates/README.txt`
- `evals/routing/opencode-routing-cases.json`
- `evals/skills/opencode-skill-cases.json`
- `scripts/release/run_evals.py`
- `scripts/release/build_release.py`
- `scripts/release/build_release.mjs`
- `packages/installer/tests/test_eval_runner.py`

**Modify**
- `packages/core/src/editpyskills/adapters/opencode.py`
- `packages/core/tests/test_adapters.py`
- `packages/installer/src/editpyskills_installer/assets.py`
- `packages/installer/src/editpyskills_installer/models.py`
- `packages/installer/src/editpyskills_installer/manifest.py`
- `packages/installer/src/editpyskills_installer/paths.py`
- `packages/installer/src/editpyskills_installer/install_flow.py`
- `packages/installer/src/editpyskills_installer/uninstall_flow.py`
- `packages/installer/src/editpyskills_installer/doctor.py`
- `packages/installer/src/editpyskills_installer/cli.py`
- `packages/installer/tests/fixture_builder.py`
- `packages/installer/tests/test_manifest.py`
- `packages/installer/tests/test_install_flow.py`
- `packages/installer/tests/test_uninstall_flow.py`
- `packages/installer/tests/test_doctor.py`
- `packages/installer/tests/test_cli.py`
- `packages/plugin/opencode/manifest.json`
- `README.md`
- `DESIGN.md`
- `docs/compatibility/opencode.md`
- `docs/plans/2026-03-19-plugin-plan.md`

## Chunk 1: OpenCode installer scaffold

### Task 1: Add OpenCode helper module

**Files:**
- Create: `packages/installer/src/editpyskills_installer/opencode.py`
- Create: `packages/installer/tests/test_opencode.py`
- Modify: `packages/installer/tests/fixture_builder.py`

- [ ] **Step 1: Write the failing test**

```python
class OpenCodeInstallerHelpersTests(unittest.TestCase):
    def test_explicit_opencode_user_root_wins(self):
        self.assertEqual(resolve_opencode_user_root("/tmp/opencode"), Path("/tmp/opencode"))

    def test_managed_settings_groups_round_trip(self):
        settings = merge_managed_opencode_settings({}, command="python launcher.py")
        cleaned = remove_managed_opencode_settings(settings, command="python launcher.py")
        self.assertEqual(cleaned, {})
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_opencode.py" -v`

- [ ] **Step 3: Write minimal implementation**

Implement `resolve_opencode_user_root`, `opencode_settings_path`, `opencode_scaffold_dir`, `merge_managed_opencode_settings`, and `remove_managed_opencode_settings`. Update `fixture_builder.py` so repo fixtures can include the new OpenCode scaffold assets.

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_opencode.py" -v`

- [ ] **Step 5: Checkpoint**

Re-read only the files above and confirm the helper API stays limited to explicit temp-root support.

### Task 2: Extend asset inventory and manifest claim-state contract

**Files:**
- Create: `packages/plugin/opencode/scaffold/launcher.py`
- Create: `packages/plugin/opencode/scaffold/runtime/__init__.py`
- Create: `packages/plugin/opencode/scaffold/runtime/opencode_scaffold.py`
- Create: `packages/plugin/opencode/templates/README.txt`
- Modify: `packages/plugin/opencode/manifest.json`
- Modify: `packages/installer/src/editpyskills_installer/assets.py`
- Modify: `packages/installer/src/editpyskills_installer/models.py`
- Modify: `packages/installer/src/editpyskills_installer/manifest.py`
- Modify: `packages/installer/tests/test_manifest.py`
- Modify: `packages/installer/tests/test_install_flow.py`

- [ ] **Step 1: Write the failing tests**

```python
def test_collect_repo_assets_includes_opencode_scaffold(self):
    targets = {(asset.host, asset.kind, asset.target) for asset in collect_repo_assets(repo_root)}
    self.assertIn(("opencode", "scaffold-launcher", "packages/plugin/opencode/scaffold/launcher.py"), targets)

def test_manifest_round_trip_preserves_host_integration_states(self):
    self.assertEqual(loaded.host_integration_states["opencode"], "assumed-partial")
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_install_flow.py" -v && PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_manifest.py" -v`

- [ ] **Step 3: Write minimal implementation**

Add the OpenCode scaffold assets to inventory. Extend models and manifest I/O with `host_integration_states`, `DoctorCheck.state`, and `DoctorResult.host_states` while keeping existing `ok/warn/fail` severity behavior intact.

- [ ] **Step 4: Run tests to verify they pass**

Run the same two commands from Step 2.

- [ ] **Step 5: Checkpoint**

Confirm the new OpenCode asset names say `scaffold`, not native host hooks/skills.

### Task 3: Wire OpenCode install, doctor, uninstall, and CLI support

**Files:**
- Modify: `packages/installer/src/editpyskills_installer/paths.py`
- Modify: `packages/installer/src/editpyskills_installer/install_flow.py`
- Modify: `packages/installer/src/editpyskills_installer/uninstall_flow.py`
- Modify: `packages/installer/src/editpyskills_installer/doctor.py`
- Modify: `packages/installer/src/editpyskills_installer/cli.py`
- Modify: `packages/installer/tests/test_install_flow.py`
- Modify: `packages/installer/tests/test_uninstall_flow.py`
- Modify: `packages/installer/tests/test_doctor.py`
- Modify: `packages/installer/tests/test_cli.py`

- [ ] **Step 1: Write the failing tests**

```python
def test_doctor_reports_opencode_host_state_without_claiming_verification(self):
    report = run_doctor(install_root=install_root, opencode_user_root=opencode_root)
    self.assertEqual(report.host_states["opencode"], "assumed-complete")
    self.assertTrue(any(check.name == "opencode-settings-managed" for check in report.checks))
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_doctor.py" -v`

- [ ] **Step 3: Write minimal implementation**

Add `--opencode-user-root` to CLI subcommands. Install scaffold files into the managed install root, manage OpenCode settings only when an explicit root is supplied, persist `host_integration_states`, emit neutral doctor checks (`opencode-settings-managed`, `opencode-scaffold-files-present`, `opencode-runtime-files-present`, `opencode-manifest-state-recorded`, `opencode-verification-evidence-recorded`), and uninstall only manifest-owned OpenCode files/settings groups.

- [ ] **Step 4: Run tests to verify they pass**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_install_flow.py" -v && PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_uninstall_flow.py" -v && PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_doctor.py" -v && PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_cli.py" -v`

- [ ] **Step 5: Checkpoint**

Confirm doctor text/JSON reports severity separately from OpenCode claim state.

## Chunk 2: OpenCode adapter and docs

### Task 4: Refine OpenCode adapter reasons

**Files:**
- Modify: `packages/core/src/editpyskills/adapters/opencode.py`
- Modify: `packages/core/tests/test_adapters.py`

- [ ] **Step 1: Write the failing test**

```python
def test_opencode_action_marks_assumed_scaffold_and_missing_host_verification(self):
    self.assertIn("integration-point-assumed", action.reasons)
    self.assertIn("host-verification-missing", action.reasons)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_adapters.py" -v`

- [ ] **Step 3: Write minimal implementation**

Keep the routing behavior unchanged, but replace the single OpenCode reason with explicit assumed/unverified reasons that match the new installer contract.

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_adapters.py" -v`

- [ ] **Step 5: Checkpoint**

Re-read the adapter and confirm no branch now implies verified host-global support.

## Chunk 3: Evals and local release baseline

### Task 5: Add eval corpora and runner

**Files:**
- Create: `evals/routing/opencode-routing-cases.json`
- Create: `evals/skills/opencode-skill-cases.json`
- Create: `scripts/release/run_evals.py`
- Create: `packages/installer/tests/test_eval_runner.py`

- [ ] **Step 1: Write the failing tests**

```python
class EvalRunnerTests(unittest.TestCase):
    def test_routing_suite_returns_json_summary(self): ...
    def test_skill_suite_returns_json_summary(self): ...
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_eval_runner.py" -v`

- [ ] **Step 3: Write minimal implementation**

Create routing cases for direct-edit/helper-module/skill-handoff and skill cases for complex Python edit guidance. Implement `run_evals.py` with `--suite routing|skills --json` and a shared JSON summary contract.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_eval_runner.py" -v`

- [ ] **Step 5: Checkpoint**

Run: `python "scripts/release/run_evals.py" --suite routing --json && python "scripts/release/run_evals.py" --suite skills --json`

### Task 6: Add stdlib-only release artifact scripts

**Files:**
- Create: `scripts/release/build_release.py`
- Create: `scripts/release/build_release.mjs`

- [ ] **Step 1: Write the failing smoke checks**

Run both commands first and confirm they fail because the files do not exist.

- [ ] **Step 2: Run smoke checks to verify they fail**

Run: `python "scripts/release/build_release.py" --help && node "scripts/release/build_release.mjs" --help`

- [ ] **Step 3: Write minimal implementation**

Implement a Python script that runs `run_evals.py`, creates a local zip artifact from curated repo paths with `zipfile`, and emits JSON. Implement a Node wrapper that delegates to the Python script.

- [ ] **Step 4: Run smoke checks to verify they pass**

Run: `python "scripts/release/build_release.py" --json && node "scripts/release/build_release.mjs" --json`

- [ ] **Step 5: Checkpoint**

Confirm the script only creates local artifacts and does not imply publication.

## Chunk 4: Final docs and verification

### Task 7: Sync docs and run full verification

**Files:**
- Modify: `README.md`
- Modify: `DESIGN.md`
- Modify: `docs/compatibility/opencode.md`
- Modify: `docs/plans/2026-03-19-plugin-plan.md`

- [ ] **Step 1: Update docs to exact verified/assumed wording**

Document only verified facts: Claude Code remains explicit temp-root verified, OpenCode now has an installer-owned assumed scaffold for explicit temp roots, and eval/release scripts are local repo workflows only.

- [ ] **Step 2: Run full automated suites**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_*.py" -v && PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_*.py" -v`

- [ ] **Step 3: Run eval and release flows**

Run: `python "scripts/release/run_evals.py" --suite routing --json && python "scripts/release/run_evals.py" --suite skills --json && python "scripts/release/build_release.py" --json && node "scripts/release/build_release.mjs" --json`

- [ ] **Step 4: Run repository verification gates**

Run: `node ~/.claude/skills/run_skill.js verify-change && node ~/.claude/skills/run_skill.js verify-quality`

- [ ] **Step 5: Final checkpoint**

Re-read `README.md`, `DESIGN.md`, and `docs/compatibility/opencode.md`; if any line overclaims verified OpenCode behavior, fix it in the same session.

## Final verification

- `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_*.py" -v`
- `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_*.py" -v`
- `python "scripts/release/run_evals.py" --suite routing --json`
- `python "scripts/release/run_evals.py" --suite skills --json`
- `python "scripts/release/build_release.py" --json`
- `node "scripts/release/build_release.mjs" --json`
- `node ~/.claude/skills/run_skill.js verify-change`
- `node ~/.claude/skills/run_skill.js verify-quality`

## Execution notes

- Use `@superpowers:test-driven-development` for Tasks 1-6.
- Use `@python-safe-editing` if Python file edits become brittle.
- Use `@superpowers:requesting-code-review` after Task 4 and after Task 7.
- Use `@superpowers:verification-before-completion` before claiming completion.
- Do not claim real OpenCode host-global verification in this plan.
- Do not add registry, marketplace, or external build-tool publication steps.
