# Project Context

## Goal

Build `editpyskills` as a Python safe-edit plugin for Claude Code and OpenCode.

This repository is **not** a standalone tool. It is a plugin-oriented project that combines:
- plugin packaging
- global installer
- Claude Code integration
- OpenCode integration
- intelligent routing
- Python safe-edit helper engine
- supporting skills

## Current status

Phase 1 core helper baseline, Phase 2 routing/adapters prototype, and the Phase 3 installer baseline are implemented.

Implemented now:
- repo-local Python helper engine
- formatter detection
- compile validation + rollback
- conservative edit operations
- shared router classifier + policy
- Claude Code adapter planning boundary
- OpenCode adapter boundary with unverified host details preserved
- repo-local CLI and test coverage under `packages/core`
- installer manifest models, path resolution, manifest IO, asset inventory, install/uninstall/doctor flows, and installer CLI under `packages/installer`
- install/uninstall/doctor baseline is now verified against explicit test install roots plus explicit temp Claude user roots via `--claude-user-root`; this includes managed `settings.json` hook groups for `UserPromptSubmit` and `PreToolUse`, installer-managed Claude skill files under `skills/<skill-name>/SKILL.md`, and distinct doctor checks for Claude wiring. For default-home Claude roots, install now records `host-global-candidate` first, and `doctor` only derives `verified-host-global` after managed launcher smoke succeeds against the installed default-home tree
- Python and Node thin wrappers under `scripts/install`, `scripts/uninstall`, and `scripts/doctor`, with Node wrappers delegating to the Python installer entrypoints
- Claude Code repo-managed manifest, template, hook launcher, and runtime assets under `packages/plugin/claude-code`; explicit non-default Claude roots remain `verified-explicit-root`, while default-home rollout promotion is now gated on `doctor` launcher smoke and limited to the repo-managed hooks / skills / launcher / runtime / install-doctor-uninstall contract surface
- OpenCode repo-managed manifest, template, and installer-owned scaffold baseline under `packages/plugin/opencode`, while host-global behavior remains unverified and claim-gated

Current next milestone:
- keep Claude Code host-global claims aligned with the current verified rollout gate and do not extend them beyond the verified repo-managed default-home surface
- OpenCode details only after implementation-time verification
- packaging/release automation and evals

## Read first in a new session

1. `README.md`
2. `DESIGN.md`
3. `docs/plans/2026-03-19-plugin-plan.md`
4. `docs/decisions/2026-03-19-initial-architecture.md`
5. `docs/compatibility/claude-code.md`
6. `docs/compatibility/opencode.md`
7. `docs/superpowers/plans/2026-03-19-installer-and-packaging.md`
8. `docs/superpowers/specs/2026-03-19-core-helper-baseline-design.md`
9. `docs/superpowers/plans/2026-03-19-core-helper-baseline.md`
10. `docs/superpowers/plans/2026-03-19-routing-and-adapters.md`

## Confirmed constraints

- Delivery model: `plugin + installer`
- Hosts: `Claude Code + OpenCode`
- Platforms: `Windows + macOS + Linux`
- Runtime strategy: `Python + Node`
- Install entry: `one-liner + GitHub URL driven`
- Default scope: `global install`
- Routing policy: `intelligent routing`
  - complex Python edits -> safe-edit pipeline
  - small low-risk edits -> may pass through

## Implementation priorities

1. Verify installer baseline end-to-end in explicit test environments
2. Add Claude Code integration on verified host surfaces
3. Add OpenCode integration after host-specific verification
4. Add evals and packaging/release automation

## Guardrails

- Do not claim exact OpenCode config behavior without verifying it during implementation.
- Keep Python edits transactional: validate before replace, rollback on failure.
- Keep Claude Code assets repo-local until host-global wiring is verified.
- Keep docs in sync with structure changes.
- If implementation changes the planned layout, update `README.md` and `DESIGN.md` in the same session.
