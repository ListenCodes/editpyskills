# ADR-0001: Initial plugin architecture

- **Date**: 2026-03-19
- **Status**: Accepted

## Context

The project goal is to share a reusable solution on GitHub that makes Python editing safer in Claude Code and OpenCode. The user does not want a project-local workaround. They want a globally installable solution that can automatically route complex Python edits into a safer pipeline.

A single `SKILL.md` is not enough for this goal because skill triggering is probabilistic and cannot guarantee routing for vague requests such as merging or restructuring Python files.

## Decision

Adopt a **plugin-centric architecture** with six modules:

1. `installer`
2. `plugin package`
3. `host adapters`
4. `router`
5. `python helper engine`
6. `skills layer`

## Why this decision was made

- The user wants **global installation**.
- The user wants **Claude Code + OpenCode compatibility**.
- The user wants **intelligent automatic routing** rather than manual skill invocation.
- The project will be shared publicly on GitHub, so packaging, upgrade, uninstall, and self-check flows matter.

## Consequences

### Positive

- Clear separation between installation, routing, execution, and skill guidance
- Easier to extend to more hosts later
- Easier to ship as a public repository
- Safer evolution path from current A1 helper toward full plugin behavior

### Negative

- More initial design overhead
- Requires host-specific compatibility research
- Needs stronger documentation discipline than a single-script project

## Rejected alternatives

### Single-skill approach

Rejected because it improves triggering probability but cannot guarantee stable automatic routing.

### Pure-hook approach

Rejected as the sole design because it makes distribution and long-term maintainability weaker without a clear packaging and helper layer.

## Follow-up

- Implement the helper engine first as the technical core.
- Add Claude Code adapter before OpenCode adapter.
- Treat OpenCode integration points as verified facts only after implementation-time validation.
