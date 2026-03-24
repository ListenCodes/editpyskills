# Publication Workflow Design

## Context

`editpyskills` 当前已经具备 repo-local eval 与 local release baseline：

- `scripts/release/run_evals.py` 可输出 routing / skills suite 的 shared JSON summary contract
- `scripts/release/build_release.py` 可在本地生成 curated zip artifact
- `scripts/release/build_release.mjs` 是委托 Python 的 thin wrapper
- 现有 release payload 固定声明 `local_only: true` 与 `published: false`

当前缺口不是“重新做打包”，而是：在不引入 registry / marketplace / PyPI / npm claim 的前提下，为 **artifact-first GitHub release publication** 定义一个可验证、可 dry-run、可显式执行的 workflow。

## Scope

### In scope

- 在当前 local artifact baseline 之上增加 publication-prep / publish workflow
- 继续以 zip artifact 为唯一发布物，不引入 Python wheel、sdist、npm tarball
- 继续以 Python 为业务逻辑源，Node 只做 thin wrapper
- 为 publication workflow 定义版本号、checksum、manifest、release notes/body contract
- 默认 dry-run，不触发任何外部可见状态修改
- 仅在显式 opt-in 时调用 `gh release create`
- 补充对应测试与文档

### Out of scope

- PyPI 发布
- npm registry 发布
- marketplace / plugin registry / native package manager claim
- 修改 install / uninstall / doctor 的产品范围
- 自动推断 git tag / remote state 并隐式发布
- 在未显式传参时访问网络或修改 GitHub 状态

## User Outcome

该设计完成后，仓库将同时具备两层发布能力：

1. **local build**：继续生成 repo-local zip artifact，不改变既有 contract
2. **publication workflow**：在显式提供版本号与 GitHub release 参数时，生成可发布的 versioned artifact、checksum、manifest，并在 `--execute` 时真正调用 `gh release create`

这样用户可以先本地验证 release payload，再选择是否执行外部 publish。

## Approaches

### 方案 A：在 `build_release.py` 上直接叠加 publish 参数

把 build 与 publish 混在一个脚本里，通过 flags 切换：dry-run / publish / checksum / notes。

**优点**
- 文件数最少

**缺点**
- 会污染当前已稳定的 local-only contract
- `build_release.py` 语义从“构建本地 artifact”膨胀成“构建 + 发布”
- 测试会更难隔离

### 方案 B：保留 `build_release.py`，新增独立 `publish_release.py`（推荐）

让 `build_release.py` 继续负责 local release artifact，新增 `publish_release.py` 作为 publication orchestrator，调用 build 结果并补充 checksum / manifest / GitHub release body / optional `gh release create`。

**优点**
- 保持现有 local-only baseline 稳定
- build 与 publication 边界清晰
- dry-run 与 execute 更容易分层测试
- Node wrapper 仍可保持薄层

**缺点**
- 多一个脚本与一组测试

### 方案 C：只生成 publication metadata，不提供任何 publish 执行能力

只输出 artifact、checksum、manifest 和推荐命令，让用户手动运行 `gh`。

**优点**
- 风险最低

**缺点**
- 仍缺少真正的 publication execution contract
- 用户需要自己拼装命令，体验不一致

## Decision

采用 **方案 B：独立 `publish_release.py` orchestrator**。

核心原则：

- `build_release.py` 保持 current contract，不扩大职责
- `publish_release.py` 只在显式参数下准备或执行 publication
- 默认行为必须是 dry-run
- 外部 publish 行为必须 opt-in 且可测试
- 文档继续避免 registry / marketplace / PyPI / npm overclaim

## Architecture

### 1. Existing local build remains the source of packaged contents

`scripts/release/build_release.py` 继续作为 curated zip 构建器。publication workflow 不重写文件选择逻辑，而是复用其输出，再生成 publication-specific 衍生物。

### 2. New publication orchestrator owns versioning and GitHub release metadata

新增：

- `scripts/release/publish_release.py`
- `scripts/release/publish_release.mjs`

Python 脚本负责：

- 参数校验
- 调用 local build
- 生成 versioned artifact 名称
- 计算 sha256 checksum
- 生成 publication manifest JSON
- 生成 GitHub release body
- 在 `--execute` 模式下调用 `gh release create`

Node wrapper 仍只委托 Python。

### 3. Publication assets live under `dist/publication/`

新增 publication 产物目录，避免与 current local release zip 混淆。

建议产物：

- `dist/publication/editpyskills-v<version>.zip`
- `dist/publication/editpyskills-v<version>.zip.sha256`
- `dist/publication/editpyskills-v<version>-manifest.json`
- `dist/publication/editpyskills-v<version>-release-notes.md`

### 4. Publication manifest is the authoritative contract

manifest 至少包含：

- `success`
- `prepared`
- `published`
- `version`
- `tag`
- `artifact_path`
- `checksum_path`
- `manifest_path`
- `release_notes_path`
- `evals`
- `gh_command`

这样 dry-run 与 execute 都能共享同一输出结构。

## CLI Contract

### Python

```text
python "scripts/release/publish_release.py" --version 0.1.0 --json
python "scripts/release/publish_release.py" --version 0.1.0 --github-repo owner/repo --tag v0.1.0 --execute --json
```

### Node

```text
node "scripts/release/publish_release.mjs" --version 0.1.0 --json
node "scripts/release/publish_release.mjs" --version 0.1.0 --github-repo owner/repo --tag v0.1.0 --execute --json
```

### Flags

- `--version`：必填，显式版本号
- `--github-repo`：`owner/repo` 形式；`--execute` 时必填，dry-run 时可省略
- `--tag`：发布 tag；`--execute` 时必填，且只允许发布到已存在 tag
- `--execute`：可选；缺省时为 dry-run
- `--json`：输出 JSON payload

## Data Flow

### Path A: publication dry-run

1. 用户传入 `--version`
2. publication script 调用 local build
3. script 仅消费既有 local artifact，并把该 zip staged 为 versioned artifact
4. script 计算 sha256
5. script 生成 manifest 与 release notes
6. script 返回 `prepared: true`、`published: false`
7. 若用户同时提供了 `--github-repo` 与 `--tag`，payload 可附带拟执行的 `gh` 命令；否则只返回本地 preparation 结果

### Path B: publication execute

1. 用户显式传入 `--execute --github-repo <owner/repo> --tag <tag>`
2. script 先校验 tag 与 `--version` 一致，例如 `v0.1.0` 对应 `0.1.0`
3. script 通过 `gh release view <tag> --repo <owner/repo>` 校验该 tag 对应 release 尚不存在，并且不依赖隐式 tag 创建
4. script 完成与 dry-run 相同的 preparation
5. script 调用 `gh release create <tag> <artifact> --repo <owner/repo> --verify-tag --notes-file <...> --title <...>`
6. 成功时返回 `prepared: true`、`published: true`
7. 若 `gh` 返回非零，则返回失败 payload，保留所有本地产物便于排障

## Error Handling

### Argument errors

以下情况直接失败，不执行 build：

- 缺少 `--version`
- `--version` 为空或包含路径分隔符/空白异常值
- `--execute` 时缺少 `--github-repo`
- `--execute` 时缺少 `--tag`
- `--github-repo` 不符合 `owner/repo` 形态
- `--tag` 与 `--version` 不匹配，例如 `v0.1.0` 必须对应 `0.1.0`

### Build/eval failures

若 local build 返回 `success: false` 或 eval 有失败：

- publication workflow 直接失败
- 不调用 `gh`
- 返回 build payload 中的 eval 摘要

### External publish failures

若 tag 不存在、release 已存在，或 `gh release create` 失败：

- 返回 `published: false`
- 保留 versioned artifact、checksum、manifest、notes
- 在 JSON / text 输出中包含 `gh` stderr 摘要
- 不允许通过隐式 tag 创建来“补救”发布流程

## Testing Strategy

### Unit / integration tests

新增测试覆盖：

1. Python dry-run JSON payload
2. Node wrapper dry-run JSON payload
3. 生成的 versioned artifact / checksum / manifest / notes 文件存在
4. dry-run 不调用 `gh`
5. `--execute` 先校验 tag/release 前置条件，再调用带 `--verify-tag` 的正确 `gh release create` 命令
6. build failure 时 publication 失败且不调用 `gh`
7. 参数缺失或 `tag/version` 不匹配时返回 argument-error contract
8. publication 只消费既有 local zip，不回改 `build_release.py` 的 local artifact naming 与 payload contract

### Verification

最终验证需要包括：

- installer tests
- core tests
- routing/skills evals
- local build release tests
- new publication release tests
- `verify-change`
- `verify-quality`

## Documentation Impact

需要同步：

- `README.md`
- `DESIGN.md`
- `docs/plans/2026-03-19-plugin-plan.md`

文档口径应明确：

- local-only build baseline 仍然存在
- 新增的是 GitHub release artifact-first publication workflow
- 默认 dry-run
- 只有显式 `--execute` 才尝试外部 publish
- 不宣称 PyPI / npm / marketplace / registry 发布能力

## Acceptance Criteria

- 新增 publication 脚本与 Node wrapper
- dry-run 可生成 versioned publication bundle
- execute 模式会构造并调用 `gh release create`
- publication payload 可稳定表达 prepared / published 状态
- 现有 local build contract 不破坏
- 测试与文档全部同步
