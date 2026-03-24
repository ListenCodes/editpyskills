from dataclasses import dataclass

from editpyskills.router.classifier import RoutingRequest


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


_OPERATION_ARGUMENTS: dict[str, tuple[tuple[str, str], ...]] = {
    "insert-before-main": (("snippet_file", "--snippet-file"),),
    "insert-after-marker": (("marker", "--marker"), ("snippet_file", "--snippet-file")),
    "replace-symbol": (("symbol", "--symbol"), ("snippet_file", "--snippet-file")),
}

_OPERATION_ERRORS = {
    "insert-before-main": "insert-before-main requires snippet_file",
    "insert-after-marker": "insert-after-marker requires marker and snippet_file",
    "replace-symbol": "replace-symbol requires symbol and snippet_file",
}


def build_helper_argv(request: RoutingRequest, operation: str) -> tuple[str, ...]:
    argument_fields = _OPERATION_ARGUMENTS.get(operation)
    if argument_fields is None:
        raise ValueError(f"Unsupported helper operation: {operation}")

    missing_fields = [field_name for field_name, _ in argument_fields if getattr(request, field_name) is None]
    if missing_fields:
        raise ValueError(_OPERATION_ERRORS[operation])

    argv = ["--json", operation, "--path", request.target_path]
    for field_name, flag in argument_fields:
        argv.extend([flag, getattr(request, field_name)])

    return tuple(argv)
