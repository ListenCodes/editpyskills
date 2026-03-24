# editpyskills

> 一个面向 Claude Code 与 OpenCode 的 Python safe-edit 插件，用 installer、router 和 helper 为复杂 Python 编辑提供更安全的执行路径。

## 概述

`editpyskills` 采用 plugin + installer 交付，默认全局安装到用户环境，并在复杂 Python 编辑时提供 routing、guard 与 safe-edit helper 能力。

## 当前已确认的设计约束

- **交付形态**: plugin + installer
- **宿主兼容**: Claude Code + OpenCode
- **平台支持**: Windows + macOS + Linux
- **运行时策略**: Python / Node 双栈兼容
- **安装入口**: 单命令安装 + GitHub URL 驱动安装
- **默认作用域**: 全局安装
- **自动路由策略**: 智能路由（复杂编辑强制 safe-edit，小改动可放行）

## 核心模块

- **installer**: 安装、升级、卸载、自检
- **plugin package**: 分发与打包
- **host adapters**: Claude Code / OpenCode 差异适配
- **router**: 判断是否进入 safe-edit pipeline
- **python helper engine**: Python 安全编辑执行器
- **skills layer**: 语义触发与模型指导层

## 当前目录结构（含 installer baseline）

```text
editpyskills/
├── README.md
├── DESIGN.md
├── CLAUDE.md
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
│   │   └── tests/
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
│   │   │   └── uninstall_flow.py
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
│       │   ├── manifest.json
│       │   └── templates/README.txt
│       └── opencode/
│           ├── scaffold/
│           │   ├── launcher.py
│           │   └── runtime/
│           │       ├── __init__.py
│           │       └── opencode_scaffold.py
│           ├── manifest.json
│           └── templates/README.txt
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
│   └── python/
│       └── complex_fixture.py
└── evals/
    ├── routing/
    │   └── opencode-routing-cases.json
    └── skills/
        └── opencode-skill-cases.json
```

## 当前阶段说明

当前已完成 **Phase 1 - Core helper baseline**、**Phase 2 - Routing and adapters prototype**、**Phase 3 - Installer baseline + Claude rollout gating verification**，并补齐了 **repo-local eval / local release baseline** 与 **GitHub artifact-first publication workflow baseline**：
- `packages/core` 已落地 repo-local Python helper package
- 已实现 formatter detection、compile validation、transactional rollback
- 已实现 conservative edit operations：`insert-before-main`、`insert-after-marker`、`replace-symbol`
- 已实现共享 `router` classifier / policy 与 Claude Code / OpenCode adapter planning boundary
- `packages/installer` 已实现 manifest models、path resolution、manifest IO、repo asset inventory
- install / uninstall / doctor flows 已支持显式 `install_root`，并支持显式 `--claude-user-root` 用于 Claude user-scope temp-root 验证；当 Claude root 落到 Claude 默认 home 路径时，install 会先记录 `host-global-candidate`
- installer 里程碑已在显式 temp Claude roots 中验证 installer-managed `settings.json` hook groups（`UserPromptSubmit`、`PreToolUse`）与 `skills/<skill-name>/SKILL.md` Claude skill files；这些显式非默认 Claude roots 维持 `verified-explicit-root`
- `doctor` 现在除 `claude-settings-hooked`、`claude-skills-present`、`claude-hook-launchers-present`、`claude-hook-runtime-present` 外，还会报告 `claude-root-scope-recorded`、`claude-launcher-user-prompt-smoke`、`claude-launcher-pre-tool-smoke` 与 `claude-host-global-rollout-gated`；只有默认 home 上的 managed launcher smoke 通过时，才会导出 `verified-host-global`
- `packages/installer/src/editpyskills_installer/cli.py` 已提供 `install` / `uninstall` / `doctor` 命令与 JSON / text 输出契约
- `scripts/install|uninstall|doctor` 已提供 Python 与 Node thin wrappers，其中 Node wrappers 统一委托 Python installer 实现
- `packages/plugin/claude-code` 包含 repo-managed manifest、template、hook launcher 与 runtime assets；当前已验证的 Claude surface 仅限 repo-managed hooks、skills、launcher assets、runtime assets、install / doctor / uninstall contracts，以及 pinned launcher smoke payloads，不把 registry、managed policy、native plugin installation 或任意 settings merge 行为算作已验证能力
- Claude hooks 当前分成两个明确角色：`UserPromptSubmit` 只提供 prompt-text heuristic planning guidance，用于提示可能需要进入 Python safe-edit planning；`PreToolUse` 则是 `.py` 结构化 `Edit` / `Write` 请求的 authoritative direct-edit guard，并通过 `ask` 形式充当 direct-edit confirmation gate，而不是在 hook 内直接执行 helper-module writes。两者都不会在 hook 内直接执行 helper-module writes。
- 上述 Claude default-home rollout gating 已通过 automated fake-home smoke 与一次 real default-home local-account verification pass 验证；`doctor` 在该受限 surface 上可将默认 home 的 Claude host state 从 `host-global-candidate` 提升为 `verified-host-global`
- `packages/plugin/opencode` 当前提供 repo-managed plugin manifest、template、installer-owned scaffold，以及 plugin/custom-tool-first rebuild 所需的显式 `OPENCODE_CONFIG_DIR` 语义；当前 installer-managed surface 以 explicit `OPENCODE_CONFIG_DIR` + installer-managed `plugins/` + generated bridge config 为准
- `packages/plugin/opencode/manifest.json` 仍保持保守 claim-state：`status: unverified` 与 `integration_state: assumed-partial`；这与 installer / doctor 可在运行时报告 `explicit-config-dir-candidate` 或 `verified-explicit-config-dir` 的 operational state 并不冲突，因为后者是 installer evidence，不是 plugin-manifest claim promotion
- OpenCode 较旧的 `settings.json` / `settings.commands`、command-first、`--opencode-user-root` 相关表述现在仅作为 frozen historical context；一次配置模型审计已经确认这些仓库内旧假设与官方 OpenCode 文档记录的 `opencode.json` / `opencode.jsonc`、config `command`、`commands/` 目录，以及 plugin/custom-tool-first extension surface 不一致
- 因此当前 OpenCode authoritative rebuild boundary 明确限定为 explicit `OPENCODE_CONFIG_DIR` rebuild 边界，不声明 host-global / default-root 行为；default-root / host-global 工作继续冻结，直到 explicit config-dir slice 完成并获得新的 smoke-backed evidence
- `evals/routing` 与 `evals/skills` 已提供 repo-local JSON corpora，`scripts/release/run_evals.py` 统一输出 routing / skills suite 的 shared JSON summary contract
- `scripts/release/build_release.py` 与 `scripts/release/build_release.mjs` 保持为 local-only build scripts；当前只生成本地 zip artifact，payload 固定标记 `local_only: true`、`published: false`，不声明 PyPI、npm、registry、marketplace 或其他 external publication
- `scripts/release/publish_release.py` 与 `scripts/release/publish_release.mjs` 新增 GitHub artifact-first publication workflow：默认模式只做 dry-run preparation，产出 `dist/publication` 下的 artifact / checksum / manifest / release-notes 准备结果；只有显式传入 `--execute` 时才尝试外部发布

下一阶段聚焦：
- 保持 Claude Code claim surface 严格限定在当前已验证的 repo-managed default-home rollout surface，不外推到 registry、managed policy、native plugin installation 或任意 Claude settings merge 行为
- OpenCode 仅在当前 explicit `OPENCODE_CONFIG_DIR` plugin/custom-tool-first rebuild surface 完成验证后，再收敛 default-root / host-global 细节；旧 explicit-root / `settings.json` 说法仅保留为 historical context
- 继续将 publication workflow 的 verified scope 限定在当前 GitHub artifact-first baseline：默认 dry-run preparation，只有显式 `--execute` 才尝试外部发布，且不外推到 PyPI、npm、registry 或 marketplace claims

## 相关文档

- [设计文档](DESIGN.md)
- [项目主计划](docs/plans/2026-03-19-plugin-plan.md)
- [初始架构决策](docs/decisions/2026-03-19-initial-architecture.md)
- [Core helper baseline 设计](docs/superpowers/specs/2026-03-19-core-helper-baseline-design.md)
- [Core helper baseline 计划](docs/superpowers/plans/2026-03-19-core-helper-baseline.md)
- [Routing and adapters 计划](docs/superpowers/plans/2026-03-19-routing-and-adapters.md)
- [Installer and packaging 计划](docs/superpowers/plans/2026-03-19-installer-and-packaging.md)
