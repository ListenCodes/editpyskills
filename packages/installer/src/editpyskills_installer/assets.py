from __future__ import annotations

from pathlib import Path

from .models import InstalledAsset


def _build_asset(
    repo_root: Path,
    relative_path: str,
    kind: str,
    host: str | None = None,
    *,
    root: str = "install-root",
    target: str | None = None,
) -> InstalledAsset:
    return InstalledAsset(
        source=str(repo_root / relative_path),
        target=relative_path if target is None else target,
        kind=kind,
        host=host,
        root=root,
    )


def collect_repo_assets(repo_root: Path) -> tuple[InstalledAsset, ...]:
    return (
        _build_asset(
            repo_root,
            "skills/python-safe-editing/SKILL.md",
            "skill",
            root="claude-user",
        ),
        _build_asset(
            repo_root,
            "skills/host-routing/SKILL.md",
            "skill",
            root="claude-user",
        ),
        _build_asset(
            repo_root,
            "packages/plugin/claude-code/manifest.json",
            "plugin-manifest",
            host="claude-code",
        ),
        _build_asset(
            repo_root,
            "packages/plugin/claude-code/templates/README.txt",
            "template",
            host="claude-code",
        ),
        _build_asset(
            repo_root,
            "packages/plugin/claude-code/hooks/_bootstrap.py",
            "hook-launcher",
            host="claude-code",
        ),
        _build_asset(
            repo_root,
            "packages/plugin/claude-code/hooks/user_prompt_submit.py",
            "hook-launcher",
            host="claude-code",
        ),
        _build_asset(
            repo_root,
            "packages/plugin/claude-code/hooks/pre_tool_use.py",
            "hook-launcher",
            host="claude-code",
        ),
        _build_asset(
            repo_root,
            "packages/plugin/claude-code/runtime/__init__.py",
            "hook-runtime",
            host="claude-code",
        ),
        _build_asset(
            repo_root,
            "packages/plugin/claude-code/runtime/claude_code_hooks.py",
            "hook-runtime",
            host="claude-code",
        ),
        _build_asset(
            repo_root,
            "packages/plugin/opencode/manifest.json",
            "plugin-manifest",
            host="opencode",
        ),
        _build_asset(
            repo_root,
            "packages/plugin/opencode/config-dir/plugins/editpyskills.js",
            "config-dir-plugin",
            host="opencode",
            root="opencode-config-dir",
            target="plugins/editpyskills.js",
        ),
        _build_asset(
            repo_root,
            "packages/plugin/opencode/scaffold/launcher.py",
            "scaffold-launcher",
            host="opencode",
        ),
        _build_asset(
            repo_root,
            "packages/plugin/opencode/scaffold/runtime/__init__.py",
            "scaffold-runtime",
            host="opencode",
        ),
        _build_asset(
            repo_root,
            "packages/plugin/opencode/scaffold/runtime/opencode_scaffold.py",
            "scaffold-runtime",
            host="opencode",
        ),
        _build_asset(
            repo_root,
            "packages/plugin/opencode/scaffold/runtime/contracts.py",
            "scaffold-runtime",
            host="opencode",
        ),
        _build_asset(
            repo_root,
            "packages/plugin/opencode/templates/README.txt",
            "template",
            host="opencode",
        ),
    )
