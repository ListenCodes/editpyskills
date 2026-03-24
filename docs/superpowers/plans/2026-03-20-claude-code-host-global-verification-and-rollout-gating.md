# Claude Code Host-Global Verification and Rollout Gating Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Separate explicit Claude temp-root verification from automated default-home-path regression coverage, then promote Claude Code host-global claims only after installed-launcher smoke returns valid hook JSON and a dedicated real default-home verification pass is recorded.

**Architecture:** Keep the current repo-managed Claude assets, hook launchers, and runtime layout unchanged. Add a small Claude root-scope model in the installer so `install` records a conservative host state, `doctor` derives a stronger host-global state only after installed launchers return valid `UserPromptSubmit` / `PreToolUse` JSON for sample payloads, and `CLI/docs` report that distinction without mutating unrelated settings or widening claims. Use fake-home automation to prevent default-home regressions, but treat docs claim promotion as gated on re-running the same flow against a real default-home Claude directory on a dedicated local test account. OpenCode remains unchanged.

**Tech Stack:** Python stdlib (`json`, `pathlib`, `subprocess`, `unittest`, `unittest.mock`), existing Node thin wrappers, Markdown/JSON docs

---

## File map

**Modify**
- `packages/installer/src/editpyskills_installer/claude_code.py`
- `packages/installer/src/editpyskills_installer/install_flow.py`
- `packages/installer/src/editpyskills_installer/doctor.py`
- `packages/installer/src/editpyskills_installer/cli.py`
- `packages/installer/tests/fixture_builder.py`
- `packages/installer/tests/test_claude_code.py`
- `packages/installer/tests/test_install_flow.py`
- `packages/installer/tests/test_doctor.py`
- `packages/installer/tests/test_uninstall_flow.py`
- `packages/installer/tests/test_cli.py`
- `README.md`
- `DESIGN.md`
- `CLAUDE.md`
- `docs/plans/2026-03-19-plugin-plan.md`
- `docs/compatibility/claude-code.md`

**Modify if preservation tests prove a gap**
- `packages/installer/src/editpyskills_installer/uninstall_flow.py`

**Execute/verify only**
- `scripts/install/install.py`
- `scripts/doctor/doctor.py`
- `scripts/uninstall/uninstall.py`

**Responsibilities**
- `claude_code.py`: classify Claude root scope and provide conservative Claude host-state helpers.
- `install_flow.py`: stop hard-coding Claude as fully verified; record explicit-root vs host-global-candidate state.
- `doctor.py`: add rollout-gating checks, launcher smoke execution with parsed JSON assertions, and derived Claude host-state output.
- `uninstall_flow.py`: keep the current safe default-home behavior and touch it only if preservation tests prove a gap.
- `cli.py`: expose the derived Claude host state cleanly in JSON/text output.
- installer tests: prove explicit-root remains conservative, fake-home default-path automation stays separate from real default-home verification, and uninstall preserves unrelated settings/skills.
- wrapper scripts: black-box verification surface for no-flag default-home behavior; source changes are only in scope if subprocess tests expose an env propagation bug.
- docs: promote claims only after automated fake-home coverage and dedicated real-default-home verification commands pass; keep registry/native-plugin claims out of scope.

## Chunk 1: Conservative Claude rollout state

### Task 1: Add Claude root-scope and host-state helpers

**Files:**
- Modify: `packages/installer/src/editpyskills_installer/claude_code.py`
- Test: `packages/installer/tests/test_claude_code.py`

- [ ] **Step 1: Write the failing tests**

```python
class ClaudeCodeScopeTests(unittest.TestCase):
    def test_claude_root_scope_is_explicit_for_non_default_root(self):
        self.assertEqual(claude_root_scope(Path("/tmp/custom-claude")), "explicit-root")

    def test_claude_root_scope_is_default_home_for_home_dot_claude(self):
        with mock.patch("editpyskills_installer.claude_code.Path.home", return_value=Path("/tmp/home")):
            self.assertEqual(claude_root_scope(Path("/tmp/home/.claude")), "default-home")

    def test_claude_install_state_stays_conservative(self):
        self.assertEqual(claude_host_state_for_scope("explicit-root"), "verified-explicit-root")
        self.assertEqual(claude_host_state_for_scope("default-home"), "host-global-candidate")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_claude_code.py" -v`
Expected: FAIL because the new Claude scope/state helpers do not exist.

- [ ] **Step 3: Write the minimal implementation**

```python
def claude_root_scope(root: Path) -> str:
    default_root = Path.home() / ".claude"
    return "default-home" if root == default_root else "explicit-root"


def claude_host_state_for_scope(scope: str) -> str:
    return "host-global-candidate" if scope == "default-home" else "verified-explicit-root"
```

Rules:
- keep `resolve_claude_user_root()` unchanged as the path resolver
- treat only the real default `Path.home() / ".claude"` as host-global candidate
- do not reintroduce `verified-complete` for Claude in helper logic

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_claude_code.py" -v`
Expected: PASS for Claude scope/state tests.

- [ ] **Step 5: Commit**

```bash
git add packages/installer/src/editpyskills_installer/claude_code.py packages/installer/tests/test_claude_code.py
git commit -m "feat: add claude rollout scope helpers"
```

### Task 2: Gate install and doctor Claude host-state promotion

**Files:**
- Modify: `packages/installer/src/editpyskills_installer/install_flow.py`
- Modify: `packages/installer/src/editpyskills_installer/doctor.py`
- Modify: `packages/installer/src/editpyskills_installer/cli.py`
- Test: `packages/installer/tests/test_install_flow.py`
- Test: `packages/installer/tests/test_doctor.py`
- Test: `packages/installer/tests/test_cli.py`

- [ ] **Step 1: Write the failing tests**

```python
def test_install_records_verified_explicit_root_for_non_default_claude_root(self):
    result = install_repo_assets(repo_root=repo_root, install_root=install_root, claude_user_root=claude_root)
    self.assertEqual(result.host_integration_states["claude-code"], "verified-explicit-root")


def test_install_records_host_global_candidate_for_default_home_root(self):
    with mock.patch("editpyskills_installer.claude_code.Path.home", return_value=fake_home):
        result = install_repo_assets(repo_root=repo_root, install_root=install_root)
    self.assertEqual(result.host_integration_states["claude-code"], "host-global-candidate")


def test_doctor_promotes_default_home_candidate_only_after_launcher_smoke(self):
    with mock.patch("editpyskills_installer.claude_code.Path.home", return_value=fake_home):
        install_repo_assets(repo_root=repo_root, install_root=install_root)
        report = run_doctor(install_root=install_root)
    self.assertEqual(report.host_states["claude-code"], "verified-host-global")
    checks = {check.name: check for check in report.checks}
    self.assertEqual(checks["claude-host-global-rollout-gated"].status, "ok")


def test_doctor_keeps_candidate_state_when_launcher_smoke_fails(self):
    with mock.patch("editpyskills_installer.claude_code.Path.home", return_value=fake_home):
        install_repo_assets(repo_root=repo_root, install_root=install_root)
        (install_root / "assets/packages/plugin/claude-code/hooks/user_prompt_submit.py").unlink()
        report = run_doctor(install_root=install_root)
    self.assertEqual(report.host_states["claude-code"], "host-global-candidate")
```

Current expectations to replace first:
- `packages/installer/src/editpyskills_installer/install_flow.py:28-31` hard-codes Claude as `verified-complete`
- `packages/installer/tests/test_doctor.py:38-47` still asserts `verified-complete`
- `packages/installer/tests/test_cli.py:112-131` currently exercises doctor JSON output but has no explicit Claude host-state assertion
- `packages/installer/tests/test_cli.py:72-86` currently has no explicit Claude host-state text assertion and must gain one when doctor text output changes
- `packages/installer/tests/test_install_flow.py:145-147` currently checks host integration state coverage only for OpenCode and must add the Claude state expectation alongside it

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_install_flow.py" -v && PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_doctor.py" -v && PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_cli.py" -v`
Expected: FAIL because `install_flow.py` still marks Claude as `verified-complete` and `doctor.py` has no rollout-gating smoke checks.

- [ ] **Step 3: Write the minimal implementation**

```python
claude_state = claude_host_state_for_scope(claude_root_scope(resolved_claude_user_root))
host_integration_states = {
    "claude-code": claude_state,
    "opencode": "assumed-partial",
}
```

Also implement these exact rules:
- remove the fixed Claude state from `packages/installer/src/editpyskills_installer/install_flow.py`
- in `doctor.py`, add checks named `claude-root-scope-recorded`, `claude-launcher-user-prompt-smoke`, `claude-launcher-pre-tool-smoke`, and `claude-host-global-rollout-gated`
- run launcher smoke with `subprocess.run(..., input=<JSON payload>, capture_output=True, text=True)` against the installed launcher scripts under `assets/packages/plugin/claude-code/hooks/`
- parse launcher stdout as JSON and assert real hook behavior, not just exit `0`: `user_prompt_submit.py` must return `hookSpecificOutput.hookEventName == "UserPromptSubmit"` plus `additionalContext`, and `pre_tool_use.py` must be exercised with this exact payload `{"hook_event_name": "PreToolUse", "tool_name": "Edit", "tool_input": {"file_path": "src/app.py", "old_string": "value = 1", "new_string": "value = 2"}}`, which must return `hookSpecificOutput.hookEventName == "PreToolUse"` and `permissionDecision == "allow"`
- only attempt launcher smoke when the manifest Claude state is `host-global-candidate`
- derive `report.host_states["claude-code"] = "verified-host-global"` only when both launcher smoke checks pass and the existing Claude wiring checks are `ok`
- keep explicit non-default Claude roots at `verified-explicit-root`
- do **not** mutate the manifest from `doctor`; promotion is a derived reporting decision only
- in `cli.py` text mode, print `host state <name>: <state>` lines before the doctor checks so the derived Claude state is visible outside JSON
- keep current OpenCode behavior unchanged: no explicit OpenCode root stays `assumed-partial`, explicit `--opencode-user-root` stays `assumed-complete`

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_install_flow.py" -v && PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_doctor.py" -v && PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_cli.py" -v`
Expected: PASS for conservative install state and derived doctor promotion.

- [ ] **Step 5: Commit**

```bash
git add packages/installer/src/editpyskills_installer/install_flow.py packages/installer/src/editpyskills_installer/doctor.py packages/installer/src/editpyskills_installer/cli.py packages/installer/tests/test_install_flow.py packages/installer/tests/test_doctor.py packages/installer/tests/test_cli.py
git commit -m "feat: gate claude host-global rollout promotion"
```

## Chunk 2: Default-home end-to-end verification

### Task 3: Add safe default-home install/doctor/uninstall smoke coverage

**Files:**
- Modify if preservation tests prove a gap: `packages/installer/src/editpyskills_installer/uninstall_flow.py`
- Modify: `packages/installer/tests/fixture_builder.py`
- Modify: `packages/installer/tests/test_install_flow.py`
- Modify: `packages/installer/tests/test_uninstall_flow.py`
- Modify: `packages/installer/tests/test_doctor.py`
- Modify: `packages/installer/tests/test_cli.py`
- Execute/verify only: `scripts/install/install.py`
- Execute/verify only: `scripts/doctor/doctor.py`
- Execute/verify only: `scripts/uninstall/uninstall.py`

- [ ] **Step 1: Write the failing tests**

```python
def test_default_home_flow_preserves_unrelated_claude_settings_and_custom_skill(self):
    fake_home, custom_skill, settings_path = build_seeded_fake_claude_home()
    with mock.patch("editpyskills_installer.claude_code.Path.home", return_value=fake_home):
        install_repo_assets(repo_root=repo_root, install_root=install_root)
        first_report = run_doctor(install_root=install_root)
        uninstall_repo_assets(install_root=install_root)
        second_report = run_doctor(install_root=install_root)
    self.assertEqual(json.loads(settings_path.read_text(encoding="utf-8"))["theme"], "dark")
    self.assertTrue(custom_skill.exists())
    self.assertEqual(first_report.host_states["claude-code"], "verified-host-global")
    self.assertEqual(second_report.status, "warn")


def test_cli_wrappers_support_default_home_smoke_without_claude_user_root_flag(self):
    payload = run_default_home_wrapper_smoke(repo_root=repo_root)
    self.assertEqual(payload["doctor_before_uninstall"]["host_states"]["claude-code"], "verified-host-global")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_uninstall_flow.py" -v && PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_cli.py" -v`
Expected: FAIL because the default-home smoke fixtures/helpers do not exist yet; only change `uninstall_flow.py` if the new preservation assertions show a real gap.

- [ ] **Step 3: Write the minimal implementation**

Implement these changes:
- add a small fake-home fixture helper that seeds `<fake-home>/.claude/settings.json` with `{"theme": "dark"}` and creates `<fake-home>/.claude/skills/custom-skill/SKILL.md`
- add one wrapper smoke helper that runs `scripts/install/install.py`, `scripts/doctor/doctor.py`, and `scripts/uninstall/uninstall.py` without `--claude-user-root` while `HOME` and `USERPROFILE` point at the fake home
- keep `uninstall_flow.py` root-aware and manifest-aware; only change it if a test proves default-home cleanup is not preserving unrelated Claude content
- verify the installed launcher script `assets/packages/plugin/claude-code/hooks/user_prompt_submit.py` executes from the managed install tree during the wrapper smoke flow

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_uninstall_flow.py" -v && PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_cli.py" -v`
Expected: PASS for default-home install/doctor/uninstall wrapper smoke and preservation of unrelated Claude content.

- [ ] **Step 5: Commit**

```bash
git add packages/installer/src/editpyskills_installer/uninstall_flow.py packages/installer/tests/fixture_builder.py packages/installer/tests/test_install_flow.py packages/installer/tests/test_uninstall_flow.py packages/installer/tests/test_doctor.py packages/installer/tests/test_cli.py
git commit -m "test: cover claude default-home rollout smoke"
```

## Chunk 3: Docs and verification gates

### Task 4: Sync docs and run the gated verification commands

**Files:**
- Modify: `README.md`
- Modify: `DESIGN.md`
- Modify: `CLAUDE.md`
- Modify: `docs/plans/2026-03-19-plugin-plan.md`
- Modify: `docs/compatibility/claude-code.md`

- [ ] **Step 1: Run the full automated suites**

Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_*.py" -v && PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_*.py" -v`
Expected: PASS.

- [ ] **Step 2: Run the default-home smoke flow with a fake home and no `--claude-user-root`**

Run:
```bash
python - <<'PY'
import json, os, subprocess, sys, tempfile
from pathlib import Path
repo_root = Path("<repo-root>")
install_root = Path(tempfile.mkdtemp())
fake_home = Path(tempfile.mkdtemp())
claude_root = fake_home / ".claude"
(claude_root / "skills/custom-skill").mkdir(parents=True, exist_ok=True)
(claude_root / "skills/custom-skill/SKILL.md").write_text("# custom\n", encoding="utf-8")
(claude_root / "settings.json").write_text(json.dumps({"theme": "dark"}), encoding="utf-8")
env = os.environ.copy()
env["HOME"] = str(fake_home)
env["USERPROFILE"] = str(fake_home)
install_payload = json.loads(subprocess.run([sys.executable, "scripts/install/install.py", "install", "--repo-root", str(repo_root), "--install-root", str(install_root), "--json"], check=True, capture_output=True, text=True, env=env).stdout)
doctor_payload = json.loads(subprocess.run([sys.executable, "scripts/doctor/doctor.py", "doctor", "--install-root", str(install_root), "--json"], check=True, capture_output=True, text=True, env=env).stdout)
user_prompt_payload = {"hook_event_name": "UserPromptSubmit", "cwd": str(repo_root), "prompt": "Refactor src/app.py"}
user_prompt_result = json.loads(subprocess.run([sys.executable, str(install_root / "assets/packages/plugin/claude-code/hooks/user_prompt_submit.py")], input=json.dumps(user_prompt_payload), check=True, capture_output=True, text=True, env=env).stdout)
pre_tool_payload = {"hook_event_name": "PreToolUse", "tool_name": "Edit", "tool_input": {"file_path": "src/app.py", "old_string": "value = 1", "new_string": "value = 2"}}
pre_tool_result = json.loads(subprocess.run([sys.executable, str(install_root / "assets/packages/plugin/claude-code/hooks/pre_tool_use.py")], input=json.dumps(pre_tool_payload), check=True, capture_output=True, text=True, env=env).stdout)
subprocess.run([sys.executable, "scripts/uninstall/uninstall.py", "uninstall", "--install-root", str(install_root), "--json"], check=True, capture_output=True, text=True, env=env)
assert install_payload["host_integration_states"]["claude-code"] == "host-global-candidate"
assert doctor_payload["host_states"]["claude-code"] == "verified-host-global"
assert user_prompt_result["hookSpecificOutput"]["hookEventName"] == "UserPromptSubmit"
assert user_prompt_result["hookSpecificOutput"]["additionalContext"]
assert pre_tool_result["hookSpecificOutput"]["hookEventName"] == "PreToolUse"
assert pre_tool_result["hookSpecificOutput"]["permissionDecision"] == "allow"
assert json.loads((claude_root / "settings.json").read_text(encoding="utf-8"))["theme"] == "dark"
assert (claude_root / "skills/custom-skill/SKILL.md").exists()
PY
```
Expected:
- install/doctor/uninstall all exit `0`
- install reports `host_integration_states.claude-code == "host-global-candidate"`
- the first doctor payload reports `host_states.claude-code == "verified-host-global"`
- the `UserPromptSubmit` launcher smoke JSON contains `hookSpecificOutput.hookEventName == "UserPromptSubmit"` and non-empty `additionalContext`
- the `PreToolUse` launcher smoke JSON contains `hookSpecificOutput.hookEventName == "PreToolUse"` and `permissionDecision == "allow"` for the pinned small Python `Edit` payload
- the seeded `theme` key remains in `<fake-home>/.claude/settings.json`
- the seeded `custom-skill/SKILL.md` still exists after uninstall

- [ ] **Step 3: Run the dedicated real default-home verification pass on a local test account**

Run the same install → doctor → launcher smoke → uninstall flow from Step 2 on a dedicated local test account whose real Claude directory is the Claude default home path, with no `--claude-user-root` override. Reuse the same pinned `UserPromptSubmit` and `PreToolUse` payloads from Step 2, and record the exact commands and resulting payloads in your session notes before updating docs.

Expected:
- the real default-home install records `host-global-candidate`
- the real default-home doctor payload reports `host_states.claude-code == "verified-host-global"`
- installed launcher smoke returns parsed JSON with the same `UserPromptSubmit` assertions and the same pinned `PreToolUse` `permissionDecision == "allow"` assertion used in Step 2
- unrelated Claude settings keys and unrelated skill directories remain intact after uninstall

- [ ] **Step 4: Update docs only after both fake-home automation and the dedicated real default-home verification pass exist**

Document these exact facts:
- explicit Claude temp roots remain `verified-explicit-root`
- default-home installs first record `host-global-candidate`
- `doctor` promotes Claude to `verified-host-global` only when launcher smoke passes against the managed default-home tree
- current verified surface is still limited to repo-managed hooks, skills, launcher assets, runtime assets, install/doctor/uninstall contracts, and launcher smoke
- registry, managed policy, native plugin installation, and arbitrary Claude settings merge behavior remain out of scope
- OpenCode wording stays assumption-first and unchanged

- [ ] **Step 5: Run repository verification gates**

Run: `@verify-change`
Expected: host-state gating and docs sync are detected correctly.

Run: `@verify-quality`
Expected: no blocking complexity or duplication regressions.

- [ ] **Step 6: Commit**

```bash
git add README.md DESIGN.md CLAUDE.md docs/plans/2026-03-19-plugin-plan.md docs/compatibility/claude-code.md docs/superpowers/plans/2026-03-20-claude-code-host-global-verification-and-rollout-gating.md
git commit -m "docs: record claude host-global rollout verification"
```

## Final verification

- Run: `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_*.py" -v`
- Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_*.py" -v`
- Re-run the fake-home default-home smoke flow from Task 4 Step 2 and confirm the first `doctor` result reports `verified-host-global`.
- Re-run the dedicated real default-home verification pass from Task 4 Step 3 and confirm the same derived Claude state and launcher JSON assertions are recorded before treating docs claims as upgraded.
- Read `README.md`, `DESIGN.md`, `CLAUDE.md`, `docs/plans/2026-03-19-plugin-plan.md`, and `docs/compatibility/claude-code.md`; if any text still says Claude is universally `verified-complete` without the new rollout gate, fix it in the same session.

## Execution notes

- Use `@superpowers:test-driven-development` for Tasks 1-3.
- Use `@python-safe-editing` when editing existing Python files with nested dict/list logic on Windows.
- Use `@superpowers:requesting-code-review` after Chunk 2 and again after final verification.
- Use `@superpowers:verification-before-completion` before claiming the milestone is done.
- Do not widen OpenCode scope in this plan.
- Do not claim registry, policy, or native plugin behavior from this milestone.
