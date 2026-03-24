from dataclasses import dataclass
from pathlib import Path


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


_SUPPORTED_SAFE_EDIT_OPERATIONS = {
    "insert-before-main",
    "insert-after-marker",
    "replace-symbol",
}

_SIMPLE_LOW_RISK_PATTERNS = (
    "typo",
    "docstring",
    "comment",
    "whitespace",
)

_COMPLEXITY_HINT_PATTERNS = (
    "replace",
    "rewrite",
    "refactor",
    "restructure",
    "insert",
)


def classify_request(request: RoutingRequest) -> RequestClassification:
    is_python_target = Path(request.target_path).suffix.lower() == ".py"
    reasons: list[str] = []
    requested_operation = request.operation_hint
    safe_edit_candidate = False
    complexity = "complex"

    if request.operation_hint in _SUPPORTED_SAFE_EDIT_OPERATIONS:
        safe_edit_candidate = True
        reasons.append("explicit-operation")
        complexity = "complex"

    instruction = request.instruction.lower()
    is_single_line_low_risk = (
        is_python_target
        and request.selection_line_count == 1
        and any(pattern in instruction for pattern in _SIMPLE_LOW_RISK_PATTERNS)
    )
    if is_single_line_low_risk:
        complexity = "simple"
        if not safe_edit_candidate:
            reasons.append("low-risk-python-edit")
    elif any(pattern in instruction for pattern in _COMPLEXITY_HINT_PATTERNS):
        complexity = "complex"
        reasons.append("freeform-complexity-hint")

    if is_python_target:
        reasons.append("python-target")
    else:
        reasons.append("non-python-target")

    return RequestClassification(
        is_python_target=is_python_target,
        complexity=complexity,
        safe_edit_candidate=safe_edit_candidate,
        requested_operation=requested_operation,
        reasons=tuple(reasons),
    )
