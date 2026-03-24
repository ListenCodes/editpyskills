# editpyskills plugin plan

## Purpose

This file started as the handoff and planning anchor for the first Claude Code implementation session in `E:\Projects\code\editpyskills`.

It now records the confirmed scope, repository layout baseline, and remaining implementation order after Phases 1-3 landed.

## Confirmed product definition

`editpyskills` ships as a globally installable Python safe-edit plugin for Claude Code and OpenCode.

### Confirmed requirements

- plugin + installer distribution
- Claude Code + OpenCode compatibility
- Windows + macOS + Linux support
- Python + Node runtime compatibility
- one-liner install + GitHub URL driven install
- global install by default
- intelligent routing for Python edits

## Current repository status

Completed now:
- Phase 1 core helper baseline under `packages/core`
- Phase 2 routing and adapters prototype under `packages/core`
- Phase 3 installer baseline plus explicit Claude temp-root wiring verification under `packages/installer`, `packages/plugin`, and `scripts/*`

Remaining after the current baseline:
- keep Claude Code host-global claims aligned with the current verified rollout gate
- keep OpenCode verification scoped to the current explicit `OPENCODE_CONFIG_DIR` plugin/custom-tool-first rebuild surface until new evidence exists
- keep the publication workflow constrained to the current verified GitHub artifact-first baseline without widening claims beyond dry-run preparation and explicit `--execute` publish attempts

## Repository layout baseline

```text
editpyskills/
├── CLAUDE.md
├── README.md
├── DESIGN.md
├── docs/
│   ├── decisions/
│   │   └── 2026-03-19-initial-architecture.md
│   ├── plans/
│   │   └── 2026-03-19-plugin-plan.md
│   ├── compatibility/
│   │   ├── claude-code.md
│   │   └── opencode.md
│   └── superpowers/
│       ├── plans/
│       │   ├── 2026-03-19-core-helper-baseline.md
│       │   ├── 2026-03-19-routing-and-adapters.md
│       │   ├── 2026-03-19-installer-and-packaging.md
│       │   └── 2026-03-21-publication-workflow.md
│       └── specs/
│           ├── 2026-03-19-core-helper-baseline-design.md
│           └── 2026-03-21-publication-workflow-design.md
├── packages/
│   ├── core/
│   │   ├── src/editpyskills/
│   │   │   ├── adapters/
│   │   │   ├── formatters/
│   │   │   ├── helpers/
│   │   │   ├── router/
│   │   │   ├── validation/
│   │   │   ├── cli.py
│   │   │   ├── models.py
│   │   │   └── __init__.py
│   │   └── tests/
│   │       ├── data/inserted_feature.py
│   │       ├── fixture_builder.py
│   │       ├── test_adapters.py
│   │       ├── test_python_safe_edit.py
│   │       └── test_router.py
│   ├── installer/
│   │   ├── src/editpyskills_installer/
│   │   │   ├── assets.py
│   │   │   ├── cli.py
│   │   │   ├── doctor.py
│   │   │   ├── install_flow.py
│   │   │   ├── manifest.py
│   │   │   ├── models.py
│   │   │   ├── opencode.py
│   │   │   ├── paths.py
│   │   │   ├── uninstall_flow.py
│   │   │   └── __init__.py
│   │   └── tests/
│   │       ├── fixture_builder.py
│   │       ├── test_cli.py
│   │       ├── test_doctor.py
│   │       ├── test_eval_runner.py
│   │       ├── test_install_flow.py
│   │       ├── test_manifest.py
│   │       ├── test_opencode.py
│   │       ├── test_paths.py
│   │       ├── test_release_scripts.py
│   │       └── test_uninstall_flow.py
│   └── plugin/
│       ├── claude-code/
│       │   ├── hooks/
│       │   │   ├── _bootstrap.py
│       │   │   ├── pre_tool_use.py
│       │   │   └── user_prompt_submit.py
│       │   ├── runtime/
│       │   │   ├── __init__.py
│       │   │   └── claude_code_hooks.py
│       │   ├── templates/README.txt
│       │   └── manifest.json
│       └── opencode/
│           ├── scaffold/
│           │   ├── launcher.py
│           │   └── runtime/
│           │       ├── __init__.py
│           │       └── opencode_scaffold.py
│           ├── templates/README.txt
│           └── manifest.json
├── skills/
│   ├── python-safe-editing/SKILL.md
│   └── host-routing/SKILL.md
├── scripts/
│   ├── install/
│   │   ├── install.py
│   │   └── install.mjs
│   ├── uninstall/
│   │   ├── uninstall.py
│   │   └── uninstall.mjs
│   ├── doctor/
│   │   ├── doctor.py
│   │   └── doctor.mjs
│   └── release/
│       ├── build_release.mjs
│       ├── build_release.py
│       ├── publish_release.mjs
│       ├── publish_release.py
│       └── run_evals.py
├── fixtures/
│   └── python/complex_fixture.py
└── evals/
    ├── routing/
    │   └── opencode-routing-cases.json
    └── skills/
        └── opencode-skill-cases.json
```

## Why the layout is shaped this way

- `packages/core` holds the reusable Python logic for routing and safe-edit execution.
- `packages/installer` holds manifest-driven install, uninstall, doctor, and CLI contracts.
- `packages/plugin` holds repo-managed host metadata and template artifacts.
- `scripts/install|uninstall|doctor` provide dual entrypoints for different user environments while delegating installer business logic to Python.
- `skills/` keeps repo-managed skill definitions separate from the user's personal global skills.
- `docs/compatibility` isolates host-specific verified facts and open verification work.

## Implementation order and status

### Phase 1 - Core helper baseline — complete

Completed scope:
1. Created the Python package skeleton under `packages/core/src/editpyskills/`
2. Ported the safe-edit helper into repo-local code
3. Added formatter detection, compile validation, and rollback helpers
4. Added tests and fixtures

### Phase 2 - Routing and adapters — complete

Completed scope:
1. Defined routing models and policy
2. Added Claude Code adapter interface
3. Added OpenCode adapter interface
4. Implemented request classification and route decision tests

### Phase 3 - Installer and packaging baseline — complete with Claude rollout gating verification

Completed scope:
1. Added install manifest and host metadata
2. Implemented Python installer / uninstall / doctor / CLI
3. Implemented Node installer / uninstall / doctor wrappers that delegate to Python
4. Added repo-managed Claude Code manifest, template, hook launcher, and runtime assets plus OpenCode manifest, template, and installer-owned scaffold assets
5. Verified installer-managed Claude hook groups (`UserPromptSubmit`, `PreToolUse`) and Claude skill files in explicit temp Claude roots via `--claude-user-root`, with explicit non-default Claude roots recorded as `verified-explicit-root`
6. Added distinct doctor checks so partial Claude wiring is reported explicitly rather than as fully healthy
7. Added Claude default-home rollout gating: install records `host-global-candidate`, and `doctor` only derives `verified-host-global` when `claude-root-scope-recorded`, launcher smoke, and the existing Claude wiring checks all pass against the managed default-home tree
8. Verified the default-home rollout gate with automated fake-home smoke plus one controlled real default-home local-account verification pass, including pinned `UserPromptSubmit` / `PreToolUse` launcher JSON assertions and uninstall preservation of unrelated Claude settings keys and unrelated skill directories
9. Added repo-local routing and skill eval corpora plus `scripts/release/run_evals.py` shared JSON summary contract
10. Added `scripts/release/build_release.py` and `scripts/release/build_release.mjs` as local-only build scripts for stdlib-only zip artifact creation with `local_only: true` and `published: false`
11. Added `scripts/release/publish_release.py` and `scripts/release/publish_release.mjs` for a GitHub artifact-first publication workflow whose default mode is dry-run preparation; they prepare `dist/publication` outputs such as artifact, checksum, manifest, and release-notes data, and only explicit `--execute` attempts external publication
12. Kept the OpenCode plugin manifest conservative at `status: unverified` / `integration_state: assumed-partial` while rebuilding the current OpenCode installer surface around explicit `OPENCODE_CONFIG_DIR` evidence, installer-managed `plugins/`, and generated bridge config
13. Froze the repository's earlier `settings.json` / `settings.commands` / `--opencode-user-root` assumptions as historical context after official OpenCode documentation showed the documented `opencode.json` / `opencode.jsonc`, config `command`, `commands/` directory, and plugin/custom-tool surfaces differ from that older repo-specific model
14. Kept OpenCode operational reporting scoped to explicit-config-dir evidence such as `explicit-config-dir-candidate` and `verified-explicit-config-dir`, while continuing to block default-root / host-global follow-up until the explicit config-dir rebuild is smoke-backed

Guardrails that still apply:
- Claude Code `verified-host-global` is limited to the verified repo-managed default-home rollout surface: hooks, skills, launcher assets, runtime assets, install / doctor / uninstall contracts, and pinned launcher smoke payloads.
- Registry, managed policy, native plugin installation, and arbitrary Claude settings merge behavior remain out of scope.
- OpenCode plugin-manifest claim state remains `status: unverified` / `integration_state: assumed-partial`; installer / doctor may independently report explicit-config-dir operational states such as `explicit-config-dir-candidate` or `verified-explicit-config-dir`, while earlier installer-side explicit-root wording is frozen historical context after the documented config-model mismatch with official OpenCode docs. Default-root / host-global behavior remains unverified.
- `build_release.*` remains local-only and does not claim PyPI, npm, registry, or marketplace publication.
- `publish_release.*` is limited to the verified GitHub artifact-first workflow: default dry-run preparation under `dist/publication`, and only explicit `--execute` attempts external publication.

### Phase 4 - Host verification and publication gating — remaining

Next scope:
1. Keep repo-local `python-safe-editing` skill aligned with the helper engine
2. Keep `host-routing` skill aligned with shared routing behavior if still needed after host wiring
3. Keep Claude Code rollout claims aligned with the current verified default-home gate and avoid widening the verified surface without new evidence
4. Verify OpenCode host integration points before upgrading its claim-state
5. Keep the publication workflow aligned with the current verified GitHub artifact-first contract and avoid widening claims beyond dry-run preparation and explicit `--execute` publish attempts

## First usable milestone baseline

The repository baseline now includes:
- a working helper engine under `packages/core`
- shared routing and adapter boundaries for Claude Code and OpenCode
- an installer that can place repo-managed assets into an explicit test environment, wire explicit temp Claude user roots via `--claude-user-root`, and record default-home Claude installs as `host-global-candidate`
- manifest-driven uninstall and doctor behavior with distinct Claude wiring checks plus rollout-gating launcher smoke checks
- repo-managed Claude Code manifest, template, hook launcher, and runtime assets verified in explicit temp roots and in the controlled default-home rollout gate surface only
- an OpenCode installer-owned plugin/custom-tool-first baseline with repo-managed manifest/template assets, explicit `OPENCODE_CONFIG_DIR` operational reporting, and claim-gated unverified manifest state
- repo-local routing and skill eval corpora plus a shared eval runner JSON contract
- stdlib-only local build scripts that create local zip artifacts without claiming publication
- GitHub artifact-first publication scripts whose default mode is dry-run preparation under `dist/publication`, with external publication attempted only when `--execute` is passed

## Handoff note

Future sessions should treat this file as a living baseline record rather than a planned-only snapshot.
