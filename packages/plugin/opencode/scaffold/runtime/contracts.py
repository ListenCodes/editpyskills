from __future__ import annotations

from collections.abc import Mapping

from editpyskills.adapters.base import AdapterAction
from editpyskills.adapters.opencode import OpenCodeContext

_OPTIONAL_STRING_FIELDS = (
    "operation_hint",
    "marker",
    "symbol",
    "snippet_file",
)


def _require_non_empty_string(raw: Mapping[str, object], field_name: str) -> str:
    value = raw.get(field_name)
    if not isinstance(value, str) or not value:
        raise ValueError(f"{field_name} is required")
    return value


def _validate_optional_string_field(raw: Mapping[str, object], field_name: str) -> str | None:
    if field_name not in raw:
        return None
    value = raw[field_name]
    if not isinstance(value, str) or not value:
        raise ValueError(f"{field_name} must be a non-empty string")
    return value


def payload_to_context(raw: dict[str, object]) -> OpenCodeContext:
    if not isinstance(raw, Mapping):
        raise ValueError("payload must be a mapping")

    known_fields: dict[str, object] = {
        "instruction": _require_non_empty_string(raw, "instruction"),
        "target_path": _require_non_empty_string(raw, "target_path"),
    }

    for field_name in _OPTIONAL_STRING_FIELDS:
        value = _validate_optional_string_field(raw, field_name)
        if value is not None:
            known_fields[field_name] = value

    if "selection_line_count" in raw:
        selection_line_count = raw["selection_line_count"]
        if selection_line_count is not None and not isinstance(selection_line_count, int):
            raise ValueError("selection_line_count must be an int or None")
        known_fields["selection_line_count"] = selection_line_count

    return OpenCodeContext(**known_fields)


def action_to_payload(action: AdapterAction) -> dict[str, object]:
    payload: dict[str, object] = {
        "host": action.host,
        "strategy": action.strategy,
        "execution": action.execution,
        "reasons": list(action.reasons),
    }
    if action.helper is not None:
        payload["helper_module"] = action.helper.module
        payload["helper_argv"] = list(action.helper.argv)
    return payload


def error_payload(kind: str, message: str) -> dict[str, object]:
    return {
        "kind": kind,
        "message": message,
    }
