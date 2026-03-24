# OpenCode compatibility baseline

## Goal

Provide an OpenCode integration path that aims for the same user outcome as Claude Code without inventing unverified host details.

## Current verified baseline

OpenCode is now described as a plugin/custom-tool-first rebuild anchored on an explicit `OPENCODE_CONFIG_DIR`, installer-managed `plugins/`, and a generated bridge config. Legacy `settings.json` / `settings.commands` wording remains frozen historical context only.

### plugin-manifest claim state

- `packages/plugin/opencode/manifest.json` remains conservative at `status: unverified` with `integration_state: assumed-partial`.
- The repo-managed plugin payload currently covers the OpenCode manifest, template, and installer-owned scaffold assets under `packages/plugin/opencode/scaffold/**`.
- This plugin-manifest claim state does not assert verified host-global behavior, arbitrary OpenCode settings semantics, or marketplace / native plugin installation details.

### installer manifest operational state

- The current rebuild baseline is explicit `OPENCODE_CONFIG_DIR` plus installer-managed `plugins/` and one generated bridge config consumed by repo-managed assets.
- In plain terms, the current installer-managed plugins/ surface is the first OpenCode execution boundary that this rebuild treats as authoritative.
- Installer / doctor operational reporting may now use `explicit-config-dir-candidate` while stronger operational evidence may later promote that installer-side state to `verified-explicit-config-dir`.
- Those installer-manifest operational states are intentionally separate from the conservative plugin-manifest claim state in `packages/plugin/opencode/manifest.json`, which still remains `status: unverified` with `integration_state: assumed-partial`.
- A configuration-model audit found that the older repo-specific OpenCode assumptions (`settings.json`, `settings.commands`, command-first wiring, and `--opencode-user-root`) diverge from official OpenCode documentation, which instead documents `opencode.json` / `opencode.jsonc`, config `command`, `commands/` directories, and plugins as the documented executable extension surface.
- Because of that divergence, the older installer-side wording should be treated as frozen historical context rather than a current verified OpenCode host fact.
- Default-root / host-global OpenCode behavior is still unverified; no host-global/default-root claim is made in the plugin/custom-tool-first rebuild.

## Official configuration-model baseline for the rebuild

### Config files and scope

- Official global runtime config is `~/.config/opencode/opencode.json`.
- Official project runtime config is `opencode.json` at the project root.
- Official docs also accept `opencode.jsonc` / JSONC variants instead of JSON-only assumptions.
- Project config discovery starts from the current working directory and walks upward until the nearest Git directory.

### Environment-controlled config surfaces

- `OPENCODE_CONFIG` points to one custom config file loaded between global config and project config.
- `OPENCODE_CONFIG_DIR` points to one custom config directory that follows the same `.opencode`-style extension layout, including managed subdirectories such as `commands/`.
- `OPENCODE_CONFIG_CONTENT` provides the final inline runtime-override layer.

### Documented precedence

Official docs describe this merge order:
1. remote config
2. global config
3. custom config file via `OPENCODE_CONFIG`
4. project config
5. `.opencode` directories
6. inline config via `OPENCODE_CONFIG_CONTENT`

### Command surfaces

- OpenCode documents two command-definition surfaces: config `command` and Markdown command files under `commands/` directories.
- The documented config shape is singular `command`, implemented as an object keyed by command name, not a top-level `commands` array.
- Official global command directory is `~/.config/opencode/commands/`.
- Official project command directory is `.opencode/commands/`.
- Command files are Markdown with frontmatter; custom commands can override built-in commands with the same name.
- Official docs describe these command surfaces as prompt-template commands, not as an external executable registry.
- Official docs do not currently state precedence between global and project command directories when both define the same command name.

### Documented execution and extension surfaces

- Official plugin docs describe plugins as JavaScript / TypeScript modules that can extend OpenCode with custom tools, hooks, and integrations.
- Official custom tools expose execution logic through plugin code rather than through config `command` / Markdown command files.
- Official skills docs describe `SKILL.md` assets as reusable behavior loaded through the native skill tool, not as a direct external-process launcher surface.

### Implications for `editpyskills`

- Future explicit-root verification can no longer mean "an arbitrary directory containing `settings.json`".
- OpenCode's documented executable extension surface is plugin/custom-tool loading, so the rebuild must not treat config `command` or Markdown `commands/` files as the authoritative execution path.
- The safest first official rebuild slice is an explicit `OPENCODE_CONFIG_DIR` tree with installer-managed `plugins/` and a generated bridge config, because that surface is documented, isolated, and avoids inflating default-root or host-global claims before smoke-backed evidence exists.
- Config `command` and Markdown `commands/` files may still remain useful for user-facing prompt UX later, but they are not the installer-managed execution authority for `editpyskills`.

## Required implementation-time verification

- installation directory and scope model
- whether OpenCode has equivalents for skills, hooks, and plugin packaging
- what host events or interception points can support intelligent routing
- what environment is available for invoking Python and Node helper logic
- how doctor should detect partial or broken OpenCode installation health
- whether one deterministic OpenCode default root exists before any host-global claim is introduced

## Next verification target

OpenCode support moves beyond the current baseline when:
- explicit `OPENCODE_CONFIG_DIR` verification produces smoke-backed `explicit-config-dir-candidate` and, if warranted, `verified-explicit-config-dir` operational evidence
- one deterministic default-root model is later proven from OpenCode-specific host facts before any host-global wording is introduced
- any future plugin-manifest claim promotion is synchronized separately from installer-side host-state reporting
