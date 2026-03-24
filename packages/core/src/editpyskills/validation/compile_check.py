import ast
import py_compile
from pathlib import Path

from editpyskills.models import SafeEditError


def read_text(path: Path) -> str:
    return Path(path).read_text(encoding="utf-8")


def load_snippet(snippet: str | Path) -> str:
    if isinstance(snippet, Path):
        return read_text(snippet)
    return snippet


def _indent_for_wrapper(snippet: str) -> str:
    lines = snippet.splitlines()
    return "\n".join(f"    {line}" if line else "" for line in lines)


def assert_module_snippet(snippet: str | Path) -> str:
    text = load_snippet(snippet)
    if not text or not text.strip():
        raise SafeEditError("Snippet must not be empty.")
    try:
        ast.parse(text)
    except SyntaxError as exc:
        raise SafeEditError("Snippet is not valid Python.") from exc
    return text


def block_body_from_snippet(snippet: str | Path) -> str:
    """Validate block-body syntax and return the original snippet text."""
    text = load_snippet(snippet)
    if not text or not text.strip():
        raise SafeEditError("Snippet body must not be empty.")
    wrapped = f"def __snippet__():\n{_indent_for_wrapper(text)}\n"
    try:
        module = ast.parse(wrapped)
    except SyntaxError as exc:
        raise SafeEditError("Snippet is not valid block Python.") from exc
    body = module.body[0].body
    if not body:
        raise SafeEditError("Snippet body must not be empty.")
    return text


def validate_python_path(path: str | Path) -> Path:
    file_path = Path(path)
    source = read_text(file_path)
    try:
        ast.parse(source, filename=str(file_path))
    except SyntaxError as exc:
        raise SafeEditError(f"Invalid Python source: {file_path}") from exc
    try:
        py_compile.compile(str(file_path), doraise=True)
    except py_compile.PyCompileError as exc:
        raise SafeEditError(f"Python compilation failed: {file_path}") from exc
    return file_path
