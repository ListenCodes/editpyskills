from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "packages/core/src"))

from editpyskills.adapters.opencode import OpenCodeContext, build_opencode_action


def _load_cases(relative_path: str) -> list[dict[str, object]]:
    return json.loads((REPO_ROOT / relative_path).read_text(encoding="utf-8"))


def _run_routing_case(case: dict[str, object]) -> dict[str, object]:
    context = OpenCodeContext(**case["context"])
    expected = case["expected"]
    action = build_opencode_action(context)
    passed = (
        action.strategy == expected["strategy"]
        and action.execution == expected["execution"]
        and (action.helper is not None) == expected["helper"]
        and all(reason in action.reasons for reason in expected["reasons"])
    )
    details = {
        "strategy": action.strategy,
        "execution": action.execution,
        "reasons": list(action.reasons),
        "helper": action.helper is not None,
    }
    return {"name": case["name"], "passed": passed, "details": details}


def _run_skill_case(case: dict[str, object]) -> dict[str, object]:
    skill_path = REPO_ROOT / case["path"]
    details = {"path": str(skill_path), "contains": list(case["contains"])}
    if not skill_path.exists():
        return {"name": case["name"], "passed": False, "details": details}
    content = skill_path.read_text(encoding="utf-8")
    passed = all(snippet in content for snippet in case["contains"])
    return {"name": case["name"], "passed": passed, "details": details}


def _build_summary(suite: str, cases: list[dict[str, object]]) -> dict[str, object]:
    passed = sum(1 for case in cases if case["passed"])
    total = len(cases)
    return {
        "suite": suite,
        "total": total,
        "passed": passed,
        "failed": total - passed,
        "cases": cases,
    }


def run_suite(suite: str) -> dict[str, object]:
    if suite == "routing":
        cases = [_run_routing_case(case) for case in _load_cases("evals/routing/opencode-routing-cases.json")]
        return _build_summary(suite, cases)
    cases = [_run_skill_case(case) for case in _load_cases("evals/skills/opencode-skill-cases.json")]
    return _build_summary(suite, cases)


def _print_text(summary: dict[str, object]) -> None:
    print(f"suite: {summary['suite']}")
    print(f"passed: {summary['passed']}/{summary['total']}")
    for case in summary["cases"]:
        status = "PASS" if case["passed"] else "FAIL"
        print(f"- {status} {case['name']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="run_evals.py")
    parser.add_argument("--suite", choices=("routing", "skills"), required=True)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    summary = run_suite(args.suite)
    if args.json:
        print(json.dumps(summary, ensure_ascii=False))
    else:
        _print_text(summary)
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
