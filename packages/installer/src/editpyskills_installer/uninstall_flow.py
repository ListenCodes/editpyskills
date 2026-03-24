from __future__ import annotations

import json
from pathlib import Path

from .assets import collect_repo_assets
from .claude_code import claude_managed_hook_commands, claude_skill_dir, remove_managed_hooks, resolve_claude_user_root
from .manifest import load_manifest
from .models import InstallManifest, InstalledAsset, UninstallResult
from .opencode import (
    OPENCODE_BRIDGE_CONFIG_NAME,
    OPENCODE_CONFIG_DIR_ROOT,
    OPENCODE_EXPLICIT_SCOPE_STATES,
    opencode_bridge_config_path,
    resolve_opencode_config_dir,
)
from .paths import managed_asset_record, manifest_path_for, resolve_install_root, resolve_managed_destination


def _prune_empty_parents(path: Path, stop_at: Path) -> None:
    current = path.parent
    resolved_stop_at = stop_at.resolve()
    while current.exists() and current.resolve() != resolved_stop_at:
        if any(current.iterdir()):
            break
        current.rmdir()
        current = current.parent


_OPENCODE_HOST = "opencode"


def _opencode_fallback_assets(
    manifest: InstallManifest,
    install_root: Path,
) -> tuple[InstalledAsset, ...]:
    recorded_opencode_root = manifest.managed_roots.get(OPENCODE_CONFIG_DIR_ROOT)
    recorded_opencode_state = manifest.host_integration_states.get(_OPENCODE_HOST)
    if recorded_opencode_root is None or recorded_opencode_state not in OPENCODE_EXPLICIT_SCOPE_STATES:
        return ()

    fallback_assets: list[InstalledAsset] = []
    existing_targets = {(asset.root, asset.target) for asset in manifest.assets}
    for asset in collect_repo_assets(install_root):
        if asset.host != _OPENCODE_HOST:
            continue
        managed_asset = managed_asset_record(asset)
        if (managed_asset.root, managed_asset.target) not in existing_targets:
            fallback_assets.append(managed_asset)
            existing_targets.add((managed_asset.root, managed_asset.target))

    bridge_asset = InstalledAsset(
        source=str(opencode_bridge_config_path(Path(recorded_opencode_root))),
        target=OPENCODE_BRIDGE_CONFIG_NAME,
        kind="opencode-bridge-config",
        host=_OPENCODE_HOST,
        root=OPENCODE_CONFIG_DIR_ROOT,
    )
    if (bridge_asset.root, bridge_asset.target) not in existing_targets:
        fallback_assets.append(bridge_asset)

    return tuple(fallback_assets)


def uninstall_repo_assets(
    install_root: Path | str,
    claude_user_root: Path | str | None = None,
    opencode_config_dir: Path | str | None = None,
) -> UninstallResult:
    resolved_install_root = resolve_install_root(str(install_root))
    resolved_claude_user_root = resolve_claude_user_root(str(claude_user_root) if claude_user_root is not None else None)
    resolved_opencode_config_dir = resolve_opencode_config_dir(
        str(opencode_config_dir) if opencode_config_dir is not None else None
    )
    manifest_path = manifest_path_for(resolved_install_root)

    if not manifest_path.exists():
        return UninstallResult(
            success=False,
            message=f"No manifest found at {manifest_path}.",
        )

    try:
        manifest = load_manifest(manifest_path)
    except ValueError as exc:
        return UninstallResult(
            success=False,
            message=f"Invalid manifest at {manifest_path}: {exc}",
        )

    if claude_user_root is not None and manifest.managed_roots.get("claude-user") != str(resolved_claude_user_root):
        return UninstallResult(
            success=False,
            message=(
                "Explicit Claude user root does not match manifest managed_roots: "
                f"{resolved_claude_user_root} != {manifest.managed_roots.get('claude-user')}"
            ),
        )
    if opencode_config_dir is not None and manifest.managed_roots.get(OPENCODE_CONFIG_DIR_ROOT) != str(resolved_opencode_config_dir):
        return UninstallResult(
            success=False,
            message=(
                "Explicit OpenCode config dir does not match manifest managed_roots: "
                f"{resolved_opencode_config_dir} != {manifest.managed_roots.get(OPENCODE_CONFIG_DIR_ROOT)}"
            ),
        )

    manifest_assets = tuple(manifest.assets)
    effective_assets = manifest_assets + _opencode_fallback_assets(manifest, resolved_install_root)

    try:
        target_paths = [
            (asset, resolve_managed_destination(manifest.managed_roots, asset.root, asset.target))
            for asset in effective_assets
        ]
    except ValueError as exc:
        return UninstallResult(
            success=False,
            message=str(exc),
        )

    removed_assets = []
    missing_targets = []
    settings_notes = []
    settings_entries = [(asset, target_path) for asset, target_path in target_paths if asset.kind == "claude-settings"]
    ordinary_entries = [(asset, target_path) for asset, target_path in target_paths if asset.kind != "claude-settings"]

    for asset, target_path in ordinary_entries:
        if target_path.exists():
            target_path.unlink()
            removed_assets.append(asset)
            _prune_empty_parents(target_path, Path(manifest.managed_roots[asset.root]))
        else:
            missing_targets.append(asset.target)

    settings_asset, settings_path = settings_entries[0] if settings_entries else (None, None)
    if settings_asset is not None and settings_path is not None:
        if settings_path.exists():
            try:
                settings = json.loads(settings_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                settings_notes.append(f"settings unchanged: invalid Claude settings JSON at {settings_path}")
            else:
                if not isinstance(settings, dict):
                    settings_notes.append(f"settings unchanged: Claude settings JSON must be an object at {settings_path}")
                else:
                    managed_hook_commands = claude_managed_hook_commands(resolved_install_root)
                    cleaned = remove_managed_hooks(
                        settings,
                        user_prompt_command=managed_hook_commands["user_prompt_submit.py"],
                        pre_tool_command=managed_hook_commands["pre_tool_use.py"],
                    )
                    hooks = cleaned.get("hooks")
                    if isinstance(hooks, dict):
                        for event_name in ("UserPromptSubmit", "PreToolUse"):
                            if hooks.get(event_name) == []:
                                hooks.pop(event_name)
                        if not hooks:
                            cleaned.pop("hooks")
                    settings_path.write_text(json.dumps(cleaned), encoding="utf-8")
                    removed_assets.append(settings_asset)
        else:
            missing_targets.append(settings_asset.target)

    claude_user_root_path = manifest.managed_roots.get("claude-user")
    if claude_user_root_path is not None:
        for skill_name in ("python-safe-editing", "host-routing"):
            skill_dir = claude_skill_dir(Path(claude_user_root_path), skill_name)
            if skill_dir.exists() and not any(skill_dir.iterdir()):
                skill_dir.rmdir()
        skills_root = Path(claude_user_root_path) / "skills"
        if skills_root.exists() and not any(skills_root.iterdir()):
            skills_root.rmdir()

    manifest_path.unlink()

    message = "Uninstalled repo-managed assets."
    notes = []
    if missing_targets:
        notes.append("missing managed files: " + ", ".join(missing_targets))
    if settings_notes:
        notes.extend(settings_notes)
    if notes:
        message = message[:-1] + " with " + "; ".join(notes) + "."

    return UninstallResult(
        success=True,
        message=message,
        removed_assets=removed_assets,
    )
