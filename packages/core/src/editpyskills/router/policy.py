from dataclasses import dataclass

from editpyskills.router.classifier import RoutingRequest, classify_request


_REQUIRED_FIELDS_BY_OPERATION = {
    "insert-before-main": ("snippet_file",),
    "insert-after-marker": ("marker", "snippet_file"),
    "replace-symbol": ("symbol", "snippet_file"),
}


@dataclass(slots=True)
class RouteDecision:
    strategy: str
    operation: str | None
    structured_fields_complete: bool
    reasons: tuple[str, ...]


def decide_route(request: RoutingRequest) -> RouteDecision:
    classification = classify_request(request)

    if not classification.is_python_target or classification.complexity == "simple":
        return RouteDecision(
            strategy="direct-edit",
            operation=None,
            structured_fields_complete=False,
            reasons=classification.reasons,
        )

    if classification.safe_edit_candidate and classification.requested_operation is not None:
        required_fields = _REQUIRED_FIELDS_BY_OPERATION.get(
            classification.requested_operation,
            ()
        )
        structured_fields_complete = all(
            getattr(request, field_name) is not None for field_name in required_fields
        )
        return RouteDecision(
            strategy="safe-edit",
            operation=classification.requested_operation,
            structured_fields_complete=structured_fields_complete,
            reasons=classification.reasons,
        )

    return RouteDecision(
        strategy="safe-edit",
        operation=None,
        structured_fields_complete=False,
        reasons=classification.reasons,
    )
