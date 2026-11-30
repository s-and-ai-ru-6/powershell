#!/usr/bin/env python3
"""Verification harness for R09-T058 (series metadata, runner, and reference checks)."""

from __future__ import annotations

import json
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
EXERCISE_DIR = REPO_ROOT / "exercises" / "practice" / "series"
CONFIG_PATH = EXERCISE_DIR / ".meta" / "config.json"
MAINTENANCE_PATH = EXERCISE_DIR / ".meta" / "maintenance.md"
WORK_DIR = Path(__file__).resolve().parent
RESULTS_PATH = WORK_DIR / "results.json"
REPORT_PATH = WORK_DIR / "report.md"

REQUIRED_FILE_GROUPS = ("solution", "test", "example")
OPTIONAL_FILE_GROUPS = ("editor",)
NAMED_CASES = [
    "Test Get-Slices.Passing Tests.slices of one from one",
    "Test Get-Slices.Passing Tests.slices of one from two",
]
EXPECTED_TOTAL_CASES = 11


class MetadataValidationError(ValueError):
    """Raised when exercise config.json files metadata fails validation."""


class PesterExecutionError(RuntimeError):
    """Raised when pwsh/Invoke-Pester fails or violates test count assertions."""


def validate_files_metadata(config: dict[str, Any], exercise_dir: Path) -> dict[str, list[Path]]:
    """Parse and validate config['files'] entries against exercise_dir."""
    files_obj = config.get("files")
    if not isinstance(files_obj, dict):
        raise MetadataValidationError("Missing or non-object 'files' section in config.json")

    resolved_exercise_dir = exercise_dir.resolve()
    resolved_groups: dict[str, list[Path]] = {}

    for group in REQUIRED_FILE_GROUPS:
        if group not in files_obj or not isinstance(files_obj[group], list) or not files_obj[group]:
            raise MetadataValidationError(f"Missing or empty required files.{group} list")

    for group in REQUIRED_FILE_GROUPS + OPTIONAL_FILE_GROUPS:
        if group not in files_obj:
            continue
        entries = files_obj[group]
        if not isinstance(entries, list):
            raise MetadataValidationError(f"files.{group} must be a list")

        group_paths: list[Path] = []
        for raw_entry in entries:
            if not isinstance(raw_entry, str) or not raw_entry.strip():
                raise MetadataValidationError(f"Invalid empty/non-string path in files.{group}: {raw_entry!r}")

            posix_path = PurePosixPath(raw_entry)
            if posix_path.is_absolute() or raw_entry.startswith("\\"):
                raise MetadataValidationError(
                    f"Absolute path rejected in files.{group}: {raw_entry}"
                )
            if ".." in posix_path.parts:
                raise MetadataValidationError(
                    f"Parent traversal ('..') rejected in files.{group}: {raw_entry}"
                )

            candidate = (resolved_exercise_dir / raw_entry).resolve()
            try:
                candidate.relative_to(resolved_exercise_dir)
            except ValueError as exc:
                raise MetadataValidationError(
                    f"Path resolves outside exercise directory in files.{group}: {raw_entry}"
                ) from exc

            if not candidate.is_file():
                raise MetadataValidationError(
                    f"Declared file does not exist for files.{group}: {raw_entry} ({candidate})"
                )

            group_paths.append(candidate)

        resolved_groups[group] = group_paths

    return resolved_groups


def verify_learner_stub_unsolved(solution_path: Path) -> None:
    content = solution_path.read_text(encoding="utf-8")
    if 'throw "please implement this function"' not in content.lower():
        raise AssertionError(
            f"Learner stub {solution_path} appears modified; expected 'Throw \"Please implement this function\"'"
        )


def verify_maintenance_doc() -> None:
    if not MAINTENANCE_PATH.is_file():
        raise AssertionError(f"Maintenance document missing: {MAINTENANCE_PATH}")
    text = MAINTENANCE_PATH.read_text(encoding="utf-8")
    required_snippets = (
        "exercises/practice/series/Series.ps1",
        "exercises/practice/series/.meta/Series.example.ps1",
        "exercises/practice/series/Series.tests.ps1",
        "exercises/practice/series/.meta/tests.toml",
        "exercises/practice/series/.docs/instructions.md",
        "bin/run-tests.ps1",
        "Invoke-Pester",
    )
    for snippet in required_snippets:
        if snippet not in text:
            raise AssertionError(f"Maintenance document {MAINTENANCE_PATH} missing reference to {snippet!r}")


def find_pwsh() -> str:
    pwsh = shutil.which("pwsh")
    if not pwsh:
        raise RuntimeError("pwsh (PowerShell) executable not found in PATH.")
    return pwsh


def evaluate_pester_process(returncode: int, stdout: str, stderr: str) -> dict[str, Any]:
    """Validate child exit code, parse Pester JSON output, and enforce count assertions."""
    if returncode != 0:
        raise PesterExecutionError(
            f"pwsh exited with non-zero code {returncode}.\nSTDOUT:\n{stdout}\nSTDERR:\n{stderr}"
        )

    stripped = stdout.strip()
    if stripped.startswith("{"):
        json_text = stripped
    else:
        json_start = stripped.rfind("\n{")
        if json_start == -1:
            raise PesterExecutionError(f"Could not locate JSON output from pwsh.\nSTDOUT:\n{stdout}")
        json_text = stripped[json_start + 1 :]

    data = json.loads(json_text)
    total = int(data.get("totalCount", 0))
    failed = int(data.get("failedCount", 0))
    if total == 0:
        raise PesterExecutionError("Zero-test run detected: TotalCount == 0")
    if failed > 0:
        raise PesterExecutionError(f"Test assertion failure: FailedCount == {failed}")
    return data


def run_pester_in_temp(
    pwsh: str,
    exercise_dir: Path,
    solution_rel: Path,
    test_rel: Path,
    example_rel: Path,
) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(prefix="series_check_") as tmp_dir:
        tmp_exercise = Path(tmp_dir) / "series"
        # Copy the entire exercise directory including dotfiles (.meta, .docs, etc.)
        shutil.copytree(exercise_dir, tmp_exercise)

        dest_solution = tmp_exercise / solution_rel
        src_example = tmp_exercise / example_rel
        shutil.copy2(src_example, dest_solution)

        test_file = tmp_exercise / test_rel
        ps_script = (
            "$ErrorActionPreference = 'Stop'; "
            "$pester = Get-Module -ListAvailable Pester | Sort-Object Version -Descending | Select-Object -First 1; "
            "if (-not $pester) { throw 'Pester module is not installed' }; "
            "Import-Module Pester -Force; "
            f"$res = Invoke-Pester -Path '{test_file}' -PassThru; "
            "$tests = @($res.Tests | ForEach-Object { "
            "[ordered]@{ name = $_.ExpandedPath; result = $_.Result; passed = ($_.Result -eq 'Passed') } "
            "}); "
            "$out = [ordered]@{ "
            "pwshVersion = $PSVersionTable.PSVersion.ToString(); "
            "pesterVersion = $pester.Version.ToString(); "
            "totalCount = $res.TotalCount; "
            "passedCount = $res.PassedCount; "
            "failedCount = $res.FailedCount; "
            "skippedCount = $res.SkippedCount; "
            "tests = $tests "
            "}; "
            "$out | ConvertTo-Json -Depth 5"
        )

        proc = subprocess.run(
            [pwsh, "-NoProfile", "-NonInteractive", "-Command", ps_script],
            cwd=str(tmp_exercise),
            capture_output=True,
            text=True,
        )
        return evaluate_pester_process(proc.returncode, proc.stdout, proc.stderr)


def run_invalid_metadata_fixtures() -> list[dict[str, Any]]:
    """Test three deliberately invalid metadata fixtures in temporary copies."""
    fixtures = [
        {
            "name": "missing-reference",
            "override": {"example": [".meta/Missing.example.ps1"]},
            "expected_error_substring": "Declared file does not exist for files.example",
        },
        {
            "name": "missing-test",
            "override": {"test": ["Missing.tests.ps1"]},
            "expected_error_substring": "Declared file does not exist for files.test",
        },
        {
            "name": "outside-exercise",
            "override": {"solution": ["../pangram/Pangram.ps1"]},
            "expected_error_substring": "Parent traversal ('..') rejected in files.solution",
        },
    ]

    results: list[dict[str, Any]] = []
    base_config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))

    with tempfile.TemporaryDirectory(prefix="series_fixtures_") as tmp_dir:
        tmp_exercise = Path(tmp_dir) / "series"
        shutil.copytree(EXERCISE_DIR, tmp_exercise)

        for fixture in fixtures:
            cfg = json.loads(json.dumps(base_config))
            cfg["files"].update(fixture["override"])
            try:
                validate_files_metadata(cfg, tmp_exercise)
            except MetadataValidationError as exc:
                err_msg = str(exc)
                if fixture["expected_error_substring"] not in err_msg:
                    raise AssertionError(
                        f"Fixture {fixture['name']} failed with unexpected error: {err_msg}"
                    ) from exc
                results.append(
                    {
                        "fixture": fixture["name"],
                        "input": fixture["override"],
                        "expected": f"MetadataValidationError containing {fixture['expected_error_substring']!r}",
                        "actual": err_msg,
                        "passed": True,
                    }
                )
            else:
                raise AssertionError(
                    f"Fixture {fixture['name']} unexpectedly passed validation!"
                )

    return results


def run_failure_mode_self_checks(pwsh: str) -> list[dict[str, Any]]:
    """Verify the checker fails on zero-test run, non-zero child exit, and assertion failure."""
    checks: list[dict[str, Any]] = []

    # 1. Zero-test run
    try:
        evaluate_pester_process(
            0,
            json.dumps({"totalCount": 0, "passedCount": 0, "failedCount": 0, "tests": []}),
            "",
        )
    except PesterExecutionError as exc:
        checks.append(
            {
                "check": "zero-test-run",
                "expected": "PesterExecutionError (TotalCount == 0)",
                "actual": str(exc),
                "passed": "TotalCount == 0" in str(exc),
            }
        )
        if not checks[-1]["passed"]:
            raise AssertionError(f"Unexpected zero-test error: {exc}") from exc
    else:
        raise AssertionError("Zero-test run did not raise PesterExecutionError")

    # 2. Non-zero child exit (real pwsh subprocess exiting 2)
    proc = subprocess.run(
        [pwsh, "-NoProfile", "-NonInteractive", "-Command", "exit 2"],
        capture_output=True,
        text=True,
    )
    try:
        evaluate_pester_process(proc.returncode, proc.stdout, proc.stderr)
    except PesterExecutionError as exc:
        checks.append(
            {
                "check": "non-zero-child-exit",
                "expected": "PesterExecutionError (non-zero exit code 2)",
                "actual": str(exc).splitlines()[0],
                "passed": "non-zero code 2" in str(exc),
            }
        )
        if not checks[-1]["passed"]:
            raise AssertionError(f"Unexpected non-zero exit error: {exc}") from exc
    else:
        raise AssertionError("Non-zero child exit did not raise PesterExecutionError")

    # 3. Assertion failure (FailedCount > 0)
    try:
        evaluate_pester_process(
            0,
            json.dumps({"totalCount": 1, "passedCount": 0, "failedCount": 1, "tests": []}),
            "",
        )
    except PesterExecutionError as exc:
        checks.append(
            {
                "check": "assertion-failure",
                "expected": "PesterExecutionError (FailedCount > 0)",
                "actual": str(exc),
                "passed": "FailedCount == 1" in str(exc),
            }
        )
        if not checks[-1]["passed"]:
            raise AssertionError(f"Unexpected assertion-failure error: {exc}") from exc
    else:
        raise AssertionError("Assertion failure did not raise PesterExecutionError")

    return checks


def write_report(results: dict[str, Any]) -> None:
    lines = [
        "# R09-T058 Verification Report (`series`)",
        "",
        "## Tool Versions",
        f"- Python: `{results['toolVersions']['python']}`",
        f"- PowerShell (`pwsh`): `{results['toolVersions']['pwsh']}`",
        f"- Pester: `{results['toolVersions']['pester']}`",
        "",
        "## Real Metadata & Stub Check",
        f"- Config path: `{results['realMetadata']['configPath']}`",
        f"- Resolved solution: `{results['realMetadata']['resolved']['solution'][0]}` (unsolved stub verified)",
        f"- Resolved test: `{results['realMetadata']['resolved']['test'][0]}`",
        f"- Resolved example: `{results['realMetadata']['resolved']['example'][0]}`",
        "",
        "## Invalid Metadata Fixtures",
        "| Fixture | Expected | Actual | Status |",
        "| --- | --- | --- | --- |",
    ]
    for fx in results["invalidMetadataFixtures"]:
        lines.append(
            f"| `{fx['fixture']}` | {fx['expected']} | `{fx['actual']}` | {'PASS' if fx['passed'] else 'FAIL'} |"
        )

    lines.extend(
        [
            "",
            "## Pester Execution Against Reference (Temporary Copy)",
            f"- Executed cases: `{results['pesterRun']['totalCount']}`",
            f"- Passed: `{results['pesterRun']['passedCount']}`",
            f"- Failed: `{results['pesterRun']['failedCount']}`",
            f"- Skipped: `{results['pesterRun']['skippedCount']}`",
            "",
            "| Test Case | Result |",
            "| --- | --- |",
        ]
    )
    for test in results["pesterRun"]["tests"]:
        lines.append(f"| `{test['name']}` | {test['result']} |")

    lines.extend(
        [
            "",
            "## Failure-Mode Self-Checks",
            "| Check | Expected | Actual | Status |",
            "| --- | --- | --- | --- |",
        ]
    )
    for chk in results["failureModeSelfChecks"]:
        lines.append(
            f"| `{chk['check']}` | {chk['expected']} | `{chk['actual']}` | {'PASS' if chk['passed'] else 'FAIL'} |"
        )

    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    pwsh = find_pwsh()
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))

    # 1. Validate real config.json files object
    resolved = validate_files_metadata(config, EXERCISE_DIR)
    solution_path = resolved["solution"][0]
    test_path = resolved["test"][0]
    example_path = resolved["example"][0]

    # 2. Verify learner stub is still unsolved & maintenance doc is present
    verify_learner_stub_unsolved(solution_path)
    verify_maintenance_doc()

    # 3. Verify deliberately invalid metadata fixtures fail as intended
    fixture_results = run_invalid_metadata_fixtures()

    # 4. Run Invoke-Pester -PassThru in an isolated temporary copy with reference substituted
    solution_rel = solution_path.relative_to(EXERCISE_DIR.resolve())
    test_rel = test_path.relative_to(EXERCISE_DIR.resolve())
    example_rel = example_path.relative_to(EXERCISE_DIR.resolve())
    pester_result = run_pester_in_temp(pwsh, EXERCISE_DIR, solution_rel, test_rel, example_rel)

    if pester_result["totalCount"] != EXPECTED_TOTAL_CASES:
        raise AssertionError(
            f"Expected {EXPECTED_TOTAL_CASES} executed cases, got {pester_result['totalCount']}"
        )

    test_names = {t["name"]: t for t in pester_result["tests"]}
    for named_case in NAMED_CASES:
        if named_case not in test_names or not test_names[named_case]["passed"]:
            raise AssertionError(f"Named case did not pass: {named_case}")

    # 5. Verify failure-mode detection (zero-test, non-zero exit, assertion failure)
    self_checks = run_failure_mode_self_checks(pwsh)

    results = {
        "task": "R09-T058",
        "exercise": "series",
        "toolVersions": {
            "python": platform.python_version(),
            "pwsh": pester_result["pwshVersion"],
            "pester": pester_result["pesterVersion"],
        },
        "realMetadata": {
            "configPath": str(CONFIG_PATH.relative_to(REPO_ROOT)),
            "filesInput": config["files"],
            "resolved": {
                k: [str(p.relative_to(REPO_ROOT)) for p in v]
                for k, v in resolved.items()
            },
            "learnerStubUnsolved": True,
            "maintenanceDocVerified": True,
        },
        "invalidMetadataFixtures": fixture_results,
        "pesterRun": pester_result,
        "failureModeSelfChecks": self_checks,
    }

    RESULTS_PATH.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    write_report(results)

    print(
        f"R09-T058 check PASSED: {pester_result['passedCount']}/{pester_result['totalCount']} "
        f"cases passed; 3 invalid metadata fixtures rejected; 3 failure-mode checks passed."
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"R09-T058 check FAILED: {exc}", file=sys.stderr)
        sys.exit(1)
