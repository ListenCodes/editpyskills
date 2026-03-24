# Core Helper Baseline Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a repo-local Python safe-edit baseline in `packages/core` that supports `insert-before-main`, `insert-after-marker`, and `replace-symbol`, and only replaces the target file after temp-file formatting and validation succeed.

**Architecture:** Keep the CLI thin. `helpers/python_safe_edit.py` builds candidate content, `formatters/detect.py` finds and runs `ruff`/`black`, `validation/compile_check.py` runs `ast.parse` then `py_compile`, and `validation/rollback.py` owns temp-file write + replace-on-success semantics. Use Python stdlib only in Phase 1.

**Tech Stack:** Python stdlib (`argparse`, `ast`, `dataclasses`, `json`, `pathlib`, `py_compile`, `re`, `shutil`, `subprocess`, `tempfile`, `unittest`)

---

## File map

**Create**
- `packages/core/src/editpyskills/__init__.py`
- `packages/core/src/editpyskills/cli.py`
- `packages/core/src/editpyskills/models.py`
- `packages/core/src/editpyskills/helpers/__init__.py`
- `packages/core/src/editpyskills/helpers/python_safe_edit.py`
- `packages/core/src/editpyskills/formatters/__init__.py`
- `packages/core/src/editpyskills/formatters/detect.py`
- `packages/core/src/editpyskills/validation/__init__.py`
- `packages/core/src/editpyskills/validation/compile_check.py`
- `packages/core/src/editpyskills/validation/rollback.py`
- `packages/core/tests/fixture_builder.py`
- `packages/core/tests/test_python_safe_edit.py`
- `packages/core/tests/data/inserted_feature.py`
- `fixtures/python/complex_fixture.py`

**Do not create in Phase 1**
- `packages/core/src/editpyskills/router/**`
- `packages/core/src/editpyskills/adapters/**`
- `packages/core/src/editpyskills/helpers/merge_python_modules.py`
- `packages/installer/**`
- `packages/plugin/**`

**Doc sync gate**
- Only update `README.md` and `DESIGN.md` if the real implementation makes their current structure/stage statements inaccurate.

**Canonical Phase 1 test path**
- Use `packages/core/tests/` as the Phase 1 test location. This matches `README.md`'s higher-level layout and keeps tests outside `src/`. If a later implementation chooses a different layout, update `README.md`, `DESIGN.md`, and this plan in the same session.

**Why `cli.py` is still in scope**
- The approved spec at `docs/superpowers/specs/2026-03-19-core-helper-baseline-design.md` explicitly includes a repo-local CLI entrypoint, and the planned package layout already reserves `packages/core/src/editpyskills/cli.py`. This Phase 1 CLI is local-only and does not add router, host-adapter, installer, or plugin scope.

## Chunk 1: Foundation and safety primitives

### Task 1: Shared models and compile validation

**Files:**
- Create: `packages/core/src/editpyskills/__init__.py`
- Create: `packages/core/src/editpyskills/models.py`
- Create: `packages/core/src/editpyskills/validation/__init__.py`
- Create: `packages/core/src/editpyskills/validation/compile_check.py`
- Test: `packages/core/tests/test_python_safe_edit.py`

- [ ] **Step 1: Write the failing test**

```python
import tempfile
import unittest
from pathlib import Path

from editpyskills.models import SafeEditError
from editpyskills.validation.compile_check import assert_module_snippet, validate_python_path

class CompileCheckTests(unittest.TestCase):
    def test_invalid_module_snippet_raises(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            snippet = Path(tmp) / "broken.py"
            snippet.write_text("def broken(:\n    pass\n", encoding="utf-8")
            with self.assertRaises(SafeEditError):
                assert_module_snippet(snippet)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_python_safe_edit.py" -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'editpyskills'`

- [ ] **Step 3: Write minimal implementation**

```python
# models.py
from dataclasses import dataclass

class SafeEditError(RuntimeError):
    pass

@dataclass(slots=True)
class EditResult:
    operation: str
    path: str
    formatter: str
    validated: bool
    changed: bool
    formatter_error: str | None = None
    error: str | None = None
```

```python
# validation/compile_check.py
import ast
import py_compile
from pathlib import Path
from editpyskills.models import SafeEditError

def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")

def load_snippet(path: Path) -> str:
    text = read_text(path).strip("\n")
    if not text:
        raise SafeEditError("snippet file is empty")
    return text + "\n"

def _indent_for_wrapper(text: str, prefix: str = "    ") -> str:
    return "".join(prefix + line if line.strip() else line for line in text.splitlines(keepends=True))

def assert_module_snippet(path: Path) -> str:
    text = load_snippet(path)
    try:
        ast.parse(text)
    except SyntaxError as exc:
        raise SafeEditError(str(exc)) from exc
    return text

def block_body_from_snippet(path: Path) -> str:
    text = load_snippet(path)
    wrapped = "def __snippet__():\n" + _indent_for_wrapper(text)
    try:
        module = ast.parse(wrapped)
    except SyntaxError as exc:
        raise SafeEditError(str(exc)) from exc
    function_node = module.body[0]
    if not function_node.body:
        raise SafeEditError("snippet body is empty")
    return text

def validate_python_path(path: Path) -> None:
    source = read_text(path)
    try:
        ast.parse(source)
        py_compile.compile(str(path), doraise=True)
    except Exception as exc:
        raise SafeEditError(str(exc)) from exc
```

- [ ] **Step 4: Run test to verify it passes**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_python_safe_edit.py" -v`
Expected: PASS for `CompileCheckTests`

- [ ] **Step 5: Commit checkpoint**

Run: `git rev-parse --is-inside-work-tree && git add "packages/core/src/editpyskills/__init__.py" "packages/core/src/editpyskills/models.py" "packages/core/src/editpyskills/validation/__init__.py" "packages/core/src/editpyskills/validation/compile_check.py" "packages/core/tests/test_python_safe_edit.py" && git commit -m "feat: add core validation primitives"`
Expected: if git is initialized, commit succeeds; if this workspace is still not a git repo, skip this step and continue.

### Task 2: Formatter detection and transactional replace

**Files:**
- Create: `packages/core/src/editpyskills/formatters/__init__.py`
- Create: `packages/core/src/editpyskills/formatters/detect.py`
- Create: `packages/core/src/editpyskills/validation/rollback.py`
- Test: `packages/core/tests/test_python_safe_edit.py`

- [ ] **Step 1: Write the failing tests**

```python
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

from editpyskills.models import SafeEditError
from editpyskills.formatters.detect import detect_formatter
from editpyskills.validation.rollback import apply_validated_replace

class FormatterAndRollbackTests(unittest.TestCase):
    def test_detects_declared_ruff_when_available(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pyproject.toml").write_text("[tool.ruff]\nline-length = 88\n", encoding="utf-8")
            target = root / "sample.py"
            target.write_text("x = 1\n", encoding="utf-8")
            with patch("shutil.which", side_effect=lambda name: "/tmp/ruff" if name == "ruff" else None):
                self.assertEqual(detect_formatter(root), "ruff")

    def test_transaction_keeps_original_on_validation_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "sample.py"
            original = "x = 1\n"
            target.write_text(original, encoding="utf-8")

            def fake_formatter_runner(formatter: str, temp_path: Path, cwd: Path) -> tuple[str, str | None]:
                return formatter, None

            def failing_validator(temp_path: Path) -> None:
                raise SafeEditError("compile failed")

            with self.assertRaises(SafeEditError):
                apply_validated_replace(target, "def broken(:\n", fake_formatter_runner, failing_validator, root, "none")
            self.assertEqual(target.read_text(encoding="utf-8"), original)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_python_safe_edit.py" -v`
Expected: FAIL with missing `detect_formatter` or `apply_validated_replace`

- [ ] **Step 3: Write minimal implementation**

```python
# formatters/detect.py
import os
import shutil
import subprocess
from pathlib import Path

def find_project_root(path: Path) -> Path:
    for root in [path.parent, *path.parents]:
        if any((root / name).exists() for name in ("pyproject.toml", "ruff.toml", ".ruff.toml")):
            return root
    return path.parent

def formatter_from_config(root: Path) -> str | None:
    pyproject = root / "pyproject.toml"
    if pyproject.exists():
        text = pyproject.read_text(encoding="utf-8")
        if "[tool.ruff" in text and shutil.which("ruff"):
            return "ruff"
        if "[tool.black" in text and shutil.which("black"):
            return "black"
    if any((root / name).exists() for name in ("ruff.toml", ".ruff.toml")) and shutil.which("ruff"):
        return "ruff"
    return None

def detect_formatter(root: Path) -> str:
    declared = formatter_from_config(root)
    if declared:
        return declared
    for name in ("ruff", "black"):
        if shutil.which(name):
            return name
    return "none"

def command_on_path(name: str) -> str | None:
    candidate = shutil.which(name)
    if candidate:
        return candidate
    if os.name == "nt":
        candidate = shutil.which(f"{name}.cmd")
        if candidate:
            return candidate
    return None

def run_formatter(formatter: str, temp_path: Path, cwd: Path) -> tuple[str, str | None]:
    if formatter == "none":
        return formatter, None
    executable = command_on_path(formatter)
    if not executable:
        return "none", f"{formatter} not found"
    commands = {
        "ruff": [executable, "format", str(temp_path)],
        "black": [executable, "--quiet", str(temp_path)],
    }
    result = subprocess.run(commands[formatter], cwd=str(cwd), capture_output=True, text=True)
    if result.returncode == 0:
        return formatter, None
    return "none", (result.stderr or result.stdout).strip() or f"{formatter} failed"
```

```python
# validation/rollback.py
import os
import tempfile
from pathlib import Path

def apply_validated_replace(target: Path, content: str, formatter_runner, validator, cwd: Path, formatter: str):
    with tempfile.TemporaryDirectory(prefix="python-safe-edit-") as tmp:
        temp_path = Path(tmp) / target.name
        temp_path.write_text(content, encoding="utf-8")
        formatter_used, formatter_error = formatter_runner(formatter, temp_path, cwd)
        validator(temp_path)
        os.replace(temp_path, target)
    return formatter_used, formatter_error
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_python_safe_edit.py" -v`
Expected: PASS for formatter-selection and rollback-preservation tests

- [ ] **Step 5: Commit checkpoint**

Run: `git rev-parse --is-inside-work-tree && git add "packages/core/src/editpyskills/formatters/__init__.py" "packages/core/src/editpyskills/formatters/detect.py" "packages/core/src/editpyskills/validation/rollback.py" "packages/core/tests/test_python_safe_edit.py" && git commit -m "feat: add formatter detection and transactional replace"`
Expected: if git is initialized, commit succeeds; otherwise skip.

## Chunk 2: Helper operations and CLI

### Task 3: Conservative Python edit operations

**Files:**
- Create: `packages/core/src/editpyskills/helpers/__init__.py`
- Create: `packages/core/src/editpyskills/helpers/python_safe_edit.py`
- Create: `packages/core/tests/fixture_builder.py`
- Create: `packages/core/tests/data/inserted_feature.py`
- Create: `fixtures/python/complex_fixture.py`
- Test: `packages/core/tests/test_python_safe_edit.py`

- [ ] **Step 0: Create reusable snippet fixture**

Write `packages/core/tests/data/inserted_feature.py` with exactly:

```python
def inserted_feature(flag: bool) -> str:
    if flag:
        return "enabled"
    return "disabled"
```

- [ ] **Step 1: Write the failing tests**

```python
import tempfile
import unittest
from pathlib import Path

from fixture_builder import build_complex_fixture
from editpyskills.helpers.python_safe_edit import insert_after_marker, module_insert_before_main, replace_symbol

class HelperOperationTests(unittest.TestCase):
    def test_insert_after_marker_reindents_nested_code(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = build_complex_fixture(Path(tmp) / "complex_fixture.py")
            snippet = "hook_size = len(items)\nself.event_log.append(f\"hook:{hook_size}\")\n"
            updated = insert_after_marker(target.read_text(encoding="utf-8"), "# SAFE-EDIT-HOOK", snippet)
            self.assertIn("                hook_size = len(items)", updated)
            self.assertIn("                self.event_log.append(f\"hook:{hook_size}\")", updated)

    def test_replace_symbol_rewrites_method_transactionally(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = build_complex_fixture(Path(tmp) / "complex_fixture.py")
            replacement = (
                "def orchestrate(self, items: list[int]) -> dict[str, int]:\n"
                "    values = []\n"
                "    for item in items:\n"
                "        if item <= 0:\n"
                "            continue\n"
                "        values.append(item * 10)\n"
                "    self.metrics[\"processed\"] += len(values)\n"
                "    return {\"count\": len(values), \"summary\": sum(values), \"average\": int(sum(values) / len(values)) if values else 0}\n"
            )
            updated = replace_symbol(target.read_text(encoding="utf-8"), "Orchestrator.orchestrate", replacement)
            self.assertIn("values.append(item * 10)", updated)
            self.assertNotIn("prepared = self._prepare", updated)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_python_safe_edit.py" -v`
Expected: FAIL with missing helper functions

- [ ] **Step 3: Write minimal implementation**

```python
# helpers/python_safe_edit.py
import ast
import re
from dataclasses import asdict
from pathlib import Path
from editpyskills.models import EditResult, SafeEditError
from editpyskills.formatters.detect import detect_formatter, find_project_root, run_formatter
from editpyskills.validation.compile_check import assert_module_snippet, block_body_from_snippet, load_snippet, validate_python_path
from editpyskills.validation.rollback import apply_validated_replace

def textwrap_indent(text: str, prefix: str) -> str:
    return "".join(prefix + line if line.strip() else line for line in text.splitlines(keepends=True))

def non_empty_indent(line: str, prefix: str) -> str:
    return prefix + line if line.strip() else ""

def indent_block(text: str, prefix: str) -> str:
    lines = text.strip("\n").splitlines()
    return "\n".join(non_empty_indent(line, prefix) for line in lines) + "\n"

def module_insert_before_main(original: str, snippet: str) -> str:
    lines = original.splitlines(keepends=True)
    for index, line in enumerate(lines):
        if re.match(r'^if __name__ == ["\']__main__["\']:\s*$', line.strip()):
            before = "".join(lines[:index]).rstrip("\n")
            after = "".join(lines[index:]).lstrip("\n")
            return f"{before}\n\n{snippet.strip()}\n\n{after}"
    raise SafeEditError("main guard not found")

def insert_after_marker(original: str, marker: str, snippet: str) -> str:
    lines = original.splitlines(keepends=True)
    for index, line in enumerate(lines):
        if marker in line:
            prefix = re.match(r"^(\s*)", line).group(1)
            injected = indent_block(snippet, prefix)
            return "".join(lines[: index + 1]) + injected + "".join(lines[index + 1 :])
    raise SafeEditError(f"marker not found: {marker}")

def locate_symbol_node(tree: ast.Module, symbol: str) -> ast.AST:
    owner, _, name = symbol.partition(".")
    if name:
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and node.name == owner:
                for child in node.body:
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) and child.name == name:
                        return child
        raise SafeEditError(f"symbol not found: {symbol}")
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == owner:
            return node
    raise SafeEditError(f"symbol not found: {symbol}")

def replace_symbol(original: str, symbol: str, snippet: str) -> str:
    tree = ast.parse(original)
    node = locate_symbol_node(tree, symbol)
    if not getattr(node, "end_lineno", None):
        raise SafeEditError("symbol location data missing")
    lines = original.splitlines()
    prefix = re.match(r"^(\s*)", lines[node.lineno - 1]).group(1)
    replacement = indent_block(snippet, prefix).rstrip("\n").splitlines()
    return "\n".join(lines[: node.lineno - 1] + replacement + lines[node.end_lineno :]) + "\n"

def handle_insert_before_main(args) -> dict[str, object]:
    target = Path(args.path)
    snippet = assert_module_snippet(Path(args.snippet_file))
    updated = module_insert_before_main(target.read_text(encoding="utf-8"), snippet)
    root = find_project_root(target)
    formatter = detect_formatter(root)
    formatter_used, formatter_error = apply_validated_replace(target, updated, run_formatter, validate_python_path, root, formatter)
    return asdict(EditResult(operation="insert-before-main", path=str(target), formatter=formatter_used, validated=True, changed=True, formatter_error=formatter_error))

def handle_insert_after_marker(args) -> dict[str, object]:
    target = Path(args.path)
    snippet = block_body_from_snippet(Path(args.snippet_file))
    updated = insert_after_marker(target.read_text(encoding="utf-8"), args.marker, snippet)
    root = find_project_root(target)
    formatter = detect_formatter(root)
    formatter_used, formatter_error = apply_validated_replace(target, updated, run_formatter, validate_python_path, root, formatter)
    return asdict(EditResult(operation="insert-after-marker", path=str(target), formatter=formatter_used, validated=True, changed=True, formatter_error=formatter_error))

def handle_replace_symbol(args) -> dict[str, object]:
    target = Path(args.path)
    snippet = assert_module_snippet(Path(args.snippet_file))
    updated = replace_symbol(target.read_text(encoding="utf-8"), args.symbol, snippet)
    root = find_project_root(target)
    formatter = detect_formatter(root)
    formatter_used, formatter_error = apply_validated_replace(target, updated, run_formatter, validate_python_path, root, formatter)
    return asdict(EditResult(operation="replace-symbol", path=str(target), formatter=formatter_used, validated=True, changed=True, formatter_error=formatter_error))
```

```python
# fixture_builder.py
from pathlib import Path

CORE_MODULE = '''from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from statistics import mean

@dataclass(slots=True)
class TaskRecord:
    key: str
    payload: list[int]
    tags: tuple[str, ...] = ()
    metadata: dict[str, int] = field(default_factory=dict)

    def normalized(self) -> list[int]:
        cleaned = [value for value in self.payload if value >= 0]
        return sorted(cleaned)

class Orchestrator:
    def __init__(self, name: str) -> None:
        self.name = name
        self.metrics = {"processed": 0, "errors": 0}
        self.event_log: list[str] = []

    def orchestrate(self, items: list[int]) -> dict[str, int]:
        processed: list[int] = []
        for index, item in enumerate(items):
            try:
                prepared = self._prepare(item, index)
                # SAFE-EDIT-HOOK
                if prepared["status"] == "skip":
                    self.event_log.append(f"skip:{item}")
                    continue
                processed.append(prepared["value"])
            except ValueError as exc:
                self.metrics["errors"] += 1
                self.event_log.append(f"error:{item}:{exc}")
        self.metrics["processed"] += len(processed)
        summary = sum(processed)
        average = int(mean(processed)) if processed else 0
        return {"count": len(processed), "summary": summary, "average": average}

    def _prepare(self, item: int, index: int) -> dict[str, int | str]:
        if item < 0:
            raise ValueError("negative values are not supported")
        if item == 0:
            return {"status": "skip", "value": 0}
        multiplier = (index % 3) + 1
        return {"status": "ok", "value": item * multiplier}

if __name__ == "__main__":
    print(Orchestrator("demo").orchestrate([0, 1, 2, 3]))
'''

def _helper_block(index: int) -> str:
    return f"""
def generated_helper_{index}(values: list[int]) -> tuple[int, int]:
    total = 0
    balance = 0
    for position, value in enumerate(values):
        weight = (position % 4) + 1
        if value % 2 == 0:
            total += value * weight
        else:
            balance -= value
    if total > 250:
        total -= {index}
    return total, balance
""".strip()

def build_complex_fixture(path: Path, helper_count: int = 90) -> Path:
    sections = [CORE_MODULE.strip()]
    for index in range(helper_count):
        sections.append(_helper_block(index))
    full_source = "\n\n".join(sections) + "\n"
    path.write_text(full_source, encoding="utf-8")
    return path
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_python_safe_edit.py" -v`
Expected: PASS for insert-before-main, insert-after-marker, replace-symbol, and invalid-snippet rollback tests

- [ ] **Step 5: Commit checkpoint**

Run: `git rev-parse --is-inside-work-tree && git add "packages/core/src/editpyskills/helpers/__init__.py" "packages/core/src/editpyskills/helpers/python_safe_edit.py" "packages/core/tests/fixture_builder.py" "packages/core/tests/data/inserted_feature.py" "fixtures/python/complex_fixture.py" "packages/core/tests/test_python_safe_edit.py" && git commit -m "feat: add conservative python edit operations"`
Expected: if git is initialized, commit succeeds; otherwise skip.

### Task 4: CLI wiring and JSON contract

**Files:**
- Create: `packages/core/src/editpyskills/cli.py`
- Modify: `packages/core/tests/test_python_safe_edit.py`

- [ ] **Step 1: Write the failing CLI tests**

```python
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    target = build_complex_fixture(root / "complex_fixture.py")
    snippet = root / "inserted_feature.py"
    snippet.write_text(
        "def inserted_feature(flag: bool) -> str:\n"
        "    if flag:\n"
        "        return \"enabled\"\n"
        "    return \"disabled\"\n",
        encoding="utf-8",
    )
    env = os.environ.copy()
    env["PYTHONPATH"] = "packages/core/src"
    command = [
        sys.executable,
        "-m",
        "editpyskills.cli",
        "--json",
        "insert-before-main",
        "--path",
        str(target),
        "--snippet-file",
        str(snippet),
    ]
    result = subprocess.run(command, capture_output=True, text=True, env=env)
    payload = json.loads(result.stdout.strip() or result.stderr.strip())
    self.assertEqual(result.returncode, 0)
    self.assertTrue(payload["validated"])
    self.assertEqual(payload["operation"], "insert-before-main")
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_python_safe_edit.py" -v`
Expected: FAIL with `No module named editpyskills.cli`

- [ ] **Step 3: Write minimal implementation**

```python
# cli.py
import argparse
import json
from editpyskills.helpers.python_safe_edit import handle_insert_after_marker, handle_insert_before_main, handle_replace_symbol

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Conservative Python editing helper")
    parser.add_argument("--json", action="store_true", help="emit JSON output")
    subparsers = parser.add_subparsers(dest="command", required=True)

    before_main = subparsers.add_parser("insert-before-main")
    before_main.add_argument("--path", required=True)
    before_main.add_argument("--snippet-file", required=True)
    before_main.set_defaults(handler=handle_insert_before_main)

    after_marker = subparsers.add_parser("insert-after-marker")
    after_marker.add_argument("--path", required=True)
    after_marker.add_argument("--marker", required=True)
    after_marker.add_argument("--snippet-file", required=True)
    after_marker.set_defaults(handler=handle_insert_after_marker)

    replace = subparsers.add_parser("replace-symbol")
    replace.add_argument("--path", required=True)
    replace.add_argument("--symbol", required=True)
    replace.add_argument("--snippet-file", required=True)
    replace.set_defaults(handler=handle_replace_symbol)
    return parser

def emit(payload: dict[str, object], code: int) -> int:
    print(json.dumps(payload, ensure_ascii=False))
    return code

def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return emit(args.handler(args), 0)
    except Exception as exc:
        return emit({"operation": getattr(args, "command", "unknown"), "path": str(getattr(args, "path", "")), "formatter": "none", "validated": False, "changed": False, "error": str(exc)}, 1)

if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 4: Run the full suite to verify it passes**

Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_python_safe_edit.py" -v`
Expected: PASS for the full Phase 1 suite, including CLI JSON payload checks

- [ ] **Step 5: Commit checkpoint**

Run: `git rev-parse --is-inside-work-tree && git add "packages/core/src/editpyskills/cli.py" "packages/core/tests/test_python_safe_edit.py" && git commit -m "feat: add python safe edit cli"`
Expected: if git is initialized, commit succeeds; otherwise skip.

## Final verification

- Run: `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_python_safe_edit.py" -v`
- Run: `PYTHONPATH="packages/core/src" python -m editpyskills.cli --json insert-before-main --path "fixtures/python/complex_fixture.py" --snippet-file "packages/core/tests/data/inserted_feature.py"`
  Expected: exit code is `0`; stdout is valid JSON; `operation` is `insert-before-main`; `validated` is `true`; `changed` is `true`.
- Read `README.md` and `DESIGN.md`; if the created file tree or stage wording is now inaccurate, update them in the same implementation session.

## Execution notes

- Use `@superpowers:test-driven-development` for each task.
- Use `@python-safe-editing` when modifying existing Python files during follow-up refactors.
- Do not add `router/`, `adapters/`, installer, plugin, or merge-module work in this plan.
