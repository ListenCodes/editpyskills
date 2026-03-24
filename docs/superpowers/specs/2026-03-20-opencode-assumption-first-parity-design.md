# OpenCode Host Verification Design

## Context

`editpyskills` already has a working helper engine, shared routing, the Claude Code adapter boundary, and a verified Claude rollout-gating baseline. OpenCode is still intentionally conservative.

Current repository facts:
- `packages/plugin/opencode/manifest.json` records `status: unverified` and `integration_state: assumed-partial`
- installer-managed OpenCode operational state is tracked separately in `InstallManifest.host_integration_states`
- the repository still contains an older assumption-based explicit-root test model for OpenCode wiring plus scaffold assets across installer, doctor, uninstall, and tests
- a later config-model audit found that the earlier repo-specific `settings.json` / `settings.commands` assumptions diverge from official OpenCode documentation
- `packages/plugin/opencode/scaffold/runtime/opencode_scaffold.py` plus `packages/plugin/opencode/scaffold/runtime/contracts.py` now provide a stable runtime contract, but that contract is not yet loaded through one verified official OpenCode plugin/custom-tool surface

This design defines how to extend OpenCode from the current assumption-based scaffold baseline to a verified plugin/custom-tool-first integration path without inventing unverified host behavior.

> **Status note:** this spec now contains a mix of historical assumption-first design text and still-valid guardrails. A later config-model audit found that the earlier repo-specific `settings.json` / `settings.commands` assumptions diverge from official OpenCode documentation. Any remaining references below to that older config shape are frozen historical design context, not current verified OpenCode host fact.

## Scope

### In scope

- keep OpenCode claim language aligned with verified repository evidence
- preserve the conservative plugin-manifest baseline while the repository rebuilds its OpenCode config-model assumptions against official documentation
- support explicit temp-root verification only after the managed config surface is redefined to match official OpenCode facts
- add fake-home/default-root automation and controlled real user-root verification only if implementation-time verification proves a deterministic host root model after that rebuild
- extend installer, doctor, uninstall, CLI, tests, and docs only on top of a verified OpenCode config-model baseline
- keep claim promotion gated on fresh evidence rather than install-time assumptions

### Out of scope

- registry, marketplace, native plugin, or undocumented host APIs
- arbitrary settings merge behavior beyond the plugin/custom-tool-first rebuild surface of explicit `OPENCODE_CONFIG_DIR` + installer-managed `plugins/` + generated bridge config
- non-Python safe-edit expansion
- widening Claude Code claims or changing Claude behavior outside shared neutral refactors

## Decision

Use a plugin/custom-tool-first OpenCode integration model that rebuilds the current baseline around explicit `OPENCODE_CONFIG_DIR`, installer-managed `plugins/`, and one generated bridge config.

The installer manages repo-owned scaffold assets plus one installer-managed config-dir surface matched by exact ownership semantics. The current baseline remains conservative: installer / doctor may report operational evidence such as `explicit-config-dir-candidate` or `verified-explicit-config-dir`, while `packages/plugin/opencode/manifest.json` remains at `status: unverified` and `integration_state: assumed-partial` until stronger synchronized evidence exists.

## Official configuration-model facts that now constrain implementation

Verified from official OpenCode documentation:
- global runtime config is `~/.config/opencode/opencode.json`
- project runtime config is `opencode.json` at the project root
- JSONC variants such as `opencode.jsonc` are documented
- project config discovery starts at the current working directory and walks upward until the nearest Git directory
- `OPENCODE_CONFIG` inserts one custom config file between global config and project config
- `OPENCODE_CONFIG_DIR` inserts one custom config directory with `.opencode`-style extension layout, including `commands/`
- `OPENCODE_CONFIG_CONTENT` provides the final inline runtime-override layer
- documented merge order is: remote -> global -> `OPENCODE_CONFIG` -> project -> `.opencode` directories -> `OPENCODE_CONFIG_CONTENT`
- commands are documented in two forms: config `command` and Markdown command files in `commands/` directories
- the documented config shape is singular `command`, implemented as an object keyed by command name, not a top-level `commands` array
- documented command directories are `~/.config/opencode/commands/` and `.opencode/commands/`
- custom commands can override built-in commands with the same name
- current official docs describe these command surfaces as prompt-template commands, not as an external executable registry
- current official docs do **not** state precedence between global and project command directories when both define the same command name
- official plugin docs describe plugins as JavaScript / TypeScript modules that can provide custom tools, hooks, and integrations; that is the documented executable extension surface

Implementation guardrail from those facts:
- do not keep treating `--opencode-user-root` as "a directory containing `settings.json`"
- do not choose between config `command` and managed `commands/` files by analogy to Claude Code; choose only from documented OpenCode surfaces
- do not derive default-root or host-global claims until one deterministic official root model is both selected and smoke-backed

## State Model and Guardrails

### Current repository contracts

OpenCode currently uses two distinct state layers.

#### Plugin manifest claim state

The repo-managed OpenCode plugin manifest currently remains:
- `status: unverified`
- `integration_state: assumed-partial`

#### Installer manifest operational state

`InstallManifest.host_integration_states["opencode"]` now records installer-side operational evidence independently of the conservative plugin manifest claim state:
- `assumed-partial` remains historical context for the older assumption-first model
- `explicit-config-dir-candidate` is the current plugin/custom-tool-first operational baseline for an explicit `OPENCODE_CONFIG_DIR`
- `verified-explicit-config-dir` is the stronger installer-side operational state once explicit config-dir evidence and smoke checks all pass

#### Current doctor behavior

Current OpenCode doctor checks validate:
- explicit config-dir recording
- installer-managed `plugins/` asset presence
- generated bridge-config presence
- scaffold launcher presence
- scaffold runtime presence
- OpenCode plugin manifest state consistency
- recorded OpenCode verification evidence in the installer manifest

Current doctor does **not** derive a stronger verified OpenCode host state.

### Target claim-state extension for this implementation

If implementation-time verification proves explicit `OPENCODE_CONFIG_DIR` behavior and any deterministic default-root / host-global behavior, this work may adopt stronger OpenCode claim vocabulary. That vocabulary is a target design outcome, not current repository fact.

Candidate future plugin-manifest vocabulary:

#### `status`

- `unverified`
- `verified`

#### `integration_state`

- `assumed-partial`
- `candidate`
- `verified-explicit-config-dir`
- `verified-host-global`

Adoption guardrails:
- do not add verified vocabulary to code or docs before host path/scope behavior is proven
- do not conflate plugin manifest claim state with installer manifest operational state
- do not add doctor-derived stronger conclusions before launcher/runtime smoke coverage exists
- do not assume a Claude-like default root for OpenCode until implementation-time verification proves it
- if new claim vocabulary is adopted, update plugin manifest behavior, installer manifest behavior, doctor output, CLI output, tests, and docs in the same implementation slice

## Components and Responsibilities

### Installer

- keep explicit OpenCode config-dir handling conservative until the repository rebuilds its config-model assumptions against official host facts
- add implicit/default-root discovery only after implementation-time verification proves the host path model
- select and manage one installer-owned OpenCode command/config surface only after the official model is re-established
- copy scaffold launcher/runtime assets into the managed install tree
- record OpenCode operational state in the installer manifest while keeping plugin-manifest claims conservative until evidence supports synchronized promotion

### Launcher and scaffold runtime

Current baseline:
- the launcher file exists
- the scaffold runtime is still a stub

Target implementation:
- parse host input into an `OpenCodeContext`
- call shared routing via `editpyskills.adapters.opencode.build_opencode_action`
- return a stable runtime contract for `direct-edit`, `helper-module`, or `skill-handoff`

### Doctor

Current baseline:
- validate that the authoritative current baseline is explicit `OPENCODE_CONFIG_DIR` + installer-managed `plugins/` + generated bridge config
- treat the older command/settings wording as frozen historical context only
- validate scaffold launcher/runtime presence
- validate plugin-manifest claim-state consistency
- report current assumption-state evidence recorded in the installer manifest

Target extension:
- add pinned smoke checks against the managed launcher/runtime path only after the runtime contract exists
- report severity separately from current assumption-state reporting and any future verified claim vocabulary
- derive stronger OpenCode conclusions only after smoke-backed evidence exists

### Uninstall

- remove only installer-managed OpenCode assets within the authoritative current baseline of explicit `OPENCODE_CONFIG_DIR` + installer-managed `plugins/` + generated bridge config
- treat the older command/settings wording as frozen historical context only
- remove only manifest-recorded OpenCode scaffold assets
- preserve unrelated settings, commands, and custom content

### Docs

- describe only the verified OpenCode surface
- avoid claiming undocumented hooks, plugin APIs, registry behavior, or arbitrary settings semantics
- avoid inferring OpenCode parity from Claude Code rollout behavior without OpenCode-specific evidence

## Target Data Flow

This is the target verified path, not the current baseline.

1. OpenCode consumes the plugin/custom-tool-first rebuild surface rooted in explicit `OPENCODE_CONFIG_DIR`
2. `installer-managed plugins/` is the repo-owned execution surface
3. generated bridge config provides the internal bridge into repo-owned execution
4. `packages/plugin/opencode/scaffold/launcher.py` remains the internal execution bridge
5. The launcher loads `runtime/opencode_scaffold.py`
6. The runtime maps host input into `OpenCodeContext`
7. `build_opencode_action()` decides `direct-edit`, `helper-module`, or `skill-handoff`
8. The runtime returns a parseable result contract and exits cleanly

This path must be proven through automation before OpenCode claim vocabulary is upgraded.

## Error Handling

- no explicit or verified config-dir root detected: do not fabricate host paths; keep OpenCode conservative
- invalid or conflicting generated bridge config state: stop touching the managed config-dir content and surface a business failure or doctor warning
- missing scaffold assets: report warnings and keep claims below verified
- runtime contract missing or smoke failure: do not promote claim vocabulary or docs
- unmanaged conflicts: refuse install rather than overwrite user-owned entries
- uninstall mismatch: preserve data and report the mismatch instead of forcing cleanup

## Testing and Verification

### Unit tests

- OpenCode root resolution and path helpers, including no implicit fallback before verification
- installer-managed `plugins/` and generated bridge-config install/remove idempotence and exact-path ownership behavior
- runtime input/output contract parsing once the runtime is implemented
- adapter routing mapping for `direct-edit` / `helper-module` / `skill-handoff`
- manifest and doctor round-trips for plugin claim state versus installer operational state

### Integration tests

- explicit temp-root install -> doctor -> uninstall
- preservation of unrelated settings/commands/custom content
- repeated runs against already-managed targets
- fake-home/default-root automation for install -> doctor -> smoke -> uninstall only if implementation-time verification proves deterministic default-root behavior
- controlled real user-root verification on the current machine only if a host-global claim is pursued

### Final verification gate

Before any OpenCode `verified` vocabulary is added to code or docs, require all applicable fresh evidence:
- installer suite passes
- core suite passes
- explicit temp-root automation passes
- working launcher/runtime contract with pinned smoke coverage passes
- fake-home/default-root automation passes if default-root or host-global behavior is claimed
- controlled real user-root verification passes if a host-global claim is made
- `verify-change` passes
- `verify-quality` passes without new blocking regressions

## Acceptance Criteria

1. the spec distinguishes plugin manifest claim state from installer manifest operational state
2. the spec does not describe a working OpenCode launcher/runtime path as current baseline before implementation and tests exist
3. the spec defines a plugin/custom-tool-first target integration path with explicit `OPENCODE_CONFIG_DIR`, installer-managed `plugins/`, generated bridge config, and exact-path-managed ownership
4. the spec requires explicit evidence gates before any verified OpenCode or host-global/default-root claim
5. uninstall preserves unrelated user content
6. docs upgrade OpenCode claims only to the extent supported by verified evidence

## Deferred Work

- registry, marketplace, or native plugin workflows
- unverified host-global behavior beyond the proven plugin/custom-tool-first OpenCode surface of explicit `OPENCODE_CONFIG_DIR` + installer-managed `plugins/` + generated bridge config, with launcher/scaffold/runtime retained as the internal execution bridge
- arbitrary OpenCode settings merge contracts
- multi-platform OpenCode verification beyond the environments actually exercised
