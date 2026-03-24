from __future__ import annotations

import json
from pathlib import Path

from .models import InstallManifest, InstalledAsset

MANIFEST_VERSION = 1
_DEFAULT_ROOT_NAME = "install-root"


def _default_managed_roots(install_root: str) -> dict[str, str]:
    return {_DEFAULT_ROOT_NAME: install_root}


def _is_absolute_path_string(path: str) -> bool:
    return Path(path).is_absolute() or path.startswith(("/", "\\"))


def _validate_relative_target(target: str) -> None:
    if not isinstance(target, str):
        raise ValueError("manifest asset target must be a string")
    if _is_absolute_path_string(target):
        raise ValueError(f"manifest target must be relative: {target}")


def validate_manifest(manifest: InstallManifest) -> None:
    if manifest.manifest_version != MANIFEST_VERSION:
        raise ValueError(f"unsupported manifest_version: {manifest.manifest_version}")

    if _DEFAULT_ROOT_NAME not in manifest.managed_roots:
        raise ValueError(f"missing required managed root: {_DEFAULT_ROOT_NAME}")

    for root_name, root_path in manifest.managed_roots.items():
        if not isinstance(root_name, str) or not isinstance(root_path, str):
            raise ValueError("manifest managed_roots must map strings to strings")
        if not _is_absolute_path_string(root_path):
            raise ValueError(f"manifest managed root must be absolute: {root_name}")

    for host_name, host_state in manifest.host_integration_states.items():
        if not isinstance(host_name, str) or not isinstance(host_state, str):
            raise ValueError("manifest host_integration_states must map strings to strings")

    for asset in manifest.assets:
        if not isinstance(asset.root, str):
            raise ValueError("manifest asset root must be a string")
        _validate_relative_target(asset.target)
        if asset.root not in manifest.managed_roots:
            raise ValueError(f"manifest asset root not found in managed_roots: {asset.root}")


def write_manifest(path: Path, manifest: InstallManifest) -> None:
    validate_manifest(manifest)
    payload = {
        "manifest_version": manifest.manifest_version,
        "tool": manifest.tool,
        "install_mode": manifest.install_mode,
        "install_root": manifest.install_root,
        "source_root": manifest.source_root,
        "assets": [
            {
                "source": asset.source,
                "target": asset.target,
                "kind": asset.kind,
                "host": asset.host,
                "root": asset.root,
            }
            for asset in manifest.assets
        ],
        "managed_roots": manifest.managed_roots,
        "hosts": list(manifest.hosts),
        "host_integration_states": manifest.host_integration_states,
    }
    path.write_text(json.dumps(payload), encoding="utf-8")


def load_manifest(path: Path) -> InstallManifest:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError("invalid manifest JSON") from exc

    if not isinstance(raw, dict):
        raise ValueError("invalid manifest JSON")

    try:
        manifest_version = raw["manifest_version"]
        tool = raw["tool"]
        install_mode = raw["install_mode"]
        install_root = raw["install_root"]
        source_root = raw["source_root"]
        assets_raw = raw["assets"]
        hosts_raw = raw["hosts"]
    except KeyError as exc:
        raise ValueError(f"missing required manifest field: {exc.args[0]}") from exc

    managed_roots = raw.get("managed_roots", _default_managed_roots(install_root))
    host_integration_states = raw.get("host_integration_states", {})

    if not isinstance(assets_raw, list):
        raise ValueError("manifest assets must be a list")
    if not isinstance(hosts_raw, list):
        raise ValueError("manifest hosts must be a list")
    if not isinstance(managed_roots, dict):
        raise ValueError("manifest managed_roots must be an object")
    if not isinstance(host_integration_states, dict):
        raise ValueError("manifest host_integration_states must be an object")

    for root_name, root_path in managed_roots.items():
        if not isinstance(root_name, str) or not isinstance(root_path, str):
            raise ValueError("manifest managed_roots must map strings to strings")

    for host_name, host_state in host_integration_states.items():
        if not isinstance(host_name, str) or not isinstance(host_state, str):
            raise ValueError("manifest host_integration_states must map strings to strings")

    assets = []
    for asset in assets_raw:
        if not isinstance(asset, dict):
            raise ValueError("manifest asset entries must be objects")
        try:
            source = asset["source"]
            target = asset["target"]
            kind = asset["kind"]
        except KeyError as exc:
            raise ValueError(f"missing required asset field: {exc.args[0]}") from exc

        root = asset.get("root", _DEFAULT_ROOT_NAME)
        if not isinstance(source, str):
            raise ValueError("manifest asset source must be a string")
        if not isinstance(target, str):
            raise ValueError("manifest asset target must be a string")
        if not isinstance(kind, str):
            raise ValueError("manifest asset kind must be a string")
        if asset.get("host") is not None and not isinstance(asset.get("host"), str):
            raise ValueError("manifest asset host must be a string or null")
        if not isinstance(root, str):
            raise ValueError("manifest asset root must be a string")

        assets.append(
            InstalledAsset(
                source=source,
                target=target,
                kind=kind,
                host=asset.get("host"),
                root=root,
            )
        )

    for host in hosts_raw:
        if not isinstance(host, str):
            raise ValueError("manifest hosts must contain strings")

    manifest = InstallManifest(
        manifest_version=manifest_version,
        tool=tool,
        install_mode=install_mode,
        install_root=install_root,
        source_root=source_root,
        assets=tuple(assets),
        managed_roots=managed_roots,
        hosts=tuple(hosts_raw),
        host_integration_states=host_integration_states,
    )
    validate_manifest(manifest)
    return manifest
