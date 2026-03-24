from __future__ import annotations

import json
from pathlib import Path
import sys

from editpyskills_installer.paths import assets_root_for


OPENCODE_CONFIG_DIR_ROOT = "opencode-config-dir"
OPENCODE_BRIDGE_CONFIG_NAME = "editpyskills-bridge.json"
OPENCODE_HOST_GLOBAL_CANDIDATE_STATE = "host-global-candidate"
OPENCODE_EXPLICIT_CONFIG_DIR_CANDIDATE_STATE = "explicit-config-dir-candidate"
OPENCODE_VERIFIED_EXPLICIT_CONFIG_DIR_STATE = "verified-explicit-config-dir"
OPENCODE_EXPLICIT_SCOPE_STATES = frozenset(
    {
        OPENCODE_EXPLICIT_CONFIG_DIR_CANDIDATE_STATE,
        OPENCODE_VERIFIED_EXPLICIT_CONFIG_DIR_STATE,
    }
)


def is_explicit_opencode_host_state(state: str | None) -> bool:
    return state in OPENCODE_EXPLICIT_SCOPE_STATES


def opencode_host_state_claim(state: str | None) -> str | None:
    if state is None:
        return "missing"
    if state.startswith("assumed") or state.endswith("candidate"):
        return "assumed"
    if state.startswith("verified"):
        return "verified"
    if state.startswith("unsupported"):
        return "unsupported"
    return None


def _verified_default_opencode_user_root() -> Path:
    return Path.home() / ".config" / "opencode"


def verified_default_opencode_user_root() -> Path:
    return _verified_default_opencode_user_root()


def resolve_opencode_user_root(explicit_root: str | None) -> Path:
    if explicit_root is None:
        return verified_default_opencode_user_root()
    if explicit_root == "":
        raise ValueError("OpenCode config dir must not be empty.")
    return Path(explicit_root)


def resolve_opencode_config_dir(explicit_root: str | None) -> Path | None:
    if explicit_root is None:
        return None
    return resolve_opencode_user_root(explicit_root)


def opencode_plugins_dir(config_dir: Path) -> Path:
    return config_dir / "plugins"


def opencode_bridge_config_path(config_dir: Path) -> Path:
    return config_dir / OPENCODE_BRIDGE_CONFIG_NAME


def build_opencode_bridge_payload(*, repo_root: Path, install_root: Path) -> dict[str, str]:
    return {
        "core_src": str(repo_root / "packages" / "core" / "src"),
        "launcher_path": str(opencode_launcher_path(install_root)),
        "python_executable": sys.executable,
    }


def serialize_opencode_bridge_payload(payload: dict[str, str]) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"

def opencode_scaffold_dir(install_root: Path) -> Path:
    return assets_root_for(install_root) / "packages" / "plugin" / "opencode" / "scaffold"


def opencode_launcher_path(install_root: Path) -> Path:
    return opencode_scaffold_dir(install_root) / "launcher.py"


def opencode_command(install_root: Path) -> str:
    return f'"{sys.executable}" "{opencode_launcher_path(install_root)}"'
