import ast
import re
from dataclasses import asdict
from pathlib import Path

from editpyskills.formatters.detect import detect_formatter, find_project_root
from editpyskills.models import EditResult, SafeEditError
from editpyskills.validation.compile_check import (
    assert_module_snippet,
    block_body_from_snippet,
    load_snippet,
    validate_python_path,
)
from editpyskills.validation.rollback import apply_validated_replace


_MAIN_GUARD_PATTERN = re.compile(r'^if __name__ == ["\']__main__["\']:\s*$')


def _detect_newline(text: str) -> str:
    return "\r\n" if "\r\n" in text else "\n"


def _normalize_newlines(text: str, newline: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", newline)


def _ensure_trailing_newline(text: str, newline: str = "\n") -> str:
    normalized = _normalize_newlines(text, newline)
    return normalized if normalized.endswith(newline) else normalized + newline


def _indent_block(text: str, prefix: str, newline: str = "\n") -> str:
    normalized = _ensure_trailing_newline(text, newline).splitlines(keepends=True)
    return "".join(f"{prefix}{line}" if line.strip() else line for line in normalized)


def module_insert_before_main(original: str, snippet: str) -> str:
    newline = _detect_newline(original)
    lines = original.splitlines(keepends=True)
    snippet_text = _ensure_trailing_newline(snippet, newline).removesuffix(newline)
    for index, line in enumerate(lines):
        if _MAIN_GUARD_PATTERN.match(line.strip()):
            before = "".join(lines[:index]).rstrip("\r\n")
            after = "".join(lines[index:]).lstrip("\r\n")
            if before:
                return f"{before}{newline}{newline}{snippet_text}{newline}{newline}{after}"
            return f"{snippet_text}{newline}{newline}{after}"
    raise SafeEditError("main guard not found")


def insert_after_marker(original: str, marker: str, snippet: str) -> str:
    newline = _detect_newline(original)
    lines = original.splitlines(keepends=True)
    for index, line in enumerate(lines):
        if line.strip() == marker:
            prefix = re.match(r"^(\s*)", line).group(1)
            injected = _indent_block(block_body_from_snippet(snippet), prefix, newline)
            return "".join(lines[: index + 1]) + injected + "".join(lines[index + 1 :])
    raise SafeEditError(f"marker not found: {marker}")


def locate_symbol_node(tree: ast.Module, symbol: str) -> ast.AST:
    owner, separator, member = symbol.partition(".")
    if separator:
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and node.name == owner:
                for child in node.body:
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) and child.name == member:
                        return child
        raise SafeEditError(f"symbol not found: {symbol}")

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == owner:
            return node
    raise SafeEditError(f"symbol not found: {symbol}")


def replace_symbol(original: str, symbol: str, snippet: str) -> str:
    newline = _detect_newline(original)
    tree = ast.parse(original)
    node = locate_symbol_node(tree, symbol)
    end_lineno = getattr(node, "end_lineno", None)
    if end_lineno is None:
        raise SafeEditError("symbol location data missing")

    original_lines = original.splitlines()
    base_indent = re.match(r"^(\s*)", original_lines[node.lineno - 1]).group(1)
    replacement_source = assert_module_snippet(snippet)
    replacement_tree = ast.parse(replacement_source)
    if len(replacement_tree.body) != 1:
        raise SafeEditError("replacement snippet must contain exactly one symbol definition")
    replacement_node = replacement_tree.body[0]
    if type(replacement_node) is not type(node):
        raise SafeEditError("replacement snippet kind does not match target symbol")
    if not isinstance(replacement_node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        raise SafeEditError("replacement snippet must define a function symbol")
    target_name = symbol.partition(".")[2] or symbol.partition(".")[0]
    if replacement_node.name != target_name:
        raise SafeEditError(f"replacement snippet defines {replacement_node.name}, expected {target_name}")

    replacement_lines = _indent_block(replacement_source, base_indent, newline).removesuffix(newline).splitlines()
    updated_lines = original_lines[: node.lineno - 1] + replacement_lines + original_lines[end_lineno:]
    return newline.join(updated_lines) + newline


def _build_result(
    *,
    operation: str,
    path: Path,
    formatter: str,
    formatter_error: str | None,
) -> dict[str, object]:
    return asdict(
        EditResult(
            operation=operation,
            path=str(path),
            formatter=formatter,
            validated=True,
            changed=True,
            formatter_error=formatter_error,
            error=None,
        )
    )


def handle_insert_before_main(args) -> dict[str, object]:
    target = validate_python_path(args.path)
    project_root = find_project_root(target)
    snippet = assert_module_snippet(load_snippet(Path(args.snippet_file)))
    updated = module_insert_before_main(target.read_text(encoding="utf-8"), snippet)
    formatter = detect_formatter(project_root)
    formatter_used, formatter_error = apply_validated_replace(
        target_path=target,
        new_text=updated,
        formatter=formatter,
        validator=validate_python_path,
    )
    return _build_result(
        operation="insert-before-main",
        path=target,
        formatter=formatter_used,
        formatter_error=formatter_error,
    )


def handle_insert_after_marker(args) -> dict[str, object]:
    target = validate_python_path(args.path)
    project_root = find_project_root(target)
    snippet = load_snippet(Path(args.snippet_file))
    updated = insert_after_marker(target.read_text(encoding="utf-8"), args.marker, snippet)
    formatter = detect_formatter(project_root)
    formatter_used, formatter_error = apply_validated_replace(
        target_path=target,
        new_text=updated,
        formatter=formatter,
        validator=validate_python_path,
    )
    return _build_result(
        operation="insert-after-marker",
        path=target,
        formatter=formatter_used,
        formatter_error=formatter_error,
    )


def handle_replace_symbol(args) -> dict[str, object]:
    target = validate_python_path(args.path)
    project_root = find_project_root(target)
    snippet = assert_module_snippet(load_snippet(Path(args.snippet_file)))
    updated = replace_symbol(target.read_text(encoding="utf-8"), args.symbol, snippet)
    formatter = detect_formatter(project_root)
    formatter_used, formatter_error = apply_validated_replace(
        target_path=target,
        new_text=updated,
        formatter=formatter,
        validator=validate_python_path,
    )
    return _build_result(
        operation="replace-symbol",
        path=target,
        formatter=formatter_used,
        formatter_error=formatter_error,
    )
