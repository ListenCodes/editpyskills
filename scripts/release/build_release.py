from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

REPO_ROOT = Path(__file__).resolve().parents[2]
DIST_ROOT = REPO_ROOT / "dist"
ARTIFACT_PATH = DIST_ROOT / "editpyskills-local-release.zip"
CURATED_PATHS = [
    "README.md",
    "DESIGN.md",
    "packages/core",
    "packages/installer",
    "packages/plugin",
    "skills",
    "scripts/install",
    "scripts/uninstall",
    "scripts/doctor",
    "scripts/release",
    "evals",
]


def _run_eval_suite(suite: str) -> dict[str, object]:
    command = [
        sys.executable,
        str(REPO_ROOT / "scripts/release/run_evals.py"),
        "--suite",
        suite,
        "--json",
    ]
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode not in (0, 1):
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or f"eval suite failed: {suite}")
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"eval suite returned invalid json: {suite}") from exc


def _iter_release_files() -> list[tuple[Path, Path]]:
    files: list[tuple[Path, Path]] = []
    for relative_path in CURATED_PATHS:
        absolute_path = REPO_ROOT / relative_path
        if absolute_path.is_file():
            files.append((absolute_path, Path(relative_path)))
            continue
        for path in sorted(absolute_path.rglob("*")):
            if not path.is_file():
                continue
            if "__pycache__" in path.parts or path.suffix == ".pyc":
                continue
            files.append((path, path.relative_to(REPO_ROOT)))
    return files


def build_release() -> dict[str, object]:
    evals = {
        "routing": _run_eval_suite("routing"),
        "skills": _run_eval_suite("skills"),
    }
    DIST_ROOT.mkdir(parents=True, exist_ok=True)
    with ZipFile(ARTIFACT_PATH, "w", compression=ZIP_DEFLATED) as archive:
        for source_path, archive_path in _iter_release_files():
            archive.write(source_path, arcname=archive_path.as_posix())
    failed = evals["routing"]["failed"] + evals["skills"]["failed"]
    return {
        "success": failed == 0,
        "local_only": True,
        "published": False,
        "artifact_path": str(ARTIFACT_PATH),
        "included_paths": list(CURATED_PATHS),
        "evals": evals,
    }


def _print_text(payload: dict[str, object]) -> None:
    print(f"artifact: {payload['artifact_path']}")
    print("local-only: yes")
    print("published: no")
    print(f"routing: {payload['evals']['routing']['passed']}/{payload['evals']['routing']['total']}")
    print(f"skills: {payload['evals']['skills']['passed']}/{payload['evals']['skills']['total']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="build_release.py")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    payload = build_release()
    if args.json:
        print(json.dumps(payload, ensure_ascii=False))
    else:
        _print_text(payload)
    failed = payload["evals"]["routing"]["failed"] + payload["evals"]["skills"]["failed"]
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
