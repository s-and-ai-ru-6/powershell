#!/usr/bin/env python3
"""Assignment verification and failure-mode checks for R09-T039 (list-ops)."""

from __future__ import annotations

import hashlib
import json
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPOSITORY_ROOT / "exercises/practice/list-ops"
RUNNER = REPOSITORY_ROOT / "tools/course_checks/r09-t039.py"
EVIDENCE_PATH = Path(__file__).resolve().parent / "results.json"
ANCHORS = ("ListOps test cases", "empty lists", "list to empty list")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_paths(exercise_dir: Path) -> dict[str, Path]:
    config = json.loads((exercise_dir / ".meta/config.json").read_text(encoding="utf-8"))
    files = config["files"]
    return {
        "solution": exercise_dir / files["solution"][0],
        "test": exercise_dir / files["test"][0],
        "example": exercise_dir / files["example"][0],
    }


def learner_hashes() -> dict[str, str]:
    paths = load_paths(EXERCISE_DIR)
    return {
        "solution": sha256_file(paths["solution"]),
        "test": sha256_file(paths["test"]),
    }


def invoke_runner(exercise_dir: Path) -> tuple[int, dict[str, Any]]:
    process = subprocess.run(
        [sys.executable, str(RUNNER), "--exercise-dir", str(exercise_dir)],
        cwd=REPOSITORY_ROOT,
        capture_output=True,
        text=True,
    )
    report = json.loads(process.stdout)
    return process.returncode, report


def run_case(name: str, exercise_dir: Path) -> dict[str, Any]:
    before = learner_hashes()
    return_code, report = invoke_runner(exercise_dir)
    after = learner_hashes()
    return {
        "name": name,
        "returncode": return_code,
        "report": report,
        "working_tree_hashes_unchanged": before == after,
    }


def copy_exercise(destination: Path) -> Path:
    shutil.copytree(EXERCISE_DIR, destination)
    return destination


def get_tool_versions() -> dict[str, str | None]:
    versions: dict[str, str | None] = {"python3": platform.python_version(), "pwsh": None}
    pwsh = shutil.which("pwsh")
    if pwsh:
        process = subprocess.run([pwsh, "--version"], capture_output=True, text=True)
        versions["pwsh"] = process.stdout.strip() or process.stderr.strip()
    return versions


def main() -> int:
    paths = load_paths(EXERCISE_DIR)
    initial_hashes = learner_hashes()
    stub_unsolved = 'Throw "Please implement this function"' in paths["solution"].read_text(encoding="utf-8")
    test_content = paths["test"].read_text(encoding="utf-8")
    expected_test_count = len(re.findall(r'(?m)^\s*It\s+"', test_content))

    success = run_case("reference", EXERCISE_DIR)
    successful_report = success["report"]
    expanded_paths = [item.get("expandedPath", "") for item in successful_report.get("tests", [])]
    anchors_present = all(
        any(anchor in expanded_path for expanded_path in expanded_paths)
        for anchor in ANCHORS
    )

    with tempfile.TemporaryDirectory(prefix="r09_t039_checks_") as temp_name:
        temp_root = Path(temp_name)

        wrong_reference = copy_exercise(temp_root / "assertion_failure")
        wrong_paths = load_paths(wrong_reference)
        wrong_paths["example"].write_text(
            """
Function Invoke-Append { param($List1, $List2) @('wrong') }
Function Invoke-Concatenate { param($Lists) @('wrong') }
Function Invoke-Filter { param($List, $Predicate) @('wrong') }
Function Get-Length { param($List) -1 }
Function Invoke-Map { param($List, $Function) @('wrong') }
Function Invoke-Foldl { param($Function, $List, $Accumulator) -1 }
Function Invoke-Foldr { param($Function, $List, $Accumulator) -1 }
Function Invoke-Reverse { param($List) @('wrong') }
""".lstrip(),
            encoding="utf-8",
        )
        assertion_failure = run_case("assertion_failure", wrong_reference)

        zero_tests = copy_exercise(temp_root / "zero_tests")
        zero_paths = load_paths(zero_tests)
        zero_paths["test"].write_text('Describe "Empty" { }\n', encoding="utf-8")
        zero_test_run = run_case("zero_test_run", zero_tests)

        child_error = copy_exercise(temp_root / "nonzero_child")
        child_paths = load_paths(child_error)
        child_paths["example"].write_text("Function Broken { syntax error\n", encoding="utf-8")
        nonzero_child = run_case("nonzero_child_exit", child_error)

        learner_stub = copy_exercise(temp_root / "learner_stub")
        stub_paths = load_paths(learner_stub)
        shutil.copyfile(stub_paths["solution"], stub_paths["example"])
        stub_run = run_case("learner_stub", learner_stub)

    final_hashes = learner_hashes()
    assertions = {
        "stub_unsolved": stub_unsolved,
        "working_tree_hashes_unchanged": initial_hashes == final_hashes
        and all(
            result["working_tree_hashes_unchanged"]
            for result in (success, assertion_failure, zero_test_run, nonzero_child, stub_run)
        ),
        "reference_passes_all_enabled_cases": (
            success["returncode"] == 0
            and successful_report["total_count"] == expected_test_count
            and successful_report["failed_count"] == 0
            and successful_report["skipped_count"] == 0
            and anchors_present
        ),
        "assertion_failure_rejected": (
            assertion_failure["returncode"] != 0
            and assertion_failure["report"]["failed_count"] > 0
        ),
        "zero_test_run_rejected": (
            zero_test_run["returncode"] != 0
            and zero_test_run["report"]["total_count"] == 0
        ),
        "nonzero_child_exit_rejected": (
            nonzero_child["returncode"] != 0
            and nonzero_child["report"]["returncode"] != 0
        ),
        "learner_stub_rejected": stub_run["returncode"] != 0 and stub_run["report"]["failed_count"] > 0,
    }
    evidence = {
        "task_id": "R09-T039",
        "exercise": "exercises/practice/list-ops",
        "tool_versions": get_tool_versions(),
        "expected_enabled_test_count": expected_test_count,
        "anchors": list(ANCHORS),
        "learner_hashes": {
            "before": initial_hashes,
            "after": final_hashes,
            "unchanged": initial_hashes == final_hashes,
        },
        "reference_run": success,
        "failure_mode_checks": {
            "assertion_failure": assertion_failure,
            "zero_test_run": zero_test_run,
            "nonzero_child_exit": nonzero_child,
            "learner_stub": stub_run,
        },
        "assertions": assertions,
        "exit_code": 0 if all(assertions.values()) else 1,
    }
    EVIDENCE_PATH.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(evidence, indent=2))
    return evidence["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
