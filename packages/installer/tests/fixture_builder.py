from __future__ import annotations

import json
import tempfile
from pathlib import Path


_REAL_REPO_ROOT = Path(__file__).resolve().parents[3]
_REAL_CLAUDE_ASSET_PATHS = (
    "packages/plugin/claude-code/hooks/_bootstrap.py",
    "packages/plugin/claude-code/hooks/user_prompt_submit.py",
    "packages/plugin/claude-code/hooks/pre_tool_use.py",
    "packages/plugin/claude-code/runtime/__init__.py",
    "packages/plugin/claude-code/runtime/claude_code_hooks.py",
)


_REPO_ASSETS = {
    "skills/python-safe-editing/SKILL.md": "# Python Safe Editing\n\nRepo-local baseline skill asset.\n",
    "skills/host-routing/SKILL.md": "# Host Routing\n\nRepo-local baseline routing skill asset.\n",
    "packages/plugin/claude-code/manifest.json": '{\n  "host": "claude-code",\n  "status": "baseline-repo-local"\n}\n',
    "packages/plugin/claude-code/templates/README.txt": "Repo-local Claude Code template baseline.\n",
    "packages/plugin/claude-code/hooks/_bootstrap.py": "def bootstrap():\n    return 'bootstrap'\n",
    "packages/plugin/claude-code/hooks/user_prompt_submit.py": "from _bootstrap import bootstrap\n\nprint(bootstrap())\n",
    "packages/plugin/claude-code/hooks/pre_tool_use.py": "from _bootstrap import bootstrap\n\nprint(bootstrap())\n",
    "packages/plugin/claude-code/runtime/__init__.py": "from .claude_code_hooks import main\n",
    "packages/plugin/claude-code/runtime/claude_code_hooks.py": "def main(argv=None):\n    return 0\n",
    "packages/plugin/opencode/manifest.json": '{\n  "host": "opencode",\n  "status": "unverified",\n  "integration_state": "assumed-partial",\n  "notes": "Repo-managed scaffold baseline only. Host integration details remain unverified and claim-gated."\n}\n',
    "packages/plugin/opencode/config-dir/plugins/editpyskills.js": "export const EditPySkillsPlugin = async () => ({})\n",
    "packages/plugin/opencode/scaffold/launcher.py": "from runtime.opencode_scaffold import main\n\nif __name__ == '__main__':\n    raise SystemExit(main())\n",
    "packages/plugin/opencode/scaffold/runtime/__init__.py": "from .opencode_scaffold import main\n",
    "packages/plugin/opencode/scaffold/runtime/opencode_scaffold.py": "def main(argv=None):\n    return 0\n",
    "packages/plugin/opencode/scaffold/runtime/contracts.py": "from editpyskills.adapters.base import AdapterAction\n",
    "packages/plugin/opencode/templates/README.txt": "Repo-local OpenCode template baseline.\n",
}


def build_installer_repo_fixture() -> Path:
    repo_root = Path(tempfile.mkdtemp())
    for relative_path, content in _REPO_ASSETS.items():
        path = repo_root / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    for relative_path in _REAL_CLAUDE_ASSET_PATHS:
        source_path = _REAL_REPO_ROOT / relative_path
        target_path = repo_root / relative_path
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_text(source_path.read_text(encoding="utf-8"), encoding="utf-8")

    ignored_path = repo_root / "packages/plugin/opencode/templates/ignored.txt"
    ignored_path.parent.mkdir(parents=True, exist_ok=True)
    ignored_path.write_text("should not be collected\n", encoding="utf-8")

    return repo_root


def seed_default_home_claude_state(fake_home: Path) -> tuple[Path, Path]:
    claude_user_root = fake_home / ".claude"
    settings_path = claude_user_root / "settings.json"
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    settings_path.write_text(json.dumps({"theme": "dark"}), encoding="utf-8")

    custom_skill_path = claude_user_root / "skills/custom-skill/SKILL.md"
    custom_skill_path.parent.mkdir(parents=True, exist_ok=True)
    custom_skill_path.write_text("# Custom Skill\n\nKeep me.\n", encoding="utf-8")
    return settings_path, custom_skill_path
