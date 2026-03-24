from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from .claude_code import (
    CLAUDE_HOST_GLOBAL_CANDIDATE_STATE,
    CLAUDE_PRE_TOOL_USE_EVENT,
    CLAUDE_USER_PROMPT_SUBMIT_EVENT,
    CLAUDE_VERIFIED_EXPLICIT_ROOT_STATE,
    CLAUDE_VERIFIED_HOST_GLOBAL_STATE,
    claude_managed_hook_commands,
    claude_root_scope,
    claude_settings_path,
    claude_skill_dir,
    claude_hooks_dir,
    remove_managed_hooks,
    resolve_claude_user_root,
)
from .manifest import load_manifest
from .models import DoctorCheck, DoctorResult, InstallManifest, InstalledAsset
from .opencode import (
    OPENCODE_BRIDGE_CONFIG_NAME,
    OPENCODE_CONFIG_DIR_ROOT,
    OPENCODE_EXPLICIT_CONFIG_DIR_CANDIDATE_STATE,
    OPENCODE_EXPLICIT_SCOPE_STATES,
    OPENCODE_HOST_GLOBAL_CANDIDATE_STATE,
    OPENCODE_VERIFIED_EXPLICIT_CONFIG_DIR_STATE,
    is_explicit_opencode_host_state,
    opencode_bridge_config_path,
    opencode_host_state_claim,
    opencode_launcher_path,
    resolve_opencode_config_dir,
    verified_default_opencode_user_root,
)
from .paths import manifest_path_for, resolve_install_root, resolve_managed_destination

_OK = "ok"
_WARN = "warn"
_FAIL = "fail"
_LAUNCHER_SMOKE_TIMEOUT_SECONDS = 3
_ALLOWED_OPENCODE_METADATA_ONLY_STATUSES = {"unverified", "metadata-only-unverified"}
_OPENCODE_SMOKE_PAYLOAD = {
    "instruction": "Fix this docstring typo.",
    "target_path": "/tmp/sample.py",
    "selection_line_count": 1,
}


def _claude_user_prompt_payload() -> dict[str, object]:
    return {
        "hook_event_name": CLAUDE_USER_PROMPT_SUBMIT_EVENT,
        "prompt": "Please refactor src/app.py safely.",
    }


def _claude_pre_tool_payload() -> dict[str, object]:
    return {
        "hook_event_name": CLAUDE_PRE_TOOL_USE_EVENT,
        "tool_name": "Edit",
        "tool_input": {"file_path": "src/app.py", "old_string": "value = 1", "new_string": "value = 2"},
    }


def _skip_claude_launcher_smoke(check_name: str, smoke_label: str) -> tuple[DoctorCheck, bool]:
    return DoctorCheck(
        name=check_name,
        status=_OK,
        message=(
            f"{smoke_label} smoke not attempted because Claude state is not "
            f"{CLAUDE_HOST_GLOBAL_CANDIDATE_STATE}."
        ),
    ), False


def _claude_launcher_smoke_output(
    manifest: InstallManifest,
    check_name: str,
    script_name: str,
    payload: dict[str, object],
) -> tuple[DoctorCheck | None, dict[str, object] | None]:
    install_root = manifest.managed_roots.get("install-root")
    if install_root is None:
        return DoctorCheck(
            name=check_name,
            status=_FAIL,
            message="Install root is not recorded in managed_roots.",
        ), None
    ok, response = _run_launcher_smoke(
        claude_hooks_dir(Path(install_root)) / script_name,
        payload,
    )
    if not ok:
        return DoctorCheck(name=check_name, status=_WARN, message=response), None
    assert isinstance(response, dict)
    output = response.get("hookSpecificOutput")
    if not isinstance(output, dict):
        return DoctorCheck(
            name=check_name,
            status=_WARN,
            message="Launcher response missing hookSpecificOutput object.",
        ), None
    return None, output


def _check_manifest_present(manifest_path: Path) -> tuple[DoctorCheck, bool]:
    if manifest_path.exists():
        return DoctorCheck(name="manifest-present", status=_OK, message=f"Manifest found at {manifest_path}."), True
    return DoctorCheck(name="manifest-present", status=_WARN, message=f"Manifest missing at {manifest_path}."), False


def _check_manifest_parseable(manifest_path: Path) -> tuple[DoctorCheck, dict[str, object] | None]:
    try:
        raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return DoctorCheck(name="manifest-parseable", status=_FAIL, message=f"Manifest is not valid JSON: {exc.msg}."), None

    if not isinstance(raw, dict):
        return DoctorCheck(name="manifest-parseable", status=_FAIL, message="Manifest JSON must be an object."), None

    return DoctorCheck(name="manifest-parseable", status=_OK, message="Manifest JSON parsed successfully."), raw


def _check_manifest_schema_valid(manifest_path: Path) -> tuple[DoctorCheck, InstallManifest | None]:
    try:
        manifest = load_manifest(manifest_path)
    except ValueError as exc:
        return DoctorCheck(name="manifest-schema-valid", status=_FAIL, message=f"Manifest schema invalid: {exc}"), None

    return DoctorCheck(name="manifest-schema-valid", status=_OK, message="Manifest schema validated."), manifest


def _check_recorded_assets_present(manifest: InstallManifest) -> DoctorCheck:
    missing_targets: list[str] = []
    for asset in manifest.assets:
        try:
            target_path = resolve_managed_destination(manifest.managed_roots, asset.root, asset.target)
        except ValueError as exc:
            return DoctorCheck(name="recorded-assets-present", status=_FAIL, message=str(exc))
        if not target_path.exists():
            missing_targets.append(f"{asset.root}:{asset.target}")

    if missing_targets:
        return DoctorCheck(
            name="recorded-assets-present",
            status=_WARN,
            message="Missing managed assets: " + ", ".join(missing_targets),
        )

    return DoctorCheck(name="recorded-assets-present", status=_OK, message="All recorded assets are present.")


def _check_python_runtime_available() -> DoctorCheck:
    executable = Path(sys.executable) if sys.executable else None
    if executable is not None and executable.exists():
        return DoctorCheck(
            name="python-runtime-available",
            status=_OK,
            message=f"Python runtime available at {executable}.",
        )

    return DoctorCheck(name="python-runtime-available", status=_FAIL, message="Python runtime is unavailable.")


def _opencode_claim_state(manifest: InstallManifest) -> str | None:
    return opencode_host_state_claim(manifest.host_integration_states.get("opencode"))


def _check_opencode_config_dir_recorded(manifest: InstallManifest) -> DoctorCheck:
    claim_state = _opencode_claim_state(manifest)
    opencode_config_dir = manifest.managed_roots.get(OPENCODE_CONFIG_DIR_ROOT)
    scope_label = _opencode_scope_label(manifest)
    if opencode_config_dir is None:
        return DoctorCheck(
            name="opencode-config-dir-recorded",
            status=_OK,
            message="OpenCode config dir is not recorded in managed_roots.",
            state=claim_state,
        )
    recorded_subject = scope_label or "config dir"
    return DoctorCheck(
        name="opencode-config-dir-recorded",
        status=_OK,
        message=f"OpenCode {recorded_subject} is recorded at {opencode_config_dir}.",
        state=claim_state,
    )


def _opencode_no_plugin_assets_message(scope_label: str | None) -> str:
    if scope_label == "default root":
        return "No OpenCode plugin assets are recorded in the default root."
    if scope_label == "explicit config dir":
        return "No OpenCode plugin assets are recorded in the explicit config dir."
    return "No OpenCode plugin assets are recorded."


def _opencode_missing_plugin_assets_message(
    scope_label: str | None,
    missing_targets: list[str],
    missing_display_targets: list[str],
) -> str:
    if scope_label == "default root":
        return "Missing OpenCode plugin assets in the default root: " + ", ".join(missing_display_targets)
    if scope_label == "explicit config dir":
        return "Missing OpenCode plugin assets in the explicit config dir: " + ", ".join(missing_display_targets)
    return "Missing OpenCode plugin assets: " + ", ".join(missing_targets)


class OpenCodeAssetState:
    def __init__(
        self,
        plugin_assets: list[InstalledAsset],
        has_recorded_opencode_assets: bool,
        has_recorded_bridge_config: bool,
    ) -> None:
        self.plugin_assets = plugin_assets
        self.has_recorded_opencode_assets = has_recorded_opencode_assets
        self.has_recorded_bridge_config = has_recorded_bridge_config


def _opencode_plugin_assets_state(manifest: InstallManifest) -> OpenCodeAssetState:
    plugin_assets: list[InstalledAsset] = []
    has_recorded_opencode_assets = False
    has_recorded_bridge_config = False
    for asset in manifest.assets:
        if asset.host != "opencode":
            continue
        has_recorded_opencode_assets = True
        if asset.root != OPENCODE_CONFIG_DIR_ROOT:
            continue
        plugin_assets.append(asset)
        if asset.target == OPENCODE_BRIDGE_CONFIG_NAME:
            has_recorded_bridge_config = True
    return OpenCodeAssetState(
        plugin_assets=plugin_assets,
        has_recorded_opencode_assets=has_recorded_opencode_assets,
        has_recorded_bridge_config=has_recorded_bridge_config,
    )


def _opencode_missing_plugin_targets(
    manifest: InstallManifest,
    plugin_assets: list[InstalledAsset],
    claim_state: str | None,
) -> DoctorCheck | tuple[list[str], list[str]]:
    missing_targets: list[str] = []
    missing_display_targets: list[str] = []
    for asset in plugin_assets:
        try:
            target_path = resolve_managed_destination(manifest.managed_roots, asset.root, asset.target)
        except ValueError as exc:
            return DoctorCheck(
                name="opencode-plugin-assets-present",
                status=_FAIL,
                message=str(exc),
                state=claim_state,
            )
        if not target_path.exists():
            missing_targets.append(f"{asset.root}:{asset.target}")
            missing_display_targets.append(asset.target)
    return missing_targets, missing_display_targets



def _check_opencode_plugin_assets_present(
    manifest: InstallManifest,
    asset_state: OpenCodeAssetState | None = None,
) -> DoctorCheck:
    claim_state = _opencode_claim_state(manifest)
    scope_label = _opencode_scope_label(manifest)
    host_state = manifest.host_integration_states.get("opencode")
    asset_state = asset_state or _opencode_plugin_assets_state(manifest)
    plugin_assets = asset_state.plugin_assets
    has_recorded_opencode_assets = asset_state.has_recorded_opencode_assets
    has_recorded_opencode_config_dir = manifest.managed_roots.get(OPENCODE_CONFIG_DIR_ROOT) is not None
    if not plugin_assets:
        if has_recorded_opencode_config_dir and (
            has_recorded_opencode_assets or host_state in OPENCODE_EXPLICIT_SCOPE_STATES
        ):
            return DoctorCheck(
                name="opencode-plugin-assets-present",
                status=_WARN,
                message=_opencode_unrecorded_plugin_assets_message(scope_label),
                state=claim_state,
            )
        return DoctorCheck(
            name="opencode-plugin-assets-present",
            status=_OK,
            message=_opencode_no_plugin_assets_message(scope_label),
            state=claim_state,
        )

    missing_plugin_targets = _opencode_missing_plugin_targets(manifest, plugin_assets, claim_state)
    if isinstance(missing_plugin_targets, DoctorCheck):
        return missing_plugin_targets

    missing_targets, missing_display_targets = missing_plugin_targets
    if missing_targets:
        return DoctorCheck(
            name="opencode-plugin-assets-present",
            status=_WARN,
            message=_opencode_missing_plugin_assets_message(
                scope_label,
                missing_targets,
                missing_display_targets,
            ),
            state=claim_state,
        )

    return DoctorCheck(
        name="opencode-plugin-assets-present",
        status=_OK,
        message=_opencode_present_plugin_assets_message(scope_label),
        state=claim_state,
    )


def _opencode_present_plugin_assets_message(scope_label: str | None) -> str:
    if scope_label == "default root":
        return "OpenCode plugin assets are present in the default root."
    if scope_label == "explicit config dir":
        return "OpenCode plugin assets are present in the explicit config dir."
    return "OpenCode plugin assets are present."


def _opencode_unrecorded_plugin_assets_message(scope_label: str | None) -> str:
    if scope_label == "default root":
        return "OpenCode assets are recorded without managed plugin assets in the default root."
    if scope_label == "explicit config dir":
        return "OpenCode assets are recorded without managed plugin assets in the explicit config dir."
    return "OpenCode assets are recorded without managed plugin assets."



def _opencode_no_bridge_config_message(scope_label: str | None) -> str:
    if scope_label == "default root":
        return "No OpenCode bridge config is recorded in the default root."
    if scope_label == "explicit config dir":
        return "No OpenCode bridge config is recorded in the explicit config dir."
    return "No OpenCode bridge config is recorded."


def _opencode_unrecorded_bridge_config_message(scope_label: str | None) -> str:
    if scope_label == "default root":
        return "OpenCode assets are recorded without a managed bridge config in the default root."
    if scope_label == "explicit config dir":
        return "OpenCode assets are recorded without a managed bridge config in the explicit config dir."
    return "OpenCode assets are recorded without a managed bridge config."


def _opencode_bridge_config_state(
    manifest: InstallManifest,
    asset_state: OpenCodeAssetState | None = None,
) -> OpenCodeAssetState:
    return asset_state or _opencode_plugin_assets_state(manifest)


def _check_opencode_bridge_config_present(
    manifest: InstallManifest,
    asset_state: OpenCodeAssetState | None = None,
) -> DoctorCheck:
    claim_state = _opencode_claim_state(manifest)
    host_state = manifest.host_integration_states.get("opencode")
    opencode_config_dir = manifest.managed_roots.get(OPENCODE_CONFIG_DIR_ROOT)
    scope_label = _opencode_scope_label(manifest)
    if opencode_config_dir is None:
        return DoctorCheck(
            name="opencode-bridge-config-present",
            status=_OK,
            message="OpenCode bridge config is not expected because no config dir is recorded.",
            state=claim_state,
        )

    asset_state = _opencode_bridge_config_state(manifest, asset_state)
    if not asset_state.has_recorded_bridge_config:
        if asset_state.has_recorded_opencode_assets or host_state in OPENCODE_EXPLICIT_SCOPE_STATES:
            return DoctorCheck(
                name="opencode-bridge-config-present",
                status=_WARN,
                message=_opencode_unrecorded_bridge_config_message(scope_label),
                state=claim_state,
            )
        return DoctorCheck(
            name="opencode-bridge-config-present",
            status=_OK,
            message=_opencode_no_bridge_config_message(scope_label),
            state=claim_state,
        )

    bridge_config_path = opencode_bridge_config_path(Path(opencode_config_dir))
    if not bridge_config_path.exists():
        if scope_label == "default root":
            message = f"OpenCode bridge config missing in the default root at {bridge_config_path}."
        elif scope_label == "explicit config dir":
            message = f"OpenCode bridge config missing in the explicit config dir at {bridge_config_path}."
        else:
            message = f"OpenCode bridge config missing at {bridge_config_path}."
        return DoctorCheck(
            name="opencode-bridge-config-present",
            status=_WARN,
            message=message,
            state=claim_state,
        )
    if scope_label == "default root":
        message = f"OpenCode bridge config is present in the default root at {bridge_config_path}."
    elif scope_label == "explicit config dir":
        message = f"OpenCode bridge config is present in the explicit config dir at {bridge_config_path}."
    else:
        message = f"OpenCode bridge config is present at {bridge_config_path}."
    return DoctorCheck(
        name="opencode-bridge-config-present",
        status=_OK,
        message=message,
        state=claim_state,
    )


def _opencode_no_plugin_manifest_recorded_check(
    has_recorded_opencode_assets: bool,
    claim_state: str | None,
) -> DoctorCheck:
    if has_recorded_opencode_assets:
        return DoctorCheck(
            name="opencode-manifest-state-recorded",
            status=_WARN,
            message="OpenCode assets are recorded without a managed plugin manifest.",
            state=claim_state,
        )
    return DoctorCheck(
        name="opencode-manifest-state-recorded",
        status=_OK,
        message="No managed OpenCode plugin manifest recorded.",
        state=claim_state,
    )



def _read_opencode_plugin_manifest_payload(
    manifest: InstallManifest,
    asset,
    claim_state: str | None,
) -> DoctorCheck | dict[str, object]:
    try:
        manifest_path = resolve_managed_destination(manifest.managed_roots, asset.root, asset.target)
    except ValueError as exc:
        return DoctorCheck(
            name="opencode-manifest-state-recorded",
            status=_FAIL,
            message=str(exc),
            state=claim_state,
        )
    if not manifest_path.exists():
        return DoctorCheck(
            name="opencode-manifest-state-recorded",
            status=_WARN,
            message="Managed OpenCode plugin manifest is missing.",
            state=claim_state,
        )
    try:
        raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return DoctorCheck(
            name="opencode-manifest-state-recorded",
            status=_FAIL,
            message=f"OpenCode plugin manifest is not valid JSON: {exc.msg}.",
            state=claim_state,
        )
    if not isinstance(raw, dict):
        return DoctorCheck(
            name="opencode-manifest-state-recorded",
            status=_FAIL,
            message="OpenCode plugin manifest JSON must be an object.",
            state=claim_state,
        )
    return raw



def _opencode_manifest_status_check(
    status: object,
    only_metadata_exists: bool,
    claim_state: str | None,
) -> DoctorCheck:
    if only_metadata_exists and status in _ALLOWED_OPENCODE_METADATA_ONLY_STATUSES:
        return DoctorCheck(
            name="opencode-manifest-state-recorded",
            status=_OK,
            message=f"OpenCode manifest status remains {status}.",
            state=claim_state,
        )
    if not only_metadata_exists and status == "unverified":
        return DoctorCheck(
            name="opencode-manifest-state-recorded",
            status=_OK,
            message="OpenCode manifest status remains unverified for non-metadata assets.",
            state=claim_state,
        )
    expected_status = "unverified" if not only_metadata_exists else "unverified or metadata-only-unverified"
    return DoctorCheck(
        name="opencode-manifest-state-recorded",
        status=_WARN,
        message=f"OpenCode status {status!r} does not match expected {expected_status}.",
        state=claim_state,
    )



def _check_opencode_manifest_state_recorded(manifest: InstallManifest) -> DoctorCheck:
    claim_state = _opencode_claim_state(manifest)
    opencode_assets = [asset for asset in manifest.assets if asset.host == "opencode"]
    plugin_manifests = [asset for asset in opencode_assets if asset.kind == "plugin-manifest"]
    if not plugin_manifests:
        return _opencode_no_plugin_manifest_recorded_check(bool(opencode_assets), claim_state)
    if len(plugin_manifests) != 1:
        return DoctorCheck(
            name="opencode-manifest-state-recorded",
            status=_FAIL,
            message="Expected exactly one managed OpenCode plugin manifest.",
            state=claim_state,
        )

    manifest_payload = _read_opencode_plugin_manifest_payload(manifest, plugin_manifests[0], claim_state)
    if isinstance(manifest_payload, DoctorCheck):
        return manifest_payload

    only_metadata_exists = all(asset.kind == "plugin-manifest" for asset in opencode_assets)
    status = manifest_payload.get("status")
    return _opencode_manifest_status_check(status, only_metadata_exists, claim_state)


def _opencode_launcher_smoke_env(manifest: InstallManifest) -> tuple[dict[str, str] | None, str | None]:
    opencode_config_dir = manifest.managed_roots.get(OPENCODE_CONFIG_DIR_ROOT)
    scope_label = _opencode_scope_label(manifest)
    if opencode_config_dir is None:
        return None, "OpenCode launcher smoke requires a recorded config dir."

    bridge_config_path = opencode_bridge_config_path(Path(opencode_config_dir))
    if not bridge_config_path.exists():
        if scope_label == "default root":
            return None, f"OpenCode launcher smoke requires bridge config in the default root at {bridge_config_path}."
        if scope_label == "explicit config dir":
            return None, f"OpenCode launcher smoke requires bridge config in the explicit config dir at {bridge_config_path}."
        return None, f"OpenCode launcher smoke requires bridge config at {bridge_config_path}."

    try:
        bridge_payload = json.loads(bridge_config_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return None, f"OpenCode bridge config is not valid JSON: {exc.msg}."

    if not isinstance(bridge_payload, dict):
        return None, "OpenCode bridge config JSON must be an object."

    core_src = bridge_payload.get("core_src")
    if not isinstance(core_src, str) or core_src == "":
        return None, "OpenCode bridge config missing core_src."

    core_src_path = Path(core_src)
    if not core_src_path.exists():
        return None, f"OpenCode launcher smoke requires core src at {core_src_path}."

    env = os.environ.copy()
    existing_pythonpath = env.get("PYTHONPATH")
    env["PYTHONPATH"] = (
        str(core_src_path)
        if not existing_pythonpath
        else os.pathsep.join((str(core_src_path), existing_pythonpath))
    )
    return env, None


def _check_opencode_launcher_smoke(manifest: InstallManifest, should_run: bool) -> tuple[DoctorCheck, bool]:
    claim_state = _opencode_claim_state(manifest)
    if not should_run:
        return DoctorCheck(
            name="opencode-launcher-smoke",
            status=_OK,
            message="OpenCode launcher smoke not attempted because the current config-dir contract is not eligible for launcher smoke verification.",
            state=claim_state,
        ), False

    install_root = manifest.managed_roots.get("install-root")
    if install_root is None:
        return DoctorCheck(
            name="opencode-launcher-smoke",
            status=_FAIL,
            message="Install root is not recorded in managed_roots.",
            state=claim_state,
        ), False

    env, env_error = _opencode_launcher_smoke_env(manifest)
    if env_error is not None:
        return DoctorCheck(
            name="opencode-launcher-smoke",
            status=_WARN,
            message=env_error,
            state=claim_state,
        ), False

    ok, response = _run_launcher_smoke(
        opencode_launcher_path(Path(install_root)),
        _OPENCODE_SMOKE_PAYLOAD,
        env=env,
        use_payload_arg=True,
    )
    if not ok:
        return DoctorCheck(
            name="opencode-launcher-smoke",
            status=_WARN,
            message=str(response),
            state=claim_state,
        ), False

    assert isinstance(response, dict)
    if response.get("ok") is not True:
        return DoctorCheck(
            name="opencode-launcher-smoke",
            status=_WARN,
            message="Launcher response missing ok=true.",
            state=claim_state,
        ), False

    action = response.get("action")
    if not isinstance(action, dict):
        return DoctorCheck(
            name="opencode-launcher-smoke",
            status=_WARN,
            message="Launcher response missing action object.",
            state=claim_state,
        ), False
    if action.get("host") != "opencode":
        return DoctorCheck(
            name="opencode-launcher-smoke",
            status=_WARN,
            message="Launcher action host is not opencode.",
            state=claim_state,
        ), False
    if action.get("strategy") != "direct-edit":
        return DoctorCheck(
            name="opencode-launcher-smoke",
            status=_WARN,
            message="Launcher action strategy is not direct-edit.",
            state=claim_state,
        ), False
    if action.get("execution") != "direct-edit":
        return DoctorCheck(
            name="opencode-launcher-smoke",
            status=_WARN,
            message="Launcher action execution is not direct-edit.",
            state=claim_state,
        ), False
    reasons = action.get("reasons")
    if not isinstance(reasons, list) or not reasons:
        return DoctorCheck(
            name="opencode-launcher-smoke",
            status=_WARN,
            message="Launcher action reasons must be a non-empty list.",
            state=claim_state,
        ), False

    return DoctorCheck(
        name="opencode-launcher-smoke",
        status=_OK,
        message="OpenCode launcher returned the expected direct-edit action contract.",
        state=claim_state,
    ), True


def _check_opencode_explicit_config_dir_rollout_gated(
    manifest: InstallManifest,
    opencode_checks_ok: bool,
    smoke_ok: bool,
) -> tuple[DoctorCheck, str]:
    claim_state = _opencode_claim_state(manifest)
    host_state = manifest.host_integration_states.get("opencode")
    if host_state not in OPENCODE_EXPLICIT_SCOPE_STATES:
        status = _OK if host_state is None else _WARN
        message = f"OpenCode host state remains {host_state}; explicit-config-dir promotion is not needed."
        if status != _OK:
            message = (
                "OpenCode host-global/default-root behavior remains unverified; "
                "doctor will not emit a host-global state from the current rebuild surface."
            )
        return DoctorCheck(
            name="opencode-explicit-config-dir-rollout-gated",
            status=status,
            message=message,
            state=claim_state,
        ), "unknown"
    if opencode_checks_ok and smoke_ok:
        return DoctorCheck(
            name="opencode-explicit-config-dir-rollout-gated",
            status=_OK,
            message="OpenCode explicit-config-dir candidate passed config-dir, plugin assets, bridge config, and launcher smoke checks.",
            state="verified",
        ), OPENCODE_VERIFIED_EXPLICIT_CONFIG_DIR_STATE
    return DoctorCheck(
        name="opencode-explicit-config-dir-rollout-gated",
        status=_WARN,
        message="OpenCode explicit-config-dir candidate remains gated until config-dir, plugin assets, bridge config, and launcher smoke checks all pass.",
        state=claim_state,
    ), OPENCODE_EXPLICIT_CONFIG_DIR_CANDIDATE_STATE


def _opencode_root_scope(manifest: InstallManifest) -> str | None:
    host_state = manifest.host_integration_states.get("opencode")
    opencode_config_dir = manifest.managed_roots.get(OPENCODE_CONFIG_DIR_ROOT)
    if opencode_config_dir is None:
        return None
    default_root = verified_default_opencode_user_root().resolve()
    recorded_root = Path(opencode_config_dir).resolve()
    if is_explicit_opencode_host_state(host_state):
        return "explicit-config-dir"
    return "default-root" if recorded_root == default_root else "explicit-config-dir"


def _opencode_scope_label(manifest: InstallManifest) -> str | None:
    scope = _opencode_root_scope(manifest)
    if scope == "default-root":
        return "default root"
    if scope == "explicit-config-dir":
        return "explicit config dir"
    return None


def _check_opencode_root_scope_recorded(manifest: InstallManifest) -> tuple[DoctorCheck, str | None]:
    claim_state = _opencode_claim_state(manifest)
    host_state = manifest.host_integration_states.get("opencode")
    if host_state is None:
        return DoctorCheck(
            name="opencode-root-scope-recorded",
            status=_WARN,
            message="OpenCode host integration state is missing from the manifest.",
            state=claim_state,
        ), None
    opencode_config_dir = manifest.managed_roots.get(OPENCODE_CONFIG_DIR_ROOT)
    if opencode_config_dir is None:
        return DoctorCheck(
            name="opencode-root-scope-recorded",
            status=_WARN,
            message="OpenCode config dir is not recorded in managed_roots.",
            state=claim_state,
        ), None
    scope = _opencode_root_scope(manifest)
    default_root_states = {OPENCODE_HOST_GLOBAL_CANDIDATE_STATE}
    expected_states = default_root_states if scope == "default-root" else OPENCODE_EXPLICIT_SCOPE_STATES
    status = _OK if host_state in expected_states else _WARN
    message = f"OpenCode root scope {scope} is recorded as {host_state}."
    if status != _OK:
        expected_label = ", ".join(sorted(expected_states))
        message = f"OpenCode root scope {scope} expected one of {expected_label} but found {host_state}."
    return DoctorCheck(
        name="opencode-root-scope-recorded",
        status=status,
        message=message,
        state=claim_state,
    ), scope


def _check_opencode_host_global_rollout_gated(
    manifest: InstallManifest,
    opencode_checks_ok: bool,
    smoke_ok: bool,
) -> tuple[DoctorCheck, str]:
    claim_state = _opencode_claim_state(manifest)
    host_state = manifest.host_integration_states.get("opencode")
    if host_state in {None, OPENCODE_EXPLICIT_CONFIG_DIR_CANDIDATE_STATE, OPENCODE_VERIFIED_EXPLICIT_CONFIG_DIR_STATE}:
        return DoctorCheck(
            name="opencode-host-global-rollout-gated",
            status=_OK,
            message=f"OpenCode host state remains {host_state}; host-global promotion is not needed.",
            state=claim_state,
        ), host_state or "unknown"
    return DoctorCheck(
        name="opencode-host-global-rollout-gated",
        status=_WARN,
        message=(
            "OpenCode host-global/default-root behavior remains unverified; "
            "doctor will not promote or emit a host-global state from the current rebuild surface."
        ),
        state=claim_state,
    ), "unknown"


def _check_claude_settings_hooked(manifest: InstallManifest) -> DoctorCheck:
    claude_root = manifest.managed_roots.get("claude-user")
    if claude_root is None:
        return DoctorCheck("claude-settings-hooked", _WARN, "Claude user root is not recorded in managed_roots.")
    install_root = manifest.managed_roots.get("install-root")
    if install_root is None:
        return DoctorCheck("claude-settings-hooked", _FAIL, "Install root is not recorded in managed_roots.")
    settings_path = claude_settings_path(Path(claude_root))
    if not settings_path.exists():
        return DoctorCheck("claude-settings-hooked", _WARN, f"Claude settings missing at {settings_path}.")
    try:
        settings = json.loads(settings_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return DoctorCheck("claude-settings-hooked", _FAIL, f"Claude settings invalid JSON: {exc.msg}.")
    if not isinstance(settings, dict):
        return DoctorCheck("claude-settings-hooked", _FAIL, "Claude settings JSON must be an object.")

    managed_hook_commands = claude_managed_hook_commands(Path(install_root))
    cleaned = remove_managed_hooks(
        settings,
        user_prompt_command=managed_hook_commands["user_prompt_submit.py"],
        pre_tool_command=managed_hook_commands["pre_tool_use.py"],
    )
    if cleaned == settings:
        return DoctorCheck("claude-settings-hooked", _WARN, "Installer-managed Claude hook groups are missing.")
    return DoctorCheck("claude-settings-hooked", _OK, "Claude settings include installer-managed hook groups.")


def _check_claude_skills_present(manifest: InstallManifest) -> DoctorCheck:
    claude_root = manifest.managed_roots.get("claude-user")
    if claude_root is None:
        return DoctorCheck("claude-skills-present", _WARN, "Claude user root is not recorded in managed_roots.")
    missing = []
    for skill_name in ("python-safe-editing", "host-routing"):
        skill_path = claude_skill_dir(Path(claude_root), skill_name) / "SKILL.md"
        if not skill_path.exists():
            missing.append(str(skill_path))
    if missing:
        return DoctorCheck("claude-skills-present", _WARN, "Missing Claude skill files: " + ", ".join(missing))
    return DoctorCheck("claude-skills-present", _OK, "Claude skill files are present.")


def _check_claude_hook_launchers_present(manifest: InstallManifest) -> DoctorCheck:
    install_root = manifest.managed_roots.get("install-root")
    if install_root is None:
        return DoctorCheck("claude-hook-launchers-present", _FAIL, "Install root is not recorded in managed_roots.")
    missing = []
    for relative_path in ("_bootstrap.py", "user_prompt_submit.py", "pre_tool_use.py"):
        launcher = claude_hooks_dir(Path(install_root)) / relative_path
        if not launcher.exists():
            missing.append(str(launcher))
    if missing:
        return DoctorCheck("claude-hook-launchers-present", _WARN, "Missing Claude hook launchers: " + ", ".join(missing))
    return DoctorCheck("claude-hook-launchers-present", _OK, "Claude hook launchers are present.")


def _check_claude_hook_runtime_present(manifest: InstallManifest) -> DoctorCheck:
    install_root = manifest.managed_roots.get("install-root")
    if install_root is None:
        return DoctorCheck("claude-hook-runtime-present", _FAIL, "Install root is not recorded in managed_roots.")
    runtime_root = Path(install_root) / "assets/packages/plugin/claude-code/runtime"
    missing = []
    for relative_path in ("__init__.py", "claude_code_hooks.py"):
        runtime_path = runtime_root / relative_path
        if not runtime_path.exists():
            missing.append(str(runtime_path))
    if missing:
        return DoctorCheck("claude-hook-runtime-present", _WARN, "Missing Claude hook runtime: " + ", ".join(missing))
    return DoctorCheck("claude-hook-runtime-present", _OK, "Claude hook runtime is present.")


def _check_claude_root_scope_recorded(manifest: InstallManifest) -> tuple[DoctorCheck, str | None]:
    host_state = manifest.host_integration_states.get("claude-code")
    if host_state is None:
        return DoctorCheck(
            name="claude-root-scope-recorded",
            status=_WARN,
            message="Claude host integration state is missing from the manifest.",
        ), None
    claude_root = manifest.managed_roots.get("claude-user")
    if claude_root is None:
        return DoctorCheck(
            name="claude-root-scope-recorded",
            status=_WARN,
            message="Claude user root is not recorded in managed_roots.",
        ), None
    scope = claude_root_scope(Path(claude_root))
    expected_state = (
        CLAUDE_HOST_GLOBAL_CANDIDATE_STATE
        if scope == "default-home"
        else CLAUDE_VERIFIED_EXPLICIT_ROOT_STATE
    )
    status = _OK if host_state == expected_state else _WARN
    message = f"Claude root scope {scope} is recorded as {host_state}."
    if status != _OK:
        message = f"Claude root scope {scope} expected {expected_state} but found {host_state}."
    return DoctorCheck(name="claude-root-scope-recorded", status=status, message=message), scope


def _run_launcher_smoke(
    launcher_path: Path,
    payload: dict[str, object],
    *,
    env: dict[str, str] | None = None,
    use_payload_arg: bool = False,
) -> tuple[bool, str | dict[str, object]]:
    if not launcher_path.exists():
        return False, f"Launcher missing at {launcher_path}."
    command = [sys.executable, str(launcher_path)]
    stdin_text = json.dumps(payload)
    if use_payload_arg:
        command.extend(["--payload-json", stdin_text])
        stdin_text = None
    try:
        result = subprocess.run(
            command,
            input=stdin_text,
            capture_output=True,
            text=True,
            timeout=_LAUNCHER_SMOKE_TIMEOUT_SECONDS,
            env=env,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return False, f"Launcher timed out after {_LAUNCHER_SMOKE_TIMEOUT_SECONDS} seconds."
    if result.returncode != 0:
        return False, f"Launcher exited with code {result.returncode}."
    try:
        raw = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        return False, f"Launcher stdout is not valid JSON: {exc.msg}."
    if not isinstance(raw, dict):
        return False, "Launcher stdout JSON must be an object."
    return True, raw


def _check_claude_launcher_user_prompt_smoke(manifest: InstallManifest, should_run: bool) -> tuple[DoctorCheck, bool]:
    check_name = "claude-launcher-user-prompt-smoke"
    if not should_run:
        return _skip_claude_launcher_smoke(check_name, "User prompt")
    check, output = _claude_launcher_smoke_output(
        manifest,
        check_name,
        "user_prompt_submit.py",
        _claude_user_prompt_payload(),
    )
    if check is not None:
        return check, False
    assert output is not None
    if output.get("hookEventName") != CLAUDE_USER_PROMPT_SUBMIT_EVENT:
        return DoctorCheck(
            name=check_name,
            status=_WARN,
            message=(
                "Launcher response did not report "
                f"{CLAUDE_USER_PROMPT_SUBMIT_EVENT}."
            ),
        ), False
    if not output.get("additionalContext"):
        return DoctorCheck(
            name=check_name,
            status=_WARN,
            message="Launcher response missing additionalContext.",
        ), False
    return DoctorCheck(
        name=check_name,
        status=_OK,
        message=(
            "Claude user prompt launcher returned expected "
            f"{CLAUDE_USER_PROMPT_SUBMIT_EVENT} output."
        ),
    ), True


def _check_claude_launcher_pre_tool_smoke(manifest: InstallManifest, should_run: bool) -> tuple[DoctorCheck, bool]:
    check_name = "claude-launcher-pre-tool-smoke"
    if not should_run:
        return _skip_claude_launcher_smoke(check_name, "Pre-tool")
    check, output = _claude_launcher_smoke_output(
        manifest,
        check_name,
        "pre_tool_use.py",
        _claude_pre_tool_payload(),
    )
    if check is not None:
        return check, False
    assert output is not None
    if output.get("hookEventName") != CLAUDE_PRE_TOOL_USE_EVENT:
        return DoctorCheck(
            name=check_name,
            status=_WARN,
            message=(
                "Launcher response did not report "
                f"{CLAUDE_PRE_TOOL_USE_EVENT}."
            ),
        ), False
    if output.get("permissionDecision") != "allow":
        return DoctorCheck(
            name=check_name,
            status=_WARN,
            message="Launcher response did not allow the conservative Edit payload.",
        ), False
    return DoctorCheck(
        name=check_name,
        status=_OK,
        message=(
            "Claude pre-tool launcher returned expected "
            f"{CLAUDE_PRE_TOOL_USE_EVENT} allow output."
        ),
    ), True


def _check_claude_host_global_rollout_gated(
    manifest: InstallManifest,
    claude_checks_ok: bool,
    user_prompt_ok: bool,
    pre_tool_ok: bool,
) -> tuple[DoctorCheck, str]:
    host_state = manifest.host_integration_states.get("claude-code")
    if host_state != CLAUDE_HOST_GLOBAL_CANDIDATE_STATE:
        return DoctorCheck(
            name="claude-host-global-rollout-gated",
            status=_OK,
            message=f"Claude host state remains {host_state}; host-global promotion is not needed.",
        ), host_state or "unknown"
    if claude_checks_ok and user_prompt_ok and pre_tool_ok:
        return DoctorCheck(
            name="claude-host-global-rollout-gated",
            status=_OK,
            message="Claude host-global candidate passed wiring and launcher smoke checks.",
        ), CLAUDE_VERIFIED_HOST_GLOBAL_STATE
    return DoctorCheck(
        name="claude-host-global-rollout-gated",
        status=_WARN,
        message="Claude host-global candidate remains gated until wiring and launcher smoke checks all pass.",
    ), CLAUDE_HOST_GLOBAL_CANDIDATE_STATE


def _aggregate_status(checks: list[DoctorCheck]) -> str:
    statuses = {check.status for check in checks}
    if _FAIL in statuses:
        return _FAIL
    if _WARN in statuses:
        return _WARN
    return _OK


def run_doctor(
    install_root: Path | str | None = None,
    claude_user_root: Path | str | None = None,
    opencode_config_dir: Path | str | None = None,
) -> DoctorResult:
    resolved_install_root = resolve_install_root(str(install_root) if install_root is not None else None)
    requested_claude_user_root = (
        resolve_claude_user_root(str(claude_user_root)) if claude_user_root is not None else None
    )
    requested_opencode_config_dir = (
        resolve_opencode_config_dir(str(opencode_config_dir)) if opencode_config_dir is not None else None
    )
    manifest_path = manifest_path_for(resolved_install_root)
    checks: list[DoctorCheck] = []
    host_states: dict[str, str] = {}

    def _result() -> DoctorResult:
        status = _aggregate_status(checks)
        issues = [f"{check.name}: {check.message}" for check in checks if check.status != _OK]
        return DoctorResult(
            success=True,
            message=f"Doctor completed with status {status}.",
            status=status,
            checks=checks,
            issues=issues,
            host_states=host_states,
        )

    manifest_present_check, manifest_present = _check_manifest_present(manifest_path)
    checks.append(manifest_present_check)
    if not manifest_present:
        return _result()

    manifest_parseable_check, _raw_manifest = _check_manifest_parseable(manifest_path)
    checks.append(manifest_parseable_check)
    if _raw_manifest is None:
        return _result()

    manifest_schema_check, manifest = _check_manifest_schema_valid(manifest_path)
    checks.append(manifest_schema_check)
    if manifest is None:
        return _result()

    recorded_assets_check = _check_recorded_assets_present(manifest)
    checks.append(recorded_assets_check)

    python_runtime_check = _check_python_runtime_available()
    checks.append(python_runtime_check)

    recorded_claude_root = manifest.managed_roots.get("claude-user")
    if requested_claude_user_root is None:
        claude_user_root_match_check = DoctorCheck(
            name="claude-user-root-match",
            status=_OK,
            message="Claude user root not explicitly provided; using manifest recorded root.",
        )
        claude_user_root_matches = True
    elif recorded_claude_root is None:
        claude_user_root_match_check = DoctorCheck(
            name="claude-user-root-match",
            status=_WARN,
            message="Manifest did not record a Claude user root to match against.",
        )
        claude_user_root_matches = False
    else:
        claude_user_root_matches = Path(recorded_claude_root).resolve() == requested_claude_user_root.resolve()
        claude_user_root_match_check = DoctorCheck(
            name="claude-user-root-match",
            status=_OK if claude_user_root_matches else _WARN,
            message=(
                f"Claude user root matches manifest: {recorded_claude_root}."
                if claude_user_root_matches
                else (
                    "Claude user root does not match manifest managed_roots: "
                    f"{requested_claude_user_root} != {recorded_claude_root}"
                )
            ),
        )
    checks.append(claude_user_root_match_check)

    claude_settings_check = _check_claude_settings_hooked(manifest)
    claude_skills_check = _check_claude_skills_present(manifest)
    claude_launchers_check = _check_claude_hook_launchers_present(manifest)
    claude_runtime_check = _check_claude_hook_runtime_present(manifest)
    claude_root_scope_check, _claude_scope = _check_claude_root_scope_recorded(manifest)
    checks.extend(
        (
            claude_settings_check,
            claude_skills_check,
            claude_launchers_check,
            claude_runtime_check,
            claude_root_scope_check,
        )
    )

    should_run_claude_smoke = manifest.host_integration_states.get("claude-code") == CLAUDE_HOST_GLOBAL_CANDIDATE_STATE
    claude_user_prompt_check, claude_user_prompt_ok = _check_claude_launcher_user_prompt_smoke(
        manifest,
        should_run_claude_smoke,
    )
    claude_pre_tool_check, claude_pre_tool_ok = _check_claude_launcher_pre_tool_smoke(
        manifest,
        should_run_claude_smoke,
    )
    checks.extend((claude_user_prompt_check, claude_pre_tool_check))

    claude_checks_ok = all(
        check.status == _OK
        for check in (
            claude_settings_check,
            claude_skills_check,
            claude_launchers_check,
            claude_runtime_check,
            claude_root_scope_check,
        )
    )
    claude_rollout_check, derived_claude_state = _check_claude_host_global_rollout_gated(
        manifest,
        claude_checks_ok,
        claude_user_prompt_ok,
        claude_pre_tool_ok,
    )
    checks.append(claude_rollout_check)
    if derived_claude_state != "unknown":
        host_states["claude-code"] = derived_claude_state

    recorded_opencode_config_dir = manifest.managed_roots.get(OPENCODE_CONFIG_DIR_ROOT)
    if requested_opencode_config_dir is None:
        opencode_config_dir_match_check = DoctorCheck(
            name="opencode-config-dir-match",
            status=_OK,
            message="OpenCode config dir not explicitly provided; using manifest recorded value.",
            state=_opencode_claim_state(manifest),
        )
        opencode_config_dir_matches = True
    elif recorded_opencode_config_dir is None:
        opencode_config_dir_match_check = DoctorCheck(
            name="opencode-config-dir-match",
            status=_WARN,
            message="Manifest did not record an OpenCode config dir to match against.",
            state=_opencode_claim_state(manifest),
        )
        opencode_config_dir_matches = False
    else:
        opencode_config_dir_matches = (
            Path(recorded_opencode_config_dir).resolve() == requested_opencode_config_dir.resolve()
        )
        opencode_config_dir_match_check = DoctorCheck(
            name="opencode-config-dir-match",
            status=_OK if opencode_config_dir_matches else _WARN,
            message=(
                f"OpenCode config dir matches manifest: {recorded_opencode_config_dir}."
                if opencode_config_dir_matches
                else (
                    "OpenCode config dir does not match manifest managed_roots: "
                    f"{requested_opencode_config_dir} != {recorded_opencode_config_dir}"
                )
            ),
            state=_opencode_claim_state(manifest),
        )
    checks.append(opencode_config_dir_match_check)

    opencode_config_dir_check = _check_opencode_config_dir_recorded(manifest)
    opencode_asset_state = _opencode_plugin_assets_state(manifest)
    opencode_plugin_assets_check = _check_opencode_plugin_assets_present(manifest, opencode_asset_state)
    opencode_bridge_config_check = _check_opencode_bridge_config_present(manifest, opencode_asset_state)
    opencode_manifest_check = _check_opencode_manifest_state_recorded(manifest)
    opencode_root_scope_check, _opencode_scope = _check_opencode_root_scope_recorded(manifest)
    checks.extend(
        (
            opencode_config_dir_check,
            opencode_plugin_assets_check,
            opencode_bridge_config_check,
            opencode_manifest_check,
            opencode_root_scope_check,
        )
    )

    should_run_opencode_smoke = (
        manifest.host_integration_states.get("opencode")
        in OPENCODE_EXPLICIT_SCOPE_STATES | {OPENCODE_HOST_GLOBAL_CANDIDATE_STATE}
        and recorded_opencode_config_dir is not None
        and opencode_config_dir_matches
    )
    opencode_launcher_smoke_check, opencode_launcher_smoke_ok = _check_opencode_launcher_smoke(
        manifest,
        should_run_opencode_smoke,
    )
    checks.append(opencode_launcher_smoke_check)

    opencode_checks_ok = all(
        check.status == _OK
        for check in (
            opencode_config_dir_check,
            opencode_plugin_assets_check,
            opencode_bridge_config_check,
        )
    ) and recorded_opencode_config_dir is not None and opencode_config_dir_matches
    opencode_host_global_checks_ok = opencode_checks_ok and opencode_root_scope_check.status == _OK

    opencode_rollout_check, derived_opencode_state = _check_opencode_explicit_config_dir_rollout_gated(
        manifest,
        opencode_checks_ok,
        opencode_launcher_smoke_ok,
    )
    checks.append(opencode_rollout_check)
    opencode_host_global_rollout_check, derived_host_global_opencode_state = _check_opencode_host_global_rollout_gated(
        manifest,
        opencode_host_global_checks_ok,
        opencode_launcher_smoke_ok,
    )
    checks.append(opencode_host_global_rollout_check)
    final_opencode_state = derived_opencode_state
    if manifest.host_integration_states.get("opencode") == OPENCODE_HOST_GLOBAL_CANDIDATE_STATE:
        final_opencode_state = derived_host_global_opencode_state
    if final_opencode_state != "unknown":
        host_states["opencode"] = final_opencode_state

    return _result()

