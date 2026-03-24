from __future__ import annotations

import json
import shutil
from pathlib import Path

from .assets import collect_repo_assets
from .claude_code import (
    claude_host_state_for_scope,
    claude_managed_hook_commands,
    claude_settings_path,
    claude_root_scope,
    merge_managed_hooks,
    resolve_claude_user_root,
)
from .manifest import MANIFEST_VERSION, load_manifest, write_manifest
from .models import InstallManifest, InstallResult, InstalledAsset
from .opencode import (
    OPENCODE_BRIDGE_CONFIG_NAME,
    OPENCODE_CONFIG_DIR_ROOT,
    OPENCODE_EXPLICIT_CONFIG_DIR_CANDIDATE_STATE,
    build_opencode_bridge_payload,
    is_explicit_opencode_host_state,
    opencode_bridge_config_path,
    resolve_opencode_config_dir,
    serialize_opencode_bridge_payload,
)
from .paths import managed_asset_record, manifest_path_for, resolve_install_root, resolve_managed_destination

_TOOL_NAME = "editpyskills-installer"
_INSTALL_MODE = "repo-managed"


def _managed_roots(
    install_root: Path,
    claude_user_root: Path,
    opencode_config_dir: Path | None = None,
) -> dict[str, str]:
    roots = {
        "install-root": str(install_root),
        "claude-user": str(claude_user_root),
    }
    if opencode_config_dir is not None:
        roots[OPENCODE_CONFIG_DIR_ROOT] = str(opencode_config_dir)
    return roots


def _collect_hosts(
    assets: tuple[InstalledAsset, ...],
    managed_roots: dict[str, str] | None = None,
) -> tuple[str, ...]:
    hosts: list[str] = []
    for asset in assets:
        host = asset.host
        if not host:
            continue
        if host == "opencode" and (managed_roots is None or OPENCODE_CONFIG_DIR_ROOT not in managed_roots):
            continue
        if host not in hosts:
            hosts.append(host)
    return tuple(hosts)


def _supported_assets(
    assets: tuple[InstalledAsset, ...],
    managed_roots: dict[str, str],
) -> tuple[InstalledAsset, ...]:
    return tuple(asset for asset in assets if asset.root in managed_roots)


def _load_managed_targets(install_root: Path) -> tuple[set[tuple[str, str]] | None, str | None]:
    manifest_path = manifest_path_for(install_root)
    if not manifest_path.exists():
        return set(), None

    try:
        manifest = load_manifest(manifest_path)
    except ValueError:
        return None, f"Refusing install: invalid manifest at {manifest_path}."

    return {(asset.root, asset.target) for asset in manifest.assets}, None


def _validate_overwrite_ownership(
    installed_assets: tuple[InstalledAsset, ...],
    managed_roots: dict[str, str],
    install_root: Path,
    *,
    opencode_config_dir: Path | None = None,
) -> str | None:
    managed_targets, error = _load_managed_targets(install_root)
    if error is not None:
        return error

    assert managed_targets is not None
    for installed_asset in installed_assets:
        destination = resolve_managed_destination(managed_roots, installed_asset.root, installed_asset.target)
        if destination.exists() and (installed_asset.root, installed_asset.target) not in managed_targets:
            return (
                "Refusing install: target is not installer-managed: "
                f"{installed_asset.root}:{installed_asset.target}"
            )

    if opencode_config_dir is not None:
        bridge_target = (OPENCODE_CONFIG_DIR_ROOT, OPENCODE_BRIDGE_CONFIG_NAME)
        bridge_destination = resolve_managed_destination(managed_roots, bridge_target[0], bridge_target[1])
        if bridge_destination.exists() and bridge_target not in managed_targets:
            return (
                "Refusing install: target is not installer-managed: "
                f"{OPENCODE_CONFIG_DIR_ROOT}:{OPENCODE_BRIDGE_CONFIG_NAME}"
            )

    return None


def _load_settings(settings_path: Path, *, label: str, validate_hooks_shape: bool = False) -> dict[str, object]:
    if not settings_path.exists():
        return {}
    try:
        raw = json.loads(settings_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{label} settings invalid JSON at {settings_path}: {exc.msg}.") from exc
    if not isinstance(raw, dict):
        raise ValueError(f"{label} settings JSON must be an object at {settings_path}.")
    if validate_hooks_shape:
        hooks = raw.get("hooks")
        if hooks is not None and not isinstance(hooks, dict):
            raise ValueError(f"{label} settings hooks must be an object at {settings_path}.")
    return raw


def _host_integration_states(
    claude_user_root: Path,
    hosts: tuple[str, ...],
    *,
    opencode_config_dir: Path | None = None,
    opencode_config_dir_was_explicit: bool = False,
) -> dict[str, str]:
    states: dict[str, str] = {}
    for host in hosts:
        if host == "claude-code":
            states[host] = claude_host_state_for_scope(claude_root_scope(claude_user_root))
        elif host == "opencode":
            if opencode_config_dir is not None and opencode_config_dir_was_explicit:
                states[host] = OPENCODE_EXPLICIT_CONFIG_DIR_CANDIDATE_STATE
    return states


def _load_existing_manifest(install_root: Path) -> InstallManifest | None:
    manifest_path = manifest_path_for(install_root)
    if not manifest_path.exists():
        return None
    return load_manifest(manifest_path)


def _validate_opencode_manifest_transition(
    existing_manifest: InstallManifest | None,
    opencode_config_dir: Path | None,
    *,
    opencode_config_dir_was_explicit: bool,
) -> str | None:
    if existing_manifest is None:
        return None

    legacy_root = existing_manifest.managed_roots.get("opencode-user")
    legacy_assets = {
        (asset.root, asset.target)
        for asset in existing_manifest.assets
        if asset.root == "opencode-user" or (asset.host == "opencode" and asset.target == "settings.json")
    }
    if legacy_root is not None or legacy_assets:
        return "Refusing install: legacy OpenCode manifest ownership requires explicit migration before reinstall."

    recorded_config_dir = existing_manifest.managed_roots.get(OPENCODE_CONFIG_DIR_ROOT)
    recorded_host_state = existing_manifest.host_integration_states.get("opencode")
    if recorded_config_dir is None:
        return None
    if is_explicit_opencode_host_state(recorded_host_state) and not opencode_config_dir_was_explicit:
        return (
            "Refusing install: recorded OpenCode config dir requires explicit config dir "
            "or explicit migration before reinstall."
        )
    if opencode_config_dir is None:
        return (
            "Refusing install: recorded OpenCode config dir requires explicit config dir "
            "or explicit migration before reinstall."
        )
    if recorded_config_dir != str(opencode_config_dir):
        return (
            "Refusing install: explicit OpenCode config dir does not match manifest managed_roots: "
            f"{opencode_config_dir} != {recorded_config_dir}"
        )
    return None


def install_repo_assets(
    repo_root: Path,
    install_root: Path | str | None = None,
    claude_user_root: Path | str | None = None,
    opencode_config_dir: Path | str | None = None,
) -> InstallResult:
    resolved_install_root = resolve_install_root(str(install_root) if install_root is not None else None)
    resolved_claude_user_root = resolve_claude_user_root(
        str(claude_user_root) if claude_user_root is not None else None
    )
    try:
        resolved_opencode_config_dir = resolve_opencode_config_dir(
            str(opencode_config_dir) if opencode_config_dir is not None else None
        )
    except ValueError as exc:
        return InstallResult(
            success=False,
            message=str(exc),
            install_root=resolved_install_root,
            installed_assets=(),
            installed_count=0,
            hosts=(),
        )
    resolved_install_root.mkdir(parents=True, exist_ok=True)
    resolved_claude_user_root.mkdir(parents=True, exist_ok=True)

    try:
        existing_manifest = _load_existing_manifest(resolved_install_root)
    except ValueError:
        return InstallResult(
            success=False,
            message=f"Refusing install: invalid manifest at {manifest_path_for(resolved_install_root)}.",
            install_root=resolved_install_root,
            installed_assets=(),
            installed_count=0,
            hosts=(),
        )

    manifest_transition_error = _validate_opencode_manifest_transition(
        existing_manifest,
        resolved_opencode_config_dir,
        opencode_config_dir_was_explicit=opencode_config_dir is not None,
    )
    if manifest_transition_error is not None:
        return InstallResult(
            success=False,
            message=manifest_transition_error,
            install_root=resolved_install_root,
            installed_assets=(),
            installed_count=0,
            hosts=(),
        )

    repo_assets = collect_repo_assets(repo_root)
    managed_roots = _managed_roots(
        resolved_install_root,
        resolved_claude_user_root,
        resolved_opencode_config_dir,
    )
    repo_assets = _supported_assets(repo_assets, managed_roots)
    installed_assets = tuple(managed_asset_record(asset) for asset in repo_assets)

    ownership_error = _validate_overwrite_ownership(
        installed_assets,
        managed_roots,
        resolved_install_root,
        opencode_config_dir=resolved_opencode_config_dir,
    )
    if ownership_error is not None:
        return InstallResult(
            success=False,
            message=ownership_error,
            install_root=resolved_install_root,
            installed_assets=(),
            installed_count=0,
            hosts=(),
        )

    settings_path = claude_settings_path(resolved_claude_user_root)
    try:
        existing_settings = _load_settings(settings_path, label="Claude", validate_hooks_shape=True)
    except ValueError as exc:
        return InstallResult(
            success=False,
            message=str(exc),
            install_root=resolved_install_root,
            installed_assets=(),
            installed_count=0,
            hosts=(),
        )

    for repo_asset, installed_asset in zip(repo_assets, installed_assets, strict=True):
        destination = resolve_managed_destination(managed_roots, installed_asset.root, installed_asset.target)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(repo_asset.source, destination)

    managed_hook_commands = claude_managed_hook_commands(resolved_install_root)
    merged_settings = merge_managed_hooks(
        existing_settings,
        user_prompt_command=managed_hook_commands["user_prompt_submit.py"],
        pre_tool_command=managed_hook_commands["pre_tool_use.py"],
    )
    settings_path.write_text(json.dumps(merged_settings), encoding="utf-8")

    installed_assets_with_settings = list(installed_assets)
    installed_assets_with_settings.append(
        InstalledAsset(
            source=str(settings_path),
            target="settings.json",
            kind="claude-settings",
            host="claude-code",
            root="claude-user",
        )
    )

    if resolved_opencode_config_dir is not None:
        bridge_payload = build_opencode_bridge_payload(repo_root=repo_root, install_root=resolved_install_root)
        bridge_path = opencode_bridge_config_path(resolved_opencode_config_dir)
        bridge_path.parent.mkdir(parents=True, exist_ok=True)
        bridge_path.write_text(serialize_opencode_bridge_payload(bridge_payload), encoding="utf-8")
        installed_assets_with_settings.append(
            InstalledAsset(
                source=str(bridge_path),
                target=OPENCODE_BRIDGE_CONFIG_NAME,
                kind="opencode-bridge-config",
                host="opencode",
                root=OPENCODE_CONFIG_DIR_ROOT,
            )
        )

    installed_assets_tuple = tuple(installed_assets_with_settings)
    hosts = _collect_hosts(installed_assets_tuple, managed_roots)
    host_integration_states = _host_integration_states(
        resolved_claude_user_root,
        hosts,
        opencode_config_dir=resolved_opencode_config_dir,
        opencode_config_dir_was_explicit=opencode_config_dir is not None,
    )
    manifest = InstallManifest(
        manifest_version=MANIFEST_VERSION,
        tool=_TOOL_NAME,
        install_mode=_INSTALL_MODE,
        install_root=str(resolved_install_root),
        source_root=str(repo_root),
        assets=installed_assets_tuple,
        managed_roots=managed_roots,
        hosts=hosts,
        host_integration_states={host: host_integration_states[host] for host in hosts},
    )
    write_manifest(manifest_path_for(resolved_install_root), manifest)

    return InstallResult(
        success=True,
        message="Installed repo-managed assets.",
        install_root=resolved_install_root,
        installed_assets=installed_assets_tuple,
        installed_count=len(installed_assets_tuple),
        hosts=hosts,
        host_integration_states={host: host_integration_states[host] for host in hosts},
    )
