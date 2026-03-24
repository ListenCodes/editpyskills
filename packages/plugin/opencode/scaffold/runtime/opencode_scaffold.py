from __future__ import annotations

import argparse
import json
import sys

from editpyskills.adapters.opencode import build_opencode_action

from .contracts import action_to_payload, error_payload, payload_to_context


class _ArgumentParseError(ValueError):
    pass


class _ArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise _ArgumentParseError(message)


def main(argv: list[str] | None = None) -> int:
    try:
        args = _parse_args(argv)
        payload = _load_payload(args)
        context = payload_to_context(payload)
    except _ArgumentParseError as exc:
        return _emit_error(2, "invalid-argument", str(exc))
    except argparse.ArgumentError as exc:
        return _emit_error(2, "invalid-argument", str(exc))
    except json.JSONDecodeError as exc:
        return _emit_error(2, "invalid-argument", f"invalid JSON: {exc.msg}")
    except ValueError as exc:
        return _emit_error(2, "invalid-payload", str(exc))

    try:
        action = build_opencode_action(context)
        action_payload = action_to_payload(action)
    except Exception as exc:
        return _emit_error(1, "runtime-failure", str(exc))

    return _emit_ok(action_payload)


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = _ArgumentParser(add_help=False)
    parser.add_argument("--payload-json")
    return parser.parse_args(argv)


def _load_payload(args: argparse.Namespace) -> dict[str, object]:
    if args.payload_json is not None:
        payload = json.loads(args.payload_json)
    else:
        payload = json.load(sys.stdin)

    if not isinstance(payload, dict):
        raise ValueError("payload must be a mapping")
    return payload


def _emit_ok(action: dict[str, object]) -> int:
    _write_json({"ok": True, "action": action})
    return 0


def _emit_error(exit_code: int, kind: str, message: str) -> int:
    _write_json({"ok": False, "error": error_payload(kind, message)})
    return exit_code


def _write_json(payload: dict[str, object]) -> None:
    json.dump(payload, sys.stdout, ensure_ascii=False, sort_keys=True)
    sys.stdout.write("\n")
