# Plugin Terminology Unification Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rename the canonical plugin plan path and align active docs plus user-visible path tokens to plugin-first terminology without changing package/module identifiers or legitimate OS platform-support wording.

**Architecture:** Treat this as a documentation and path-token migration, not an architecture change. Do one canonical file rename, update all active references that still point at the old path, verify that user-visible JSON/TXT surfaces do not leak old product-positioning terms, and enforce grep-based gates that preserve legal `平台支持` / `三平台` semantics.

**Tech Stack:** Markdown docs, repo text assets (`.md`, `.txt`, `.json`), Claude Code search/edit tools, Bash for the single file rename, verification skills `@verify-change`, `@verify-quality`, `@verify-security`

---

## File map

**Rename**
- `docs/plans/2026-03-19-platform-plan.md` → `docs/plans/2026-03-19-plugin-plan.md`

**Modify**
- `README.md`
- `DESIGN.md`
- `CLAUDE.md`
- `docs/plans/2026-03-19-plugin-plan.md`
- `docs/superpowers/specs/2026-03-19-core-helper-baseline-design.md`
- `docs/superpowers/specs/2026-03-21-publication-workflow-design.md`
- `docs/superpowers/plans/2026-03-19-installer-and-packaging.md`
- `docs/superpowers/plans/2026-03-20-claude-code-host-global-verification-and-rollout-gating.md`
- `docs/superpowers/plans/2026-03-20-claude-code-verified-host-wiring.md`
- `docs/superpowers/plans/2026-03-20-project-completion-plan.md`
- `docs/superpowers/plans/2026-03-20-opencode-host-verification-plan.md`
- `docs/superpowers/plans/2026-03-21-opencode-plugin-first-rebuild-plan.md`
- `docs/superpowers/plans/2026-03-21-publication-workflow.md`

**Review-only / conditional modify if user-visible leftovers are found**
- `docs/compatibility/claude-code.md`
- `docs/compatibility/opencode.md`
- `packages/plugin/claude-code/manifest.json`
- `packages/plugin/claude-code/templates/README.txt`
- `packages/plugin/opencode/manifest.json`
- `packages/plugin/opencode/templates/README.txt`
- `packages/installer/src/editpyskills_installer/cli.py`
- `packages/installer/src/editpyskills_installer/doctor.py`
- `packages/installer/src/editpyskills_installer/install_flow.py`
- `packages/installer/src/editpyskills_installer/uninstall_flow.py`
- `scripts/install/install.py`
- `scripts/install/install.mjs`
- `scripts/uninstall/uninstall.py`
- `scripts/uninstall/uninstall.mjs`
- `scripts/doctor/doctor.py`
- `scripts/doctor/doctor.mjs`
- `scripts/release/build_release.py`
- `scripts/release/build_release.mjs`
- `scripts/release/publish_release.py`
- `scripts/release/publish_release.mjs`

**Keep unchanged by design**
- `docs/superpowers/specs/2026-03-24-plugin-terminology-unification-design.md`
- `packages/core/**`
- `packages/plugin/**/runtime/**`

## Chunk 1: Canonical rename and top-level docs

### Task 1: Rename the canonical plugin plan file

**Files:**
- Rename: `docs/plans/2026-03-19-platform-plan.md` → `docs/plans/2026-03-19-plugin-plan.md`
- Verify: `README.md`, `DESIGN.md`, `CLAUDE.md`, `docs/plans/**/*.md`, `docs/compatibility/**/*.md`, `docs/superpowers/**/*.md`

- [ ] **Step 1: Capture the failing baseline**

Run:

```bash
rg -n "2026-03-19-platform-plan\.md" README.md DESIGN.md CLAUDE.md docs/plans docs/compatibility docs/superpowers
```

Expected: hits in `README.md`, `DESIGN.md`, `CLAUDE.md`, `docs/plans/2026-03-19-platform-plan.md`, and multiple historical plans/specs.

- [ ] **Step 2: Rename the canonical file**

Run:

```bash
mv "docs/plans/2026-03-19-platform-plan.md" "docs/plans/2026-03-19-plugin-plan.md"
```

Expected: `docs/plans/2026-03-19-plugin-plan.md` exists and the old path no longer exists as a filesystem entry.

- [ ] **Step 3: Verify the renamed file preserved the content anchor**

Run:

```bash
rg -n "^# editpyskills plugin plan$" docs/plans/2026-03-19-plugin-plan.md
```

Expected: 1 hit at the top of the renamed file.

- [ ] **Step 4: Re-run the old-path search**

Run:

```bash
rg -n "2026-03-19-platform-plan\.md" README.md DESIGN.md CLAUDE.md docs/plans docs/compatibility docs/superpowers
```

Expected: the old path still appears as references to update, but not as an existing file under `docs/plans/`.

- [ ] **Step 5: Commit checkpoint (conditional)**

Run:

```bash
git rev-parse --is-inside-work-tree
```

Expected:
- If output is `true`, run:

```bash
git add "docs/plans/2026-03-19-plugin-plan.md"
git commit -m "docs: rename canonical plugin plan"
```

- If the command fails because the current environment is not a git repo, record the boundary and continue.

### Task 2: Update top-level docs and the renamed plan's self-reference

**Files:**
- Modify: `README.md:39`, `README.md:158`
- Modify: `DESIGN.md:151`, `DESIGN.md:190`, `DESIGN.md:198`, `DESIGN.md:214`
- Modify: `CLAUDE.md:44`
- Modify: `docs/plans/2026-03-19-plugin-plan.md:46`

- [ ] **Step 1: Capture the top-level failing baseline**

Run:

```bash
rg -n "2026-03-19-platform-plan\.md" README.md DESIGN.md CLAUDE.md docs/plans/2026-03-19-plugin-plan.md
```

Expected: hits in the README directory tree + main plan link, DESIGN cross-links/impact scopes, CLAUDE read-first list, and the renamed plan's internal directory tree.

- [ ] **Step 2: Replace the exact path token in the top-level docs**

Apply this exact replacement wherever it appears in the files above:

```text
Old: docs/plans/2026-03-19-platform-plan.md
New: docs/plans/2026-03-19-plugin-plan.md
```

Make sure these contexts are updated in the same pass:
- README repository tree entry
- README main plan link
- DESIGN main plan link
- DESIGN historical `影响范围` entries
- CLAUDE `Read first in a new session` entry
- The renamed plan's own repository tree entry

- [ ] **Step 3: Verify the top-level docs now point at the new canonical path**

Run:

```bash
rg -n "2026-03-19-plugin-plan\.md" README.md DESIGN.md CLAUDE.md docs/plans/2026-03-19-plugin-plan.md
```

Expected: hits in every top-level entry updated in Step 2.

- [ ] **Step 4: Verify legal platform-support wording remains unchanged**

Run:

```bash
rg -n "平台支持|三平台|Windows \+ macOS \+ Linux" README.md DESIGN.md
```

Expected:
- `README.md` still contains `平台支持`
- `DESIGN.md` still contains `三平台`
- No product-positioning text was accidentally rewritten into incorrect support wording

- [ ] **Step 5: Commit checkpoint (conditional)**

Run:

```bash
git rev-parse --is-inside-work-tree
```

Expected:
- If output is `true`, run:

```bash
git add README.md DESIGN.md CLAUDE.md docs/plans/2026-03-19-plugin-plan.md
git commit -m "docs: update top-level plugin plan references"
```

- If the command fails because the current environment is not a git repo, record the boundary and continue.

## Chunk 2: Historical reference sweep and verification

### Task 3: Update historical plans and specs that still carry the old path token

**Files:**
- Modify: `docs/superpowers/specs/2026-03-19-core-helper-baseline-design.md:61`
- Modify: `docs/superpowers/specs/2026-03-21-publication-workflow-design.md:257`
- Modify: `docs/superpowers/plans/2026-03-19-installer-and-packaging.md:48`, `docs/superpowers/plans/2026-03-19-installer-and-packaging.md:606`, `docs/superpowers/plans/2026-03-19-installer-and-packaging.md:636`
- Modify: `docs/superpowers/plans/2026-03-20-claude-code-host-global-verification-and-rollout-gating.md:29`, `docs/superpowers/plans/2026-03-20-claude-code-host-global-verification-and-rollout-gating.md:264`, `docs/superpowers/plans/2026-03-20-claude-code-host-global-verification-and-rollout-gating.md:346`, `docs/superpowers/plans/2026-03-20-claude-code-host-global-verification-and-rollout-gating.md:356`
- Modify: `docs/superpowers/plans/2026-03-20-claude-code-verified-host-wiring.md:47`, `docs/superpowers/plans/2026-03-20-claude-code-verified-host-wiring.md:407`, `docs/superpowers/plans/2026-03-20-claude-code-verified-host-wiring.md:451`
- Modify: `docs/superpowers/plans/2026-03-20-project-completion-plan.md:50`, `docs/superpowers/plans/2026-03-20-project-completion-plan.md:269`
- Modify: `docs/superpowers/plans/2026-03-20-opencode-host-verification-plan.md:77`, `docs/superpowers/plans/2026-03-20-opencode-host-verification-plan.md:963`, `docs/superpowers/plans/2026-03-20-opencode-host-verification-plan.md:983`, `docs/superpowers/plans/2026-03-20-opencode-host-verification-plan.md:1023`, `docs/superpowers/plans/2026-03-20-opencode-host-verification-plan.md:1086`, `docs/superpowers/plans/2026-03-20-opencode-host-verification-plan.md:1117`
- Modify: `docs/superpowers/plans/2026-03-21-opencode-plugin-first-rebuild-plan.md:49`, `docs/superpowers/plans/2026-03-21-opencode-plugin-first-rebuild-plan.md:497`, `docs/superpowers/plans/2026-03-21-opencode-plugin-first-rebuild-plan.md:547`
- Modify: `docs/superpowers/plans/2026-03-21-publication-workflow.md:23`, `docs/superpowers/plans/2026-03-21-publication-workflow.md:379`, `docs/superpowers/plans/2026-03-21-publication-workflow.md:419`

- [ ] **Step 1: Capture the historical-doc baseline**

Run:

```bash
rg -n "2026-03-19-platform-plan\.md" docs/superpowers/specs docs/superpowers/plans
```

Expected: hits across the exact files listed above, including plain links, `Modify:` lists, `git add` examples, `Re-read` instructions, and JSON example keys in the OpenCode verification plan.

- [ ] **Step 2: Replace the exact path token everywhere it appears in the listed historical docs**

Apply this exact replacement in every file listed above:

```text
Old: docs/plans/2026-03-19-platform-plan.md
New: docs/plans/2026-03-19-plugin-plan.md
```

Do not rewrite surrounding historical context. Only update the path token so that copied commands, checklists, JSON examples, and links remain correct.

- [ ] **Step 3: Verify the historical docs now point at the new canonical path**

Run:

```bash
rg -n "2026-03-19-plugin-plan\.md" docs/superpowers/specs docs/superpowers/plans
```

Expected: hits in the same historical-doc families updated in Step 2.

- [ ] **Step 4: Verify no active historical doc still carries the old path token**

Run:

```bash
rg -n "2026-03-19-platform-plan\.md" docs/superpowers/specs docs/superpowers/plans
```

Expected: 0 hits, except this implementation plan file itself if it is included in the search path.

- [ ] **Step 5: Commit checkpoint (conditional)**

Run:

```bash
git rev-parse --is-inside-work-tree
```

Expected:
- If output is `true`, run:

```bash
git add docs/superpowers/specs/2026-03-19-core-helper-baseline-design.md docs/superpowers/specs/2026-03-21-publication-workflow-design.md docs/superpowers/plans/2026-03-19-installer-and-packaging.md docs/superpowers/plans/2026-03-20-claude-code-host-global-verification-and-rollout-gating.md docs/superpowers/plans/2026-03-20-claude-code-verified-host-wiring.md docs/superpowers/plans/2026-03-20-project-completion-plan.md docs/superpowers/plans/2026-03-20-opencode-host-verification-plan.md docs/superpowers/plans/2026-03-21-opencode-plugin-first-rebuild-plan.md docs/superpowers/plans/2026-03-21-publication-workflow.md
git commit -m "docs: align historical plugin plan references"
```

- If the command fails because the current environment is not a git repo, record the boundary and continue.

### Task 4: Review user-visible TXT/JSON surfaces and conditional output strings without touching identifiers

**Files:**
- Review: `docs/compatibility/claude-code.md`
- Review: `docs/compatibility/opencode.md`
- Review: `packages/plugin/claude-code/manifest.json`
- Review: `packages/plugin/claude-code/templates/README.txt`
- Review: `packages/plugin/opencode/manifest.json`
- Review: `packages/plugin/opencode/templates/README.txt`
- Review: `packages/installer/src/editpyskills_installer/cli.py`
- Review: `packages/installer/src/editpyskills_installer/doctor.py`
- Review: `packages/installer/src/editpyskills_installer/install_flow.py`
- Review: `packages/installer/src/editpyskills_installer/uninstall_flow.py`
- Review: `scripts/install/install.py`
- Review: `scripts/install/install.mjs`
- Review: `scripts/uninstall/uninstall.py`
- Review: `scripts/uninstall/uninstall.mjs`
- Review: `scripts/doctor/doctor.py`
- Review: `scripts/doctor/doctor.mjs`
- Review: `scripts/release/build_release.py`
- Review: `scripts/release/build_release.mjs`
- Review: `scripts/release/publish_release.py`
- Review: `scripts/release/publish_release.mjs`

- [ ] **Step 1: Search the review-only surfaces for old path tokens or product-positioning leftovers**

Run:

```bash
rg -n "2026-03-19-platform-plan\.md|\bplatform\b|平台" docs/compatibility packages/plugin packages/installer/src/editpyskills_installer scripts
```

Expected: either 0 hits or only legitimate host/plugin/platform-support wording that does not describe `editpyskills` as a platform.

- [ ] **Step 2: Apply the hard boundary if any match appears**

If the search finds a real leftover, only update:
- user-visible strings
- manifest `name` / `description` / README guidance text
- README/template text
- CLI / installer / doctor / release output text
- path tokens

Do **not** rename:
- package/module identifiers
- import paths
- JSON schema keys that are part of stable schema/API contracts
- class/function/constant names
- test identifiers

- [ ] **Step 3: Verify no identifier/API/import rename is required**

Run:

```bash
rg -n "2026-03-19-platform-plan\.md|\bplatform\b|平台" packages/core packages/installer scripts
```

Expected:
- 0 hits in implementation code, or only user-visible output strings that can be safely edited in place
- If any hit would require an identifier/API/import rename instead of a user-visible string edit, stop and re-scope rather than extending the migration

### Task 5: Run the final grep gates and quality/security checks

**Files:**
- Verify: `README.md`
- Verify: `DESIGN.md`
- Verify: `CLAUDE.md`
- Verify: `docs/plans/**/*.md`
- Verify: `docs/compatibility/**/*.md`
- Verify: `docs/superpowers/**/*.md`

- [ ] **Step 1: Run the old-path grep gate**

Run:

```bash
rg -n "2026-03-19-platform-plan\.md" README.md DESIGN.md CLAUDE.md docs/plans docs/compatibility docs/superpowers
```

Expected: 0 hits outside the migration-authoring documents that intentionally describe the rename target:
- `docs/superpowers/specs/2026-03-24-plugin-terminology-unification-design.md`
- `docs/superpowers/plans/2026-03-24-plugin-terminology-unification.md`

- [ ] **Step 2: Run the product-positioning grep gate**

Run:

```bash
rg -n "\bplatform\b|平台" README.md DESIGN.md CLAUDE.md docs/plans docs/compatibility docs/superpowers
```

Expected:
- Remaining hits are only legitimate OS/support wording such as `平台支持`, `三平台`, or `multi-platform`
- The two migration-authoring documents above may also mention `platform` because they describe the migration itself
- No active product-positioning text outside those exceptions still describes `editpyskills` as a platform

- [ ] **Step 3: Run @verify-change**

Run:

```bash
node ~/.claude/skills/run_skill.js verify-change
```

Expected: either a normal change report, or the known environment boundary `当前目录不是 git 仓库，无法分析变更`. If the boundary appears, report it as a tool limitation rather than an implementation failure.

- [ ] **Step 4: Run @verify-quality**

Run:

```bash
node ~/.claude/skills/run_skill.js verify-quality
```

Expected: no new warnings attributable to this doc/path-token migration.

- [ ] **Step 5: Run @verify-security**

Run:

```bash
node ~/.claude/skills/run_skill.js verify-security
```

Expected: no security findings introduced by these doc/user-visible string changes.

- [ ] **Step 6: Final commit checkpoint (conditional)**

Run:

```bash
git rev-parse --is-inside-work-tree
```

Expected:
- If output is `true`, run:

```bash
git add README.md DESIGN.md CLAUDE.md docs/plans/2026-03-19-plugin-plan.md docs/compatibility/claude-code.md docs/compatibility/opencode.md docs/superpowers/specs/2026-03-19-core-helper-baseline-design.md docs/superpowers/specs/2026-03-21-publication-workflow-design.md docs/superpowers/plans/2026-03-19-installer-and-packaging.md docs/superpowers/plans/2026-03-20-claude-code-host-global-verification-and-rollout-gating.md docs/superpowers/plans/2026-03-20-claude-code-verified-host-wiring.md docs/superpowers/plans/2026-03-20-project-completion-plan.md docs/superpowers/plans/2026-03-20-opencode-host-verification-plan.md docs/superpowers/plans/2026-03-21-opencode-plugin-first-rebuild-plan.md docs/superpowers/plans/2026-03-21-publication-workflow.md
git commit -m "docs: unify plugin terminology references"
```

- If the command fails because the current environment is not a git repo, record the boundary and finish the verification report without a commit.
