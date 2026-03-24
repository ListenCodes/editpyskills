from dataclasses import dataclass


class SafeEditError(RuntimeError):
    """Raised when safe-edit validation fails."""


@dataclass(slots=True)
class EditResult:
    operation: str
    path: str
    formatter: str
    validated: bool
    changed: bool
    formatter_error: str | None = None
    error: str | None = None
