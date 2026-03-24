# editpyskills 设计文档

## 设计概述

### 目标

`editpyskills` 的目标是在 Claude Code 与 OpenCode 上提供 Python safe-edit 执行路径，在复杂 Python 编辑场景下通过 routing、guard 与 helper 降低缩进损坏、块结构破坏、格式器不一致和失败后文件污染的风险。

该插件需要支持：
- 全局安装，一次安装后对该用户所有项目可用
- Windows / macOS / Linux 三平台
- Claude Code / OpenCode 双宿主
- Python / Node 双运行时兜底
- 单命令安装与 GitHub URL 驱动安装
- 智能路由：复杂 Python 编辑优先进入 safe-edit planning 或结构化 safe-edit 路径，小改动可放行

### 非目标

首个版本明确不追求：
- 对所有模糊请求实现 100% 强制命中
- 在 v1 中支持 Python 以外语言的 safe-edit
- 在没有验证前对 OpenCode 的具体配置格式做硬编码承诺
- 把 formatter 管理做成独立包管理器或环境管理器

## 当前实现状态

### 已完成

- `packages/core` 已提供可导入的 repo-local helper package
- 已实现 formatter detection、compile validation、transactional rollback
- 已实现三种 conservative Python edit operation：`insert-before-main`、`insert-after-marker`、`replace-symbol`
- 已实现 repo-local CLI，支持 JSON / text 输出契约
- 已实现 `router/classifier.py` 与 `router/policy.py`，用于共享请求分类与路由决策
- 已实现 `adapters/claude_code.py` 与 `adapters/opencode.py`，用于宿主本地 action planning boundary
- `packages/installer` 已实现 manifest models、path resolution、manifest IO、repo asset inventory
- install / uninstall / doctor flows 已支持显式 `install_root`，并支持显式 `--claude-user-root` 用于 Claude user-scope temp-root 验证；当 Claude root 落到默认 home 路径时，install 先记录 `host-global-candidate`
- installer 里程碑已在显式 temp Claude roots 中验证 installer-managed `settings.json` hook groups（`UserPromptSubmit`、`PreToolUse`）与 `skills/<skill-name>/SKILL.md` Claude skill files；显式非默认 Claude roots 保持 `verified-explicit-root`
- `doctor` 已区分 `claude-settings-hooked`、`claude-skills-present`、`claude-hook-launchers-present`、`claude-hook-runtime-present`，并新增 `claude-root-scope-recorded`、`claude-launcher-user-prompt-smoke`、`claude-launcher-pre-tool-smoke` 与 `claude-host-global-rollout-gated`，只有默认 home 下的 managed launcher smoke 通过时才导出 `verified-host-global`
- `packages/installer/src/editpyskills_installer/cli.py` 已提供 `install` / `uninstall` / `doctor` 命令与 JSON / text 输出契约
- `scripts/install|uninstall|doctor` 已提供 Python 与 Node thin wrappers，Node 入口统一委托 Python 实现
- `packages/plugin/claude-code` 当前包含 repo-managed manifest、template、hook launcher 与 runtime assets；当前已验证的 Claude surface 限于 repo-managed hooks、skills、launcher assets、runtime assets、install / doctor / uninstall contracts 与 pinned launcher smoke payloads，不宣称 registry、managed policy、native plugin installation 或任意 Claude settings merge 行为
- Claude hook runtime 现已从 generic reminders 升级为 explicit safe-edit planning + direct-edit guard semantics：`UserPromptSubmit` 是 heuristic planning only，`PreToolUse` 是 authoritative direct-edit guard，并以 `permissionDecision: "ask"` 的 review / confirmation gate 形式拦住结构化 `.py` direct edits；hook 仍不会直接执行 helper-module writes 或在 hook 内运行 helper logic。
- `packages/plugin/opencode` 当前提供 repo-managed manifest、template、installer-owned scaffold，并已将当前文档口径切换到 plugin/custom-tool-first rebuild：即 explicit `OPENCODE_CONFIG_DIR` + installer-managed `plugins/` + generated bridge config
- `packages/plugin/opencode/manifest.json` 继续保持保守 claim-state：`status: unverified` 与 `integration_state: assumed-partial`；与此同时，installer / doctor 的 OpenCode operational states 可以独立报告 `explicit-config-dir-candidate` 或 `verified-explicit-config-dir`，但这不等于 plugin-manifest claim promotion
- OpenCode 较旧的 `settings.json` / `settings.commands`、command-first、旧 explicit-root wiring 说法现在只作为 frozen historical context；配置模型审计已确认这些旧假设与官方 OpenCode 文档记录的 `opencode.json` / `opencode.jsonc`、config `command`、`commands/` 目录，以及 plugin/custom-tool execution surface 不一致
- OpenCode default-root / host-global 行为仍未验证；在 explicit `OPENCODE_CONFIG_DIR` rebuild slice 获得新的 smoke-backed evidence 前，不再把旧 explicit-root 路径表述为已验证宿主事实，也不会导出任何 host-global claim
- `evals/routing/opencode-routing-cases.json` 与 `evals/skills/opencode-skill-cases.json` 已提供 repo-local eval corpora，`scripts/release/run_evals.py` 统一输出 routing / skills suite 的 shared JSON summary contract
- `scripts/release/build_release.py` 与 `scripts/release/build_release.mjs` 仍是 stdlib-only local-only build scripts；当前只生成本地 zip，并在 payload 中显式标记 `local_only: true`、`published: false`，不声明 PyPI、npm、registry、marketplace 或其他外部发布
- `scripts/release/publish_release.py` 与 `scripts/release/publish_release.mjs` 已提供 GitHub artifact-first publication workflow；默认模式仅做 dry-run preparation，可在 `dist/publication` 下准备 artifact、checksum、manifest 与 release-notes 输出，只有显式 `--execute` 才尝试外部发布

### 下一步

- 保持 Claude Code rollout claim 与当前已验证的 default-home managed surface 一致，不外推到未验证宿主能力
- OpenCode 仅在当前 explicit `OPENCODE_CONFIG_DIR` plugin/custom-tool-first rebuild surface 完成验证后，再收敛 default-root / host-global 细节；旧 explicit-root / `settings.json` wording 仅保留为 historical context
- 保持 publication workflow 的 verified scope 与当前实现一致：GitHub artifact-first、默认 dry-run preparation、仅显式 `--execute` 尝试外部发布，且不宣称 PyPI、npm、registry 或 marketplace 发布

## 架构设计

### 整体架构

```text
┌──────────────────────────────────────────────────────────────┐
│                        User Request                          │
└──────────────────────────────┬───────────────────────────────┘
                               │
                     ┌─────────▼─────────┐
                     │   Host Adapter    │
                     │ Claude / OpenCode │
                     └─────────┬─────────┘
                               │
                     ┌─────────▼─────────┐
                     │      Router       │
                     │ risk + intent     │
                     └───────┬─────┬─────┘
                             │     │
                  direct edit │     │ safe-edit pipeline
                             │     │
                    ┌────────▼─────▼────────┐
                    │  Python Helper Engine  │
                    │ insert/replace/merge   │
                    └────────┬───────────────┘
                             │
          ┌──────────────────▼──────────────────┐
          │ formatters + validation + rollback  │
          └──────────────────┬──────────────────┘
                             │
                    ┌────────▼────────┐
                    │ skills / hooks  │
                    │ install package │
                    └─────────────────┘
```

### 核心组件

- **installer**: 负责 manifest-driven install、uninstall 与 doctor 基线；当前已在显式 `install_root`、显式 `--claude-user-root` temp roots，以及受控 default-home rollout gating 流程中验证 Claude wiring。默认 home 安装先记 `host-global-candidate`，只有 doctor 对 managed launcher smoke 校验通过时才派生 `verified-host-global`。
- **plugin package**: 负责分发与封装；当前 Claude Code 已提供 repo-managed manifest、template、hook launcher 与 runtime assets，并只在 repo-managed hooks、skills、launcher assets、runtime assets、install / doctor / uninstall contracts 与 pinned launcher smoke payloads 这一受限 surface 上提升 default-home host-global claim；OpenCode 当前提供 repo-managed manifest、template 与 installer-owned scaffold baseline，并以 claim-gated `unverified` / `assumed-partial` 状态保守表达未验证宿主行为。
- **host adapters**: 抽象 Claude Code 与 OpenCode 差异，统一路由输入、输出与配置写入边界。
- **router**: 根据文件类型、请求语义、变更复杂度与风险等级决定是直接编辑还是进入 safe-edit pipeline。
- **python helper engine**: 负责稳定的 Python 结构化编辑、formatter 选择、编译校验与失败回滚。
- **skills layer**: 提供模型层面的语义触发、编辑策略说明与兜底操作提示。

## 设计决策

### 决策记录

| 日期 | 决策 | 理由 | 影响 |
|------|------|------|------|
| 2026-03-19 | 采用插件化方案而非单 skill 方案 | 用户目标是自动路由与全局安装，不是单点文档触发 | 需要 installer、adapters、router、helper 分层 |
| 2026-03-19 | 默认全局安装 | 用户希望装一次后对所有项目生效 | 安装器需要操作用户级目录与配置 |
| 2026-03-19 | 采用智能路由 | 兼顾自动化与编辑体验，不对所有 `.py` 一刀切 | 需要定义复杂编辑识别规则 |
| 2026-03-19 | 运行时采用 Python + Node 双栈 | 目标用户环境差异较大 | 安装入口与发布脚本需支持双实现 |
| 2026-03-19 | Node installer 入口统一委托 Python 实现 | 避免在 Node 与 Python 间复制 installer 业务逻辑 | Node wrappers 保持薄层，installer contract 只在 Python 收敛 |

### 技术选型

- **Python**: 作为 helper engine 与 installer 主实现语言，适合做 AST、语法校验、格式器探测、manifest 处理与 Python 编辑逻辑。
- **Node.js**: 作为发布、包装与跨宿主入口壳层；当前 Node release 入口同时覆盖 local-only build 与 publication workflow，其中 `build_release.mjs` 仍保持本地构建语义，`publish_release.mjs` 则提供 GitHub artifact-first 发布流程的薄壳入口。
- **Markdown / JSON / YAML**: 用于文档、清单、模板、路由规则与技能元数据。

## 权衡取舍

### 已知限制

- **Claude Code host-global claim 仍是受限验证面**: 当前已验证的是显式 temp Claude roots 与受控 default-home rollout gating 流程中的 installer-managed wiring；host-global claim 仅覆盖 repo-managed hooks、skills、launcher assets、runtime assets、install / doctor / uninstall contracts 与 pinned launcher smoke payloads。
- **OpenCode 适配细节待验证**: 当前已确定要兼容 OpenCode，但其 plugin/custom-tool surface 与 explicit config-dir loading 仍需在实现阶段继续核实。
- **自动路由不是绝对确定性**: 智能路由可以尽量稳定，但仍依赖宿主能力与请求上下文。
- **首版本聚焦 Python**: 先把 Python safe-edit 跑通，再考虑多语言扩展。

### 技术债务

- **宿主全局目录 claim 仍需边界控制**: installer 当前已验证显式 test install root、显式 temp Claude user root 与受控 default-home 流程，但 `verified-host-global` 只代表当前 repo-managed default-home rollout surface，不能外推到 registry、managed policy、native plugin installation 或任意 settings merge 语义。
- **宿主适配先保功能再抽象**: Claude Code wiring 先在已验证 temp-root 流程中收口，OpenCode 适配在首版后继续收敛。

## 安全考量

### 威胁模型

- **错误覆盖用户文件**: 编辑失败或格式化失败导致目标文件损坏。
- **不可信安装源**: 从 GitHub 或脚本入口安装时，存在供应链与版本漂移风险。
- **宿主配置误写**: 写入全局 hooks / settings 时影响现有用户环境。

### 安全措施

- **候选文件先验证再替换**: 所有 Python safe-edit 输出先通过语法校验，再覆盖原文件。
- **失败即回滚**: 校验或格式化失败时保留原文件，不做脏写入。
- **安装器显式记录变更**: 安装时写入 manifest / doctor 信息，支持卸载与自检。
- **来源固定与版本可追踪**: 发布流程应支持 pin tag / release 版本，不依赖漂移中的不确定内容。

## 参考文档

- [主计划文档](docs/plans/2026-03-19-plugin-plan.md)
- [初始架构决策](docs/decisions/2026-03-19-initial-architecture.md)
- [Claude Code 兼容说明](docs/compatibility/claude-code.md)
- [OpenCode 兼容说明](docs/compatibility/opencode.md)
- [Publication workflow 设计](docs/superpowers/specs/2026-03-21-publication-workflow-design.md)
- [Publication workflow 计划](docs/superpowers/plans/2026-03-21-publication-workflow.md)

## 变更历史

### 2026-03-19 - 初始版本

**变更内容**: 建立项目设计文档，确认插件边界、模块拆分、安装作用域与兼容目标。

**变更理由**: 为后续在 `E:\Projects\code\editpyskills` 目录下重新启动 Claude Code 并进入实现阶段提供稳定上下文。

### 2026-03-19 - Phase 1 core helper baseline 落地

**变更内容**: `packages/core` 已实现 repo-local Python helper engine、formatter detection、compile validation、transactional rollback、CLI wiring 与测试夹具。

**变更理由**: 将设计阶段的核心 helper 能力落地为可测试实现，并为下一阶段的 routing / adapters 提供稳定执行内核。

### 2026-03-19 - Phase 2 routing and adapters prototype 落地

**变更内容**: 新增共享 `router` 分类与策略层，以及 Claude Code / OpenCode adapter planning boundary；补齐 `test_router.py`、`test_adapters.py` 回归覆盖，并明确 OpenCode 仅保留已验证边界，不声明真实宿主接入细节。

**变更理由**: 将 Phase 2 从设计推进为可测试实现，让复杂 Python 编辑请求能在共享路由层完成 direct-edit 与 safe-edit 决策，同时为后续 installer 与宿主接入 wiring 提供稳定边界。

### 2026-03-19 - Phase 3 installer baseline 落地

**变更内容**: 新增 `packages/installer` 下的 manifest、assets、install / uninstall / doctor / CLI 基线；补齐 Python / Node thin wrappers；为 Claude Code 添加 repo-local baseline artifacts，为 OpenCode 添加 metadata-only manifest。

**变更理由**: 先把 installer 业务逻辑收敛到 Python 并建立 manifest-driven baseline，使项目可以在显式测试安装根目录中验证安装、自检和卸载行为，同时继续避免对未验证宿主接入点做过度承诺。

### 2026-03-20 - Claude Code explicit temp-root wiring milestone 落地

**变更内容**: 文档同步记录 installer 对显式 `--claude-user-root` 的支持、显式 temp Claude roots 中已验证的 `settings.json` managed hook groups（`UserPromptSubmit`、`PreToolUse`）、installer-managed Claude skill files，以及 `doctor` 的分项 Claude wiring checks；同时保持 OpenCode 宿主行为未验证，不提升真实 host-global rollout claim。

**变更理由**: 将 Phase 3 的 Claude Code wiring milestone 从实现状态同步为已验证事实，确保 README、DESIGN、兼容性文档与主计划文档对外口径一致，并继续避免对未验证宿主全局目录、registry、managed policy 或 native plugin installation 做过度承诺。

**影响范围**: `README.md`、`DESIGN.md`、`CLAUDE.md`、`docs/plans/2026-03-19-plugin-plan.md`、`docs/compatibility/claude-code.md`

### 2026-03-20 - Claude Code host-global rollout gating 文档同步

**变更内容**: 文档同步记录 Claude default-home install 先记 `host-global-candidate`、`doctor` 仅在 `claude-root-scope-recorded`、launcher smoke 与现有 wiring checks 全部通过时导出 `verified-host-global`，并明确当前 verified surface 仅限 repo-managed hooks、skills、launcher assets、runtime assets、install / doctor / uninstall contracts 与 pinned launcher smoke payloads；同时记录 automated fake-home smoke 与一次受控 real default-home local-account verification pass 的证据边界。

**变更理由**: Task 4 已将 Claude host-global claim 从“完全未验证”推进到“受控 gating 后可派生 verified-host-global”的状态；若文档仍停留在 explicit temp-root only，会与 install / doctor / CLI 契约、launcher smoke 证据和现有 gate 规则不一致。

**影响范围**: `README.md`、`DESIGN.md`、`CLAUDE.md`、`docs/plans/2026-03-19-plugin-plan.md`、`docs/compatibility/claude-code.md`

### 2026-03-20 - OpenCode scaffold baseline 文档同步

**变更内容**: 将当时的事实文档从 OpenCode metadata-only 旧表述同步为 repo-managed manifest、template 与 installer-owned scaffold baseline，并明确其 claim-state 为 `status: unverified` 与 `integration_state: assumed-partial`；这里记录的是 assumption-first 历史阶段，后续已被 explicit `OPENCODE_CONFIG_DIR` + installer-managed `plugins/` + generated bridge config 的 plugin/custom-tool-first rebuild 取代。

**变更理由**: Task 2 当时将 OpenCode 从纯 metadata 基线推进到 assumption-first scaffold baseline；文档若继续保留 metadata-only 描述，会与当时的 installer 资产清单、manifest 状态和 doctor claim-state contract 冲突。

**影响范围**: `README.md`、`DESIGN.md`、`CLAUDE.md`、`docs/compatibility/opencode.md`

### 2026-03-20 - repo-local eval 与 local release baseline 文档同步

**变更内容**: 补充 `evals/routing`、`evals/skills`、`scripts/release/run_evals.py`、`scripts/release/build_release.py`、`scripts/release/build_release.mjs` 的现状，明确 eval 是 repo-local verification workflow，release 只生成本地 zip artifact，并在 payload 中声明 `local_only: true`、`published: false`。

**变更理由**: Task 5 与 Task 6 已将 eval runner 与 local release baseline 实现落地；若文档仍写成“待增加 evals 与 packaging / release automation”，会与当前代码、测试与 release JSON contract 不一致。

**影响范围**: `README.md`、`DESIGN.md`、`docs/plans/2026-03-19-plugin-plan.md`
