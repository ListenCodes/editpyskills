# Claude Code compatibility baseline

## Goal

Provide a Claude Code integration path that reuses the shared router and Python safe-edit pipeline while keeping host-global claims limited to verified facts.

## Current verified baseline

- `packages/core/src/editpyskills/adapters/claude_code.py` exists as the Claude Code adapter planning boundary.
- `packages/plugin/claude-code/manifest.json` records Claude Code assets as `baseline-repo-local`.
- `packages/plugin/claude-code/` now contains the repo-managed manifest, template, hook launcher, and runtime assets used by the installer milestone.
- Installer CLI supports explicit `--claude-user-root` for `install`, `doctor`, and `uninstall`, so Claude user-scope wiring can be verified against explicit temp roots.
- Explicit non-default Claude roots are recorded conservatively as `verified-explicit-root`.
- Default-home Claude installs are recorded conservatively as `host-global-candidate` first.
- The install milestone verifies installer-managed `settings.json` hook groups for `UserPromptSubmit` and `PreToolUse` in explicit temp Claude roots while preserving unrelated settings keys and unrelated hook groups.
- The install milestone verifies installer-managed Claude skill files under `skills/<skill-name>/SKILL.md` in explicit temp Claude roots.
- Within that verified repo-managed surface, `UserPromptSubmit` is heuristic planning only and `PreToolUse` is the authoritative direct-edit guard for structural `.py` `Edit` / `Write` requests, implemented as an `ask`-based confirmation gate rather than direct helper execution; the hook guidance belongs to the repo-managed launcher/runtime surface and does not directly execute helper-module writes.
- The `skills/<skill-name>/SKILL.md` asset remains installer-managed guidance only and does not claim verified host wiring by itself.
- `doctor` reports distinct Claude wiring checks: `claude-settings-hooked`, `claude-skills-present`, `claude-hook-launchers-present`, `claude-hook-runtime-present`, `claude-root-scope-recorded`, `claude-launcher-user-prompt-smoke`, `claude-launcher-pre-tool-smoke`, and `claude-host-global-rollout-gated`.
- `doctor` only derives `verified-host-global` when the manifest Claude state is `host-global-candidate` and the managed default-home tree passes both launcher smoke checks plus the existing Claude wiring checks.
- Automated fake-home smoke verifies the default-home path without `--claude-user-root`, including install / doctor / uninstall, the installed `user_prompt_submit.py` launcher JSON contract, the installed `pre_tool_use.py` launcher JSON contract for the pinned small Python `Edit` payload, and uninstall preservation of unrelated Claude settings keys and unrelated skill directories.
- A controlled real default-home local-account verification pass has exercised the same install / doctor / launcher smoke / uninstall flow on `C:\Users\llx93\.claude`, using the same pinned `UserPromptSubmit` and `PreToolUse` payloads, while preserving unrelated Claude settings and restoring the pre-existing `python-safe-editing` skill after the run.
- `uninstall` removes only installer-managed Claude hook groups and installer-managed Claude skill files, leaving unrelated settings keys and unrelated skill directories intact.

## Not yet claimed

- managed policy, registry, or native plugin installation behavior
- a universal merge contract for arbitrary Claude settings structures beyond the exact installer-managed hook groups verified here
- any host-global Claude behavior beyond the verified repo-managed default-home rollout surface: hooks, skills, launcher assets, runtime assets, install / doctor / uninstall contracts, and the pinned launcher smoke payloads above

## Next verification target

Claude Code support moves beyond the current milestone when:
- new evidence expands the verified surface beyond the current repo-managed default-home rollout gate
- docs can promote those claims without implying unverified registry, policy, native plugin, or arbitrary settings merge behavior
