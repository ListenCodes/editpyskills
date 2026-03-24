from __future__ import annotations

import json
import sys
from pathlib import Path

_STRUCTURAL_PROMPT_HINTS = (
    "refactor",
    "rewrite",
    "restructure",
    "extract",
    "replace symbol",
    "rename symbol",
    "helper class",
    "helper classes",
    "helper function",
    "helper functions",
)

_STRUCTURAL_EDIT_HINTS = (
    "\nclass ",
    "\ndef ",
    "\nasync def ",
    "if __name__ ==",
)

_SMALL_EDIT_TEXT_LIMIT = 400
_STRUCTURAL_WRITE_LINE_LIMIT = 40

_USER_PROMPT_SUBMIT_PLANNING_GUIDANCE = (
    "This prompt likely matches a heuristic for structural Python work, so consider the "
    "installer-managed python-safe-editing workflow instead of ad-hoc Edit/Write steps. "
    "If the task looks like helper-module extraction or a skill-handoff, treat this as "
    "planning guidance rather than an authoritative classifier. The supported operations may "
    "include replace-symbol, insert-before-main, and insert-after-marker when they fit the job; "
    "supported operations stay heuristic rather than mandatory."
)

_STRUCTURAL_PRE_TOOL_REROUTE_GUIDANCE = (
    "Prefer the installer-managed python-safe-editing workflow instead of ad-hoc Edit/Write "
    "for structural Python changes. If the request has one of the supported operations and the "
    "required structured fields, route it to helper-module. Otherwise keep the change in safe-edit "
    "planning and use skill-handoff instead of inventing helper arguments."
)


def handle_user_prompt_submit(payload: dict[str, object]) -> dict[str, object] | None:
    prompt = str(payload.get("prompt", ""))
    lowered = prompt.lower()

    if ".py" not in lowered:
        return None
    if not any(hint in lowered for hint in _STRUCTURAL_PROMPT_HINTS):
        return None

    additional_context = _USER_PROMPT_SUBMIT_PLANNING_GUIDANCE
    return {
        "hookSpecificOutput": {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": additional_context,
        }
    }


def handle_pre_tool_use(payload: dict[str, object]) -> dict[str, object] | None:
    tool_name = str(payload.get("tool_name", ""))
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return None

    target_path = _extract_target_path(tool_input)
    if not _is_python_target(target_path):
        return None

    if tool_name == "Edit":
        if _is_structural_edit(tool_input):
            return _ask_response(
                "Structural Python edits should be reviewed before changing code blocks.",
                additional_context=_STRUCTURAL_PRE_TOOL_REROUTE_GUIDANCE,
            )
        return _allow_response("Small Python text edit is within direct-edit policy.")

    if tool_name == "Write":
        if _is_large_or_structural_write(tool_input):
            return _ask_response(
                "Large Python writes should be confirmed before replacing file contents.",
                additional_context=_STRUCTURAL_PRE_TOOL_REROUTE_GUIDANCE,
            )
        return _allow_response("Small Python write is within direct-edit policy.")

    return None


def main(argv: list[str] | None = None) -> int:
    del argv
    payload = json.load(sys.stdin)
    event_name = payload.get("hook_event_name")

    if event_name == "UserPromptSubmit":
        result = handle_user_prompt_submit(payload)
    elif event_name == "PreToolUse":
        result = handle_pre_tool_use(payload)
    else:
        result = None

    json.dump(result if result is not None else {}, sys.stdout, ensure_ascii=False)
    sys.stdout.write("\n")
    return 0


def _extract_target_path(tool_input: dict[str, object]) -> str:
    value = tool_input.get("file_path")
    if isinstance(value, str):
        return value
    return ""


def _is_python_target(target_path: str) -> bool:
    return Path(target_path).suffix.lower() == ".py"


def _is_structural_edit(tool_input: dict[str, object]) -> bool:
    old_string = str(tool_input.get("old_string", ""))
    new_string = str(tool_input.get("new_string", ""))
    replace_all = bool(tool_input.get("replace_all", False))

    if replace_all:
        return True
    if len(old_string) > _SMALL_EDIT_TEXT_LIMIT or len(new_string) > _SMALL_EDIT_TEXT_LIMIT:
        return True
    if old_string.count("\n") >= 3 or new_string.count("\n") >= 3:
        return True
    return any(hint in new_string for hint in _STRUCTURAL_EDIT_HINTS)


def _is_large_or_structural_write(tool_input: dict[str, object]) -> bool:
    content = str(tool_input.get("content", ""))
    if not content:
        return False
    line_count = content.count("\n") + 1
    if line_count >= _STRUCTURAL_WRITE_LINE_LIMIT:
        return True
    return any(hint in content for hint in _STRUCTURAL_EDIT_HINTS)


def _allow_response(reason: str) -> dict[str, object]:
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "allow",
            "permissionDecisionReason": reason,
        }
    }


def _ask_response(reason: str, additional_context: str | None = None) -> dict[str, object]:
    output = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": reason,
        }
    }
    if additional_context is not None:
        output["hookSpecificOutput"]["additionalContext"] = additional_context
    return output


if __name__ == "__main__":
    raise SystemExit(main())
