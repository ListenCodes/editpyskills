# Claude Code Python Safe-Edit MVP Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement the Claude Code-only Python safe-edit MVP by upgrading hook guidance and guard behavior, strengthening the installer-managed `python-safe-editing` skill contract, and syncing Claude-facing docs without widening verified-host claims.

**Architecture:** Keep `packages/core/src/editpyskills/hosts/claude_code_hooks.py` as the single behavior source, and keep `packages/plugin/claude-code/runtime/claude_code_hooks.py` as an exact managed-runtime mirror. Do not change shared router or adapter contracts: `UserPromptSubmit` remains prompt-text heuristic planning only, `PreToolUse` remains the authoritative direct-edit guard, and helper execution continues to flow through the existing `direct-edit` / `helper-module` / `skill-handoff` contract.

**Tech Stack:** Python stdlib (`json`, `pathlib`, `unittest`), existing `editpyskills` helper/router/adapter modules, Markdown docs and installer-managed skill assets.

---

## File map

**Create**
- `packages/core/tests/test_skill_assets.py`
- `docs/superpowers/plans/2026-03-21-claude-code-python-safe-edit-mvp.md`

**Modify**
- `packages/core/src/editpyskills/hosts/claude_code_hooks.py`
- `packages/plugin/claude-code/runtime/claude_code_hooks.py`
- `packages/core/tests/test_claude_code_hooks.py`
- `skills/python-safe-editing/SKILL.md`
- `README.md`
- `DESIGN.md`
- `docs/compatibility/claude-code.md`

**Regression-only reads / test targets**
- `packages/core/src/editpyskills/adapters/claude_code.py`
- `packages/core/src/editpyskills/router/classifier.py`
- `packages/core/src/editpyskills/router/policy.py`
- `packages/core/tests/test_adapters.py`

**Responsibilities**
- `packages/core/src/editpyskills/hosts/claude_code_hooks.py`: authoritative Claude hook behavior source; owns prompt-text heuristic planning and `.py` direct-edit guard rules.
- `packages/plugin/claude-code/runtime/claude_code_hooks.py`: exact managed-runtime mirror of the shared hook source for installer-owned launcher execution.
- `packages/core/tests/test_claude_code_hooks.py`: hook runtime regression suite, including shared/mirror copy equality and managed-tree smoke tests.
- `skills/python-safe-editing/SKILL.md`: installer-managed guidance asset that documents supported operations, required fields, helper vs handoff routing, and explicit boundary disclaimers.
- `packages/core/tests/test_skill_assets.py`: contract tests that pin the required `SKILL.md` content so the skill text cannot drift away from helper/router reality.
- `README.md`, `DESIGN.md`, `docs/compatibility/claude-code.md`: top-level/project/compatibility docs that describe the new Claude MVP behavior while keeping verified-surface language conservative.

## Chunk 1: Claude hook runtime behavior

### Task 1: Strengthen `UserPromptSubmit` planning guidance without turning it into an authoritative classifier

**Files:**
- Modify: `packages/core/tests/test_claude_code_hooks.py`
- Modify: `packages/core/src/editpyskills/hosts/claude_code_hooks.py`
- Modify: `packages/plugin/claude-code/runtime/claude_code_hooks.py`

- [ ] **Step 1: Write the failing tests**

Add these tests to `packages/core/tests/test_claude_code_hooks.py`:

```python
    def test_user_prompt_submit_returns_planning_guidance_for_structural_python_prompt(self):
        payload = {
            "hook_event_name": "UserPromptSubmit",
            "cwd": "/repo",
            "prompt": "Refactor src/app.py into helper classes",
        }

        result = handle_user_prompt_submit(payload)

        context = result["hookSpecificOutput"]["additionalContext"]
        self.assertIn("python-safe-editing", context)
        self.assertIn("helper-module", context)
        self.assertIn("skill-handoff", context)
        self.assertIn("ad-hoc Edit/Write", context)

    def test_user_prompt_submit_mentions_supported_operations_in_guidance(self):
        payload = {
            "hook_event_name": "UserPromptSubmit",
            "cwd": "/repo",
            "prompt": "Replace symbol in src/app.py from OldName to NewName",
        }

        result = handle_user_prompt_submit(payload)

        context = result["hookSpecificOutput"]["additionalContext"]
        self.assertIn("replace-symbol", context)
        self.assertIn("insert-before-main", context)
        self.assertIn("insert-after-marker", context)
```

Keep the existing `returns_none_for_non_python_prompt` test. Do **not** remove the current smoke tests.

- [ ] **Step 2: Run the tests to verify they fail for the right reason**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_claude_code_hooks.py" -v`
Expected: FAIL because the current `additionalContext` text does not mention `helper-module`, `skill-handoff`, `ad-hoc Edit/Write`, or the supported safe-edit operations.

- [ ] **Step 3: Write the minimal implementation in the shared runtime source**

In `packages/core/src/editpyskills/hosts/claude_code_hooks.py`, add a dedicated planning guidance constant and keep the heuristic trigger deliberately narrow.

```python
_USER_PROMPT_SAFE_EDIT_GUIDANCE = (
    "This looks like Python safe-edit work. Use the installer-managed "
    "python-safe-editing workflow instead of ad-hoc Edit/Write when the change is structural. "
    "If you can express the request as insert-before-main, insert-after-marker, or replace-symbol, "
    "prepare structured inputs for helper-module execution. Otherwise keep the change in safe-edit "
    "planning and use skill-handoff instead of fabricating helper arguments."
)
```

Implementation rules:
- Keep `UserPromptSubmit` heuristic-only: it may still look only at prompt text.
- Keep the existing `.py` + structural-hint gating shape.
- Do **not** add target-path parsing, persistent state, or direct helper execution.
- The text must say this is likely/heuristic guidance, not an authoritative classification result.

- [ ] **Step 4: Sync the managed runtime mirror exactly**

Copy the final contents of `packages/core/src/editpyskills/hosts/claude_code_hooks.py` into `packages/plugin/claude-code/runtime/claude_code_hooks.py` so the runtime-copy equality test still passes. Do not introduce drift between these two files.

- [ ] **Step 5: Run the tests to verify they pass**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_claude_code_hooks.py" -v`
Expected: PASS for the new planning-guidance tests, the runtime-copy equality test, and the existing managed-tree smoke tests.

- [ ] **Step 6: Commit checkpoint**

```bash
git rev-parse --is-inside-work-tree && git add "packages/core/tests/test_claude_code_hooks.py" "packages/core/src/editpyskills/hosts/claude_code_hooks.py" "packages/plugin/claude-code/runtime/claude_code_hooks.py" && git commit -m "feat: strengthen claude prompt safe-edit guidance"
```

Expected: if git is initialized, commit succeeds; otherwise skip.

### Task 2: Tighten `PreToolUse` structural reroute guidance while preserving low-risk direct-edit

**Files:**
- Modify: `packages/core/tests/test_claude_code_hooks.py`
- Modify: `packages/core/src/editpyskills/hosts/claude_code_hooks.py`
- Modify: `packages/plugin/claude-code/runtime/claude_code_hooks.py`

- [ ] **Step 1: Write the failing tests**

Add these tests to `packages/core/tests/test_claude_code_hooks.py`:

```python
    def test_pre_tool_use_structural_python_edit_adds_safe_edit_reroute_guidance(self):
        payload = {
            "hook_event_name": "PreToolUse",
            "tool_name": "Edit",
            "tool_input": {
                "file_path": "/repo/app.py",
                "old_string": "def old():\n    pass\n",
                "new_string": "def new():\n    helper()\n    return 1\n",
                "replace_all": False,
            },
        }

        result = handle_pre_tool_use(payload)

        self.assertEqual(result["hookSpecificOutput"]["permissionDecision"], "ask")
        context = result["hookSpecificOutput"]["additionalContext"]
        self.assertIn("python-safe-editing", context)
        self.assertIn("helper-module", context)
        self.assertIn("skill-handoff", context)

    def test_pre_tool_use_structural_python_write_mentions_supported_safe_edit_path(self):
        payload = {
            "hook_event_name": "PreToolUse",
            "tool_name": "Write",
            "tool_input": {
                "file_path": "/repo/app.py",
                "content": "\n".join(["def a():\n    pass"] * 80),
            },
        }

        result = handle_pre_tool_use(payload)

        self.assertEqual(result["hookSpecificOutput"]["permissionDecision"], "ask")
        context = result["hookSpecificOutput"]["additionalContext"]
        self.assertIn("python-safe-editing", context)
        self.assertIn("ad-hoc Edit/Write", context)
        self.assertIn("skill-handoff", context)
```

Keep the existing `test_pre_tool_use_allows_small_python_edit` test unchanged so the low-risk `allow` path stays pinned.

- [ ] **Step 2: Run the tests to verify they fail for the right reason**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_claude_code_hooks.py" -v`
Expected: FAIL because the current structural `Edit` / `Write` `additionalContext` text is too generic and does not mention `helper-module`, `skill-handoff`, or the direct-edit avoidance guidance.

- [ ] **Step 3: Write the minimal implementation in the shared runtime source**

In `packages/core/src/editpyskills/hosts/claude_code_hooks.py`, add a shared reroute guidance constant and reuse it for both structural `Edit` and structural/large `Write` ask responses.

```python
_PRE_TOOL_SAFE_EDIT_GUIDANCE = (
    "Structural Python changes should go through the installer-managed python-safe-editing workflow "
    "instead of ad-hoc Edit/Write. If the request has one of the supported operations and the required "
    "structured fields, route it to helper-module. Otherwise keep the change in safe-edit planning and "
    "use skill-handoff instead of inventing helper arguments."
)
```

Implementation rules:
- Keep small `.py` `Edit` / `Write` requests on the existing `allow` path.
- Keep non-Python targets returning `None`.
- Do **not** add helper execution, subprocess calls, or cross-event state.
- Do **not** change `_is_structural_edit()` or `_is_large_or_structural_write()` thresholds unless a test proves the current threshold is wrong.

- [ ] **Step 4: Sync the managed runtime mirror exactly**

Copy the final shared-runtime file into `packages/plugin/claude-code/runtime/claude_code_hooks.py` again. The mirror must remain byte-for-byte aligned with the shared source.

- [ ] **Step 5: Run the hook suite and smoke tests to verify they pass**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_claude_code_hooks.py" -v`
Expected: PASS for the strengthened structural `ask` tests, the low-risk `allow` tests, the runtime-copy equality test, and both launcher smoke tests.

- [ ] **Step 6: Commit checkpoint**

```bash
git rev-parse --is-inside-work-tree && git add "packages/core/tests/test_claude_code_hooks.py" "packages/core/src/editpyskills/hosts/claude_code_hooks.py" "packages/plugin/claude-code/runtime/claude_code_hooks.py" && git commit -m "feat: tighten claude pre-tool safe-edit guard guidance"
```

Expected: if git is initialized, commit succeeds; otherwise skip.

## Chunk 2: Skill contract and asset boundary

### Task 3: Replace the placeholder skill asset with a real routing contract and pin it with tests

**Files:**
- Create: `packages/core/tests/test_skill_assets.py`
- Modify: `skills/python-safe-editing/SKILL.md`

- [ ] **Step 1: Write the failing test**

Create `packages/core/tests/test_skill_assets.py` with this minimum contract test:

```python
import unittest
from pathlib import Path

class PythonSafeEditingSkillAssetTests(unittest.TestCase):
    def test_skill_documents_supported_operations_and_boundaries(self):
        text = Path("skills/python-safe-editing/SKILL.md").read_text(encoding="utf-8")

        for required_text in (
            "insert-before-main",
            "insert-after-marker",
            "replace-symbol",
            "snippet-file",
            "marker",
            "symbol",
            "helper-module",
            "skill-handoff",
            "installer-managed",
            "does not claim verified host wiring",
        ):
            self.assertIn(required_text, text)
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_skill_assets.py" -v`
Expected: FAIL because the current `skills/python-safe-editing/SKILL.md` placeholder does not yet document the operations, required fields, or the helper/handoff boundary.

- [ ] **Step 3: Write the minimal skill contract**

Replace the placeholder `skills/python-safe-editing/SKILL.md` with a concise but executable Markdown contract. It should contain at least these sections and exact vocabulary:

```markdown
# Python Safe Editing

## Use this when
- The target is a `.py` file.
- The requested change is structural, multi-line, or block-sensitive.

## Supported operations
- `insert-before-main` — requires `--path` and `--snippet-file`
- `insert-after-marker` — requires `--path`, `--marker`, and `--snippet-file`
- `replace-symbol` — requires `--path`, `--symbol`, and `--snippet-file`

## Routing rules
- If the request already has a supported operation and all required fields, prepare `helper-module` execution.
- If the request is complex but missing required structured fields, do **not** fabricate helper arguments; keep it in safe-edit planning and use `skill-handoff`.

## Boundary
This is installer-managed guidance only and does not claim verified host wiring by itself.
```

Keep it short. Do not add OpenCode-specific claims, registry behavior, or any statement that the skill itself proves host integration.

- [ ] **Step 4: Run the skill asset test to verify it passes**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_skill_assets.py" -v`
Expected: PASS.

- [ ] **Step 5: Run hook + adapter regression after the skill change**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_claude_code_hooks.py" -v && PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_adapters.py" -v`
Expected: PASS, confirming the new skill text matches the existing adapter/helper contract and did not imply an unsupported execution path.

- [ ] **Step 6: Commit checkpoint**

```bash
git rev-parse --is-inside-work-tree && git add "packages/core/tests/test_skill_assets.py" "skills/python-safe-editing/SKILL.md" && git commit -m "docs: define python safe editing skill contract"
```

Expected: if git is initialized, commit succeeds; otherwise skip.

## Chunk 3: Doc sync and final verification

### Task 4: Sync Claude-facing docs to the implemented MVP without widening verified claims

**Files:**
- Modify: `README.md`
- Modify: `DESIGN.md`
- Modify: `docs/compatibility/claude-code.md`
- Test: `packages/core/tests/test_claude_code_hooks.py`
- Test: `packages/core/tests/test_skill_assets.py`
- Test: `packages/core/tests/test_adapters.py`

- [ ] **Step 1: Run the focused regression suite before editing docs**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_claude_code_hooks.py" -v && PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_skill_assets.py" -v && PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_adapters.py" -v`
Expected: PASS. Use this output as the evidence source for the doc updates.

- [ ] **Step 2: Update the docs with the exact new behavior and exact boundaries**

Apply these content changes:

- In `README.md`, add/update a bullet that says Claude hook behavior now has two roles: `UserPromptSubmit` provides prompt-text heuristic safe-edit planning guidance, and `PreToolUse` acts as the authoritative `.py` direct-edit guard for structural `Edit` / `Write` requests.
- In `DESIGN.md`, update the current-state section to say Claude hook runtime behavior has moved from generic reminders to explicit safe-edit planning + direct-edit guard semantics, while still not executing helper logic directly inside the hook.
- In `docs/compatibility/claude-code.md`, add/update language that keeps the verified surface conservative: stronger hook guidance is part of the repo-managed launcher/runtime surface, but `SKILL.md` remains installer-managed guidance and does not independently prove verified host wiring.

Required wording themes to include somewhere in the docs:

```text
- UserPromptSubmit is heuristic planning only.
- PreToolUse is the authoritative direct-edit guard.
- The hook does not directly execute helper-module writes.
- The skill asset is installer-managed guidance and does not claim verified host wiring by itself.
```

Do **not** add any OpenCode parity claims or any statement that Claude now supports arbitrary natural-language Python rewrites.

- [ ] **Step 3: Run change verification**

Run: `@verify-change`
Expected: the changed-file summary includes the hook runtime, mirrored runtime, hook tests, skill asset, skill asset tests, and the synced docs; no missing doc-sync findings remain.

- [ ] **Step 4: Run quality verification**

Run: `@verify-quality`
Expected: no blocking quality findings. If the verification reports unnecessary duplication between the shared runtime and the managed runtime mirror, do **not** refactor away the mirror in this task; the copy is an intentional installer/runtime artifact.

- [ ] **Step 5: Re-run the full core test suite**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_*.py" -v`
Expected: PASS for the existing helper/router/adapter suites plus the updated hook and skill asset tests.

- [ ] **Step 6: Commit checkpoint**

```bash
git rev-parse --is-inside-work-tree && git add "README.md" "DESIGN.md" "docs/compatibility/claude-code.md" "packages/core/src/editpyskills/hosts/claude_code_hooks.py" "packages/plugin/claude-code/runtime/claude_code_hooks.py" "packages/core/tests/test_claude_code_hooks.py" "packages/core/tests/test_skill_assets.py" "skills/python-safe-editing/SKILL.md" && git commit -m "feat: implement claude python safe-edit mvp"
```

Expected: if git is initialized, commit succeeds; otherwise skip.

## Final verification

- Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_*.py" -v`
  Expected: all core helper, router, adapter, hook, and skill-asset tests pass.
- Run: `@verify-change`
  Expected: no missing doc-sync or unexpected changed-file findings.
- Run: `@verify-quality`
  Expected: no blocking quality findings.
- Re-read: `README.md`, `DESIGN.md`, and `docs/compatibility/claude-code.md`
  Expected: Claude guidance claims match the implemented heuristic-planner + authoritative-guard behavior, and none of the docs claim direct helper execution from hooks or broaden the verified surface beyond repo-managed launcher/runtime/skill assets.

## Execution notes

- Use `@superpowers:test-driven-development` for Tasks 1-3.
- Use `@python-safe-editing` when editing the existing `.py` hook runtime files on Windows so indentation and block structure stay intact.
- Use `@superpowers:requesting-code-review` after each completed task batch before moving to the next chunk.
- Use `@superpowers:verification-before-completion` before claiming the MVP implementation is complete.
- Keep the shared router and adapter contracts stable. This plan does **not** authorize new helper operations, OpenCode changes, cross-event state, or hook-side helper execution.
