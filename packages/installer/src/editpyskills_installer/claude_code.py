from __future__ import annotations

import sys
from copy import deepcopy
from pathlib import Path

from editpyskills_installer.paths import assets_root_for


CLAUDE_VERIFIED_EXPLICIT_ROOT_STATE = "verified-explicit-root"
CLAUDE_HOST_GLOBAL_CANDIDATE_STATE = "host-global-candidate"
CLAUDE_VERIFIED_HOST_GLOBAL_STATE = "verified-host-global"
CLAUDE_USER_PROMPT_SUBMIT_EVENT = "UserPromptSubmit"
CLAUDE_PRE_TOOL_USE_EVENT = "PreToolUse"


def resolve_claude_user_root(explicit_root: str | None) -> Path:
    return Path(explicit_root) if explicit_root else Path.home() / ".claude"


def claude_root_scope(root: Path) -> str:
    default_root = Path.home() / ".claude"
    return "default-home" if root == default_root else "explicit-root"


def claude_host_state_for_scope(scope: str) -> str:
    if scope == "explicit-root":
        return CLAUDE_VERIFIED_EXPLICIT_ROOT_STATE
    if scope == "default-home":
        return CLAUDE_HOST_GLOBAL_CANDIDATE_STATE
    raise ValueError(f"Unknown Claude root scope: {scope}")


def claude_settings_path(root: Path) -> Path:
    return root / "settings.json"


def claude_skill_dir(root: Path, skill_name: str) -> Path:
    return root / "skills" / skill_name


def claude_hooks_dir(install_root: Path) -> Path:
    return assets_root_for(install_root) / "packages" / "plugin" / "claude-code" / "hooks"


def claude_hook_command(install_root: Path, script_name: str) -> str:
    return f'{sys.executable} "{claude_hooks_dir(install_root) / script_name}"'


def claude_managed_hook_commands(install_root: Path) -> dict[str, str]:
    return {
        "user_prompt_submit.py": claude_hook_command(install_root, "user_prompt_submit.py"),
        "pre_tool_use.py": claude_hook_command(install_root, "pre_tool_use.py"),
    }


def build_user_prompt_submit_group(command_path: str) -> dict[str, object]:
    return {
        "hooks": [
            {
                "type": "command",
                "command": command_path,
            }
        ]
    }


def build_pre_tool_use_group(command_path: str) -> dict[str, object]:
    return {
        "matcher": "Edit|Write",
        "hooks": [
            {
                "type": "command",
                "command": command_path,
            }
        ],
    }


def merge_managed_hooks(
    settings: dict[str, object],
    *,
    user_prompt_command: str,
    pre_tool_command: str,
) -> dict[str, object]:
    merged = deepcopy(settings)
    hooks = merged.setdefault("hooks", {})
    if not isinstance(hooks, dict):
        return merged

    _ensure_group(
        hooks,
        CLAUDE_USER_PROMPT_SUBMIT_EVENT,
        build_user_prompt_submit_group(user_prompt_command),
    )
    _ensure_group(
        hooks,
        CLAUDE_PRE_TOOL_USE_EVENT,
        build_pre_tool_use_group(pre_tool_command),
    )
    return merged


def remove_managed_hooks(
    settings: dict[str, object],
    *,
    user_prompt_command: str,
    pre_tool_command: str,
) -> dict[str, object]:
    cleaned = deepcopy(settings)
    hooks = cleaned.get("hooks")
    if not isinstance(hooks, dict):
        return cleaned

    _remove_group(
        hooks,
        CLAUDE_USER_PROMPT_SUBMIT_EVENT,
        build_user_prompt_submit_group(user_prompt_command),
    )
    _remove_group(
        hooks,
        CLAUDE_PRE_TOOL_USE_EVENT,
        build_pre_tool_use_group(pre_tool_command),
    )
    return cleaned


def _ensure_group(
    hooks: dict[str, object],
    event_name: str,
    managed_group: dict[str, object],
) -> None:
    groups = hooks.setdefault(event_name, [])
    if not isinstance(groups, list):
        return
    if any(_is_exact_managed_group(group, managed_group) for group in groups):
        return
    groups.append(managed_group)


def _remove_group(hooks: dict[str, object], event_name: str, managed_group: dict[str, object]) -> None:
    groups = hooks.get(event_name)
    if not isinstance(groups, list):
        return
    hooks[event_name] = [group for group in groups if not _is_exact_managed_group(group, managed_group)]


def _is_exact_managed_group(group: object, managed_group: dict[str, object]) -> bool:
    if not isinstance(group, dict):
        return False

    expected_matcher = managed_group.get("matcher")
    expected_hooks = managed_group.get("hooks")
    if not isinstance(expected_hooks, list) or len(expected_hooks) != 1:
        return False

    if expected_matcher is None:
        if set(group.keys()) != {"hooks"}:
            return False
    else:
        if set(group.keys()) != {"matcher", "hooks"}:
            return False
        if group.get("matcher") != expected_matcher:
            return False

    hooks = group.get("hooks")
    if not isinstance(hooks, list) or len(hooks) != 1:
        return False

    entry = hooks[0]
    expected_entry = expected_hooks[0]
    if not isinstance(entry, dict) or not isinstance(expected_entry, dict):
        return False
    if set(entry.keys()) != {"type", "command"}:
        return False
    return (
        expected_entry.get("type") == "command"
        and entry.get("type") == "command"
        and entry.get("command") == expected_entry.get("command")
    )
