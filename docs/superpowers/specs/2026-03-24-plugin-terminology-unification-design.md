# Plugin Terminology Unification Design

## Context

`editpyskills` 的产品定位已经明确为 **plugin**，不是 **platform**。

当前仓库的主体文案已经基本切到 plugin-first，但仍残留一类会持续传播旧定位的历史锚点：`docs/plans/2026-03-19-platform-plan.md` 这个 canonical 主计划文件名，以及 README、DESIGN、CLAUDE、superpowers plans/specs 对该旧路径的交叉引用。

因此这次工作的目标不是重做架构，也不是重命名整个代码库；而是以最小、低风险、可验证的方式，把仓库中仍会影响阅读、导航、复制命令和后续维护认知的 **platform 定位残留** 收敛为 **plugin 定位**。

## Scope

### In scope

- 将 canonical 主计划文件从 `docs/plans/2026-03-19-platform-plan.md` 重命名为 `docs/plans/2026-03-19-plugin-plan.md`
- 更新顶层文档中的活引用与目录树展示，包括 `README.md`、`DESIGN.md`、`CLAUDE.md`
- 更新 `docs/superpowers/plans/*.md` 与 `docs/superpowers/specs/*.md` 中仍会被复用的路径引用、`Modify:` 列表、`git add` 示例、`Read/Re-read` 操作说明
- 清理仍会把项目介绍成 platform 的用户可见命名、路径 token 和说明性文本
- 保留并明确区分 “产品定位 plugin” 与 “操作系统平台支持 platform support” 两类语义

### Out of scope

- 修改 `packages/core`、`packages/installer`、`packages/plugin` 的职责边界
- 为了统一口径而重命名稳定的 Python 包名、模块名或 import path
- 改写 installer、router、adapters、helper、runtime 等内部实现分层
- 修改已验证的 Claude Code / OpenCode claim surface、doctor contract 或安装行为
- 处理与本次定位统一无关的历史文档优化

## Approaches

### 方案 A：仅改顶层文案

只修改 README / DESIGN 中最显眼的产品描述，保留原主计划文件名与历史引用。

**优点**
- 改动最小
- 风险最低

**缺点**
- `platform-plan` 旧锚点继续存在
- 历史计划与 spec 中的路径示例仍会继续传播旧定位
- 用户与维护者仍可能把项目理解为 platform

### 方案 B：文案 + 主计划文件名与引用统一

除顶层文案外，再把 canonical 主计划文件与跨文档引用一并切到 plugin。

**优点**
- 解决最核心的旧路径残留
- 阅读入口更一致

**缺点**
- 若模板、示例路径、用户可见说明里仍有旧定位 token，统一仍不彻底

### 方案 C：文案 + 主计划文件名/引用 + 相关命名统一（推荐）

统一产品定位文案、canonical 文件名、交叉引用，以及所有仍会继续传播旧定位的用户可见命名；但不扩域为模块/API 大规模重命名。

**优点**
- 与用户要求一致：文档 + 相关代码命名一起改
- 能在不破坏实现结构的前提下彻底收敛定位口径
- 验证目标明确，可通过 grep 与校验关卡验收

**缺点**
- 改动面比纯文案修订更大
- 需要显式区分“产品定位 platform 残留”和“合法 platform support 语义”

## Decision

采用 **方案 C：文案 + 主计划文件名/引用 + 相关命名统一**。

核心原则：

1. **改定位，不改架构**
2. **改暴露层，不改稳定实现边界**
3. **改旧锚点，不误伤 OS/platform support 语义**
4. **所有仍会被读取、跳转、复制执行的历史路径都必须同步**

## Terminology Boundary

### 必须统一为 plugin 的语义

以下内容都应统一为 plugin / 插件语义：

- 项目的产品定位
- 主计划文件名与目录树中的 canonical 路径
- README / DESIGN / CLAUDE / 历史 plans/specs 中把项目称作 platform 的描述
- 会继续影响用户或维护者认知的用户可见说明、路径 token、命令示例

### 必须保留的合法 platform 语义

以下内容不得因为统一口径而被误改：

- Windows / macOS / Linux 平台支持
- multi-platform / cross-platform 这类 OS 支持面表达
- host compatibility、runtime strategy、verification boundary 等技术语义
- installer / router / adapters / helper / runtime 等内部实现分层名

### 命名判定规则

只有满足下列条件之一，才属于本次 rename / rewrite 范围：

- 该名字直接表达“项目是 platform”
- 该名字引用旧 canonical 路径 `2026-03-19-platform-plan.md`
- 该名字对用户或后续维护者可见，并会继续传播旧产品定位

如果只是内部实现命名、OS platform support 语义，或改名会破坏稳定契约而没有定位收益，则不改。

## Canonical File Rename

### Target rename

- Old: `docs/plans/2026-03-19-platform-plan.md`
- New: `docs/plans/2026-03-19-plugin-plan.md`

### Rename policy

- 只保留一个 canonical 文件，不保留别名文件
- 所有活动引用必须切到新路径
- 历史文档中的事实描述可以保留原上下文，但路径 token 必须可用且一致
- 被重命名文件自身的目录树、自引用链接、示例命令也必须同步改到新路径

### Known high-priority references

首批必须同步的入口包括：

- `README.md`
- `DESIGN.md`
- `CLAUDE.md`
- `docs/compatibility/claude-code.md`
- `docs/compatibility/opencode.md`
- `docs/superpowers/specs/2026-03-19-core-helper-baseline-design.md`
- `docs/superpowers/specs/2026-03-21-publication-workflow-design.md`
- `docs/superpowers/plans/2026-03-19-installer-and-packaging.md`
- `docs/superpowers/plans/2026-03-20-claude-code-host-global-verification-and-rollout-gating.md`
- `docs/superpowers/plans/2026-03-20-claude-code-verified-host-wiring.md`
- `docs/superpowers/plans/2026-03-20-project-completion-plan.md`
- `docs/superpowers/plans/2026-03-20-opencode-host-verification-plan.md`
- `docs/superpowers/plans/2026-03-21-opencode-plugin-first-rebuild-plan.md`
- `docs/superpowers/plans/2026-03-21-publication-workflow.md`

### Historical-document update rule

即使文档本身描述的是历史工作，只要其中包含今天仍可能被复制或跳转的路径，就必须更新：

- markdown links
- `Modify:` 路径清单
- `git add ...` 命令示例
- `Read` / `Re-read` / `check` / `confirm` 类操作说明
- 目录树与仓库布局示例

## Code and User-Visible Naming Boundary

### Must update if found

若以下位置仍暴露旧定位，应同步更新：

- manifest 中的用户可见 name / description / README 引导文本
- templates / scaffold 中的说明性文本
- CLI / installer / doctor / release 相关用户可见输出
- 测试样例、fixture 文案或说明中引用旧主计划路径的字符串

### Must keep stable

以下内容不应仅为术语统一而改名：

- Python 包名与模块路径
- Node wrapper 文件名
- 内部架构目录名
- 现有 installer contract 名称
- 任何已经准确表达实现职责的 technical term
- 程序内部 identifier、JSON key、测试名、class/function 名、API/schema 名、import path

### Hard boundary

本次“相关代码命名统一”仅限 **user-visible strings 与 path tokens**。

任何会改变以下稳定契约的 rename 都不在范围内：

- package / module identifier
- import path
- class / function / constant identifier
- API 或 JSON schema key
- 测试用例标识符

换句话说，这次“代码命名统一”是 **定向清理暴露层命名**，不是一轮模块重构。

## Implementation Order

1. 重命名 canonical 主计划文件
2. 更新 README / DESIGN / CLAUDE / `docs/compatibility/*.md` 与主计划内部目录树中的新路径
3. 更新 `docs/superpowers/plans/*.md` 与 `docs/superpowers/specs/*.md` 中所有仍有效的旧路径引用
4. 搜索并修正仍暴露旧产品定位的用户可见命名与路径 token
5. 重新 grep 验证活动引用残留与合法 platform 语义
6. 运行质量与安全校验关卡

## Verification

### Grep gates

实施后至少要通过以下检查：

1. 活动引用中的 `2026-03-19-platform-plan.md` 搜索结果为 0
2. 活动文档中的产品定位语境 `platform` / `平台` 残留归零
3. 合法的 OS platform support 语义仍然存在且未被破坏

### Search scope

上述 grep 门禁应优先检查以下活动文档范围：

- `README.md`
- `DESIGN.md`
- `CLAUDE.md`
- `docs/plans/**/*.md`
- `docs/compatibility/**/*.md`
- `docs/superpowers/**/*.md`

为描述迁移目标而保留旧路径字符串的本次 design 文档本身，不计入“活动引用归零”失败条件。

### Expected preserved wording

以下类型的表达应保留：

- `平台支持`
- `三平台`
- `Windows + macOS + Linux`

### Quality gates

- `verify-change`
- `verify-quality`
- `verify-security`（若用户可见安装/发布/配置文本改动需要额外安全确认）

如果当前环境的 git 识别仍有限制，需要如实报告 `verify-change` 的工具边界，而不是把它误判为实现失败。

## Risks

- 机械全量替换 `platform` 会误伤合法的 OS 支持语义
- 只改顶层文档会遗漏历史计划中的命令示例与路径 token
- 若把“代码命名统一”扩大为模块/API rename，会把低风险文案收敛变成高风险结构重构
- 不保留旧文件别名意味着外部书签、历史 issue/PR 直链可能失效；这是为了保持 canonical 路径唯一性而接受的 trade-off，因此必须先完成 README / DESIGN / CLAUDE / compatibility / superpowers 主入口的统一回链

## Acceptance Criteria

- canonical 主计划文件已统一为 `docs/plans/2026-03-19-plugin-plan.md`
- README / DESIGN / CLAUDE / docs/superpowers 中不再引用旧主计划路径
- 仓库中不再使用 platform 表述项目产品定位
- 合法的 OS platform support 语义保留不变
- 没有引入无收益的 Python / Node 模块 rename 或实现结构改动
