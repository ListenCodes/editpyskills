from __future__ import annotations

from pathlib import Path

from .models import InstalledAsset


_FALLBACK_INSTALL_ROOT = ".editpyskills-install"
_REPO_ROOT = Path(__file__).resolve().parents[4]


def _is_absolute_path_string(path: str) -> bool:
    return Path(path).is_absolute() or path.startswith(("/", "\\"))


def manifest_path_for(root: Path) -> Path:
    return root / "manifest.json"


def assets_root_for(root: Path) -> Path:
    return root / "assets"


def host_root_for(root: Path, host: str) -> Path:
    return root / host


def managed_target_for_asset(asset: InstalledAsset) -> str:
    if asset.root == "claude-user" and asset.kind == "skill":
        skill_name = Path(asset.target).parent.name
        return f"skills/{skill_name}/SKILL.md"
    if asset.root == "install-root":
        return str((Path("assets") / asset.target).as_posix())
    return asset.target


def managed_asset_record(asset: InstalledAsset) -> InstalledAsset:
    return InstalledAsset(
        source=asset.source,
        target=managed_target_for_asset(asset),
        kind=asset.kind,
        host=asset.host,
        root=asset.root,
    )


def resolve_install_root(explicit_root: str | None) -> Path:
    if explicit_root is not None:
        return Path(explicit_root)
    return _REPO_ROOT / _FALLBACK_INSTALL_ROOT


def resolve_managed_destination(managed_roots: dict[str, str], root_name: str, target: str) -> Path:
    try:
        root_value = managed_roots[root_name]
    except KeyError as exc:
        raise ValueError(f"unknown managed root: {root_name}") from exc

    if not isinstance(root_value, str):
        raise ValueError(f"managed root must be a string: {root_name}")
    if not _is_absolute_path_string(root_value):
        raise ValueError(f"managed root must be absolute: {root_name}")
    if not isinstance(target, str):
        raise ValueError("managed target must be a string")

    root_path = Path(root_value)
    target_path = Path(target)
    if target_path.is_absolute() or target.startswith(("/", "\\")):
        raise ValueError(f"managed target must be relative: {target}")

    resolved_root = root_path.resolve()
    resolved_target = (root_path / target_path).resolve()
    if resolved_target != resolved_root and resolved_root not in resolved_target.parents:
        raise ValueError(f"managed target points outside root {root_name}: {target}")

    return resolved_target
