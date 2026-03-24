from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(slots=True)
class InstalledAsset:
    source: str
    target: str
    kind: str
    host: str | None = None
    root: str = "install-root"


@dataclass(slots=True)
class InstallManifest:
    manifest_version: int
    tool: str
    install_mode: str
    install_root: str
    source_root: str
    assets: tuple[InstalledAsset, ...] = field(default_factory=tuple)
    managed_roots: dict[str, str] = field(default_factory=dict)
    hosts: tuple[str, ...] = field(default_factory=tuple)
    host_integration_states: dict[str, str] = field(default_factory=dict)


@dataclass(slots=True)
class OperationResult:
    success: bool
    message: str = ""


@dataclass(slots=True)
class InstallResult(OperationResult):
    install_root: Path | None = None
    installed_assets: tuple[InstalledAsset, ...] = field(default_factory=tuple)
    installed_count: int = 0
    hosts: tuple[str, ...] = field(default_factory=tuple)
    host_integration_states: dict[str, str] = field(default_factory=dict)


@dataclass(slots=True)
class UninstallResult(OperationResult):
    removed_assets: list[InstalledAsset] = field(default_factory=list)


@dataclass(slots=True)
class DoctorCheck:
    name: str
    status: str
    message: str = ""
    state: str | None = None


@dataclass(slots=True)
class DoctorResult(OperationResult):
    status: str = "ok"
    checks: list[DoctorCheck] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)
    host_states: dict[str, str] = field(default_factory=dict)
