from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from .claude_code import resolve_claude_user_root
from .doctor import run_doctor
from .install_flow import install_repo_assets
from .manifest import load_manifest
from .models import DoctorResult, InstallResult, UninstallResult
from .opencode import resolve_opencode_config_dir
from .paths import manifest_path_for, resolve_install_root
from .uninstall_flow import uninstall_repo_assets

_COMMANDS = {"install", "uninstall", "doctor"}
_PATH_ARGUMENTS_BY_COMMAND = {
    "install": (
        ("repo_root", "repo-root"),
        ("install_root", "install-root"),
        ("claude_user_root", "claude-user-root"),
        ("opencode_config_dir", "opencode-config-dir"),
    ),
    "uninstall": (
        ("install_root", "install-root"),
        ("claude_user_root", "claude-user-root"),
        ("opencode_config_dir", "opencode-config-dir"),
    ),
    "doctor": (
        ("install_root", "install-root"),
        ("claude_user_root", "claude-user-root"),
        ("opencode_config_dir", "opencode-config-dir"),
    ),
}


class CliArgumentError(RuntimeError):
    def __init__(self, parser: argparse.ArgumentParser, message: str) -> None:
        super().__init__(message)
        self.parser = parser
        self.message = message


class CliArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        raise CliArgumentError(self, message)


def build_parser() -> argparse.ArgumentParser:
    parser = CliArgumentParser(prog="editpyskills-installer")
    parser.add_argument("--json", action="store_true")
    subparsers = parser.add_subparsers(dest="command", required=True, parser_class=CliArgumentParser)

    install_parser = subparsers.add_parser("install")
    install_parser.add_argument("--repo-root", required=True)
    install_parser.add_argument("--install-root", required=True)
    install_parser.add_argument("--claude-user-root")
    install_parser.add_argument("--opencode-config-dir")
    install_parser.set_defaults(handler=_run_install)

    uninstall_parser = subparsers.add_parser("uninstall")
    uninstall_parser.add_argument("--install-root", required=True)
    uninstall_parser.add_argument("--claude-user-root")
    uninstall_parser.add_argument("--opencode-config-dir")
    uninstall_parser.set_defaults(handler=_run_uninstall)

    doctor_parser = subparsers.add_parser("doctor")
    doctor_parser.add_argument("--install-root", required=True)
    doctor_parser.add_argument("--claude-user-root")
    doctor_parser.add_argument("--opencode-config-dir")
    doctor_parser.set_defaults(handler=_run_doctor)

    return parser


def _extract_json_flag(argv: list[str]) -> tuple[list[str], bool]:
    cleaned: list[str] = []
    json_enabled = False
    for token in argv:
        if token == "--json":
            json_enabled = True
            continue
        cleaned.append(token)
    return cleaned, json_enabled


def _extract_command(argv: list[str]) -> str:
    return next((token for token in argv if token in _COMMANDS), "unknown")


def _argument_error_payload(command: str, message: str) -> dict[str, object]:
    return {
        "command": command,
        "success": False,
        "kind": "argument-error",
        "error": message,
    }


def _require_absolute_path_argument(value: object, flag_name: str) -> None:
    if value is None:
        return
    if not isinstance(value, str):
        raise ValueError(f"--{flag_name} must be a string path.")
    if not Path(value).is_absolute():
        raise ValueError(f"--{flag_name} must be an absolute path.")


def _validate_path_arguments(args: argparse.Namespace) -> None:
    for attribute_name, flag_name in _PATH_ARGUMENTS_BY_COMMAND.get(args.command, ()):
        _require_absolute_path_argument(getattr(args, attribute_name, None), flag_name)


def _resolved_claude_user_root(value: str | None) -> str:
    return str(resolve_claude_user_root(value))


def _resolved_opencode_config_dir(value: str | None) -> str | None:
    resolved = resolve_opencode_config_dir(value)
    return str(resolved) if resolved is not None else None


def _manifest_recorded_opencode_config_dir(install_root: str | None) -> str | None:
    if install_root is None:
        return None
    manifest_path = manifest_path_for(resolve_install_root(install_root))
    if not manifest_path.exists():
        return None
    try:
        manifest = load_manifest(manifest_path)
    except ValueError:
        return None
    recorded = manifest.managed_roots.get("opencode-config-dir")
    return recorded if isinstance(recorded, str) else None


def _manifest_aware_opencode_config_dir(install_root: str | None, opencode_config_dir: str | None) -> str | None:
    if opencode_config_dir is not None:
        return _resolved_opencode_config_dir(opencode_config_dir)
    recorded = _manifest_recorded_opencode_config_dir(install_root)
    if recorded is not None:
        return recorded
    return _resolved_opencode_config_dir(opencode_config_dir)


def _install_payload(result: InstallResult, claude_user_root: str | None, opencode_config_dir: str | None) -> dict[str, object]:
    return {
        "command": "install",
        "success": result.success,
        "message": result.message,
        "install_root": str(result.install_root) if result.install_root is not None else None,
        "claude_user_root": _resolved_claude_user_root(claude_user_root),
        "opencode_config_dir": _resolved_opencode_config_dir(opencode_config_dir),
        "installed_count": result.installed_count,
        "hosts": list(result.hosts),
        "host_integration_states": dict(result.host_integration_states),
    }


def _uninstall_payload(
    result: UninstallResult,
    install_root: str | None,
    claude_user_root: str | None,
    opencode_config_dir: str | None,
) -> dict[str, object]:
    return {
        "command": "uninstall",
        "success": result.success,
        "message": result.message,
        "claude_user_root": _resolved_claude_user_root(claude_user_root),
        "opencode_config_dir": _manifest_aware_opencode_config_dir(install_root, opencode_config_dir),
        "removed_count": len(result.removed_assets),
    }


def _doctor_payload(
    result: DoctorResult,
    install_root: str | None,
    claude_user_root: str | None,
    opencode_config_dir: str | None,
) -> dict[str, object]:
    return {
        "command": "doctor",
        "success": result.success,
        "message": result.message,
        "status": result.status,
        "claude_user_root": _resolved_claude_user_root(claude_user_root),
        "opencode_config_dir": _manifest_aware_opencode_config_dir(install_root, opencode_config_dir),
        "checks": [asdict(check) for check in result.checks],
        "issues": list(result.issues),
        "host_states": dict(result.host_states),
    }


def _run_install(args: argparse.Namespace) -> dict[str, object]:
    return _install_payload(
        install_repo_assets(
            repo_root=Path(args.repo_root),
            install_root=Path(args.install_root),
            claude_user_root=Path(args.claude_user_root) if args.claude_user_root else None,
            opencode_config_dir=Path(args.opencode_config_dir) if args.opencode_config_dir else None,
        ),
        args.claude_user_root,
        args.opencode_config_dir,
    )


def _run_uninstall(args: argparse.Namespace) -> dict[str, object]:
    effective_opencode_config_dir = _manifest_aware_opencode_config_dir(
        args.install_root,
        args.opencode_config_dir,
    )
    return _uninstall_payload(
        uninstall_repo_assets(
            install_root=Path(args.install_root),
            claude_user_root=Path(args.claude_user_root) if args.claude_user_root else None,
            opencode_config_dir=Path(args.opencode_config_dir) if args.opencode_config_dir else None,
        ),
        args.install_root,
        args.claude_user_root,
        effective_opencode_config_dir,
    )


def _run_doctor(args: argparse.Namespace) -> dict[str, object]:
    return _doctor_payload(
        run_doctor(
            install_root=Path(args.install_root),
            claude_user_root=Path(args.claude_user_root) if args.claude_user_root else None,
            opencode_config_dir=Path(args.opencode_config_dir) if args.opencode_config_dir else None,
        ),
        args.install_root,
        args.claude_user_root,
        args.opencode_config_dir,
    )


def _business_error_payload(command: str, message: str) -> dict[str, object]:
    return {
        "command": command,
        "success": False,
        "kind": "business-failure",
        "error": message,
    }


def _print_text(command: str, payload: dict[str, object]) -> None:
    if command == "doctor":
        if not payload.get("success", False):
            print(f"doctor failed: {payload.get('error', 'unknown error')}")
            return
        print(f"doctor status: {payload['status']}")
        for host_name, host_state in payload["host_states"].items():
            print(f"host state {host_name}: {host_state}")
        for check in payload["checks"]:
            state = check.get("state")
            state_suffix = f" [{state}]" if state is not None else ""
            print(f"{check['name']}: {check['status']}{state_suffix} - {check['message']}")
        if payload["issues"]:
            print("issues:")
            for issue in payload["issues"]:
                print(f"- {issue}")
        return

    if payload["success"]:
        print(payload["message"])
        return

    print(f"{command} failed: {payload['error']}")


def main(argv: list[str] | None = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    parse_argv, json_enabled = _extract_json_flag(raw_argv)
    parser = build_parser()
    command = _extract_command(raw_argv)

    try:
        args = parser.parse_args(parse_argv)
        _validate_path_arguments(args)
    except CliArgumentError as exc:
        if json_enabled:
            print(json.dumps(_argument_error_payload(command, exc.message), ensure_ascii=False))
            return 2
        print(exc.parser.format_usage(), file=sys.stderr, end="")
        print(f"{exc.parser.prog}: error: {exc.message}", file=sys.stderr)
        return 2
    except ValueError as exc:
        if json_enabled:
            print(json.dumps(_argument_error_payload(command, str(exc)), ensure_ascii=False))
            return 2
        print(parser.format_usage(), file=sys.stderr, end="")
        print(f"{parser.prog}: error: {exc}", file=sys.stderr)
        return 2

    try:
        payload = args.handler(args)
    except Exception as exc:
        payload = _business_error_payload(command, str(exc))

    if json_enabled:
        print(json.dumps(payload, ensure_ascii=False))
    else:
        _print_text(args.command, payload)
    return 0 if payload["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
