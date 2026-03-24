# Publication Workflow Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a verified GitHub artifact-first publication workflow on top of the existing local-only release baseline without changing the current local build contract or claiming PyPI/npm/registry publication.

**Architecture:** Keep `scripts/release/build_release.py` as the stable local artifact builder and add a separate publication orchestrator that consumes its output, stages versioned publication assets, and optionally executes `gh release create` only in explicit `--execute` mode. The Python script owns validation, checksum/manifest/release-notes generation, and `gh` invocation logic; the Node entrypoint remains a thin wrapper that delegates to Python.

**Tech Stack:** Python stdlib (`argparse`, `hashlib`, `json`, `pathlib`, `shutil`, `subprocess`, `tempfile`, `unittest`), Node.js (`child_process`, `path`, `process`), GitHub CLI (`gh`)

---

## File map

**Create**
- `scripts/release/publish_release.py`
- `scripts/release/publish_release.mjs`
- `packages/installer/tests/test_publish_release.py`

**Modify**
- `README.md`
- `DESIGN.md`
- `docs/plans/2026-03-19-plugin-plan.md`

**Keep unchanged by design**
- `scripts/release/build_release.py`
- `scripts/release/build_release.mjs`
- `packages/installer/tests/test_release_scripts.py`

## Chunk 1: Publication script contract

### Task 1: Add dry-run publication payload generation

**Files:**
- Create: `packages/installer/tests/test_publish_release.py`
- Create: `scripts/release/publish_release.py`

- [ ] **Step 1: Write the failing test**

```python
class PublishReleaseDryRunTests(unittest.TestCase):
    def test_python_publish_release_dry_run_emits_prepared_payload(self):
        result = subprocess.run(
            [sys.executable, str(script_path), "--version", "0.1.0", "--json"],
            capture_output=True,
            text=True,
        )

        self.assertEqual(result.returncode, 0, msg=result.stderr)
        payload = json.loads(result.stdout)
        self.assertTrue(payload["success"])
        self.assertTrue(payload["prepared"])
        self.assertFalse(payload["published"])
        self.assertEqual(payload["version"], "0.1.0")
        self.assertEqual(payload["tag"], "v0.1.0")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_publish_release.py" -v`
Expected: FAIL because `scripts/release/publish_release.py` does not exist yet.

- [ ] **Step 3: Write minimal implementation**

Implement a Python publication script that:

```python
def _default_tag(version: str) -> str:
    return f"v{version}"


def _dist_publication_root(repo_root: Path) -> Path:
    return repo_root / "dist" / "publication"


def _artifact_name(version: str) -> str:
    return f"editpyskills-v{version}.zip"
```

Add argument parsing for `--version`, `--github-repo`, `--tag`, `--execute`, and `--json`. In dry-run mode, call the existing local build flow, copy the resulting local zip into `dist/publication/` with the versioned name, and emit a JSON payload with:

```python
{
    "success": True,
    "prepared": True,
    "published": False,
    "version": "0.1.0",
    "tag": "v0.1.0",
    "artifact_path": ".../dist/publication/editpyskills-v0.1.0.zip",
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_publish_release.py" -v`
Expected: PASS for the new dry-run payload test.

- [ ] **Step 5: Checkpoint**

Re-read `scripts/release/publish_release.py` and confirm it consumes the existing local build output instead of changing `scripts/release/build_release.py` semantics.

### Task 2: Add publication assets and manifest fields

**Files:**
- Modify: `packages/installer/tests/test_publish_release.py`
- Modify: `scripts/release/publish_release.py`

- [ ] **Step 1: Write the failing tests**

```python
def test_dry_run_writes_checksum_manifest_and_release_notes(self):
    payload = self._run_python_publish_release("--version", "0.1.0")
    self.assertTrue(Path(payload["artifact_path"]).exists())
    self.assertTrue(Path(payload["checksum_path"]).exists())
    self.assertTrue(Path(payload["manifest_path"]).exists())
    self.assertTrue(Path(payload["release_notes_path"]).exists())
    self.assertIn("gh release create", payload["gh_command"])


def test_manifest_preserves_eval_summary_from_local_build(self):
    payload = self._run_python_publish_release("--version", "0.1.0")
    self.assertEqual(payload["evals"]["routing"]["failed"], 0)
    self.assertEqual(payload["evals"]["skills"]["failed"], 0)


def test_dry_run_never_invokes_gh_even_with_repo_and_tag(self):
    with patch.object(module.subprocess, "run") as mock_run:
        payload = module.publish_release(["--version", "0.1.0", "--github-repo", "owner/repo", "--tag", "v0.1.0"])
    self.assertTrue(payload["prepared"])
    self.assertFalse(payload["published"])
    self.assertFalse(any(call.args and call.args[0][:2] == ["gh", "release"] for call in mock_run.call_args_list))
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_publish_release.py" -v`
Expected: FAIL because the new payload fields and files are missing.

- [ ] **Step 3: Write minimal implementation**

Extend the publication script with helpers like:

```python
def _sha256_for_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _release_notes(version: str, evals: dict[str, object]) -> str:
    return (
        f"## Summary\n- Release editpyskills v{version}\n\n"
        f"## Verification\n- routing eval: {evals['routing']['passed']}/{evals['routing']['total']} passed\n"
        f"- skills eval: {evals['skills']['passed']}/{evals['skills']['total']} passed\n"
    )
```

Write:
- `<artifact>.sha256`
- `<artifact-stem>-manifest.json`
- `<artifact-stem>-release-notes.md`

Where `<artifact-stem>` is `editpyskills-v<version>` and `<artifact>` is `<artifact-stem>.zip`.

Return a complete payload:

```python
{
    "success": True,
    "prepared": True,
    "published": False,
    "version": version,
    "tag": tag,
    "artifact_path": str(artifact_path),
    "checksum_path": str(checksum_path),
    "manifest_path": str(manifest_path),
    "release_notes_path": str(release_notes_path),
    "evals": build_payload["evals"],
    "gh_command": "gh release create ... --verify-tag ...",
}
```

- [ ] **Step 4: Run tests to verify they pass**

Run the same command from Step 2.
Expected: PASS for the checksum/manifest/release-notes tests.

- [ ] **Step 5: Checkpoint**

Confirm the payload still reports `published: false` in dry-run mode and does not mutate the existing local build payload contract.

## Chunk 2: Execute-mode behavior and wrapper parity

### Task 3: Add argument validation and safe execute preconditions

**Files:**
- Modify: `packages/installer/tests/test_publish_release.py`
- Modify: `scripts/release/publish_release.py`

- [ ] **Step 1: Write the failing tests**

```python
def test_execute_requires_github_repo_and_tag(self):
    result = subprocess.run(
        [sys.executable, str(script_path), "--version", "0.1.0", "--execute", "--json"],
        capture_output=True,
        text=True,
    )
    self.assertEqual(result.returncode, 2)
    payload = json.loads(result.stdout)
    self.assertEqual(payload["kind"], "argument-error")


def test_tag_must_match_version(self):
    result = subprocess.run(
        [sys.executable, str(script_path), "--version", "0.1.0", "--tag", "v0.2.0", "--execute", "--github-repo", "owner/repo", "--json"],
        capture_output=True,
        text=True,
    )
    self.assertEqual(result.returncode, 2)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_publish_release.py" -v`
Expected: FAIL because execute-mode validation is not implemented yet.

- [ ] **Step 3: Write minimal implementation**

Add validation logic:

```python
def _validate_execute_args(args: argparse.Namespace) -> None:
    if args.execute and not args.github_repo:
        raise CliArgumentError("--execute requires --github-repo")
    if args.execute and not args.tag:
        raise CliArgumentError("--execute requires --tag")
    if args.tag and args.tag != f"v{args.version}":
        raise CliArgumentError("--tag must match --version")
```

Before calling `gh release create`, check:
- `gh release view <tag> --repo <owner/repo>` must fail with “release not found” semantics
- do not allow implicit tag creation
- always pass `--verify-tag` to `gh release create`

- [ ] **Step 4: Run tests to verify they pass**

Run the same command from Step 2.
Expected: PASS for execute validation tests.

- [ ] **Step 5: Checkpoint**

Re-read the execute path and confirm it never publishes without explicit `--execute --github-repo --tag` and never relies on implicit tag creation.

### Task 4: Add Node wrapper parity

**Files:**
- Modify: `packages/installer/tests/test_publish_release.py`
- Create: `scripts/release/publish_release.mjs`

- [ ] **Step 1: Write the failing test**

```python
def test_node_publish_release_wrapper_matches_python_dry_run_contract(self):
    result = subprocess.run(
        ["node", str(node_script_path), "--version", "0.1.0", "--json"],
        capture_output=True,
        text=True,
    )
    self.assertEqual(result.returncode, 0, msg=result.stderr)
    payload = json.loads(result.stdout)
    self.assertTrue(payload["prepared"])
    self.assertFalse(payload["published"])
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_publish_release.py" -v`
Expected: FAIL because `scripts/release/publish_release.mjs` does not exist yet.

- [ ] **Step 3: Write minimal implementation**

Create a Node wrapper matching the existing pattern:

```javascript
#!/usr/bin/env node
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";

const repoRoot = resolve(dirname(fileURLToPath(import.meta.url)), "..", "..");
const pythonWrapper = resolve(repoRoot, "scripts", "release", "publish_release.py");
const child = spawn("python", [pythonWrapper, ...process.argv.slice(2)], { stdio: "inherit" });
```

Preserve exit code and signal forwarding exactly like `scripts/release/build_release.mjs`.

- [ ] **Step 4: Run test to verify it passes**

Run the same command from Step 2.
Expected: PASS for the Node wrapper parity test.

- [ ] **Step 5: Checkpoint**

Compare `scripts/release/publish_release.mjs` with `scripts/release/build_release.mjs` and confirm it stays a thin wrapper.

## Chunk 3: Failure handling, docs, and verification

### Task 5: Cover build failures and `gh` failures

**Files:**
- Modify: `packages/installer/tests/test_publish_release.py`
- Modify: `scripts/release/publish_release.py`

- [ ] **Step 1: Write the failing tests**

```python
def test_build_failure_blocks_publication_and_skips_gh(self):
    with patch.object(module, "_build_local_release", return_value={"success": False, "evals": {...}}):
        payload = module.publish_release(["--version", "0.1.0"])
        self.assertFalse(payload["success"])
        self.assertFalse(payload["published"])


def test_eval_failures_block_publication_and_skip_gh(self):
    failing_build = {
        "success": True,
        "evals": {
            "routing": {"failed": 1, "passed": 0, "total": 1, "cases": []},
            "skills": {"failed": 0, "passed": 1, "total": 1, "cases": []},
        },
    }
    with patch.object(module, "_build_local_release", return_value=failing_build):
        with patch.object(module.subprocess, "run") as mock_run:
            payload = module.publish_release(["--version", "0.1.0"])
    self.assertFalse(payload["success"])
    self.assertFalse(payload["published"])
    self.assertEqual(mock_run.call_count, 0)


def test_gh_failure_preserves_prepared_assets(self):
    with patch.object(module.subprocess, "run", side_effect=[release_view_missing, gh_create_failure]):
        payload = module.publish_release(["--version", "0.1.0", "--tag", "v0.1.0", "--github-repo", "owner/repo", "--execute"])
        self.assertTrue(payload["prepared"])
        self.assertFalse(payload["published"])
        self.assertTrue(Path(payload["artifact_path"]).exists())
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_publish_release.py" -v`
Expected: FAIL because failure branches are not implemented yet.

- [ ] **Step 3: Write minimal implementation**

Add explicit failure handling so that:
- local build failures short-circuit publication
- `gh release view` / `gh release create` failures return structured JSON/text payloads
- prepared files remain on disk for debugging
- `published` remains `false` whenever any external step fails

- [ ] **Step 4: Run tests to verify they pass**

Run the same command from Step 2.
Expected: PASS for the failure-path tests.

- [ ] **Step 5: Checkpoint**

Re-read the failure payloads and confirm they report actual build/`gh` failure causes without overclaiming publication success.

### Task 6: Sync docs and run full verification

**Files:**
- Modify: `README.md`
- Modify: `DESIGN.md`
- Modify: `docs/plans/2026-03-19-plugin-plan.md`
- Test: `packages/installer/tests/test_publish_release.py`
- Test: `packages/installer/tests/test_release_scripts.py`

- [ ] **Step 1: Write the failing documentation-alignment tests or assertions**

Use the existing release tests as the executable contract and add doc-facing assertions in `test_publish_release.py` for the new payload semantics:

```python
def test_execute_payload_can_report_published_true_only_after_gh_success(self):
    ...
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m unittest discover -s "packages/installer/tests" -p "test_publish_release.py" -v`
Expected: FAIL until docs-facing payload semantics are finalized in code.

- [ ] **Step 3: Write minimal implementation**

Update docs to state exact verified facts:
- `build_release.py` / `.mjs` remain local-only build scripts
- `publish_release.py` / `.mjs` add GitHub artifact-first publication workflow
- default mode is dry-run preparation
- only explicit `--execute` attempts external publish
- no PyPI, npm, registry, or marketplace claim is introduced

- [ ] **Step 4: Run full verification**

Run:
`PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_*.py" -v && PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_*.py" -v && python "scripts/release/run_evals.py" --suite routing --json && python "scripts/release/run_evals.py" --suite skills --json && python "scripts/release/build_release.py" --json && node "scripts/release/build_release.mjs" --json && python "scripts/release/publish_release.py" --version 0.1.0 --json && node "scripts/release/publish_release.mjs" --version 0.1.0 --json`
Expected: all commands pass; existing local-only release tests still pass; new publication dry-run commands pass.

- [ ] **Step 5: Run repository verification gates**

Run: `node ~/.claude/skills/run_skill.js verify-change && node ~/.claude/skills/run_skill.js verify-quality`
Expected: no blocking findings.

- [ ] **Step 6: Final checkpoint**

Re-read `README.md`, `DESIGN.md`, `docs/plans/2026-03-19-plugin-plan.md`, `scripts/release/build_release.py`, and `scripts/release/publish_release.py`. Confirm the docs now distinguish local build from publication workflow and do not claim PyPI/npm/registry publication.

## Final verification

- `PYTHONPATH="packages/installer/src" python -m unittest discover -s "packages/installer/tests" -p "test_*.py" -v`
- `PYTHONPATH="packages/core/src" python -m unittest discover -s "packages/core/tests" -p "test_*.py" -v`
- `python "scripts/release/run_evals.py" --suite routing --json`
- `python "scripts/release/run_evals.py" --suite skills --json`
- `python "scripts/release/build_release.py" --json`
- `node "scripts/release/build_release.mjs" --json`
- `python "scripts/release/publish_release.py" --version 0.1.0 --json`
- `node "scripts/release/publish_release.mjs" --version 0.1.0 --json`
- `node ~/.claude/skills/run_skill.js verify-change`
- `node ~/.claude/skills/run_skill.js verify-quality`

## Execution notes

- Use `@superpowers:test-driven-development` for Tasks 1-6.
- Use `@python-safe-editing` if any existing `.py` file edit becomes brittle.
- Use `@superpowers:requesting-code-review` after Task 4 and after Task 6.
- Use `@superpowers:verification-before-completion` before claiming the publication workflow is complete.
- Do not modify `scripts/release/build_release.py` or its current `local_only` / `published` contract unless a failing test proves it is required.
- Do not add PyPI, npm, registry, marketplace, or native package publication steps in this plan.
