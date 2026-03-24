from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import shlex
import shutil
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


class PublicationStagingError(RuntimeError):
    def __init__(self, message: str, build_payload: dict[str, object]) -> None:
        super().__init__(message)
        self.build_payload = build_payload


def _default_tag(version: str) -> str:
    return f"v{version}"


def _dist_publication_root(repo_root: Path) -> Path:
    return repo_root / "dist" / "publication"


def _artifact_stem(version: str) -> str:
    return f"editpyskills-v{version}"


def _artifact_name(version: str) -> str:
    return f"{_artifact_stem(version)}.zip"


def _sha256_for_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _release_notes(version: str, evals: dict[str, object]) -> str:
    routing = evals.get("routing", {}) if isinstance(evals, dict) else {}
    skills = evals.get("skills", {}) if isinstance(evals, dict) else {}
    return (
        f"## Summary\n- Release editpyskills v{version}\n\n"
        f"## Verification\n"
        f"- routing eval: {routing.get('passed', 0)}/{routing.get('total', 0)} passed\n"
        f"- skills eval: {skills.get('passed', 0)}/{skills.get('total', 0)} passed\n"
    )


def _shell_join(argv: list[str]) -> str:
    return shlex.join(argv)


def _gh_release_create_command(
    tag: str,
    artifact_path: str,
    github_repo: str | None,
    release_notes_path: str | None = None,
    title: str | None = None,
) -> str:
    argv = [
        "gh",
        "release",
        "create",
        tag,
        artifact_path,
        "--repo",
        github_repo or "<repo>",
        "--verify-tag",
    ]
    if release_notes_path is not None:
        argv.extend(["--notes-file", release_notes_path])
    if title is not None:
        argv.extend(["--title", title])
    return _shell_join(argv)


def _argument_error(message: str) -> dict[str, str]:
    return {"kind": "argument-error", "message": message}


def _emit_error(message: str, json_output: bool) -> int:
    if json_output:
        print(json.dumps(_argument_error(message), ensure_ascii=False))
    else:
        print(message)
    return 2


def _count_eval_failures(evals: dict[str, object]) -> int:
    if not isinstance(evals, dict):
        return 0
    failures = 0
    for summary in evals.values():
        if isinstance(summary, dict):
            failures += int(summary.get("failed", 0) or 0)
    return failures



def _publish_error_payload(payload: dict[str, object], message: str) -> dict[str, object]:
    failure_payload = dict(payload)
    failure_payload["kind"] = "publish-error"
    failure_payload["message"] = message
    failure_payload["success"] = False
    failure_payload["published"] = False
    return failure_payload



def _extract_case_message(case: object) -> str | None:
    if isinstance(case, dict):
        for key in ("message", "error", "reason", "id"):
            value = case.get(key)
            if value:
                return str(value)
    if case:
        return str(case)
    return None



def _build_failure_message(build_payload: dict[str, object]) -> str:
    detail = build_payload.get("message") or build_payload.get("error")
    if detail:
        return f"local build failed: {detail}; publication skipped"
    return "local build failed; publication skipped"



def _staging_failure_message(detail: str) -> str:
    return f"publication staging failed: {detail}; publication skipped"



def _eval_failure_message(evals: dict[str, object]) -> str:
    details: list[str] = []
    if isinstance(evals, dict):
        for suite_name, summary in evals.items():
            if not isinstance(summary, dict):
                continue
            failed = int(summary.get("failed", 0) or 0)
            if failed <= 0:
                continue
            case_messages: list[str] = []
            for case in summary.get("cases", []) or []:
                case_message = _extract_case_message(case)
                if case_message:
                    case_messages.append(case_message)
            if case_messages:
                details.append(f"{suite_name}: {'; '.join(case_messages)}")
            else:
                details.append(f"{suite_name}: {failed} failures")
    if details:
        return f"evals failed; publication skipped ({' | '.join(details)})"
    total_failures = _count_eval_failures(evals)
    return f"evals failed ({total_failures} failures); publication skipped"



def _emit_publish_result(payload: dict[str, object], json_output: bool) -> int:
    if json_output:
        print(json.dumps(payload, ensure_ascii=False))
    else:
        prepared = "yes" if payload.get("prepared") else "no"
        published = "yes" if payload.get("published") else "no"
        print(
            f"prepared: {prepared}\n"
            f"artifact: {payload.get('artifact_path')}\n"
            f"published: {published}\n"
            f"message: {payload.get('message', '')}"
        )
    return 1


def _manifest_payload(payload: dict[str, object]) -> dict[str, object]:
    manifest = {
        "success": bool(payload.get("success")),
        "prepared": bool(payload.get("prepared")),
        "published": bool(payload.get("published")),
        "version": payload.get("version"),
        "tag": payload.get("tag"),
        "artifact_path": payload.get("artifact_path"),
        "checksum_path": payload.get("checksum_path"),
        "manifest_path": payload.get("manifest_path"),
        "release_notes_path": payload.get("release_notes_path"),
        "evals": payload.get("evals", {}),
        "gh_command": payload.get("gh_command"),
    }
    if "build_success" in payload:
        manifest["build_success"] = bool(payload.get("build_success"))
    if "kind" in payload:
        manifest["kind"] = payload.get("kind")
    if "message" in payload:
        manifest["message"] = payload.get("message")
    return manifest


def _write_manifest(payload: dict[str, object]) -> None:
    manifest_path = payload.get("manifest_path")
    if not manifest_path:
        return
    Path(str(manifest_path)).write_text(
        json.dumps(_manifest_payload(payload), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _emit_publish_failure(payload: dict[str, object], message: str, json_output: bool) -> int:
    failure_payload = _publish_error_payload(payload, message)
    _write_manifest(failure_payload)
    return _emit_publish_result(failure_payload, json_output)


def _validate_version(version: str) -> str | None:
    if not version or not version.strip():
        return "--version must not be blank"
    if any(character.isspace() for character in version):
        return "--version must not contain whitespace"
    if "/" in version or "\\" in version:
        return "--version must not contain path separators"
    return None


def _validate_github_repo(github_repo: str) -> str | None:
    if github_repo.count("/") != 1:
        return "--github-repo must be in owner/repo shape"
    owner, repo = github_repo.split("/", 1)
    if not owner or not repo:
        return "--github-repo must be in owner/repo shape"
    return None


def _validate_tag(version: str, tag: str) -> str | None:
    expected_tag = _default_tag(version)
    if tag != expected_tag:
        return f"--tag must equal {expected_tag} (got {tag})"
    return None


def _validate_args(version: str, github_repo: str | None, tag: str | None, execute: bool) -> str | None:
    version_error = _validate_version(version)
    if version_error is not None:
        return version_error
    if execute:
        missing = []
        if not github_repo:
            missing.append("--github-repo")
        if not tag:
            missing.append("--tag")
        if missing:
            return "--execute requires " + " and ".join(missing)
    if github_repo:
        repo_error = _validate_github_repo(github_repo)
        if repo_error is not None:
            return repo_error
    if tag:
        tag_error = _validate_tag(version, tag)
        if tag_error is not None:
            return tag_error
    return None


def _gh_release_view_command(tag: str, github_repo: str) -> list[str]:
    return ["gh", "release", "view", tag, "--repo", github_repo]


def _gh_release_create_args(tag: str, artifact_path: str, github_repo: str, release_notes_path: str, title: str) -> list[str]:
    return [
        "gh",
        "release",
        "create",
        tag,
        artifact_path,
        "--repo",
        github_repo,
        "--verify-tag",
        "--notes-file",
        release_notes_path,
        "--title",
        title,
    ]


def _release_title(version: str) -> str:
    return f"editpyskills v{version}"


def _release_view_is_not_found(result: subprocess.CompletedProcess[str]) -> bool:
    stderr = (result.stderr or "").lower()
    stdout = (result.stdout or "").lower()
    combined = f"{stdout}\n{stderr}"
    return result.returncode != 0 and (
        "release not found" in combined or "http 404" in combined or "404: not found" in combined
    )

def _load_build_release_module():
    script_path = REPO_ROOT / "scripts" / "release" / "build_release.py"
    spec = importlib.util.spec_from_file_location("build_release_for_publish", script_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to load build_release module from {script_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _prepare_publication_artifact(version: str, tag: str, github_repo: str | None) -> tuple[dict, Path]:
    build_release = _load_build_release_module()
    payload = build_release.build_release()
    source_artifact = Path(payload["artifact_path"])
    publication_root = _dist_publication_root(REPO_ROOT)
    publication_root.mkdir(parents=True, exist_ok=True)
    destination = publication_root / _artifact_name(version)

    try:
        shutil.copy2(source_artifact, destination)
        checksum_path = destination.with_name(f"{destination.name}.sha256")
        checksum_path.write_text(f"{_sha256_for_file(destination)}  {destination.name}\n", encoding="utf-8")
        manifest_path = destination.with_name(f"{_artifact_stem(version)}-manifest.json")
        release_notes_path = destination.with_name(f"{_artifact_stem(version)}-release-notes.md")
        evals = payload.get("evals", {})
        build_success = bool(payload.get("success"))
        eval_failures = _count_eval_failures(evals)
        success = build_success and eval_failures == 0
        prepared = success
        gh_command = _gh_release_create_command(
            tag,
            str(destination),
            github_repo,
            str(release_notes_path),
            _release_title(version),
        )
        release_notes_path.write_text(_release_notes(version, evals), encoding="utf-8")
    except OSError as exc:
        raise PublicationStagingError(_staging_failure_message(str(exc)), dict(payload)) from exc

    payload = dict(payload)
    payload["build_success"] = build_success
    payload["success"] = success
    payload["prepared"] = prepared
    payload["published"] = False
    payload["version"] = version
    payload["tag"] = tag
    payload["artifact_path"] = str(destination)
    payload["checksum_path"] = str(checksum_path)
    payload["manifest_path"] = str(manifest_path)
    payload["release_notes_path"] = str(release_notes_path)
    payload["evals"] = evals
    payload["gh_command"] = gh_command
    _write_manifest(payload)
    return payload, destination


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="publish_release.py")
    parser.add_argument("--version", required=True)
    parser.add_argument("--github-repo")
    parser.add_argument("--tag")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    validation_error = _validate_args(args.version, args.github_repo, args.tag, args.execute)
    if validation_error is not None:
        return _emit_error(validation_error, args.json)

    tag = args.tag or _default_tag(args.version)
    try:
        build_payload, artifact_path = _prepare_publication_artifact(args.version, tag, args.github_repo)
    except PublicationStagingError as exc:
        build_payload = dict(exc.build_payload)
        staged_artifact_path = _dist_publication_root(REPO_ROOT) / _artifact_name(args.version)
        payload = {
            "success": False,
            "prepared": False,
            "published": False,
            "version": args.version,
            "tag": tag,
            "artifact_path": str(staged_artifact_path),
            "checksum_path": None,
            "manifest_path": None,
            "release_notes_path": None,
            "evals": build_payload.get("evals", {}),
            "gh_command": _gh_release_create_command(
                tag,
                f"<repo-root>/dist/publication/{_artifact_name(args.version)}",
                args.github_repo,
                f"<repo-root>/dist/publication/{_artifact_stem(args.version)}-release-notes.md",
                _release_title(args.version),
            ),
            "build_success": build_payload.get("success"),
        }
        return _emit_publish_failure(payload, str(exc), args.json)
    except Exception as exc:
        return _emit_publish_result(
            {
                "kind": "publish-error",
                "message": f"local build failed: {exc}; publication skipped",
                "success": False,
                "prepared": False,
                "published": False,
                "version": args.version,
                "tag": tag,
                "artifact_path": None,
                "checksum_path": None,
                "manifest_path": None,
                "release_notes_path": None,
                "evals": {},
                "gh_command": _gh_release_create_command(
                    tag,
                    f"<repo-root>/dist/publication/{_artifact_name(args.version)}",
                    args.github_repo,
                    f"<repo-root>/dist/publication/{_artifact_stem(args.version)}-release-notes.md",
                    _release_title(args.version),
                ),
            },
            args.json,
        )
    payload = {
        "success": bool(build_payload.get("success")),
        "prepared": bool(build_payload.get("prepared")),
        "published": bool(build_payload.get("published")),
        "version": args.version,
        "tag": tag,
        "artifact_path": str(artifact_path),
        "checksum_path": build_payload.get("checksum_path"),
        "manifest_path": build_payload.get("manifest_path"),
        "release_notes_path": build_payload.get("release_notes_path"),
        "evals": build_payload.get("evals", {}),
        "gh_command": build_payload.get("gh_command"),
        "build_success": build_payload.get("build_success", build_payload.get("success")),
    }
    eval_failures = _count_eval_failures(payload["evals"])
    build_succeeded = bool(payload.get("build_success"))
    if not build_succeeded:
        return _emit_publish_failure(payload, _build_failure_message(build_payload), args.json)
    if eval_failures > 0:
        return _emit_publish_failure(payload, _eval_failure_message(payload["evals"]), args.json)

    if args.execute:
        assert args.github_repo is not None
        try:
            view_result = subprocess.run(
                _gh_release_view_command(tag, args.github_repo),
                capture_output=True,
                text=True,
                check=False,
            )
        except OSError as exc:
            return _emit_publish_failure(payload, f"gh release view failed for {tag}: {exc}", args.json)
        if view_result.returncode == 0:
            return _emit_publish_failure(payload, f"release {tag} already exists in {args.github_repo}", args.json)
        if not _release_view_is_not_found(view_result):
            return _emit_publish_failure(
                payload,
                f"gh release view failed for {tag}: {(view_result.stderr or view_result.stdout or '').strip()}",
                args.json,
            )
        try:
            create_result = subprocess.run(
                _gh_release_create_args(
                    tag,
                    str(artifact_path),
                    args.github_repo,
                    str(Path(payload["release_notes_path"])),
                    _release_title(args.version),
                ),
                capture_output=True,
                text=True,
                check=False,
            )
        except OSError as exc:
            return _emit_publish_failure(payload, f"gh release create failed for {tag}: {exc}", args.json)
        if create_result.returncode != 0:
            return _emit_publish_failure(
                payload,
                f"gh release create failed for {tag}: {(create_result.stderr or create_result.stdout or '').strip()}",
                args.json,
            )
        payload["published"] = True
        _write_manifest(payload)

    if args.json:
        print(json.dumps(payload, ensure_ascii=False))
    else:
        prepared = "yes" if payload["prepared"] else "no"
        published = "yes" if payload["published"] else "no"
        print(f"prepared: {prepared}\nartifact: {artifact_path}\npublished: {published}")
    return 0 if payload["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
