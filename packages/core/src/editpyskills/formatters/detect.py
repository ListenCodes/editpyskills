import shutil
import subprocess
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover
    tomllib = None


FORMATTERS = ("ruff", "black")
PROJECT_MARKERS = ("pyproject.toml", "ruff.toml", ".ruff.toml")


def command_on_path(command: str) -> bool:
    return shutil.which(command) is not None


def find_project_root(path: str | Path) -> Path:
    current = Path(path)
    if current.is_file():
        current = current.parent
    current = current.resolve()
    for candidate in (current, *current.parents):
        if any((candidate / marker).exists() for marker in PROJECT_MARKERS):
            return candidate
    return current


def formatter_from_config(path: str | Path) -> str | None:
    project_root = find_project_root(path)
    if (project_root / "ruff.toml").exists() or (project_root / ".ruff.toml").exists():
        return "ruff"

    pyproject_path = project_root / "pyproject.toml"
    if not pyproject_path.exists() or tomllib is None:
        return None
    data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
    tool_config = data.get("tool", {})
    for formatter in FORMATTERS:
        if formatter in tool_config:
            return formatter
    return None


def detect_formatter(path: str | Path) -> str:
    configured = formatter_from_config(path)
    if configured and command_on_path(configured):
        return configured
    for formatter in FORMATTERS:
        if command_on_path(formatter):
            return formatter
    return "none"


def run_formatter(path: str | Path, formatter: str | None = None) -> tuple[str, str | None]:
    selected = formatter or detect_formatter(path)
    if selected == "none":
        return ("none", None)

    path_obj = Path(path)
    command = [selected, "format", str(path_obj)] if selected == "ruff" else [selected, str(path_obj)]
    try:
        completed = subprocess.run(command, capture_output=True, text=True, check=False)
    except FileNotFoundError:
        return (selected, f"{selected} command not found")
    if completed.returncode == 0:
        return (selected, None)

    error = (completed.stderr or completed.stdout).strip() or f"{selected} failed"
    return (selected, error)
