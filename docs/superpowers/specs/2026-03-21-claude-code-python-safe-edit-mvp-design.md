# Claude Code Python Safe-Edit MVP Design

## Context

`editpyskills` 已经具备三块可复用基础：

- Python safe-edit helper 与三种保守操作：`insert-before-main`、`insert-after-marker`、`replace-symbol`
- shared router / adapter planning model：shared router 先给出 `direct-edit` 或 `safe-edit`，Claude adapter 再把 `safe-edit` 映射为 `helper-module` 或 `skill-handoff`
- Claude Code verified launcher/runtime baseline，可在 managed tree 中稳定运行 `UserPromptSubmit` 与 `PreToolUse`

但当前 Claude hook 行为仍停留在“提示或拦截”层：

- `UserPromptSubmit` 只对结构化 Python prompt 注入泛化 additional context
- `PreToolUse` 对小 Python 改动 `allow`
- `PreToolUse` 对结构化 `Edit` / 大块 `Write` 返回 `ask`

这还不是用户真正要的 MVP。当前目标是把范围收敛为：**只做 Claude Code，优先解决 Python 编辑时的自动 safe-edit 路由问题，不扩大到 OpenCode、installer 扩面或新的 helper 引擎。**

## Scope

### In scope

- 仅针对 Claude Code 定义首个自动 Python safe-edit MVP
- 复用现有 Claude launcher/runtime、shared adapter、shared helper CLI
- 将 Claude hook 行为升级为“自动接管 + safe-edit 规划 + direct-edit 守门”
- 保留 low-risk 小改动 direct-edit 放行
- 明确 freeform 复杂 Python 请求的最小 fallback 行为
- 为后续实现补齐 hook、adapter、skill、tests 的边界定义

### Out of scope

- OpenCode 行为扩展、host-global claim promotion 或 parity work
- 新增第四类 adapter execution 模式
- 把 helper CLI 扩展成任意自然语言 Python rewrite engine
- 在 hook 内直接执行未验证的宿主侧外部修改流程
- 修改 installer / doctor / uninstall 的产品范围

## User Outcome

用户在 Claude Code 中提出 Python 编辑请求时，MVP 追求的不是“所有 Python 编辑都无脑改写”，而是：

1. Claude 能更稳定地意识到这是 Python safe-edit 场景
2. 低风险小改动仍保持顺滑 direct-edit 体验
3. 结构化 Python 改动会被自动拉回 safe-edit 流程，而不是继续做脆弱的 ad-hoc `Edit` / `Write`
4. 当请求能映射到现有 helper operation 时，系统应引导到 helper-module 路径
5. 当请求无法映射到现有 helper operation 时，系统应明确回退到 skill-guided handoff，而不是伪造 helper 参数

## Approaches

### 方案 A：Claude-specific hook orchestration（推荐）

保留 shared router 的中性策略，在 Claude runtime 中补齐两层行为：

- `UserPromptSubmit`：早期 safe-edit planning
- `PreToolUse`：最终 direct-edit guard

**优点**
- 不改写 OpenCode 与 shared neutral contracts
- 复用现有 adapter triad
- 与当前已验证的 Claude launcher/runtime surface 一致

**缺点**
- freeform 复杂请求仍需 `skill-handoff`
- Claude-specific 行为集中在 host layer，需要额外测试覆盖

### 方案 B：全局改 shared router，让所有 Python 默认 safe-edit

把 shared `classify_request()` / `decide_route()` 的 Python 判定整体改为更激进。

**优点**
- 逻辑看起来统一

**缺点**
- 会误伤 OpenCode 当前保守边界
- 会改变 low-risk Python direct-edit 语义
- 不适合作为 Claude-only MVP

### 方案 C：在 hook 里直接执行 helper 并替用户完成文件写入

让 Claude hook 变成真正执行器，而不是 planner/guard。

**优点**
- 表面上自动化程度最高

**缺点**
- 当前没有验证证据支持 hook 直接承担完整执行责任
- 会把宿主 runtime 与 repo helper/文件写入耦合得过深
- 超出当前 verified Claude surface

## Decision

采用 **方案 A：Claude-specific hook orchestration**。

MVP 的核心原则：

- **launcher 继续保持薄层**
- **shared router 继续保持中性**
- **Claude runtime 负责接管与纠偏**
- **helper 继续负责真正的安全文件修改**
- **无法结构化的复杂请求显式回退到 `skill-handoff`**

## Architecture

### 1. Thin launcher stays unchanged

`packages/plugin/claude-code/hooks/_bootstrap.py`、`pre_tool_use.py`、`user_prompt_submit.py` 保持薄层，只负责从 managed runtime 加载入口。

原因：当前 managed-tree smoke 已经证明这条路径稳定，MVP 不应把行为塞回 launcher。

### 2. Shared Claude runtime stays the single behavior source

`packages/core/src/editpyskills/hosts/claude_code_hooks.py` 继续作为行为源文件，`packages/plugin/claude-code/runtime/claude_code_hooks.py` 继续保持镜像副本。

原因：仓库已有测试锁定 shared runtime 与 managed runtime 必须完全一致，避免宿主树与源码树语义漂移。

### 3. UserPromptSubmit becomes a heuristic early planner

`UserPromptSubmit` 当前只看 prompt 文本，不掌握 authoritative `target_path` 或 tool payload。因此 MVP 里它只能作为 **heuristic planner**，不能作为最终分类器。

当 prompt 同时满足：

- 文本中出现 `.py`
- 文本命中结构化编辑意图

runtime 不再只注入泛化说明，而是输出更明确的 additional context，告诉 Claude：

- 这很可能是 Python safe-edit 场景
- 应优先使用 installer-managed `python-safe-editing` workflow
- 若请求可结构化到已支持 operation，则准备走 helper-module
- 若请求仍是 freeform 复杂改动，则先拆成可执行的 safe-edit 操作，否则回退为 `skill-handoff`

MVP 明确保留这一路径的 heuristic 边界：

- 可能出现 false positive：prompt 提到 `.py` 但并非真正要做 Python safe-edit
- 可能出现 false negative：真实 Python 改动没有写出 `.py` 或未命中关键词
- 最终 authoritative guard 仍由 `PreToolUse` 基于真实 tool payload 执行

`UserPromptSubmit` 仍然只是 planner，不承担真实执行。

### 4. PreToolUse becomes the authoritative direct-edit guard

对 `.py` 目标：

- 小型、低风险 `Edit` / `Write`：继续 `allow`
- 结构化 `Edit`：返回 `ask`，并附带更精确的重路由上下文
- 大块或结构化 `Write`：返回 `ask`，并附带更精确的重路由上下文

其职责不是“代替 helper 改文件”，而是阻止模型绕过 safe-edit contract 继续做脆弱的文本改写。

### 5. Adapter triad remains the execution contract

Claude MVP 继续围绕现有三态执行：

- `direct-edit`
- `helper-module`
- `skill-handoff`

不新增第四类 execution。

这使实现能直接复用：

- 显式结构化请求 + 字段齐全 -> `helper-module`
- freeform 复杂请求 -> `skill-handoff`
- low-risk Python edit -> `direct-edit`

### 6. Skill file becomes an executable policy contract

`skills/python-safe-editing/SKILL.md` 当前只是占位说明。MVP 需要把它升级为真正的宿主工作流合同，至少明确：

- 何时判断为 Python safe-edit 场景
- 何时优先构造 snippet + helper 调用
- 三种 operation 分别需要哪些字段
- 何时不得伪造 helper 参数
- 何时必须回退为 `skill-handoff`

边界约束保持不变：即便增强 `SKILL.md`，它仍然只是 installer-managed guidance asset，用于指导 Claude 的工作流，不单独构成 verified Claude host wiring evidence，也不提升现有 launcher/runtime verified surface。

## Data Flow

### Path A: low-risk Python direct edit

1. 用户发出 Python 小改动请求
2. `UserPromptSubmit` 可不注入额外 safe-edit planning
3. Claude 直接尝试小范围 `Edit`
4. `PreToolUse` 判定为 low-risk direct-edit
5. hook 返回 `allow`
6. 编辑按现有 direct-edit 路径继续

### Path B: structured Python request that matches helper operations

1. 用户发出结构化 Python 请求
2. `UserPromptSubmit` 基于 prompt-text heuristic 注入更明确的 safe-edit planning context
3. Claude 按 skill/workflow 构造结构化参数
4. adapter 生成 `helper-module` action
5. helper CLI 执行 `insert-before-main` / `insert-after-marker` / `replace-symbol`
6. helper 完成 formatter / compile validation / rollback
7. 结果返回 Claude

### Path C: freeform complex Python request

1. 用户发出复杂但未结构化的 Python 请求
2. `UserPromptSubmit` 基于 prompt-text heuristic 注入更明确的 safe-edit planning context
3. Claude 若仍尝试直接进行大块 `Edit` / `Write`
4. `PreToolUse` 返回 `ask` 并纠偏
5. adapter 在缺少结构化字段时保持 `skill-handoff`
6. 模型把复杂请求拆成可执行 safe-edit 步骤，或继续作为人工引导的 safe-edit handoff

## Routing Rules

### Keep unchanged in shared router

以下 shared 行为保持不变：

- non-Python target -> `direct-edit`
- low-risk single-line Python edit -> `direct-edit`
- explicit supported operation -> `safe-edit`，并继续显式产出 `operation`
- shared router 只负责表达 `strategy`、`operation`、`structured_fields_complete`
- 是否把 `safe-edit` 进一步映射为 `helper-module` 或 `skill-handoff`，继续由 Claude adapter 负责
- complex Python without complete structured fields -> `safe-edit`，但不在 router 层直接宣称 `skill-handoff`

### Add/strengthen only in Claude host behavior

以下行为在 Claude host layer 中增强：

- 结构化 Python prompt 的早期 planning 文案
- 结构化 Python `Edit` / 大块 `Write` 的阻断与纠偏文案
- 从“泛化提醒”升级为“明确 safe-edit workflow guidance”

## Error Handling

- prompt 文本未出现 `.py`：`UserPromptSubmit` 返回 `None`，不介入
- prompt 文本出现 `.py` 但没有结构化意图：不强行注入 safe-edit context
- `UserPromptSubmit` 的 prompt-text heuristic 允许 false positive / false negative，不能替代 `PreToolUse` 的 authoritative guard
- `PreToolUse` 遇到非 `Edit` / `Write`：返回 `None`
- `PreToolUse` 遇到 `.py` 小改动：允许 direct-edit，避免过度打扰
- `PreToolUse` 遇到结构化改动：返回 `ask`，但不伪造 helper 参数
- adapter 缺少 `marker` / `symbol` / `snippet_file`：不得生成 `helper-module`
- helper 执行失败：沿用现有 formatter / compile validation / rollback 契约，不在 hook 层吞错
- managed runtime 与 shared runtime 漂移：继续通过 runtime copy test 阻断

## Testing Strategy

### Hook runtime tests

扩展 `packages/core/tests/test_claude_code_hooks.py`：

- 结构化 Python prompt 返回更明确的 safe-edit planning context
- `replace symbol` 风格 prompt 返回更明确的 planning context
- 小型 Python `Edit` 仍 `allow`
- 结构化 Python `Edit` 返回 `ask`
- 大块 Python `Write` 返回 `ask`
- non-Python target 继续不介入
- launcher smoke 继续可在 managed tree 中运行
- managed runtime package import 继续成立

### Adapter tests

保持并补强 `packages/core/tests/test_adapters.py`：

- 显式 `replace-symbol` 继续生成 `helper-module`
- freeform complex Python request 继续保持 `skill-handoff`
- low-risk Python direct-edit 语义不回归
- OpenCode unverified reasoning 不受 Claude-only MVP 影响

### Skill contract tests

若 skill 文本被显著增强，应补一组最小 contract tests 或 fixture-based assertions，确保文案中列出的 operation/field requirements 与 adapter/helper 真实行为一致。

## Acceptance Criteria

1. Claude launcher 仍保持薄层，不新增业务逻辑
2. shared Claude runtime 与 managed runtime 仍完全同步
3. 结构化 Python prompt 会基于 prompt-text heuristic 返回更明确的 safe-edit planning guidance，而不是把 `UserPromptSubmit` 写成 authoritative classifier
4. `.py` 的结构化 `Edit` / 大块 `Write` 会被 `PreToolUse` 阻断并纠偏
5. low-risk Python 小改动仍保持 `allow`
6. shared router 继续只负责 `direct-edit` / `safe-edit`、`operation` 与 `structured_fields_complete`
7. Claude adapter 继续只输出 `direct-edit` / `helper-module` / `skill-handoff` 三态
8. helper-module 只在 operation 已知且结构化字段完整时出现
9. freeform complex Python request 不会伪造 helper argv
10. OpenCode 当前测试与 claim boundary 不受本次 Claude-only MVP 影响
11. `skills/python-safe-editing/SKILL.md` 即便增强，也仍保持 installer-managed guidance asset 边界，不单独提升 verified host wiring claim
12. 相关测试覆盖 prompt planning、tool guard、adapter triad 与 managed-tree smoke

## Deferred Work

- OpenCode plugin/custom-tool-first 验证与 host-global 行为
- 新的 helper operations
- 任意自然语言 Python rewrite 自动编译为 helper invocation
- hook 与 helper 之间的跨事件持久状态
- installer / doctor 针对 Claude MVP 的额外产品化增强
- 发布流程或 marketplace/registry 语义
