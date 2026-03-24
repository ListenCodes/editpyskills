# Routing and Adapters Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a shared routing layer and repo-internal Claude Code / OpenCode adapter boundaries in `packages/core` so Phase 2 can decide when Python edits stay direct, when they enter the safe-edit pipeline, and when the host must hand off to a skill-guided flow.

**Architecture:** Keep the router host-agnostic. `router/classifier.py` normalizes risk signals from a minimal request shape, `router/policy.py` decides only whether the request stays direct or enters `safe-edit` and whether a supported structured operation is fully specified, and `adapters/*.py` translate host-local context plus router output into a host-local execution plan. Only adapters may choose `helper-module` vs `skill-handoff`; freeform risky edits must stay in `safe-edit` without inventing unverified host behavior.

**Tech Stack:** Python stdlib (`dataclasses`, `pathlib`, `re`, `typing`, `unittest`)

---

## File map

**Create**
- `packages/core/src/editpyskills/router/__init__.py`
- `packages/core/src/editpyskills/router/classifier.py`
- `packages/core/src/editpyskills/router/policy.py`
- `packages/core/src/editpyskills/adapters/__init__.py`
- `packages/core/src/editpyskills/adapters/base.py`
- `packages/core/src/editpyskills/adapters/claude_code.py`
- `packages/core/src/editpyskills/adapters/opencode.py`
- `packages/core/tests/test_router.py`
- `packages/core/tests/test_adapters.py`

**Modify if Phase 2 becomes real code, not just planned structure**
- `README.md`
- `DESIGN.md`
- `CLAUDE.md`

**Responsibilities**
- `router/classifier.py`: `RoutingRequest`, `RequestClassification`, keyword/risk heuristics, Python-target detection.
- `router/policy.py`: `RouteDecision`, structured-operation completeness checks, route selection.
- `adapters/base.py`: shared adapter result models and helper-module argv builder.
- `adapters/claude_code.py`: concrete Phase 2 Claude Code translation and action planning.
- `adapters/opencode.py`: same boundary for OpenCode, but keep unknown integration points explicit.
- `packages/core/tests/test_router.py`: router classification and policy regression tests.
- `packages/core/tests/test_adapters.py`: host adapter translation and helper invocation planning tests.

## Chunk 1: Shared router boundary

### Task 1: Add request classification primitives

**Files:**
- Create: `packages/core/src/editpyskills/router/__init__.py`
- Create: `packages/core/src/editpyskills/router/classifier.py`
- Test: `packages/core/tests/test_router.py`

- [ ] **Step 1: Write the failing tests**

```python
import unittest

from editpyskills.router.classifier import RoutingRequest, classify_request

class RoutingClassifierTests(unittest.TestCase):
    def test_explicit_replace_symbol_marks_python_request_for_safe_edit(self):
        request = RoutingRequest(
            host="claude-code",
            instruction="Replace Orchestrator.orchestrate with this snippet",
            target_path="fixtures/python/complex_fixture.py",
            operation_hint="replace-symbol",
            symbol="Orchestrator.orchestrate",
            snippet_file="snippet.py",
        )
        classification = classify_request(request)
        self.assertTrue(classification.is_python_target)
        self.assertTrue(classification.safe_edit_candidate)
        self.assertEqual(classification.requested_operation, "replace-symbol")
        self.assertIn("explicit-operation", classification.reasons)

    def test_simple_python_typo_fix_stays_low_risk(self):
        request = RoutingRequest(
            host="claude-code",
            instruction="Fix the typo in this docstring",
            target_path="pkg/sample.py",
            selection_line_count=1,
        )
        classification = classify_request(request)
        self.assertTrue(classification.is_python_target)
        self.assertFalse(classification.safe_edit_candidate)
        self.assertEqual(classification.complexity, "simple")
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_router.py" -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'editpyskills.router.classifier'`

- [ ] **Step 3: Write the minimal implementation**

```python
from dataclasses import dataclass
from pathlib import Path

SAFE_EDIT_OPERATIONS = {"insert-before-main", "insert-after-marker", "replace-symbol"}
COMPLEX_HINTS = ("replace", "rewrite", "refactor", "restructure", "insert", "before main", "after marker")
LOW_RISK_HINTS = ("typo", "comment", "docstring", "whitespace")

@dataclass(slots=True)
class RoutingRequest:
    host: str
    instruction: str
    target_path: str
    operation_hint: str | None = None
    marker: str | None = None
    symbol: str | None = None
    snippet_file: str | None = None
    selection_line_count: int | None = None

@dataclass(slots=True)
class RequestClassification:
    is_python_target: bool
    complexity: str
    safe_edit_candidate: bool
    requested_operation: str | None
    reasons: tuple[str, ...]
```

Implement `classify_request()` so `.py` targets are recognized, explicit safe-edit operations immediately mark the request as a safe-edit candidate, and one-line typo/docstring fixes stay `simple`. The shared classifier must remain host-agnostic: do not encode Claude Code or OpenCode-specific branching here, and do not add any OpenCode-specific behavior until verified facts exist.

- [ ] **Step 4: Run the test to verify it passes**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_router.py" -v`
Expected: PASS for `RoutingClassifierTests`

- [ ] **Step 5: Commit checkpoint**

Run: `git rev-parse --is-inside-work-tree && git add "packages/core/src/editpyskills/router/__init__.py" "packages/core/src/editpyskills/router/classifier.py" "packages/core/tests/test_router.py" && git commit -m "feat: add routing classifier primitives"`
Expected: if git is initialized, commit succeeds; otherwise skip.

### Task 2: Add route policy decisions

**Files:**
- Create: `packages/core/src/editpyskills/router/policy.py`
- Modify: `packages/core/tests/test_router.py`

- [ ] **Step 1: Write the failing tests**

```python
import unittest

from editpyskills.router.classifier import RoutingRequest
from editpyskills.router.policy import decide_route

class RoutingPolicyTests(unittest.TestCase):
    def test_explicit_structured_operation_routes_to_helper_module(self):
        decision = decide_route(
            RoutingRequest(
                host="claude-code",
                instruction="Replace Orchestrator.orchestrate",
                target_path="fixtures/python/complex_fixture.py",
                operation_hint="replace-symbol",
                symbol="Orchestrator.orchestrate",
                snippet_file="snippet.py",
            )
        )
        self.assertEqual(decision.strategy, "safe-edit")
        self.assertEqual(decision.operation, "replace-symbol")
        self.assertTrue(decision.structured_fields_complete)

    def test_freeform_complex_python_edit_routes_to_safe_edit_without_operation(self):
        decision = decide_route(
            RoutingRequest(
                host="claude-code",
                instruction="Refactor this Python file to extract helper functions and reorder logic",
                target_path="fixtures/python/complex_fixture.py",
                selection_line_count=40,
            )
        )
        self.assertEqual(decision.strategy, "safe-edit")
        self.assertIsNone(decision.operation)
        self.assertFalse(decision.structured_fields_complete)
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_router.py" -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'editpyskills.router.policy'`

- [ ] **Step 3: Write the minimal implementation**

```python
from dataclasses import dataclass
from editpyskills.router.classifier import RoutingRequest, classify_request

@dataclass(slots=True)
class RouteDecision:
    strategy: str
    operation: str | None
    structured_fields_complete: bool
    reasons: tuple[str, ...]
```

Implement `decide_route()` with three outcomes only:
- non-Python or low-risk edit -> `direct-edit`
- explicit supported operation -> `safe-edit`, preserving the requested operation and whether required structured fields are complete
- freeform risky Python edit -> `safe-edit` with `operation=None`

Do **not** invent extra modes or parse arbitrary natural language into helper arguments. `helper-module` vs `skill-handoff` must be decided later in adapters, not in the shared router.

- [ ] **Step 4: Run the test to verify it passes**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_router.py" -v`
Expected: PASS for classifier + policy tests

- [ ] **Step 5: Commit checkpoint**

Run: `git rev-parse --is-inside-work-tree && git add "packages/core/src/editpyskills/router/policy.py" "packages/core/tests/test_router.py" && git commit -m "feat: add route policy decisions"`
Expected: if git is initialized, commit succeeds; otherwise skip.

## Chunk 2: Host adapter boundaries

### Task 3: Add shared adapter models and Claude Code planning

**Files:**
- Create: `packages/core/src/editpyskills/adapters/__init__.py`
- Create: `packages/core/src/editpyskills/adapters/base.py`
- Create: `packages/core/src/editpyskills/adapters/claude_code.py`
- Test: `packages/core/tests/test_adapters.py`

- [ ] **Step 1: Write the failing tests**

```python
from editpyskills.adapters.claude_code import ClaudeCodeContext, build_claude_code_action

class ClaudeCodeAdapterTests(unittest.TestCase):
    def test_explicit_replace_symbol_builds_helper_module_invocation(self):
        action = build_claude_code_action(
            ClaudeCodeContext(
                instruction="Replace Orchestrator.orchestrate",
                target_path="fixtures/python/complex_fixture.py",
                operation_hint="replace-symbol",
                symbol="Orchestrator.orchestrate",
                snippet_file="snippet.py",
            )
        )
        self.assertEqual(action.strategy, "safe-edit")
        self.assertEqual(action.execution, "helper-module")
        self.assertEqual(action.helper.module, "editpyskills.cli")
        self.assertIn("replace-symbol", action.helper.argv)

    def test_freeform_complex_request_does_not_fabricate_helper_args(self):
        action = build_claude_code_action(
            ClaudeCodeContext(
                instruction="Refactor this Python file into smaller helpers",
                target_path="fixtures/python/complex_fixture.py",
                selection_line_count=30,
            )
        )
        self.assertEqual(action.execution, "skill-handoff")
        self.assertIsNone(action.helper)
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_adapters.py" -v`
Expected: FAIL with `No module named 'editpyskills.adapters'`

- [ ] **Step 3: Write the minimal implementation**

```python
from dataclasses import dataclass
from editpyskills.router.classifier import RoutingRequest
from editpyskills.router.policy import RouteDecision, decide_route

@dataclass(slots=True)
class HelperModuleInvocation:
    module: str
    argv: tuple[str, ...]

@dataclass(slots=True)
class AdapterAction:
    host: str
    strategy: str
    execution: str
    reasons: tuple[str, ...]
    helper: HelperModuleInvocation | None = None
```

Implement a shared `build_helper_argv()` in `adapters/base.py`, then implement `ClaudeCodeContext`, `to_routing_request()`, and `build_claude_code_action()` so explicit structured operations produce `("--json", operation, ...)` argv for `editpyskills.cli`, while risky freeform requests stay `skill-handoff`.

- [ ] **Step 4: Run the test to verify it passes**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_adapters.py" -v`
Expected: PASS for `ClaudeCodeAdapterTests`

- [ ] **Step 5: Commit checkpoint**

Run: `git rev-parse --is-inside-work-tree && git add "packages/core/src/editpyskills/adapters/__init__.py" "packages/core/src/editpyskills/adapters/base.py" "packages/core/src/editpyskills/adapters/claude_code.py" "packages/core/tests/test_adapters.py" && git commit -m "feat: add claude code routing adapter"`
Expected: if git is initialized, commit succeeds; otherwise skip.

### Task 4: Add OpenCode adapter boundary without inventing host details

**Files:**
- Create: `packages/core/src/editpyskills/adapters/opencode.py`
- Modify: `packages/core/tests/test_adapters.py`

- [ ] **Step 1: Write the failing tests**

```python
from editpyskills.adapters.opencode import OpenCodeContext, build_opencode_action

class OpenCodeAdapterTests(unittest.TestCase):
    def test_explicit_marker_insert_can_still_plan_helper_module(self):
        action = build_opencode_action(
            OpenCodeContext(
                instruction="Insert after marker",
                target_path="fixtures/python/complex_fixture.py",
                operation_hint="insert-after-marker",
                marker="# SAFE-EDIT-HOOK",
                snippet_file="snippet.py",
            )
        )
        self.assertEqual(action.strategy, "safe-edit")
        self.assertEqual(action.execution, "helper-module")
        self.assertIn("integration-point-unverified", action.reasons)

    def test_freeform_request_keeps_unverified_surface_explicit(self):
        action = build_opencode_action(
            OpenCodeContext(
                instruction="Rewrite this Python workflow",
                target_path="fixtures/python/complex_fixture.py",
                selection_line_count=50,
            )
        )
        self.assertEqual(action.execution, "skill-handoff")
        self.assertIn("integration-point-unverified", action.reasons)
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_adapters.py" -v`
Expected: FAIL with `No module named 'editpyskills.adapters.opencode'`

- [ ] **Step 3: Write the minimal implementation**

Implement `OpenCodeContext`, `to_routing_request()`, and `build_opencode_action()` by reusing the same shared router/policy path as Claude Code, but always append `integration-point-unverified` to `reasons` until a real OpenCode hook/plugin surface is verified.

- [ ] **Step 4: Run the test to verify it passes**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_adapters.py" -v`
Expected: PASS for Claude Code + OpenCode adapter tests

- [ ] **Step 5: Commit checkpoint**

Run: `git rev-parse --is-inside-work-tree && git add "packages/core/src/editpyskills/adapters/opencode.py" "packages/core/tests/test_adapters.py" && git commit -m "feat: add opencode adapter boundary"`
Expected: if git is initialized, commit succeeds; otherwise skip.

### Task 5: Sync docs only if implementation changes repo reality, then verify

**Files:**
- Modify if needed: `README.md`
- Modify if needed: `DESIGN.md`
- Modify if needed: `CLAUDE.md`
- Test: `packages/core/tests/test_python_safe_edit.py`
- Test: `packages/core/tests/test_router.py`
- Test: `packages/core/tests/test_adapters.py`

- [ ] **Step 1: Run the full Phase 2 test suite**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_*.py" -v`
Expected: PASS for safe-edit baseline + router + adapters

- [ ] **Step 2: Update docs only where implementation changed reality**

If router/adapter code lands in this session, update `README.md`, `DESIGN.md`, and `CLAUDE.md` so they reflect that a Phase 2 router/adapter prototype now exists under `packages/core/src/editpyskills/router/` and `packages/core/src/editpyskills/adapters/`. Do **not** claim verified OpenCode host integration beyond the adapter boundary and tests.

- [ ] **Step 3: Run change verification if the active host session provides it**

Run: `@verify-change` when the skill is available in the active session; otherwise skip this step.
Expected: changed-file summary reflects new router/adapter/test/doc files and flags any missing doc sync.

- [ ] **Step 4: Run quality verification if the active host session provides it**

Run: `@verify-quality` when the skill is available in the active session; otherwise skip this step.
Expected: no blocking quality regression; if complexity warnings appear, fix them before closing the phase.

- [ ] **Step 5: Re-run the full suite**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_*.py" -v`
Expected: PASS after doc sync and any quality fixes

## Final verification

- Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_*.py" -v`
- Run: `PYTHONPATH="packages/core/src" python -c "import tempfile; from pathlib import Path; from packages.core.tests.fixture_builder import build_complex_fixture; path = build_complex_fixture(Path(tempfile.mkdtemp()) / 'complex_fixture.py'); print(path)"`
  Expected: stdout prints a temporary fixture path that can be safely modified without dirtying the repo.
- Run: `PYTHONPATH="packages/core/src" python -m editpyskills.cli --json insert-before-main --path "<temp-fixture-path>" --snippet-file "packages/core/tests/data/inserted_feature.py"`
  Expected: exit code `0`; stdout valid JSON; `operation` is `insert-before-main`; `validated` is `true`; `changed` is `true`.
- Read `README.md`, `DESIGN.md`, and `CLAUDE.md` one last time; if any text still says router/adapters are only planned, update it in the same session.

## Execution notes

- Use `@superpowers:test-driven-development` for Tasks 1-4.
- Use `@python-safe-editing` when editing existing `.py` files that already contain logic.
- Use `@superpowers:verification-before-completion` before claiming Phase 2 is done.
- Do not add installer, plugin packaging, doctor flows, or real host hook integration in this plan.
