from dataclasses import dataclass

from editpyskills.adapters.base import AdapterAction, HelperModuleInvocation, build_helper_argv
from editpyskills.router.classifier import RoutingRequest
from editpyskills.router.policy import decide_route


@dataclass(slots=True)
class OpenCodeContext:
    instruction: str
    target_path: str
    operation_hint: str | None = None
    marker: str | None = None
    symbol: str | None = None
    snippet_file: str | None = None
    selection_line_count: int | None = None


def to_routing_request(context: OpenCodeContext) -> RoutingRequest:
    return RoutingRequest(
        host="opencode",
        instruction=context.instruction,
        target_path=context.target_path,
        operation_hint=context.operation_hint,
        marker=context.marker,
        symbol=context.symbol,
        snippet_file=context.snippet_file,
        selection_line_count=context.selection_line_count,
    )


def build_opencode_action(context: OpenCodeContext) -> AdapterAction:
    request = to_routing_request(context)
    decision = decide_route(request)
    reasons = (*decision.reasons, "integration-point-assumed", "host-verification-missing")

    if decision.strategy == "direct-edit":
        return AdapterAction(
            host="opencode",
            strategy="direct-edit",
            execution="direct-edit",
            reasons=reasons,
            helper=None,
        )

    if decision.operation is not None and decision.structured_fields_complete:
        return AdapterAction(
            host="opencode",
            strategy="safe-edit",
            execution="helper-module",
            reasons=reasons,
            helper=HelperModuleInvocation(
                module="editpyskills.cli",
                argv=build_helper_argv(request, decision.operation),
            ),
        )

    return AdapterAction(
        host="opencode",
        strategy="safe-edit",
        execution="skill-handoff",
        reasons=reasons,
        helper=None,
    )
