import importlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from editpyskills_installer.claude_code import (
    build_pre_tool_use_group,
    build_user_prompt_submit_group,
    claude_hook_command,
    claude_host_state_for_scope,
    claude_hooks_dir,
    claude_root_scope,
    claude_settings_path,
    claude_skill_dir,
    merge_managed_hooks,
    remove_managed_hooks,
    resolve_claude_user_root,
)


class ClaudeCodeInstallerTests(unittest.TestCase):
    def test_resolve_claude_user_root_returns_explicit_path(self):
        self.assertEqual(
            resolve_claude_user_root("/tmp/claude-home"),
            Path("/tmp/claude-home"),
        )

    def test_resolve_claude_user_root_falls_back_to_default_home_directory_for_falsey_values(self):
        with patch("editpyskills_installer.claude_code.Path.home", return_value=Path("/tmp/home")):
            self.assertEqual(resolve_claude_user_root(None), Path("/tmp/home/.claude"))
            self.assertEqual(resolve_claude_user_root(""), Path("/tmp/home/.claude"))

    def test_claude_root_scope_classifies_explicit_and_default_home_roots(self):
        with patch("editpyskills_installer.claude_code.Path.home", return_value=Path("/tmp/home")):
            self.assertEqual(claude_root_scope(Path("/tmp/custom-claude")), "explicit-root")
            self.assertEqual(claude_root_scope(Path("/tmp/home/.claude")), "default-home")

    def test_claude_host_state_for_scope_maps_known_scopes(self):
        self.assertEqual(claude_host_state_for_scope("explicit-root"), "verified-explicit-root")
        self.assertEqual(claude_host_state_for_scope("default-home"), "host-global-candidate")

    def test_claude_host_state_contract_is_shared(self):
        module = importlib.import_module("editpyskills_installer.claude_code")
        explicit_root_state = getattr(module, "CLAUDE_VERIFIED_EXPLICIT_ROOT_STATE", None)
        host_global_candidate_state = getattr(module, "CLAUDE_HOST_GLOBAL_CANDIDATE_STATE", None)

        self.assertEqual(explicit_root_state, "verified-explicit-root")
        self.assertEqual(host_global_candidate_state, "host-global-candidate")
        self.assertEqual(claude_host_state_for_scope("explicit-root"), explicit_root_state)
        self.assertEqual(claude_host_state_for_scope("default-home"), host_global_candidate_state)

    def test_claude_host_state_for_scope_raises_for_unknown_scope(self):
        with self.assertRaises(ValueError):
            claude_host_state_for_scope("unknown-scope")

    def test_default_claude_paths_match_documented_layout(self):
        root = Path(tempfile.mkdtemp())
        install_root = Path(tempfile.mkdtemp())

        self.assertEqual(claude_settings_path(root), root / "settings.json")
        self.assertEqual(
            claude_skill_dir(root, "python-safe-editing"),
            root / "skills" / "python-safe-editing",
        )
        self.assertEqual(
            claude_hooks_dir(install_root),
            install_root / "assets" / "packages" / "plugin" / "claude-code" / "hooks",
        )

    def test_build_user_prompt_submit_group_uses_expected_shape(self):
        self.assertEqual(
            build_user_prompt_submit_group("/managed/user_prompt_submit.py"),
            {
                "hooks": [
                    {
                        "type": "command",
                        "command": "/managed/user_prompt_submit.py",
                    }
                ]
            },
        )

    def test_build_pre_tool_use_group_uses_expected_shape(self):
        self.assertEqual(
            build_pre_tool_use_group("/managed/pre_tool_use.py"),
            {
                "matcher": "Edit|Write",
                "hooks": [
                    {
                        "type": "command",
                        "command": "/managed/pre_tool_use.py",
                    }
                ],
            },
        )

    def test_claude_hook_command_points_to_managed_hook_launcher(self):
        install_root = Path("/tmp/install-root")

        self.assertEqual(
            claude_hook_command(install_root, "user_prompt_submit.py"),
            f'{sys.executable} "{claude_hooks_dir(install_root) / "user_prompt_submit.py"}"',
        )

    def test_claude_managed_hook_commands_returns_shared_mapping_for_known_launchers(self):
        install_root = Path("/tmp/install-root")
        module = importlib.import_module("editpyskills_installer.claude_code")
        helper = getattr(module, "claude_managed_hook_commands", None)

        self.assertIsNotNone(helper)
        self.assertEqual(
            helper(install_root),
            {
                "user_prompt_submit.py": claude_hook_command(install_root, "user_prompt_submit.py"),
                "pre_tool_use.py": claude_hook_command(install_root, "pre_tool_use.py"),
            },
        )

    def test_merge_managed_hooks_adds_only_managed_groups_and_preserves_unrelated_content(self):
        settings = {
            "theme": "dark",
            "hooks": {
                "UserPromptSubmit": [
                    {
                        "hooks": [
                            {
                                "type": "command",
                                "command": "/custom/user_prompt_submit.py",
                            }
                        ]
                    },
                    {
                        "extra": True,
                        "hooks": [
                            {
                                "type": "command",
                                "command": "/managed/user_prompt_submit.py",
                            }
                        ],
                    },
                ],
                "PreToolUse": [
                    {
                        "matcher": "Read",
                        "hooks": [
                            {
                                "type": "command",
                                "command": "/custom/read_guard.py",
                            }
                        ],
                    },
                    {
                        "matcher": "Edit|Write",
                        "hooks": [
                            {
                                "type": "command",
                                "command": "/managed/pre_tool_use.py",
                            },
                            {
                                "type": "command",
                                "command": "/custom/extra_hook.py",
                            },
                        ],
                    },
                ],
            },
        }

        merged = merge_managed_hooks(
            settings,
            user_prompt_command="/managed/user_prompt_submit.py",
            pre_tool_command="/managed/pre_tool_use.py",
        )

        self.assertEqual(merged["theme"], "dark")
        self.assertEqual(
            merged["hooks"]["UserPromptSubmit"],
            [
                {
                    "hooks": [
                        {
                            "type": "command",
                            "command": "/custom/user_prompt_submit.py",
                        }
                    ]
                },
                {
                    "extra": True,
                    "hooks": [
                        {
                            "type": "command",
                            "command": "/managed/user_prompt_submit.py",
                        }
                    ],
                },
                {
                    "hooks": [
                        {
                            "type": "command",
                            "command": "/managed/user_prompt_submit.py",
                        }
                    ]
                },
            ],
        )
        self.assertEqual(
            merged["hooks"]["PreToolUse"],
            [
                {
                    "matcher": "Read",
                    "hooks": [
                        {
                            "type": "command",
                            "command": "/custom/read_guard.py",
                        }
                    ],
                },
                {
                    "matcher": "Edit|Write",
                    "hooks": [
                        {
                            "type": "command",
                            "command": "/managed/pre_tool_use.py",
                        },
                        {
                            "type": "command",
                            "command": "/custom/extra_hook.py",
                        },
                    ],
                },
                {
                    "matcher": "Edit|Write",
                    "hooks": [
                        {
                            "type": "command",
                            "command": "/managed/pre_tool_use.py",
                        }
                    ],
                },
            ],
        )

    def test_merge_managed_hooks_is_idempotent_and_preserves_unrelated_groups(self):
        settings = {
            "hooks": {
                "UserPromptSubmit": [
                    build_user_prompt_submit_group("/managed/user_prompt_submit.py"),
                    build_user_prompt_submit_group("/custom/user_prompt_submit.py"),
                ],
                "PreToolUse": [
                    build_pre_tool_use_group("/managed/pre_tool_use.py"),
                    {
                        "matcher": "Bash",
                        "hooks": [
                            {
                                "type": "command",
                                "command": "/custom/bash_guard.py",
                            }
                        ],
                    },
                ],
            }
        }

        merged = merge_managed_hooks(
            settings,
            user_prompt_command="/managed/user_prompt_submit.py",
            pre_tool_command="/managed/pre_tool_use.py",
        )
        merged_again = merge_managed_hooks(
            merged,
            user_prompt_command="/managed/user_prompt_submit.py",
            pre_tool_command="/managed/pre_tool_use.py",
        )

        self.assertEqual(merged, merged_again)
        self.assertEqual(
            merged_again["hooks"]["UserPromptSubmit"],
            [
                build_user_prompt_submit_group("/managed/user_prompt_submit.py"),
                build_user_prompt_submit_group("/custom/user_prompt_submit.py"),
            ],
        )
        self.assertEqual(
            merged_again["hooks"]["PreToolUse"],
            [
                build_pre_tool_use_group("/managed/pre_tool_use.py"),
                {
                    "matcher": "Bash",
                    "hooks": [
                        {
                            "type": "command",
                            "command": "/custom/bash_guard.py",
                        }
                    ],
                },
            ],
        )

    def test_remove_managed_hooks_removes_only_matching_command_groups(self):
        settings = {
            "editor": {"fontSize": 14},
            "hooks": {
                "UserPromptSubmit": [
                    build_user_prompt_submit_group("/custom/user_prompt_submit.py"),
                    {
                        "extra": True,
                        "hooks": [
                            {
                                "type": "command",
                                "command": "/managed/user_prompt_submit.py",
                            }
                        ],
                    },
                    build_user_prompt_submit_group("/managed/user_prompt_submit.py"),
                ],
                "PreToolUse": [
                    {
                        "matcher": "Edit|Write",
                        "hooks": [
                            {
                                "type": "command",
                                "command": "/managed/pre_tool_use.py",
                            },
                            {
                                "type": "command",
                                "command": "/custom/extra_hook.py",
                            },
                        ],
                    },
                    build_pre_tool_use_group("/managed/pre_tool_use.py"),
                    {
                        "matcher": "Edit|Write",
                        "hooks": [
                            {
                                "type": "command",
                                "command": "/custom/pre_tool_use.py",
                            }
                        ],
                    },
                ],
            },
        }

        cleaned = remove_managed_hooks(
            settings,
            user_prompt_command="/managed/user_prompt_submit.py",
            pre_tool_command="/managed/pre_tool_use.py",
        )

        self.assertEqual(cleaned["editor"], {"fontSize": 14})
        self.assertEqual(
            cleaned["hooks"]["UserPromptSubmit"],
            [
                build_user_prompt_submit_group("/custom/user_prompt_submit.py"),
                {
                    "extra": True,
                    "hooks": [
                        {
                            "type": "command",
                            "command": "/managed/user_prompt_submit.py",
                        }
                    ],
                },
            ],
        )
        self.assertEqual(
            cleaned["hooks"]["PreToolUse"],
            [
                {
                    "matcher": "Edit|Write",
                    "hooks": [
                        {
                            "type": "command",
                            "command": "/managed/pre_tool_use.py",
                        },
                        {
                            "type": "command",
                            "command": "/custom/extra_hook.py",
                        },
                    ],
                },
                {
                    "matcher": "Edit|Write",
                    "hooks": [
                        {
                            "type": "command",
                            "command": "/custom/pre_tool_use.py",
                        }
                    ],
                },
            ],
        )

    def test_remove_managed_hooks_clears_event_when_only_managed_group_exists(self):
        settings = {
            "hooks": {
                "UserPromptSubmit": [
                    build_user_prompt_submit_group("/managed/user_prompt_submit.py")
                ],
                "PreToolUse": [
                    {
                        "matcher": "Read",
                        "hooks": [
                            {
                                "type": "command",
                                "command": "/custom/read_guard.py",
                            }
                        ],
                    }
                ],
            }
        }

        cleaned = remove_managed_hooks(
            settings,
            user_prompt_command="/managed/user_prompt_submit.py",
            pre_tool_command="/managed/pre_tool_use.py",
        )

        self.assertFalse(cleaned["hooks"].get("UserPromptSubmit"))
        self.assertEqual(
            cleaned["hooks"]["PreToolUse"],
            [
                {
                    "matcher": "Read",
                    "hooks": [
                        {
                            "type": "command",
                            "command": "/custom/read_guard.py",
                        }
                    ],
                }
            ],
        )


    def test_claude_host_state_contract_exports_verified_host_global_constant(self):
        module = importlib.import_module("editpyskills_installer.claude_code")
        verified_host_global_state = getattr(module, "CLAUDE_VERIFIED_HOST_GLOBAL_STATE", None)

        self.assertEqual(verified_host_global_state, "verified-host-global")

    def test_claude_hook_event_contract_is_shared(self):
        module = importlib.import_module("editpyskills_installer.claude_code")
        user_prompt_event = getattr(module, "CLAUDE_USER_PROMPT_SUBMIT_EVENT", None)
        pre_tool_event = getattr(module, "CLAUDE_PRE_TOOL_USE_EVENT", None)

        self.assertEqual(user_prompt_event, "UserPromptSubmit")
        self.assertEqual(pre_tool_event, "PreToolUse")

if __name__ == "__main__":
    unittest.main()
