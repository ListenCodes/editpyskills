# Core Helper Baseline Design

## Context

`editpyskills` 当前仍处于设计阶段，且文档已把实现顺序明确为 **Phase 1 - Core helper baseline**：先在 `packages/core` 内落地 repo-local Python safe-edit helper，再在后续阶段接入 router、host adapters、installer 与 plugin packaging。

当前仓库最可复用的现成实现位于 `C:\Users\llx93\.claude\skills\python-safe-editing\scripts\python_safe_edit.py`，它已经验证了三类保守编辑能力：

- `insert-before-main`
- `insert-after-marker`
- `replace-symbol`

以及三项关键安全约束：

- formatter 自动探测（`ruff` / `black`）
- `py_compile` 语法校验
- 先临时写入、通过后再覆盖原文件的事务式落盘

## Scope

本次只落地 **packages/core helper baseline**，目标是把现有单脚本能力收敛成仓库内可测试、可复用、可扩展的 Python package。

### In scope

- 建立 `packages/core/src/editpyskills/` 包结构
- 提供 repo-local CLI 入口
- 提供三种 safe-edit 操作：`insert-before-main`、`insert-after-marker`、`replace-symbol`
- 抽离 formatter detection、compile validation、transactional write
- 提供 fixtures 与端到端测试
- 若本期真实实现使顶层文档描述失真，则在实现会话中同步更新 README / DESIGN

### Out of scope

- router / classifier / policy
- Claude Code / OpenCode adapters
- install / uninstall / doctor
- plugin manifests 与 templates
- 高阶 AST module merge
- OpenCode 细节验证

## Approaches

### 方案 A：直接搬运单脚本

把现有 `python_safe_edit.py` 原样复制到仓库内，只改路径。

**优点**
- 最快可运行
- 风险最低

**缺点**
- formatter / validation / operation 边界仍然耦合
- 后续 router 与 adapter 很难复用内部能力
- 不符合插件化拆分方向

### 方案 B：分层包化改造（推荐）

将现有实现拆成 `helpers`、`validation`、`formatters`、`models`、`cli` 五层，保持操作面保守、实现面模块化。

**优点**
- 与 `docs/plans/2026-03-19-plugin-plan.md` 的目标结构一致
- 便于后续 router / adapter 直接调用内部 API
- 测试粒度更清晰，可单测 formatter、validation、operation 与 CLI

**缺点**
- 首批落地文件更多
- 需要先补 package skeleton 与测试入口

### 方案 C：直接升级为完整 AST merge engine

第一期就引入模块级 AST merge、symbol graph 与更丰富的结构化编辑。

**优点**
- 未来能力上限更高

**缺点**
- 明显超出当前文档定义的 Phase 1
- 复杂度过高，验证成本大
- 容易阻塞 router / installer 后续阶段

## Decision

采用 **方案 B：分层包化改造**。

理由：它在不扩大问题规模的前提下，既复用已有 safe-edit 经验，又把能力沉淀到 `packages/core`，满足插件化架构对复用性、可测试性和后续接线能力的要求。

## File Structure

### Allowed to create in Phase 1

- `packages/core/src/editpyskills/__init__.py`
- `packages/core/src/editpyskills/cli.py`
- `packages/core/src/editpyskills/models.py`
- `packages/core/src/editpyskills/helpers/__init__.py`
- `packages/core/src/editpyskills/helpers/python_safe_edit.py`
- `packages/core/src/editpyskills/formatters/__init__.py`
- `packages/core/src/editpyskills/formatters/detect.py`
- `packages/core/src/editpyskills/validation/__init__.py`
- `packages/core/src/editpyskills/validation/compile_check.py`
- `packages/core/src/editpyskills/validation/rollback.py`
- `packages/core/tests/fixture_builder.py`
- `packages/core/tests/test_python_safe_edit.py`
- `fixtures/python/complex_fixture.py`

### Must not create in Phase 1

- `packages/core/src/editpyskills/router/`
- `packages/core/src/editpyskills/adapters/`
- `packages/core/src/editpyskills/helpers/merge_python_modules.py`
- `packages/installer/**`
- `packages/plugin/**`
- `skills/host-routing/**`
- `evals/routing/**`

### Responsibilities

- `models.py`：定义统一结果结构与错误类型
- `helpers/python_safe_edit.py`：组合编辑操作与 orchestration
- `formatters/detect.py`：项目根探测、formatter 选择与调用
- `validation/compile_check.py`：先执行 `ast.parse`，再执行 `py_compile`，两者都必须通过
- `validation/rollback.py`：负责临时文件写入、校验通过后替换原文件、校验失败时保持原文件不变
- `cli.py`：命令解析与 JSON 输出
- `packages/core/tests/*`：操作级与 CLI 级验收测试

## Architecture

核心设计采用“**operation + formatter + validation + transactional write**”单路径流程：

1. CLI 接收用户参数并加载 snippet
2. helper 根据操作类型生成 candidate text
3. rollback 层将 candidate text 写入临时文件
4. formatters 层按项目配置探测并尝试在该临时文件上原地运行 `ruff` / `black`
5. 若 formatter 不可用或执行失败，则保留当前临时文件内容继续后续校验，并在结果中记录 formatter 状态
6. validation 层总是先对当前临时文件执行 `ast.parse`，再执行 `py_compile`
7. 只有 `ast.parse` 与 `py_compile` 都通过时才替换目标文件，否则保留原文件

该设计保证了“失败不脏写”的基本安全属性，同时为后续 router / adapter 暴露稳定的内部 API。

## Data Flow

```text
CLI args
  -> load snippet
  -> build candidate content
  -> write temp file
  -> run formatter on temp file if available
  -> ast.parse(temp file)
  -> py_compile(temp file)
  -> replace original on success
  -> emit JSON result
```

## Error Handling

- snippet 为空：立即失败，不写入目标文件
- marker / symbol 不存在：立即失败，不写入目标文件
- formatter 不可用：降级为 `none`，继续对临时文件执行 `ast.parse` 与 `py_compile`
- formatter 执行失败：记录 `formatter_error`，继续对当前临时文件执行 `ast.parse` 与 `py_compile`
- `ast.parse` 失败：立即中止替换，原文件保持不变
- `py_compile` 失败：立即中止替换，原文件保持不变
- 任何异常：CLI 返回 `validated=false`、`changed=false` 的 JSON payload，并包含 `error`

## Testing Strategy

采用标准库 `unittest`，避免第一期引入额外依赖。

### Unit / component tests

- formatter declaration detection
- marker 插入缩进逻辑
- symbol replacement 的 AST 定位逻辑
- compile validation 失败时不覆盖原文件

### End-to-end tests

基于大型 fixture 验证：

- `insert-before-main` 可在主模块 guard 前插入合法代码
- `insert-after-marker` 可在嵌套块中自动重缩进
- `replace-symbol` 可事务式替换函数/方法
- 非法 snippet 不会污染原文件
- 当存在 `pyproject.toml` 时优先选用声明的 formatter

## Acceptance Criteria

本子项目完成时，以下条件必须同时满足：

1. `packages/core/src/editpyskills/` 内存在可导入的 repo-local helper package
2. CLI 可成功执行三种 safe-edit 操作
3. 所有写入都先经过临时文件验证，再覆盖原文件
4. formatter 探测、compile validation、failure rollback 有独立模块边界
5. `packages/core/tests/test_python_safe_edit.py` 覆盖成功路径与失败回滚路径
6. 若 Phase 1 的真实实现改变了顶层文档中的目录或阶段描述，则 README / DESIGN 在同一实现会话中同步更新

## Deferred Work

以下内容明确延期到后续阶段：

- route classifier / policy
- Claude Code adapter
- OpenCode adapter
- installer / doctor / uninstall
- plugin packaging
- `merge_python_modules.py` 的真实 merge 能力
