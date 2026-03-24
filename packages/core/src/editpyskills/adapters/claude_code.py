from dataclasses import dataclass

from editpyskills.adapters.base import AdapterAction, HelperModuleInvocation, build_helper_argv
from editpyskills.router.classifier import RoutingRequest
from editpyskills.router.policy import decide_route


@dataclass(slots=True)
class ClaudeCodeContext:
    instruction: str
    target_path: str
    operation_hint: str | None = None
    marker: str | None = None
    symbol: str | None = None
    snippet_file: str | None = None
    selection_line_count: int | None = None


def to_routing_request(context: ClaudeCodeContext) -> RoutingRequest:
    return RoutingRequest(
        host="claude-code",
        instruction=context.instruction,
        target_path=context.target_path,
        operation_hint=context.operation_hint,
        marker=context.marker,
        symbol=context.symbol,
        snippet_file=context.snippet_file,
        selection_line_count=context.selection_line_count,
    )


def build_claude_code_action(context: ClaudeCodeContext) -> AdapterAction:
    request = to_routing_request(context)
    decision = decide_route(request)

    if decision.strategy == "direct-edit":
        return AdapterAction(
            host="claude-code",
            strategy="direct-edit",
            execution="direct-edit",
            reasons=decision.reasons,
            helper=None,
        )

    if decision.operation is not None and decision.structured_fields_complete:
        return AdapterAction(
            host="claude-code",
            strategy="safe-edit",
            execution="helper-module",
            reasons=decision.reasons,
            helper=HelperModuleInvocation(
                module="editpyskills.cli",
                argv=build_helper_argv(request, decision.operation),
            ),
        )

    return AdapterAction(
        host="claude-code",
        strategy="safe-edit",
        execution="skill-handoff",
        reasons=decision.reasons,
        helper=None,
    )
