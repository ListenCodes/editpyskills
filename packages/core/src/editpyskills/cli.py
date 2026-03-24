import argparse
import json
import sys
from dataclasses import asdict

from editpyskills.helpers.python_safe_edit import (
    handle_insert_after_marker,
    handle_insert_before_main,
    handle_replace_symbol,
)
from editpyskills.models import EditResult

_COMMANDS = {"insert-before-main", "insert-after-marker", "replace-symbol"}


class CliArgumentError(RuntimeError):
    def __init__(self, parser: argparse.ArgumentParser, message: str) -> None:
        super().__init__(message)
        self.parser = parser
        self.message = message


class CliArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise CliArgumentError(self, message)


def build_parser() -> argparse.ArgumentParser:
    parser = CliArgumentParser(prog="editpyskills.cli")
    parser.add_argument("--json", action="store_true", help="emit JSON output")
    subparsers = parser.add_subparsers(dest="command", required=True, parser_class=CliArgumentParser)

    before_main = subparsers.add_parser("insert-before-main")
    before_main.add_argument("--path", required=True)
    before_main.add_argument("--snippet-file", required=True)
    before_main.set_defaults(handler=handle_insert_before_main)

    after_marker = subparsers.add_parser("insert-after-marker")
    after_marker.add_argument("--path", required=True)
    after_marker.add_argument("--marker", required=True)
    after_marker.add_argument("--snippet-file", required=True)
    after_marker.set_defaults(handler=handle_insert_after_marker)

    replace = subparsers.add_parser("replace-symbol")
    replace.add_argument("--path", required=True)
    replace.add_argument("--symbol", required=True)
    replace.add_argument("--snippet-file", required=True)
    replace.set_defaults(handler=handle_replace_symbol)

    return parser


def _error_payload(args: argparse.Namespace, message: str) -> dict[str, object]:
    return asdict(
        EditResult(
            operation=getattr(args, "command", None) or "unknown",
            path=getattr(args, "path", "") or "",
            formatter="none",
            validated=False,
            changed=False,
            formatter_error=None,
            error=message,
        )
    )


def _error_args_from_argv(argv: list[str], *, json_enabled: bool = False) -> argparse.Namespace:
    command = next((token for token in argv if token in _COMMANDS), "unknown")
    path = ""
    for index, token in enumerate(argv):
        if token == "--path" and index + 1 < len(argv) and not argv[index + 1].startswith("--"):
            path = argv[index + 1]
            break
    return argparse.Namespace(command=command, path=path, json=json_enabled)


def _extract_json_flag(argv: list[str]) -> tuple[list[str], bool]:
    json_enabled = False
    cleaned_argv: list[str] = []
    for token in argv:
        if token == "--json":
            json_enabled = True
            continue
        cleaned_argv.append(token)
    return cleaned_argv, json_enabled


def _print_payload(args: argparse.Namespace, payload: dict[str, object]) -> None:
    if getattr(args, "json", False):
        print(json.dumps(payload, ensure_ascii=False))
        return
    print(f"{payload['operation']} succeeded: {payload['path']}")


def _print_error(args: argparse.Namespace, message: str) -> None:
    payload = _error_payload(args, message)
    if getattr(args, "json", False):
        print(json.dumps(payload, ensure_ascii=False))
        return
    operation = payload["operation"]
    path = payload["path"]
    location = f": {path}" if path else ""
    print(f"{operation} failed{location}: {message}", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    parse_argv, json_enabled = _extract_json_flag(raw_argv)
    parser = build_parser()
    try:
        args = parser.parse_args(parse_argv)
        args.json = json_enabled
    except CliArgumentError as exc:
        if json_enabled:
            print(
                json.dumps(
                    _error_payload(_error_args_from_argv(raw_argv, json_enabled=json_enabled), exc.message),
                    ensure_ascii=False,
                )
            )
            return 1
        print(exc.parser.format_usage(), file=sys.stderr, end="")
        print(f"{exc.parser.prog}: error: {exc.message}", file=sys.stderr)
        return 2

    try:
        payload = args.handler(args)
        _print_payload(args, payload)
        return 0
    except Exception as exc:
        _print_error(args, str(exc))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
